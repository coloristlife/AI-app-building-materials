# 先补完"如何在 session 里存储"的完整链路，再做你要的深度解析

## 一、`SessionManager.add_qa()`——存储入口其实不是只落一张表,是"三连击"

### 通俗比喻

之前我们讲的 SQL 表写入（抢锁→清过期→插入→续期）,其实只是整个存储动作里的**第一拳**。真正的 `add_qa()` 是**三连击**：

1. **第一拳——记流水账**（写进我们深挖过的 `cache_qa_entries` 表）；
2. **第二拳——顺手给这句话贴一张"语义索引卡"**（悄悄建一条向量索引,为了之后"按意思找"而不是"按关键词找"）；
3. **第三拳——在门口的签到簸上打个卡**（更新这个会话"最近活跃"的心跳记录，供"这个会话是不是还活着"之类的生命周期管理用）。

**三拳里只有第一拳是"硬性要求"，第二拳、第三拳都是"打了更好，打不中也不影响这次存储成功"**——它们各自包在独立的 `try/except` 里。

### 专业解析 [session_manager.py:134-198]

```python
async def add_qa(self, *, user_id, question, context, answer, session_id=None, ...):
    session_id = self.resolve_session_id(session_id)
    self._validate_session_params(user_id=user_id, session_id=session_id)
    if not self.is_available:
        return None

    with new_span("cognee.session.add_qa") as span:
        span.set_attribute(COGNEE_SESSION_ID, session_id)
        send_telemetry("cognee.session.add_qa", user_id, additional_properties={...})

        qa_id = str(uuid.uuid4())
        await self._cache.create_qa_entry(user_id=..., session_id=..., qa_id=qa_id, question=..., context=..., answer=..., ...)
        await index_session_qa(user_id=user_id, session_id=session_id, qa_id=qa_id, question=question, answer=answer)
        await record_session_activity(user_id, session_id, dataset_id=self.dataset_id)
        return qa_id
```

**第一拳——`self._cache.create_qa_entry(...)`**：就是我们前面两轮深挖过的那个方法——按 `CACHE_BACKEND` 分发到 SQL/FS/Redis/Tapes 四选一的后端,走抢锁+清过期+插入+续期那套流程。**唯一没有包 try/except 保护的一拳**——如果这一步失败,整个 `add_qa()` 会直接向上抛异常,因为这是"存储是否真的发生"的唯一判据。[[深度解析：对话历史存在哪里、怎么存]]

**第二拳——`index_session_qa(...)`**：[session_embeddings.py:92-115]

```python
async def index_session_qa(*, user_id, session_id, qa_id, question, answer) -> None:
    text = qa_vector_text(question, answer)
    if not text:
        return
    try:
        point = SessionQAVector(id=UUID(qa_id), text=text, belongs_to_set=[session_scope_tag(user_id, session_id)])
        await index_data_points([point])
    except Exception as error:
        logger.warning("Session QA vector indexing failed open: %s", error)
```

**这是一个独立于前面讲的 SQL 表之外的第二份存储**——把这轮问答拼成一段文本,包成一个 `SessionQAVector` 对象（本质也是个 `DataPoint`），**调用和图谱建立时同一个 `index_data_points()` 函数**，往向量数据库里写一条可被语义检索的索引。**`belongs_to_set=[session_scope_tag(user_id, session_id)]`** 这个标签是关键——它让这条向量记录"归属于"某个具体的用户+会话,这样后续语义搜索才能精确限定在同一个会话范围内。**失败只打一条 warning,绝不影响 `add_qa()` 的返回结果**（docstring 自己写着"Fail-open"）。

**第三拳——`record_session_activity(...)`**：[session_lifecycle/metrics.py:551-571] docstring 原话："session_records 表对 `SessionManager` 的正确性来说是可选的,但每个进程只打一次 WARNING,让静默故障在运维侧保持可见。"——这是一个**纯心跳记录**,和会话内容本身无关,只负责"这个会话最近有没有动静",供会话生命周期管理（比如多久不活跃就算"已结束"）使用。

### 一张图总结"存"

```
SessionManager.add_qa(question, context, answer, session_id, ...)
    │
    ├─① await self._cache.create_qa_entry(...)      ← 必须成功的一拳：写进 cache_qa_entries（或 FS/Redis/Tapes 等价结构）
    │
    ├─② await index_session_qa(...)                  ← 可选的一拳：fail-open，写进向量索引 SessionQAVector
    │
    └─③ await record_session_activity(...)           ← 可选的一拳：fail-open，更新 SessionRecord 心跳
```

---

## 二、深度解析你指出的这句话——"查阅系统完全不借助数据库任何搜索能力"

> **先给你一个重要纠正**：这句话**对 `recall(scope=["session"])` 走的 `_search_session()` 这条路径是完全准确的**；但刚才查 `add_qa()` 时发现了一个关键事实——**系统其实已经在每一轮对话写入时,顺手建好了一份向量索引（`SessionQAVector`），这份索引被另一条检索路径（`select_session_history` 的语义检索，供回答生成用）在用,却完全没被 `_search_session()` 碰过**。这是一个很值得拎出来的发现,下面展开讲。

### 通俗比喻

这就像一个仓库同时雇了两个不同的管理员,管的是**同一批货**，但彼此互不通气：

- **管理员甲**（`_search_session`，服务 `recall(scope=["session"])`）——每次有人来问"有没有关于 XXX 的记录",他**从来不用仓库自己配的电子扫码系统**，而是**亲自爬进仓库,把所有没过期的箱子一个个搬下来摆在地上,拿个放大镜数每个箱子标签上和你问题重叠的字**。
- **管理员乙**（`select_session_history`，服务回答生成时的对话历史选取）——**每次有新货入库,他都会顺手给这箱货贴一张"电子标签"（向量索引）**，下次有人来找货，他直接对着电子扫码枪一扫,语义相近的货立刻跳出来——**完全不需要搬箱子**。

**两个管理员管的是同一个仓库、同一批货,甚至乙已经把电子标签贴好了,但甲压根不知道有这个标签存在,依然每次都用最原始的"人工搬箱子数字数"方式工作**。

### 专业解析——证据对照

**`_search_session()` 的检索输入来源** [recall.py:189-193]：

```python
entries = await sm.get_session(user_id=cache_user_id, session_id=session_id, formatted=False)
# → SqlCacheAdapter.get_all_qa_entries() → 纯 SELECT ... ORDER BY seq ASC，没有任何向量检索参与
```

而 `select_session_history()`（供回答生成时注入 prompt 用的那条对话历史选择逻辑,我们在更早一轮审过）的语义检索分支：

```python
search_session_qa_ids(query_text=query_text, limit=VECTOR_RECALL_TOP_K)
```

这个函数 [session_embeddings.py:118-139] 走的是**对 `SessionQAVector` 这个向量集合做真正的向量相似度检索**——而这个集合里的每一条记录,恰恰就是 `index_session_qa()` 在每次 `add_qa()` 时顺手建好的那一拳。

**这意味着：向量索引确实存在,而且是全量维护的（每一轮新对话都会建一条）——但 `recall(scope=["session"])` 这条路径完全没有调用 `search_session_qa_ids()` 或任何向量检索,只用了最朴素的关键词交集打分。** 这不是"系统没有向量检索能力",而是"这条特定的检索路径选择不用它"。

---

## 强项

1. **职责分离清晰，`_search_session` 的实现成本极低**：不依赖数据库的全文索引/向量扩展配置，纯 Python 集合运算，换后端（SQL→FS→Redis）时检索逻辑完全不用改——因为它从头到尾工作在"已经拿到手的 Python 对象列表"上，和底层存储介质无关。这是一种**天然的后端无关性**。
2. **冷启动零成本**：不需要像向量检索那样等索引建好、等 embedding 模型加载——关键词交集检索在任何时候都能立刻跑,没有"索引还没来得及建好所以搜不到刚存的那条记录"的延迟窗口。

## 需要改进的部分

1. **最直接的改进点，就是刚发现的这个"重复建设、互不复用"**——向量索引 `SessionQAVector` 已经在每次写入时免费建好了,`_search_session()` 却完全没有利用它,错失了"关键词匹配不到但语义相关"的召回能力（比如用户问"上次说的那个优化方案"，关键词交集可能完全搜不到任何历史记录,但语义检索大概率能找到）。**理想的改进方向是让 `recall(scope=["session"])` 也走一遍 `search_session_qa_ids()`，把语义检索结果和关键词检索结果做类似 `merge_ranked` 的合并**（我们之前审过的会话并发合并机制,本可以直接复用同一套合并算法）。
2. **全量拉取的扩展性瓶颈依旧存在**——哪怕换成向量检索，如果检索前依然要把全部历史实体化成 Python 对象再处理（而不是让向量数据库自己做 top-k 检索再返回少量结果），长会话场景下这个瓶颈并没有真正解决，只是从"字符串分词"换成了"构造 embedding 请求"，两者都绕不开"先把数据整批搬进应用层"这个模式。[[全量拉取的扩展性瓶颈依旧存在]]
3. **两条路径（`_search_session` 和 `select_session_history`）各自独立维护"什么算相关"的定义**——一个是词重叠数,一个是向量距离——这意味着同一个用户问同一句话,通过 `recall()` 主动查询和通过回答生成时的隐式历史注入,拿到的"相关历史"可能是完全不同的两组结果,容易在产品体验上造成不一致（用户主动查会话记不到的东西，系统回答时却悄悄用上了）。

需要我继续深挖哪一块？比如 `qa_vector_text()` 具体怎么把 question+answer 拼成嵌入用的文本，或者去确认 `_search_session` 没有复用向量索引这件事是设计者有意为之（比如出于延迟/成本考虑）还是确实是一个尚未补上的功能缺口？