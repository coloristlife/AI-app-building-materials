

# 深度解析：`_run_graph` 真正的信息检索链路——从一次函数调用到一条数据库查询

## 通俗比喻：挂号之后,病人到底经过了哪几道工序才见到医生

前面几轮我们讲的"路由决策""冷启动检查"，相当于**分诊台**的工作——决定"你该看哪个科"、"这个科今天开没开门"。但**分诊台之后,病人到底怎么被真正带到诊室、医生怎么翻你的病历、最后怎么写诊断书**——这是今天要补的那一段。完整流程是：**分诊台（`authorized_search`）→ 按数据集分流到各自的诊室（`search_in_datasets_context` 逐个数据集处理）→ 诊室门口先确认病历柜没锁错科室的钥匙（切换数据库上下文）→ 真正叫医生出诊（实例化一个具体的检索器）→ 医生按标准流程走三步：翻病历找证据（`get_retrieved_objects`）→ 把证据整理成一段话（`get_context_from_objects`）→ 写最终诊断书（`get_completion_from_context`，真正喊一次大模型）**。

---

## 专业解析：完整调用链，一层一层往下拆

### 第 1 层：`authorized_search()`——只做权限过滤,立刻转交 [search.py:159-218]

```python
search_datasets = await get_authorized_existing_datasets(datasets=dataset_ids, permission_type="read", user=user)
search_results = await search_in_datasets_context(search_datasets=search_datasets, query_type=query_type, query_text=query_text, ...)
```

这一层我们之前讲过——**只筛出"用户有读权限的数据集"，真正的检索动作全部转给下一层**。

### 第 2 层：`search_in_datasets_context()`——**逐个数据集**处理,每个数据集切一次数据库上下文 [search.py:221-325]

```python
async def _search_in_dataset_context(dataset, ...):
    async with set_database_global_context_variables(dataset.id, dataset.owner_id, llm_config=..., embedding_config=...):
        graph_engine = await get_graph_engine()
        is_empty = await graph_engine.is_empty()
        if is_empty:
            ...打警告日志...
        return await get_retriever_output(query_type=query_type, query_text=query_text, user=user, dataset=dataset, ...)
```

**关键点：如果查询涉及多个数据集,这里是逐个数据集跑一遍完整流程**，每个数据集进入时都要**切换一次数据库上下文**（`set_database_global_context_variables`——这是我们很早之前读过的那个巨大的上下文管理器,负责在多租户场景下把图/向量数据库指向这个数据集专属的物理库）。**还有一次真实的"开门检查"**：`graph_engine.is_empty()`——这次是**真正问图数据库本身**"你这个数据集的图是不是空的"（区别于我们之前讲的 `assess_memory_readiness`，那个只查关系型数据库的流水线记录,不碰图数据库；这里是真正连接图数据库问它自己）。空的话只打警告日志，**不会阻断查询**，继续往下走（这和之前讲的"冷启动短路"是两道独立的检查,一个在 `recall.py` 层面直接短路返回,一个在更底层只是记日志不拦截)。[[set_database_global_context_variables]]

### 第 3 层：`get_retriever_output()`——**决定"最终真正用哪个检索器"，还要处理两种特殊的类型改写** [get_retriever_output.py:69-138]

```python
graph_is_empty = await graph_engine.is_empty()
effective_query_type = await _effective_search_type(query_type, query_text, kwargs, graph_is_empty)
retriever_instance = await get_search_type_retriever_instance(query_type=effective_query_type, query_text=query_text, **kwargs)
retrieved_objects, context, completion = await run_session_aware_completion(retriever_instance, raw_query=query_text, ...)
return SearchResultPayload(result_object=retrieved_objects, context=context, completion=completion, ...)
```

**这里有两处"类型会被悄悄改写"的逻辑**（[23-43]），之前完全没提到过：

1. **`FEELING_LUCKY` 的解析**：如果路由器（或用户）选中的是这个"自动挑类型"的特殊值,这里会**再做一次判断**——图是空的就退化成 `HYBRID_COMPLETION`,图不空就调用 `select_search_type(query_text)` 另外跑一次类型选择。
2. **`HYBRID_COMPLETION` 的"降级改写"**：

```python
if resolved is SearchType.HYBRID_COMPLETION:
    reason = await hybrid_deferral_reason(kwargs, graph_is_empty=graph_is_empty)
    if reason:
        logger.info("Deferring HYBRID_COMPLETION to GRAPH_COMPLETION: %s", reason)
        return SearchType.GRAPH_COMPLETION
```

**即便路由器/用户选的是混合检索,在某些条件下（`hybrid_deferral_reason` 判断出的具体原因,本次未深入追）,系统会把它偷偷换成纯图谱检索**——这意味着"你以为自己在用 HYBRID_COMPLETION"，实际跑起来的可能是 `GRAPH_COMPLETION`，只是在日志里留了一条 info 记录。

### 第 4 层：`get_search_type_retriever_instance()`——真正把 `SearchType` 这个枚举值,变成一个具体的 Python 检索器对象

这是"查询策略名字"和"真正执行查询的代码"之间的**唯一桥梁**——`SearchType.HYBRID_COMPLETION` 对应实例化出一个 `HybridRetriever` 对象，`SearchType.GRAPH_COMPLETION` 对应 `GraphCompletionRetriever`，`SearchType.CODE` 对应我们之前深挖过的 `CodeRetriever`——**所有检索类型最终都收敛成"构造一个带统一接口的检索器对象"**。

### 第 5 层：`run_session_aware_completion()`——**决定走"会话感知并发"还是"普通顺序"流程** [session_aware_completion.py:418-444]

```python
if should_run_concurrent(retriever, original_search_type=..., is_batch=..., only_context=...):
    return await run_concurrent_session_turn(retriever, raw_query=raw_query, ...)
return await run_sequential_session_turn(retriever, raw_query=raw_query, only_context=only_context, ...)
```

**这就是我们很早之前深挖过的那套"并发 vs 顺序"会话检索模式的真正入口**——`should_run_concurrent` 判断条件就是我们当时讲的那几条（`SESSION_SEARCH_MODE=concurrent` 且检索器类型在白名单里）。**对没有 `session_id` 的普通查询,走的是 `run_sequential_session_turn`**，下面以这条路径为例,展开最后、也是最关键的"三步走"。

### 第 6 层（真正触达数据库的那一层）：`run_sequential_session_turn()` 的"准备→取物→织context→出答案"四步 [session_aware_completion.py:346-...]

```python
if not only_context and getattr(retriever, "supports_session_turn_preparation", True):
    turn_preparation = await retriever.prepare_session_turn_for_retrieval(raw_query)
    if not turn_preparation.should_answer:
        return None, None, [turn_preparation.response_to_user or "Got it."]
    effective_query = turn_preparation.effective_query or raw_query

retrieved_objects = await retriever.get_retrieved_objects(query=effective_query)   # ←①真正查数据库
if retrieved_objects:
    await update_node_access_timestamps(retrieved_objects)                          # ←②顺手更新访问时间戳

context = await retriever.get_context_from_objects(query=effective_query, retrieved_objects=retrieved_objects)   # ←③拼成文本
completion = await retriever.get_completion_from_context(...)                       # ←④真正喊一次 LLM（下面没贴全,但这是标准第四步）
```

**①`get_retrieved_objects()` 才是真正"发出数据库查询"的地方**——这一步的具体实现，**取决于上一层实例化出的是哪个检索器类**,我们在"图谱检索怎么建立和使用"那一轮已经深挖过两个典型实现：

- 如果是 **`GraphCompletionRetriever`**：这一步内部调用 `brute_force_triplet_search()`——同时向 `Entity_name`/`TextSummary_text`/`EntityType_name`/`DocumentChunk_text`/`EdgeType_relationship_name` 等多个向量集合发起向量检索,拿到候选节点/边后再做图邻域扩展、按"向量距离+图遍历惩罚+反馈权重+个人化权重"综合打分排序,返回 top_k 条 `Edge`。
- 如果是 **`HybridRetriever`**：这一步并发跑 `retrieve_hybrid_chunks()`（chunk 向量检索）+ `_retrieve_entities_and_facts()`（实体向量检索 + 图邻域展开出关系事实），把 chunks/entities/facts 打包进一个字典返回。
[[两套检索器GraphCompletionRetriever,HybridRetriever]]

**②更新节点访问时间戳**——这是一个之前完全没提到的细节：**每次检索命中的节点,会被记一笔"最近被访问过"**，这大概率是给我们之前见过的 `topological_rank`/衰减机制或者别的热度排序机制提供数据支撑（本次未继续往下追具体消费点,如实说明）。

**③`get_context_from_objects()`**——把①拿到的结构化对象（`Edge` 列表 或 chunks/entities/facts 字典）**转换成一段给 LLM 看的纯文本**——`GraphCompletionRetriever` 用 `resolve_edges_to_text()` 把边渲染成"节点1--关系--节点2"的三元组句子;`HybridRetriever` 用 `format_hybrid_context()` 把 chunks/entities/facts 分段落拼起来。
[[get_context_from_objects]]

**④`get_completion_from_context()`**——最后一步,这才是我们很早之前深挖过的 `build_completion_prompts()` + `LLMGateway.acreate_structured_output()` 真正发生的地方——把③产出的 `context` 塞进 Jinja2 模板的 `{{ context }}`，问题塞进 `{{ question }}`，拼成最终的 user_prompt + system_prompt,真正打一次 LLM 调用,生成最终答案。

---

## 完整链路一图流

```
_run_graph()  [recall.py]
   │
   ▼
authorized_search()                     — 权限过滤数据集
   │
   ▼
search_in_datasets_context()            — 逐个数据集循环
   │  （每个数据集：切数据库上下文 → 查 graph_engine.is_empty() 打警告）
   ▼
get_retriever_output()                  — 解析 FEELING_LUCKY / HYBRID→GRAPH 降级
   │
   ▼
get_search_type_retriever_instance()    — SearchType枚举 → 具体 Retriever 类实例
   │
   ▼
run_session_aware_completion()          — 判断走并发会话模式还是普通顺序模式
   │
   ▼
run_sequential_session_turn()（或并发版本）
   │
   ├─① retriever.get_retrieved_objects(query)     ← 真正查图/向量数据库
   │     （GraphCompletionRetriever → brute_force_triplet_search 多集合向量检索+图扩展打分）
   │     （HybridRetriever → chunk向量检索 + 实体向量检索+图邻域展开）
   │
   ├─② update_node_access_timestamps(retrieved_objects)   ← 更新命中节点的访问时间戳
   │
   ├─③ retriever.get_context_from_objects(...)     ← 结构化结果 → 纯文本 context
   │
   └─④ retriever.get_completion_from_context(...)  ← build_completion_prompts + LLMGateway 真正喊一次 LLM
          │
          ▼
     返回 (retrieved_objects, context, completion)
          │
          ▼
    包装成 SearchResultPayload，一路回传到 _run_graph，最后用 normalize_search_payload 打上 source="graph" 标签
```

需要我继续深挖哪一块？比如 `hybrid_deferral_reason()` 具体在什么条件下会把 `HYBRID_COMPLETION` 偷偷降级成 `GRAPH_COMPLETION`,或者 `update_node_access_timestamps()` 更新的这个时间戳,之后到底被哪个排序/衰减机制读取消费？