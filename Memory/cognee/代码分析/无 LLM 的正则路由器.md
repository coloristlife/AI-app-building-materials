# 深度解析（更新版）：无 LLM 的正则路由器，以及它背后真正驱动的 `authorized_search()` 全貌

> 这个问题我们在对话早期简单讲过一次，但当时还没深挖 `authorized_search()` 内部的完整管线。现在手上有了更完整的素材（路由解析、冷启动保护、检索器调度、会话感知融合、最终打分公式都已经逐层拆过），这次把"路由器"和"`authorized_search()` 到底在底层做了什么"一次性讲透。

---

## 一、无 LLM 的正则路由器——`route_query()`

### 通俗比喻：机场安检的"贴纸分道"系统,没有人工智能,只有规则手册

不是靠一个懂行李的安检员"看一眼就知道该走哪条道"，而是靠一本**贴纸对照手册**——行李上贴了"液体标志"就加 10 分走危险品通道,贴了"轻拿轻放"标志就加 5 分走易碎品通道。**每条规则各自独立判断、各自加分,最后看哪条通道的总分最高**，行李就送去那条通道。**如果所有贴纸都没对上任何规则,就送去默认的"通用安检通道"**——不报错,也不会卡在原地干等。

### 专业解析——规则表 + 否定抑制 + 默认降级三件套 [query_router.py]

**规则表** [51-143]——一份静态常量表,形如 `(正则, SearchType, 权重)`：

```python
(re.compile(r"(^MATCH\s|^RETURN\s|^CREATE\s|^MERGE\s|--\(|\)--)"), SearchType.CYPHER, 10.0),          # Cypher语法，权重最高
(re.compile(r"\b(summarize|summary|overview|...)\b", re.IGNORECASE), SearchType.GRAPH_SUMMARY_COMPLETION, 5.0),
(re.compile(r"\bbetween\s+\d{4}\s+and\s+\d{4}\b", re.IGNORECASE), SearchType.TEMPORAL, 6.0),
```

**Cypher 原生语法权重给到 10.0,全表最高**——"看起来像原生查询语句"被认为是最可信的信号,一旦命中几乎锁定路由结果。

**否定抑制**（向前看 20 个字符的否定词窗口）[36-42]：

```python
_NEGATION = re.compile(r"\b(not|n't|no|never|without|lack)\b", re.IGNORECASE)
def _is_negated(query, match):
    prefix = query[max(0, match.start() - 20):match.start()]
    return bool(_NEGATION.search(prefix))
```

如果命中片段前 20 字符内出现否定词,这次命中**直接作废不计分**——用极低成本解决纯关键词匹配最常见的误伤场景（比如"不要给我时间线"里的"时间线"不该触发 TEMPORAL）。

**打分与降级** [171-215]：

```python
for pattern, search_type, weight in _RULES:
    match = pattern.search(q)
    if match and not _is_negated(q, match):
        scores[search_type] = scores.get(search_type, 0.0) + weight
if not scores:
    return RouteResult(search_type=_DEFAULT, confidence=_DEFAULT_BASE_SCORE)   # 默认 HYBRID_COMPLETION
...
if best_score < _DEFAULT_BASE_SCORE:    # 即便命中了规则，分数不够高也降级
    return RouteResult(search_type=_DEFAULT, ...)
```

**同一个类型可以被多条规则命中,分数累加**（比如 TEMPORAL 既命中"when/before/after"又命中四位数年份规则，两次权重相加）。**两道降级门槛**：一是**完全没有规则命中**，二是**命中了,但最高分低于默认基础分 `_DEFAULT_BASE_SCORE=2.0`**——这两种情况都会退回 `HYBRID_COMPLETION`。**全程零 LLM 调用,纯正则匹配+字典查表,这就是为什么路由决策是"免费"的**。

---

## 二、绕过顶层封装,直连底层——但"底层"远比一次函数调用复杂

`_run_graph()` 拿到路由结果后 [recall.py:766, 790-794]：

```python
graph_results = await authorized_search(query_text=query_text, query_type=local_query_type, ..., session_id=session_id, ...)
# /v1/search records every question it answers; recall never did, because it calls
# authorized_search() directly and skips the logging that search() wraps around it.
await log_search_history(query_text, local_query_type.value, user.id, graph_results)
```

**为什么说是"绕过顶层封装"**：顶层 `cognee.api.v1.search.search()` 在调用 `authorized_search` 之外,还包了一层 OTel span 埋点和旧格式兼容转换；`recall()` 为了省掉这层转换开销直连 `authorized_search`，但因此**必须自己手动补一句 `log_search_history`**，否则这次查询不会被计入搜索历史——这是"抄近路"必须付的代价。

### `authorized_search()` 真正的完整管线——五层调用链

**第 1 层：权限过滤** [search.py:159-218]

```python
search_datasets = await get_authorized_existing_datasets(datasets=dataset_ids, permission_type="read", user=user)
search_results = await search_in_datasets_context(search_datasets=search_datasets, query_type=query_type, ...)
```

只筛出用户有读权限的数据集,真正的检索转给下一层。

**第 2 层：逐个数据集处理,每个数据集切一次数据库上下文** [search.py:221-325]

```python
async with set_database_global_context_variables(dataset.id, dataset.owner_id, llm_config=..., embedding_config=...):
    graph_engine = await get_graph_engine()
    is_empty = await graph_engine.is_empty()      # 真正问图数据库本身，不是查流水线记录
    if is_empty: ...打警告日志，不阻断...
    return await get_retriever_output(query_type=query_type, query_text=query_text, user=user, dataset=dataset, ...)
```

**如果涉及多个数据集,是逐个数据集完整跑一遍流程**，每次都要切换一次"这个数据集专属的图/向量数据库连接"（我们深挖过的 `DatabaseContextManager` 整套机制——按需创建/解析每个数据集独立的数据库,塞进 `graph_db_config`/`vector_db_config` 这两个 ContextVar）。

**第 3 层：决定"最终真正用哪个检索器"，还要处理两种特殊的类型改写** [get_retriever_output.py:69-138]

```python
effective_query_type = await _effective_search_type(query_type, query_text, kwargs, graph_is_empty)
retriever_instance = await get_search_type_retriever_instance(query_type=effective_query_type, query_text=query_text, **kwargs)
retrieved_objects, context, completion = await run_session_aware_completion(retriever_instance, raw_query=query_text, ...)
return SearchResultPayload(result_object=retrieved_objects, context=context, completion=completion, ...)
```

**`route_query()` 选出的类型,到这一步还可能被二次改写**：

- `FEELING_LUCKY` 这个"自动挑类型"的特殊值会被进一步解析（图空就退化成 `HYBRID_COMPLETION`,图不空就另外调用 `select_search_type()`）。
- `HYBRID_COMPLETION` 在某些条件下会被**悄悄降级**成 `GRAPH_COMPLETION`（`hybrid_deferral_reason()` 判断,只在日志里留一条 info 记录）。  
    **也就是说：`route_query()` 选出来的类型不是"最终定案"，后面这一层还有权力改写它**。

**第 4 层：把 `SearchType` 枚举值变成真正的检索器对象，并决定走"会话感知并发"还是"普通顺序"**——`get_search_type_retriever_instance()` 把类型映射成具体类（`GraphCompletionRetriever`/`HybridRetriever`/`CodeRetriever` 等）；`run_session_aware_completion()` 判断是否满足"四类特定检索器 + `SESSION_SEARCH_MODE=concurrent` + 有 `session_id`"的条件,决定走并发会话模式还是普通顺序模式。

**第 5 层：检索器标准四步** [session_aware_completion.py:346-...]

```python
turn_preparation = await retriever.prepare_session_turn_for_retrieval(raw_query)
retrieved_objects = await retriever.get_retrieved_objects(query=effective_query)   # 真正查图/向量数据库
await update_node_access_timestamps(retrieved_objects)
context = await retriever.get_context_from_objects(query=effective_query, retrieved_objects=retrieved_objects)
completion = await retriever.get_completion_from_context(...)                      # 真正喊一次 LLM
```

**真正触达数据库的是第二步**——对 `GraphCompletionRetriever` 是 `brute_force_triplet_search()`（多向量集合撒网+图投影+四因子打分公式）；对 `HybridRetriever` 是并行的 chunk 车道+实体车道。

---

## 完整链路一图流

```
_run_graph()
   │
   ├─① route_query(query_text)  ← 纯正则评分器，零LLM，输出一个 SearchType（或默认 HYBRID_COMPLETION）
   │
   ▼
authorized_search(query_type=路由结果, session_id=..., ...)
   │
   ├─ 权限过滤数据集
   ├─ 逐数据集循环：切数据库上下文 → graph_engine.is_empty() 检查
   ├─ _effective_search_type()：FEELING_LUCKY解析 / HYBRID→GRAPH 悄悄降级
   ├─ get_search_type_retriever_instance()：类型 → 具体检索器对象
   ├─ run_session_aware_completion()：并发会话模式 or 普通顺序模式
   │        │
   │        ├─ retriever.get_retrieved_objects()   ← 真正查图+向量数据库，内部有打分融合
   │        ├─ update_node_access_timestamps()
   │        ├─ retriever.get_context_from_objects() ← 渲染成文本
   │        └─ retriever.get_completion_from_context() ← 真正喊一次 LLM
   │
   ▼
graph_results
   │
   ▼
log_search_history(...)  ← recall() 自己手动补的一步，因为绕开了顶层 search() 自带的记录
```

需要我继续深挖哪一块？比如 `hybrid_deferral_reason()` 具体在什么条件下会把 `HYBRID_COMPLETION` 偷偷降级成 `GRAPH_COMPLETION`（这是目前唯一还没拆开看过的分支），或者 `get_authorized_existing_datasets()` 的权限过滤具体怎么和多租户的 ACL 表交互？