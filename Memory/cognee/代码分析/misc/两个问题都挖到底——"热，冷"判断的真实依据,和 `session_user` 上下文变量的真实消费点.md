# 深度解析：两个问题都挖到底——"热/冷"判断的真实依据,和 `session_user` 上下文变量的真实消费点

## 一、`assess_memory_readiness()` 怎么判断"热/冷"——一个意外的发现：**阈值对比的目标值,根本不是真实的图谱数据点数量**

### 通俗比喻

想象医院要判断"手术室今天是不是已经准备好了"。你可能以为他们会**真的进去数一数手术室里摆了多少件器械**（真实的图谱数据点数量）。**但实际上,这套检查完全没有进手术室**——它做的是**翻一下前台的"手术登记本"**（关系型数据库里的 `pipeline_runs` 表）：**"有没有一条记录写着'某台手术已顺利完成'？"**。如果有,护士长就直接在白板上写一个**巨大的、象征性的数字"20亿"**（`_WARM_COUNT = 2**31`），代表"反正肯定够热,不用再细数了"。**所谓的'阈值',比较的不是真实器械数,而是这个象征性的'20亿'**。

### 专业解析——真实的判断逻辑 [graph_warmup.py]

**第一步：`get_graph_build_status()` 完全不碰图/向量数据库**——文件头注释直接写明（[1-2]）："The probe never touches a graph or vector engine: it reads the relational `pipeline_runs` table"。具体判断按优先级走三道查询：

1. **"热" 判定**（[109-122]）：

```python
warm = exists(PipelineRun.dataset_id IN ids AND status == DATASET_PROCESSING_COMPLETED AND pipeline_name != "add_pipeline")
if warm: return WarmupProbe(STATE_WARM, _WARM_COUNT)
```

只要有**任何一条**非"仅暂存"（排除 `add_pipeline`,因为那只是把数据搬进来,还没真正建图）的流水线记录,状态是"已完成"——**直接判定为热**，数据点数直接填成 `_WARM_COUNT`（2³¹,一个象征"肯定够"的哨兵值,而不是真的去数）。

2. **"建图失败" 判定**（[124-139]）：

```python
latest_errored = 最近一条 status==DATASET_PROCESSING_ERRORED AND pipeline_name!="add_pipeline" 的记录
if latest_errored: return WarmupProbe(STATE_BUILD_FAILED, 0, error_class=..., error_message=...)
```

如果没有成功的,但有一条真正建图（非暂存）的流水线**失败了**——判定为"建图失败",并把那次失败的具体错误类型/错误信息带出来（对应我们之前看到的 `_run_graph` 里那条"Memory build failed... Fix the cause and re-run"提示）。

3. **"仅暂存,算一个保险的热"**（[142-156]）：

```python
any_run = exists(dataset_id IN ids AND pipeline_name IS NOT NULL)
if any_run: return WarmupProbe(STATE_WARM, _WARM_COUNT)   # fail-safe
return WarmupProbe(STATE_NEVER_BUILT, 0)
```

如果连失败的记录都没有,但**至少跑过一次任何流水线**（哪怕只是 `add_pipeline` 暂存,或者一个自定义流水线压根没留下标准日志）,**也算热**——注释解释了原因："只跑过暂存流水线,或者一个自定义流水线建了图但没走标准日志记录,这两种情况我们都不确定它到底有没有图,宁可保守地放行,别误判成冷"。**只有真正什么流水线记录都没有,才是 `NEVER_BUILT`**。

**第二步：`recall_warmup_threshold` 这个阈值,实际对比的是什么** [199-204]：

```python
probe = await get_graph_build_status(user, dataset_ids)
if probe.is_warm and probe.datapoint_count < min(config.recall_warmup_threshold, _WARM_COUNT):
    probe = WarmupProbe(STATE_NEVER_BUILT, probe.datapoint_count)
```

**这是唯一用到 `recall_warmup_threshold` 的地方**——理论设计意图是："如果判定为热,但'数据点数'低于阈值,就把它降级回'没建过'"。**但仔细推演这个条件会发现一个值得指出的现象**：

- `probe.is_warm` 为真时,`probe.datapoint_count` **永远精确等于** `_WARM_COUNT`（2³¹）——因为上面三条"热"判定路径,填的都是这同一个常量,从来不是真实计数。
- 比较的右边是 `min(config.recall_warmup_threshold, _WARM_COUNT)`——**这个 `min()` 保证了比较值永远不会超过 `_WARM_COUNT`**。
- 所以这个判断实际上等价于：**`_WARM_COUNT < min(某个值, _WARM_COUNT)`**——而 `min(任意值, _WARM_COUNT)` 的结果**数学上永远小于或等于 `_WARM_COUNT`**,绝不可能大于它。

**也就是说,只要读代码推演,这条"降级"判断在当前 `get_graph_build_status()` 的实现下,无论 `recall_warmup_threshold` 配成多大,逻辑上都不会被触发**——这不是我的猜测,是这几个常量和比较式摆在一起、顺着代码逻辑直接能推出来的结论。注释里解释了设计这个 `min()` clamp 的初衷（[36-38]）："上调 `RECALL_WARMUP_THRESHOLD` 绝不能让一个本来真实有数据的图被误判成冷"——这个初衷本身是合理的防御性设计,**但客观结果是,这条降级路径目前处于"写了但永远不会真正执行"的状态**,更像是**给未来某天"`get_graph_build_status` 改成返回真实计数"这种变更预留的兼容性保险丝**，而不是当下真正在发挥作用的判断逻辑。

**补充：缓存策略**——[194-197, 207-211] 只有"热"的结果会被缓存（`recall_warmup_cache_ttl`），"冷"的结果每次都重新探测,原因是"热是单向的（建完图不会无故变冷,后续的 `forget()` 顶多让检索落在空图上,正常走一遍搜索就好），但如果缓存了一个冷判定,会让'刚修好问题'或'刚建完图'之后的第一次 recall 仍然被误判成冷"。**整个探测函数还有一个统一的 fail-open 兜底**（[213-215]）：任何探测过程或配置加载异常,直接当作"热"处理,"一个坏掉的探测器绝不能拦住一次真实的检索"。

---

## 二、`set_session_user_context_variable()` 在图数据库查询里真正被读取消费的地方

### 通俗比喻

这是一个**贴在飞机驾驶舱门口的"当前机长"姓名牌**——`_run_graph` 在起飞前把姓名牌换成这次执飞的机长名字（`session_user.set(user)`）。**后面一路上,不管飞机经过多少个舱室（多少层函数调用）,任何舱室的乘务员想知道"现在谁在开飞机",都不需要有人专门把这个名字一层层传递下去告诉他们——他们直接走到驾驶舱门口看一眼牌子就知道了**。这就是 Python `contextvars` 解决的问题：**让深层嵌套的代码能读到"当前这次调用的归属用户",而不需要把 `user` 作为参数一层层往下传穿透十几层函数签名**。

### 专业解析

**写入端，就一行** [context_global_variables.py:35, 43-44]：

```python
session_user = ContextVar("session_user", default=None)
async def set_session_user_context_variable(user):
    session_user.set(user)
```

**真正和"图数据库查询"直接相关的消费点——`GraphCompletionRetriever._use_session_cache()`** [graph_completion_retriever.py:93-97]：

```python
def _use_session_cache(self) -> bool:
    """Check if session caching is enabled for the current user."""
    user = session_user.get()
    user_id = getattr(user, "id", None)
    return bool(user_id and CacheConfig().caching)
```

**这个方法的返回值,决定了这次图谱检索要不要激活"会话感知"的那整套机制**——也就是我们很早之前深挖过的 `session_aware_completion.py` 里的并发/顺序会话检索模式（原始查询 + 会话历史改写查询 两条并行车道,最后 `merge_ranked` 合并结果)。`HybridRetriever`、`TripletRetriever`、`CompletionRetriever`、`GraphCompletionCotRetriever` 这几个检索器**都各自有一份几乎相同的 `user = session_user.get()` 调用**（[hybrid_retriever.py:83, triplet_retriever.py:168, completion_retriever.py:262, graph_completion_cot_retriever.py:119]）——**这正好就是我们之前确认过的"会话感知并发检索"仅对这四类检索器生效（`_eligible_retriever_types`）**这件事背后真正的身份获取来源。

**更上游的一处兜底消费**——[get_search_type_retriever_instance.py:368]：

```python
user = user or session_user.get()
```

这是在**构建检索器实例**这一层,如果调用链路上没有显式传 `user` 参数,就**退回去问这个全局上下文变量**——这解释了为什么 `_run_graph` 要专门在最开始就调用 `set_session_user_context_variable(user)`：**它是在给后面一整条深层调用链（`authorized_search` → `search_in_datasets_context` → 具体的 `XxxRetriever` 实例）预先"挂好"一个兜底身份来源**，万一中间某一层没有把 `user` 显式传下去,最底层的检索器依然能通过这个上下文变量拿到正确的用户身份。

**除了图谱检索,这个变量在更广的范围里还被用来解析"个性化偏好归属"**——[user_preferences/lookup.py:50] 用它取 `user_id` 去查这个用户的 `UserPreference` 节点（我们很早之前深挖过的个性化权重机制）；[session_turn.py:421]、[session.py:25] 等多处"会话轮次"相关代码也读取它来确定"当前是谁在对话"。**所以它不是一个只服务图谱查询的窄范围变量,而是一个贯穿多个子系统的"当前用户"全局上下文**，`_run_graph` 只是其中一处写入它的调用点（`search()` 的顶层入口 [search.py:330] 也会写入同一个变量）。

---

## 小结

|问题|真实答案|
|---|---|
|`recall_warmup_threshold` 比较的是什么|**不是真实图谱数据点数**,是一个固定哨兵常量 `_WARM_COUNT`(2³¹)；由于 `min()` clamp 的数学性质,这条"按阈值降级"的判断路径在当前实现下逻辑上永远不会被触发|
|"热/冷"真正依据|关系型数据库 `pipeline_runs` 表里是否存在"已完成"的非暂存流水线记录（热）、最近一次非暂存流水线是否报错（建图失败）、或完全没有任何流水线记录（从未建过）|
|`set_session_user_context_variable` 消费点|最直接相关的是 `GraphCompletionRetriever`/`HybridRetriever`/`TripletRetriever`/`CompletionRetriever`/`GraphCompletionCotRetriever` 各自的 `session_user.get()` 调用,用来判断"要不要激活会话感知并发检索"；此外也被检索器实例构建层用作"用户参数缺失时的兜底来源"，以及个性化偏好查询等更广泛的场景消费|

需要我继续深挖哪一块？比如去确认"降级判断永远不触发"这个发现是否在测试文件里有对应的单测覆盖（可能测试是针对一个假想中会返回真实计数的 mock 场景写的）,或者去看 `_use_session_cache()` 返回 `True` 之后,具体在 `get_retrieved_objects()` 里是怎么分叉走向"会话感知"检索路径的？