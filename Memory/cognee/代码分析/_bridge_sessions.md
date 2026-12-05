# 深度解析：`_bridge_sessions()`——这次发现它**比我们上一轮纠正的还要精细**，Stage 1+2 确实是真·增量机制

> 这次往下挖到了具体的任务实现,发现一个值得专门补充的事实：**上一轮核实"是否全量扫描"时,我纠正了两篇分析把 `improve()` 整体说成"增量式"的错误——但这次读完 `_bridge_sessions()` 内部两个子阶段的真实代码后,发现它们自己确实实现了真正的增量机制,只是和那两篇分析描述的具体方式不一样**。引用行号为 [improve.py:338-384]、[memify_pipelines/apply_feedback_weights.py]、[memify_pipelines/persist_sessions_in_knowledge_graph.py]、[tasks/memify/apply_feedback_weights.py]、[tasks/memify/extract_feedback_qas.py]、[tasks/memify/extract_user_sessions.py]、[tasks/memify/cognify_session.py]。

---

## 通俗比喻：两位"誊写员"，各自拿着一支"书签"，只誊写上次停下之后的新内容

`_bridge_sessions()` 雇了两位誊写员,各自负责一本不同的账本,但**他们都用了同一个聪明的技巧——在自己上次停笔的地方夹一张书签,下次来接着誊写,绝不从头重抄**：

- **誊写员甲（反馈权重）**：他**不管整本账本,只盯着"被打过星级评价、而且还没被誊写过"的那几条记录**。誊写完一条,立刻在这条记录上盖一个"已誊写"的章，下次翻到这一条,看到章就直接跳过。
- **誊写员乙（持久化问答）**：他在每本账本的封面上夹一张**书签**，上面写着"上次誊写到第几条"。每次重新翻开账本,他**只看书签后面的新内容**，誊写完,把书签挪到新的位置。**如果账本莫名其妙变薄了（被清空重建过）**,书签上的数字反而比账本现有的内容还多——誊写员意识到"书签失效了",干脆把书签重置到开头,重新抄一遍。

**这两位誊写员,和我们上一轮见过的"仓库盘点员"（Stage 3 三元组嵌入,每次都把整个仓库重新盘点一遍）,是完全不同的工作方式**。

---

## 一、顶层编排——两个子任务,失败处理的严格程度不一样 [improve.py:338-384]

```python
async def _bridge_sessions(dataset, session_ids, user, feedback_alpha, run_in_background):
    # Stage 1
    try:
        await apply_feedback_weights_pipeline(user=user, session_ids=session_ids, dataset=dataset, alpha=feedback_alpha, run_in_background=run_in_background)
    except Exception as e:
        logger.warning("improve: feedback weights failed (non-fatal): %s", e)

    # Stage 2 —— 注意：这里没有包 try/except！
    await persist_sessions_in_knowledge_graph_pipeline(user=user, session_ids=session_ids, dataset=dataset, run_in_background=run_in_background)
```

**一个容易忽略的不对称**：Stage 1（反馈权重）失败是**非致命的**,被 try/except 吞掉只打警告日志；**Stage 2（持久化问答）没有这层保护**——**如果这一步真的抛异常,会直接往上传,打断整个 `_bridge_sessions()` 甚至整个 `improve()` 调用**。这意味着设计者认为"把会话问答写进永久图谱"这件事的失败**比"调一下权重"更严重,值得让调用方知道**。

**两个子任务都复用了同一个通用引擎——`memify()`**，只是各自传入**自定义的** `extraction_tasks`/`enrichment_tasks`——这正是我们前面深挖过的"memify 的可插拔任务架构"在这里的具体应用：**`_bridge_sessions` 不是单独写了一套流水线,是拿着我们之前详细拆过的那套通用 memify 引擎,换了两套不同的任务组合塞进去跑**。

两个管道还共享几个相同的前置动作：**显式检查写权限**（`get_authorized_existing_datasets(..., permission_type="write")`,没权限直接报错)、**设置 `session_user` 上下文变量**（我们很早深挖过的那个 `ContextVar`,这里是它的另一个真实消费场景——下游任务通过 `session_user.get()` 拿到"是谁在做这次 improve"）、以及**同一条防死锁注释**："No `set_database_global_context_variables` scope around `memify`: the pipeline enters it itself under the dataset lock...can deadlock the process (SDK-483)"——和我们更早深挖 `forget()` 时见过的**同一个内部 bug 编号**，说明"数据集锁必须先于队列名额"这条规则是一条贯穿多处代码的系统性约束,不是局部补丁。

---

## 二、Stage 1：反馈权重——真正意义上的"只处理新的、精确定位目标"

### 预筛选——`extract_feedback_qas.py` 的 `_is_eligible()` [16-42]

```python
def _is_eligible(entry: SessionQAEntry) -> bool:
    if not (1 <= feedback_score <= 5): return False
    if memify_metadata.get(MEMIFY_METADATA_FEEDBACK_WEIGHTS_APPLIED_KEY) is True: return False   # ← 已处理过的，跳过
    return has_node_ids or has_edge_ids
```

**三个条件缺一不可**：必须有合法的 1-5 分评价；**必须没有被标记为"已经应用过权重"**；必须这条问答真的引用过具体的图节点/边。**这是真正的增量过滤**——下一次 `improve()` 再跑,已经处理过的 QA 条目不会被再次纳入。

### 打分公式——一个标准的"流式指数移动平均" [apply_feedback_weights.py:44-57]

```python
def normalize_feedback_score(feedback_score: int) -> float:
    return (feedback_score - 1) / 4          # 1~5 分线性映射到 0~1

def stream_update_weight(previous_weight, normalized_rating, alpha) -> float:
    updated = float(previous_weight) + alpha * (normalized_rating - float(previous_weight))
    return round(max(0.0, min(1.0, updated)), 4)
```

**这是经典的流式均值更新公式**（和强化学习/在线学习里常见的"新估计值 = 旧估计值 + 学习率×(新观测-旧估计值)"是同一个形式）——`alpha` 就是学习率（我们之前见过默认 0.1）,**旧权重离新评价"学"多远,由 `alpha` 控制**，结果被裁剪在 `[0,1]` 区间并四舍五入到 4 位小数。

### 精确定位，不扫全图 [apply_feedback_weights.py:139-209]

```python
node_ids = _extract_ids(item.get("used_graph_element_ids"), "node_ids")
edge_ids = _extract_ids(item.get("used_graph_element_ids"), "edge_ids")
node_success = await _update_element_weights(ids=node_ids, ..., get_weights=graph_engine.get_node_feedback_weights, set_weights=graph_engine.set_node_feedback_weights)
```

**只对 `used_graph_element_ids` 里明确列出的那几个节点/边做 `get→算→set`**——这是**唯一一处真正符合"向量引导/精确打击"叙事的代码**（和我们上一轮核实时批评的那个"原文把检索时的邻域投影机制错按在 improve 身上"不同,这里不靠向量检索定位,是**直接拿着问答记录里存的具体 ID 去更新**,更直接）。

### 处理完立刻打标记,防止重复处理 [94-136]

```python
await session_manager.update_qa(user_id=..., session_id=..., qa_id=..., memify_metadata={MEMIFY_METADATA_KEY: success})
```

无论成功还是失败（`success=qa_success`）,都会在这条 QA 记录上写回处理结果——**这就是上面 `_is_eligible()` 过滤逻辑能生效的根本原因**：下次来,这个标记已经是 `True`,直接被跳过。

---

## 三、Stage 2：持久化问答——靠一个"水位线"（watermark）实现真正的增量持久化

### 读取水位线,只取水位线之后的新内容 [extract_user_sessions.py:57-110]

```python
persisted_count = await get_persisted_qa_count(session_manager, user_id, session_id)
if persisted_count > len(qa_data):
    # 会话变薄了（被清空重建过）：水位线失效，当作从零开始
    persisted_count = 0
new_entries = qa_data[persisted_count:]
if not new_entries:
    logger.info("Session %s already persisted up to entry %d, nothing new", ...)
    continue
```

文档字符串原话直接点明了设计意图（[20-28]）："读取持久化水位线…只产出水位线以上的问答条目…**一个没有新条目的会话不会产出任何东西,所以对一个没变化的会话重跑 improve() 不会做任何摄入工作**"——**这正是我们上一轮核实时苦苦寻找、却在 Stage 3 里没找到的那种"真正的 delta 增量机制"，在 Stage 2 里确实存在**。

**水位线失效的自愈处理**：如果会话的条目数**反而比水位线记录的还少**（说明会话被清空重建过,水位线是"过期的"）,直接把水位线当成 0,重新持久化全部内容——这也解释了我们更早之前在 `invalidate_sessions.py` 里见过的那句注释："Writes only ever lower the watermark; a too-low value is safe (the next improve() re-persists a little extra, deduped at add())"——**现在可以完整串起来**：`invalidate_sessions` 删除受污染的 QA 后,会把水位线**降低**（而不是删掉),这样下次 `extract_user_sessions` 读到的"水位线之后的条目"会比实际应该持久化的**多一点点**，但这完全没问题,因为 `cognify_session` 再往下走到 `add()` 时**靠内容哈希去重**,多传一点重复内容不会产生脏数据。

### 持久化+**只在成功之后才推进水位线** [cognify_session.py:55-99]

```python
await cognee.add(window.text, dataset_id=dataset_id, node_set=["user_sessions_from_cache"], user=user)
cognify_result = await cognee.cognify(datasets=[dataset_id], user=user, raise_on_error=False)
errored_run = get_errored_run_info(cognify_result)
if errored_run is not None:
    logger.error("...watermark not advanced, window will be retried on the next improve()")
    continue
await save_persisted_qa_count(get_session_manager(), user_id=window.user_id, session_id=window.session_id, persisted_qa_count=window.persisted_qa_count)
```

**这是一个"先写入、确认成功、再挪书签"的安全模式**——`cognify(raise_on_error=False)` 故意不让单个会话窗口的失败抛异常中断整个 memify 批次（注释：[70-73]"一个窗口构建失败不能杀死整个 memify 运行"),而是**检查这次运行的结果,只有真正成功才推进水位线**；失败的话**水位线原地不动,这个窗口会在下一次 `improve()` 时被重新提取、重新尝试**——这是一个**天然具备重试幂等性**的设计（靠 `add()` 的内容哈希去重,重复尝试不会导致内容重复写入两遍）。

---

## 四、对上一轮核实结论的精确补充

我们上一轮核实时下的结论是"`improve()` 不是整体增量式的,原文混淆了内存优化和扫描范围优化"——**这个结论依然成立,但现在可以更精确**：

|阶段|是否真的增量|增量机制|
|---|---|---|
|Stage 1（反馈权重）|**是**|`memify_metadata` 标记位,已处理的 QA 直接跳过|
|Stage 2（持久化问答）|**是**|每会话一个"持久化水位线"，只处理水位线之后的新条目|
|Stage 3（三元组嵌入/memify_enrichment）|**否**|无任何筛选机制,每次从 `offset=0` 重新扫描整个数据集的图|

**所以更准确的说法是**：**`_bridge_sessions()`（也就是 Stage 1+2,`improve()` 里真正"和 `session_ids` 相关"的那部分）确实是增量式的、真正避免了重复工作**——这恰恰是那两篇被核实的分析**本该拿来举例、但举错了例子**的地方（它们举的是 `feedback_weights`/`global_context_index` 这两个和 session_ids 无关或默认关闭的阶段,而不是 Stage 1/2 这两个真正增量运作的阶段）；**但它们把这份"局部的增量优势"错误地推广到了整个 `improve()` 调用,尤其是推广到了 Stage 3（三元组嵌入）身上,而 Stage 3 恰恰是唯一一个"无条件执行、每次全量重扫"的阶段**。

需要我继续深挖哪一块？比如 `session_persist_watermark.py` 这个模块具体怎么存储"水位线"这个数字（是存在会话缓存的哪张表/哪个 key 里),或者去确认 `_update_element_weights()` 里"部分节点找不到就算整体失败"这个判定逻辑具体的后续影响（`all_found` 这个变量为 False 时,`memify_metadata` 会被标记成什么)？