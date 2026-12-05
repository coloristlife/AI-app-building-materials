# 深度解析：代码（Code）在 cognee 里的"存"与"取"——一条完全绕开 LLM 的确定性管线

> 这条管线和我们之前深挖过的"普通知识图谱建立"（LLM 抽取节点边）是**姐妹管线,但骨子里完全不同**——代码图谱从头到尾**不调用任何 LLM,不做任何向量嵌入（默认情况下）**，是一套纯静态分析+确定性图算法的系统。下面分"存"和"取"两段拆解。

---

## 一、"存"——代码怎么变成图谱

### 通俗比喻：请一个"代码考古学家"而不是"翻译官"

我们之前讲普通文档建图时,比喻是"翻译官看一段话填一张表"（LLM 抽取）。**代码走的是完全不同的路**——cognee 请的是一个**专业的代码考古学家**（`enola` 这个外部静态分析工具）。考古学家不"理解"代码的语义,他**精确地**挖出"这个函数确实调用了那个函数""这个模块确实 import 了那个模块"这类**结构事实**,写成一份"考古报告"（`facts.jsonl`），然后 cognee 把这份报告**逐条翻译**成图数据库能存的节点和边——**翻译过程是纯规则映射,不夹带任何主观判断**。

### 专业解析——完整存储链路

**第 1 步：考古学家出场——`run_enola_generate()`** [extract_code_graph.py:530]

```python
snapshot_dir = await run_enola_generate(repo_path, timeout=timeout)
facts, receipt = parse_enola_snapshot(snapshot_dir)
```

对你给的代码仓库跑一次 enola 静态分析，产出 `facts.jsonl`（一条条结构事实）+ `receipt.json`（这次分析的"签收单"：版本号、git 信息、事实总数、质量指标）。

**第 2 步：幂等性检查——同一份快照不会被重复加载** [543-558]

```python
snapshot_id = snapshot_identity(snapshot_dir, receipt)
if stored_id == snapshot_id:
    logger.info("Code graph for '%s' already matches snapshot %s; skipping load.", fallback_repo, snapshot_id)
    return []
```

如果这次分析出来的快照 ID 和上次存的**完全一样**（代码没变过）,**直接跳过整次加载**——这是我们之前在"增量更新"那节见过的"内容指纹比对"思路的另一个应用场景。

**第 3 步：确定性身份映射——同名实体永远落在同一个节点** [90-99]

```python
def fact_node_id(repo: str, kind: str, name: str) -> UUID:
    """Identity is (repo, kind, name): same-named facts of the same kind within a
    repo intentionally collapse into a single node, because enola relations
    reference their targets by bare name."""
    key = "enola:" + ":".join(f"{len(part)}:{part}" for part in (repo, kind, name))
    return uuid5(NAMESPACE_OID, key)
```

节点 ID 由 `(仓库, 事实类型, 名字)` 三元组通过 `uuid5` 确定性哈希算出——**这和我们之前见过的 `Entity:<name>` 确定性 ID、chunk 的 `uuid5(doc:hash:occurrence)` 是同一套设计哲学**：同一个函数名在同一个仓库里**永远映射到同一个节点 ID**，重新分析一次代码库,旧节点会被**更新**而不是**重复创建**。

**第 4 步：事实类型→图节点类型的映射表** [47-61]

```python
KIND_TO_MODEL = {
    "module": CodeModule, "symbol": CodeSymbol, "route": ApiEndpoint,
    "storage": StorageResource, "dependency": ExternalDependency, "service": CodeService,
    "test_ref": CodeTestReference, "file_ref": CodeFileReference, "insight": CodeInsight,
    "intent": CodeIntent, "extraction": CodeExtractionAccount, "association": CodeAssociation,
    "lint": CodeLintFinding,
}
```

每一条 enola 事实,按它自己标注的 `kind` 字段,被映射成我们前面见过的那批 `DataPoint` 子类之一——这是一张**纯字典查表**，没有任何"智能判断"。

**第 5 步：真正落盘——复用我们之前深挖过的同一个 `add_data_points()`，但关键区别是：默认跳过向量嵌入** [658-722, 974-998]

```python
Task(add_code_graph_data_points, graph_only=not index_vectors),   # 默认 index_vectors=False
```

文档字符串直接点明了理由（[982-984]）："`index_vectors` 是刻意设成可选的,因为 `SearchType.CODE` 只用图索引。只有当这批代码事实还要同时服务语义/completion 类检索器时才需要打开它,而那可能需要配置 embedding 服务商的 API key。" **也就是说：默认情况下,代码节点只写进图数据库,根本不碰向量数据库**——这正好印证了 CLAUDE.md 里那句"CODE route produces no chunks and no embeddings"。

**第 6 步：关系边单独写入,且是"先有节点再接边"的两阶段写法** [744-...]

```python
Task(add_code_graph_edges, repo_path=repo_path, snapshot_dir=snapshot_dir),   # 在 add_code_graph_data_points 之后
```

docstring 直接说明（[750]）："插入类型化关系边（calls/imports/...），必须在 `add_data_points` 跑完之后进行"——**先确保所有节点都已经存在于图里，再回头重新读一遍快照,把 `calls`/`imports`/`has_method` 这些边接上**，避免"边指向一个还不存在的节点"这种竞态。

---

## 二、"取"——代码图谱怎么被查询，和普通图谱检索完全是两套机制

### 通俗比喻：不是"问图书管理员"，是"整本翻出来自己在地图上找路"

普通图谱检索（`GraphCompletionRetriever`）像是"向量扫描枪+图书管理员一起帮你从海量藏书里挑出最相关的几本"。**代码检索完全不是这个模式**——它更像是：**先把整栋楼的建筑平面图完整复印一份,摆在桌上**，然后你需要什么答案（"从 A 房间到 B 房间怎么走"、"拆了这根柱子会影响哪些房间"），**自己拿着这张完整的平面图,用图论算法去算**——**压根不需要"猜哪几个房间可能相关",因为平面图已经全部在你手上了**。

### 专业解析

**第 1 步：显式声明"这里不用模型推理"** [802-803]

```python
class CodeRetriever(BaseRetriever):
    """Run one exact code-graph operation without model inference."""
```

**类的文档字符串直接写死了这一点**——"不做模型推理"。还有一处更明确的证据（[847-856]）：

```python
async def prepare_session_turn_for_retrieval(self, query: str):
    """Bypass session interpretation, which may use LLMs or vector search."""
    return SimpleNamespace(should_answer=True, response_to_user=None, effective_query=query or "", ...)
```

**这个检索器甚至把我们之前深挖过的"会话感知检索"（session-aware completion，带 LLM 的 turn 分析）这一整套机制显式绕过了**——因为那套机制"可能会用到 LLM 或向量检索",而代码检索的设计原则就是**全程杜绝这两者**。

**第 2 步：把整个代码子图一次性加载进内存,并缓存复用** [858-868]

```python
async def _snapshot(self) -> _CodeGraphSnapshot:
    key = _code_graph_snapshot_cache_key()
    async def load() -> _CodeGraphSnapshot:
        graph_engine = await get_graph_engine()
        nodes, edges = await graph_engine.get_filtered_graph_data([{"type": [*CODE_NODE_TYPES, "CodeRepository"]}])
        return _CodeGraphSnapshot(nodes, edges)
    return await _CODE_GRAPH_SNAPSHOT_CACHE.get_or_load(key, load)
```

**这里"把全部数据拉进内存"不是一个反模式,而是刻意的设计**——和我们之前批评过的 `_search_session`"全量拉取再关键词匹配"不同,这里的"全量加载"是**图算法本身的硬性需求**：要做"两点之间有没有路径""改这个符号会影响哪些下游"这类问题,**你必须掌握完整的图拓扑结构**,不可能靠"只取 top-k 相关节点"来回答——拓扑关系是整体性的,局部截断会直接让算法失效。而且这里**加了缓存**（`_CODE_GRAPH_SNAPSHOT_CACHE`），同一个快照不会每次查询都重新从图数据库拉一遍。

**第 3 步：按操作名动态分派到对应的同步处理函数** [870-878]

```python
async def get_retrieved_objects(self, query, query_batch=None):
    snapshot = await self._snapshot()
    handler = getattr(self, f"_{self.operation}")      # 比如 self._explore / self._impact_analysis
    result = handler(snapshot, query or "")             # 注意：没有 await —— 是纯同步函数
    if self.diagram_format is not None:
        result["diagram"] = render_result_diagram(result, self.diagram_format)
    return result
```

**`handler(snapshot, query or "")` 前面没有 `await`**——这些 `_explore`/`_traverse`/`_find_path`/`_impact_analysis`/`_architecture`/`_insights`/`_delta`/`_query_facts` 方法都是**纯同步的 Python 函数**,在已经加载进内存的 `snapshot` 对象上做**确定性的图遍历/路径查找/聚合统计**——这解释了为什么 CLAUDE.md 说这条路径"deterministic graph operations... no LLM calls"：**连检索阶段的"理解查询意图"这一步,都是靠 `self.operation` 这个显式参数指定的,不需要 LLM 去猜你想做哪种操作**。

**第 4 步：结果包装也不经过 LLM** [880-886]

```python
async def get_context_from_objects(self, query=None, query_batch=None, retrieved_objects=None) -> str:
    return _json_key(retrieved_objects)
```

`get_context_from_objects` 只是把结果**原样 JSON 序列化**——不会像 `GraphCompletionRetriever` 那样再喊一次 LLM 把检索结果"写成一段自然语言回答"。`_run_code()`（recall.py 里的那层）拿到的就是这份结构化 JSON,直接包装成 `ResponseCodeEntry` 返回——**代码检索的"答案"本身就是结构化数据,不需要也不会被转述成自然语言**。

**第 5 步：图表渲染同样是确定性规则,不是 LLM 画图** [876-877, 824-845]

```python
if self.diagram_format is not None:
    result["diagram"] = render_result_diagram(result, self.diagram_format)
```

`diagram_format` 的解析逻辑本身也是纯规则判断（`"mermaid"`/`"dot"`/`True`/`False`/`None` 几种取值,`architecture` 操作默认给 `"mermaid"`,其余操作默认不画图）——和 CLAUDE.md 描述的一致："Renderer: `code_graph_diagram.py`；no LLM, no network"。

---

## 存取对照表

|环节|普通知识图谱（文档/对话）|代码图谱|
|---|---|---|
|建图方式|LLM 逐 chunk 抽取（`extract_content_graph`,一次 LLM 调用）|enola 静态分析（零 LLM，确定性解析）|
|节点身份|`Entity:<name>` 等确定性 ID|`(repo, kind, name)` 哈希出的确定性 ID|
|是否写向量库|是（`DocumentChunk`/`Entity` 等都走 `index_fields` 嵌入）|**默认否**（`graph_only=True`，只有显式 `index_vectors=True` 才嵌入）|
|幂等/增量|增量更新靠内容哈希diff chunk|靠 enola 快照 ID 比对,相同则整体跳过|
|检索方式|向量相似度（brute_force_triplet_search,宽筛选+精排序）|全量子图一次性加载进内存+缓存,纯同步图算法|
|检索是否用 LLM|用（最终生成自然语言答案）|**完全不用**（`prepare_session_turn_for_retrieval` 显式绕过会话/LLM 机制）|
|结果形态|LLM 生成的自然语言回答|结构化 JSON（+可选确定性图表）|

需要我继续深挖哪一块？比如 `build_code_graph_edges()` 具体怎么把 enola 的关系（比如 `calls`）解析成图边的 `source_node_id`/`target_node_id`（尤其是处理"关系用裸名字引用目标"这种情况下怎么做名字解析）,或者去看某一个具体操作（比如 `_impact_analysis`）内部的图算法实现细节？