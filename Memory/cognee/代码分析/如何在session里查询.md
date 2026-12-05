# 深度解析：`sources` 列表里写了 `"session"` 之后，完整的存取链路

> 这次把"存"（我们上一轮刚深挖过的 SQL 表机制）和"查"（关键词重叠打分）两段之前分开讲过的内容，沿着 `"session"` 这一条 scope 的真实调用链**首尾串起来**，并补上一个之前没点明的关键细节：`"session"` 这条通道到底扫的是**全部历史**还是**最近一部分**。

---

## 通俗比喻：先搞清楚"存"和"查"走的根本不是一条逻辑

把这想象成图书馆的两套系统：

- **入库系统**（我们上一轮讲的 SQL 存储机制）——每次你还书（产生一轮新问答），管理员**按入库顺序**把它贴上编号放进架子，还顺手检查有没有过期该下架的旧书、给整排书架续一下"保留期"。
- **查阅系统**（这次要讲的 `"session"` scope）——当你来问"有没有关于 XXX 的书"，图书馆员**不会按你给的关键词去数据库里做模糊搜索**，而是**先把这个书架上所有还没过期的书全部搬下来**，然后**手动翻开每一本，数一数封面关键词和你问的关键词重叠了几个字**，重叠最多的排在最前面给你。

**这是本节最值得注意的一点**：查阅系统完全不借助数据库的任何"搜索"能力（没有 `LIKE`、没有全文索引、没有向量检索）——它是"**先整体拉回应用层内存，再用 Python 做纯粹的字符串/集合运算**"。[[Python 做纯粹的字符串，集合运算]]

---

## 专业解析：完整调用链，从 `sources=["session",...]` 到最终结果

### 第 0 步：触发条件——`sources` 列表里确实有 `"session"`

回到我们之前审过的 `recall()` 主循环 [recall.py:983-990, 1013-1027]：

```python
runners = {"session": _run_session, "trace": _run_trace, ..., "graph": _run_graph, ...}
for src in sources:
    runner = runners.get(src)
    ...
    part = await runner()
    merged.extend(part)
```

`sources` 里有 `"session"` → 对应的 `runner` 就是 `_run_session`，被 `await` 调用一次，产出的结果追加进 `merged`。

### 第 1 步：`_run_session()` 的硬门槛 [recall.py:568-578]

```python
async def _run_session() -> list[RecallResponse]:
    if not session_id:
        return []
    return list(await _search_session(query_text=query_text, session_id=session_id, top_k=top_k, user=user))
```

我们前面讲过的"硬门槛"——哪怕 `sources` 里写了 `"session"`，**没传 `session_id` 照样直接返回空列表**,不会往下走。

### 第 2 步：确定"这把钥匙开谁家的柜子"——用户身份解析 [recall.py:177-183]

```python
caller_user_id = await _resolve_user_id(user)
cache_user_id = await _resolve_session_cache_user_id(session_id, caller_user_id)
```

这里有个前面提到过但没细讲的关键点——**真正去查缓存时用的 `cache_user_id`，不一定等于当前调用方的 `caller_user_id`**。`_resolve_session_cache_user_id()` [88-159] 要处理一个现实场景：**`session_id` 这个字符串在数据库里可能对应多个不同的 `(session_id, user_id)` 组合**——因为 SQL 表的唯一约束是 `(user_id, session_id, qa_id)` 三元组,`session_id` 单独并不唯一。这个函数会查 `SessionRecord` 表找出调用方**有权限看到**的那一行（自己拥有的,或者通过数据集授权能看到的),挑出**真正拥有缓存内容的那个 `user_id`**作为查询键——这是为了支持"一个 Agent 在用户的会话里代写缓存,用户自己用另一个身份来查"这种跨身份授权场景。

### 第 3 步：真正取数据——调用 `SessionManager.get_session()`，且**不传 `last_n`**，这意味着拉取的是**全部历史**

[recall.py:189-193]

```python
entries = await sm.get_session(user_id=cache_user_id, session_id=session_id, formatted=False)
```

对照 `SessionManager.get_session()` 的实现 [session_manager.py:481-519]：

```python
async def get_session(self, *, user_id, last_n=None, formatted=False, session_id=None, ...):
    session_id = self.resolve_session_id(session_id)
    ...
    if last_n is not None:
        entries = await self._cache.get_latest_qa_entries(user_id, session_id, last_n=last_n)
    else:
        entries = await self._cache.get_all_qa_entries(user_id, session_id)
```

**`_search_session()` 调用时没有传 `last_n` 这个参数**，所以 `last_n` 保持默认值 `None`，分支走的是 `self._cache.get_all_qa_entries(user_id, session_id)`——也就是我们上一轮讲过的那条 SQL 语句：

```python
select(cache_qa_entries.c.payload)
    .where(self._session_filter(...), self._not_expired(cache_qa_entries))
    .order_by(cache_qa_entries.c.seq.asc())
```

**这意味着：`recall()` 走 `"session"` 这个 scope 时，是把这个会话"从第一轮到现在、还没过期的全部问答历史"整批拉到应用层内存里**，不是只看最近几轮——这和我们之前审过的 `select_session_history()`（供最终答案生成用的对话历史，那边是"最近 N 轮 + 语义检索 top 3 混合"）是**两套完全不同的取数策略**，容易被混为一谈：**`recall(scope=["session"])` 是全量扫描做关键词检索；而回答生成时真正塞进 prompt 的对话历史,是有限截断的混合检索**。

### 第 4 步：应用层关键词重叠打分（我们之前深挖过的 `_tokenize` + 集合交集）

拿到的 `entries` 是一个 `List[SessionQAEntry]`（每个对象携带 `question`/`context`/`answer`/`qa_id` 等字段，就是上一轮我们审过的那张表 `payload` 列里存的 JSON，被 `SessionQAEntry.model_validate()` 反序列化回 Python 对象）。接下来 [recall.py:198-215]：

```python
query_words = _tokenize(query_text)
scored = []
for entry in entries:
    entry_text = " ".join((entry.question, entry.context, entry.answer))
    entry_words = _tokenize(entry_text)
    hits = len(query_words & entry_words)
    if hits > 0:
        scored.append((hits, entry))
scored.sort(key=lambda x: x[0], reverse=True)
```

这一步**完全发生在 Python 进程内存里**,数据库早已不参与——这是"存"和"查"在这条路径上彻底解耦的证据：**数据库只负责把"没过期的整批行"原样吐出来**，真正判断"哪一条和这次查询相关"的逻辑，100% 是应用层的字符串处理，不依赖数据库的任何检索能力（没用到 SQL 的 `LIKE`、全文索引，更没有向量相似度）。

### 第 5 步：截断 top_k，打标签返回

```python
results = [ResponseQAEntry(**entry.model_dump(), source="session") for _, entry in scored[:top_k]]
```

排序后只取前 `top_k` 条（`recall()` 默认 `top_k=15`），每条都被重新包装成 `ResponseQAEntry`,并打上 `source="session"` 标签,汇入最终 `merged` 结果列表,供外层按 `auto_fallthrough` 逻辑决定是否要继续查图谱。

---

## 完整链路图

```
recall(query_text, session_id="s1", scope=["session"])  或 scope="auto"自动展开出 "session"
          │
          ▼
sources 列表含 "session" → _run_session()
          │
          ├─ session_id 为空? ──是──> 直接返回 []（硬门槛）
          │
          ▼
_search_session(query_text, session_id, top_k, user)
          │
          ├─ _resolve_user_id(user)              → caller_user_id
          ├─ _resolve_session_cache_user_id(...)  → cache_user_id（可能和 caller 不同，处理跨身份授权）
          │
          ▼
SessionManager.get_session(user_id=cache_user_id, session_id="s1", formatted=False)
    （不传 last_n → 走 get_all_qa_entries，全量拉取）
          │
          ▼
SqlCacheAdapter.get_all_qa_entries()
    SELECT payload FROM cache_qa_entries
    WHERE user_id=cache_user_id AND session_id='s1' AND (expires_at IS NULL OR expires_at > now())
    ORDER BY seq ASC
          │
          ▼
List[SessionQAEntry]（反序列化后的 Python 对象列表，全部未过期历史）
          │
          ▼
对每条 entry：_tokenize(question+context+answer) ∩ _tokenize(query_text) → 重叠词数打分
          │
          ▼
按分数降序排列，截取前 top_k 条
          │
          ▼
包装成 ResponseQAEntry(source="session")，汇入 merged 结果
```

---

## 一句话总结这条链路的设计取舍

**"session" 这个 scope 用"全量拉取 + 应用层关键词打分"**，而不是"数据库端模糊搜索"或"向量检索"——好处是**实现简单、零额外索引成本、对短会话响应极快**；代价是**如果一个会话积累了成千上万轮历史（比如一个长期运行的 Agent 会话迟迟不清空）,每次 `recall(scope=["session"])` 调用都要把这些行全部拉进内存逐条分词打分**，没有任何分页或流式处理——这是一个在"会话通常不会无限增长"这个假设上做的性能权衡，和前面我们审过的 `session_ttl_seconds`（默认 7 天自动过期）正好形成互补：**TTL 机制客观上限制了这条全量扫描路径的最坏情况规模**。

需要我继续深挖哪一块？比如 `ResponseQAEntry` 这个包装类具体比 `SessionQAEntry` 多出哪些字段（除了 `source` 标签之外）,或者 `_validate_session_params` 对 `last_n`/`session_id` 这些参数具体做了哪些合法性校验？