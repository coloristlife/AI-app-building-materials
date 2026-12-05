# 深度解析：两套检索器的内部打分机制——这才是整个 cognee 检索系统"精度"真正的落脚点

> 这次往下挖穿了两层——不只是"调用了哪个函数"，而是**具体的打分公式、默认惩罚值、以及惰性补分机制**。引用行号为 [brute_force_triplet_search.py]、[CogneeGraph.py]、[hybrid_retriever.py]、[hybrid/chunks.py] 的实际代码。

---

## 一、`GraphCompletionRetriever` —— 先"撒网捞鱼"，再用一把带"四个砝码"的秤精确称重
[[GraphCompletionRetriever]]

### 通俗比喻

整个过程像一次**渔业作业**：

1. **撒网捞鱼**——先去好几个不同深度的渔场（`Entity_name`/`TextSummary_text` 等向量集合）各捞一批鱼（候选节点/边）。
2. **把捞到的鱼和它们认识的"邻居鱼"一起捞上船**（图邻域扩展）——**但邻居鱼身上没有渔场给的"新鲜度标签"**（没被向量检索命中过），只好先给它们贴一张**"过期食品"的默认标签**（固定惩罚值 6.5——比任何真实捞到的鱼都"更不新鲜"）。
3. **称重环节,用的是一把特制的秤,同时读四个砝码**：①鱼本身的新鲜度（向量距离）、②这条鱼在图里"分量"够不够（`importance_weight` 修正）、③以前的老顾客对这条鱼评价好不好（`feedback_weight`，反馈权重）、④**这位具体顾客**个人喜不喜欢这条鱼（`personal_weight`，个性化偏好）。**四个砝码加权混合算出一个最终"重量"（其实是距离,越轻越好）**，排序取最轻的 top_k 条边。

### 专业解析——逐层拆解真实代码

**第 1 层：先撒网——多集合向量检索（已在更早几轮讲过）**，这次重点讲之后的部分。
[[第 1 层"撒网"]]
**第 2 层：没捞到的候选,统一先贴"默认惩罚值"** [CogneeGraph.py:338-371]

```python
async def map_vector_distances_to_graph_nodes(self, node_distances, ...):
    self.reset_distances(self.nodes.values(), query_count)   # ← 先把所有节点距离重置为默认惩罚值
    for collection_name, scored_results in node_distances.items():
        for result in scored_results:
            node = self.get_node(node_id)
            score = float(getattr(result, "score", self.triplet_distance_penalty))
            node.update_distance_for_query(..., default_penalty=self.triplet_distance_penalty)
```

`reset_distances()` 先把图里**每一个节点/边**的距离初始值统一设成 `self.triplet_distance_penalty`（默认 6.5）——**这是"过期食品标签"的来源**。只有那些**真正被向量检索命中过**的节点/边,才会用它们真实的余弦距离（范围 `[0,2]`）去**覆盖**这个默认值。**这意味着：单纯靠图遍历扩展出来、从没被任何向量集合命中过的节点/边,永远带着一个 6.5 的"劣质分"，天然排在所有真实匹配结果之后**（因为后面是按"距离越小越好"排序的）。

**对"图邻域扩展"模式的特殊补救** [brute_force_triplet_search.py:174-204]：

```python
# Re-score expansion nodes discovered via neighborhood traversal.
if neighborhood_depth is not None and relevant_node_ids and vector_search.query_vector is not None:
    expansion_ids = [nid for nid in memory_fragment.nodes if nid not in seed_set]
    if expansion_ids:
        for collection_name in ...:
            extra_scores = await vector_search.vector_engine.search(collection_name=..., query_vector=..., limit=len(expansion_ids), node_name=expansion_ids)
            ...
```

**这是对上面"贴默认惩罚标签"这件事的一次补救**——如果走的是"k 跳邻域扩展"模式（`neighborhood_depth` 不为空），代码会**专门针对扩展出来的这批"邻居节点"再跑一次向量检索**（用 `node_name=expansion_ids` 限定范围），**让它们也有机会用真实的余弦距离覆盖掉默认惩罚值**，而不是任由它们永远顶着 6.5 分陪跑。

**第 3 层：真正的打分公式——`score(edge)` 函数,四个砝码逐一叠加** [CogneeGraph.py:417-503]

这个函数对**一条边**打分,要同时考察 `node1`、`node2`、`edge` 本身**三个元素**,每个元素各自走一遍下面的流程,**三个元素的结果相加**就是这条边的最终得分：

**砝码①——`importance_weight` 修正向量距离**（[498]）：

```python
distance = (2 - importance_weight) * distance
```

`importance_weight` 默认 0.5（我们很早之前见过这是 `DataPoint` 基类的字段）——**`importance_weight` 越高（越接近 1），`(2 - importance_weight)` 这个系数越小,等效于把这个节点/边的"距离"按比例缩小**（距离越小=排名越靠前）。**也就是"重要性越高的节点/边,在同样的向量相似度下会被人为拉近,排名优先"**。

**砝码②——`feedback_weight` 混合，只在"真实命中"的范围内生效** [429-451]：

```python
def _effective_distance(distance, feedback_weight):
    if active_feedback_influence <= 0.0:
        return distance
    if distance >= self.triplet_distance_penalty or distance < 0.0 or distance > 2.0:
        return distance   # ← 没有真实向量命中的（顶着惩罚值的）, 不参与反馈混合
    normalized_feedback_weight = max(0.0, min(1.0, float(feedback_weight)))
    normalized_distance = distance / 2.0
    blended_normalized = (1.0 - active_feedback_influence) * normalized_distance + (active_feedback_influence * (1.0 - normalized_feedback_weight))
    return blended_normalized * 2.0
```

**关键的守卫条件**：`if distance >= self.triplet_distance_penalty...: return distance`——**只有真正拿到了合法余弦距离（[0,2] 区间内、不是默认惩罚值）的节点/边,才会参与"反馈权重混合"**。混合公式是一个**标准的线性插值**：把距离和反馈权重都归一化到 `[0,1]` 区间,按 `feedback_influence`（配置的反馈影响力系数）做加权平均,再还原回 `[0,2]` 的距离尺度。**反馈权重越高（这条边历史上越被用户认可）,混合后的距离就越小,排名越靠前**。

**砝码③——`personal_weight` 个性化偏好,在②的结果之上再做一次缩放** [453-467]：

```python
def _personal_distance(raw, blended, element):
    if active_personal_influence <= 0.0:
        return blended
    if raw >= self.triplet_distance_penalty or raw < 0.0 or raw > 2.0:
        return blended   # ← 同样的合法性守卫，用的是原始 raw 距离判断
    weight = element.attributes.get("personal_weight")
    if weight is None:
        return blended
    return blended * personal_factor(weight, active_personal_influence, distance_space=True)
```

**这是在②产出的"混合后距离"基础上,再叠加一层个性化缩放**——用的是我们之前见过的 `apply_personal_weights()` 写进节点属性的 `personal_weight`（来自用户的 `prefers` 边权重）。**这里有个很精细的细节**：判断"是否合法"用的是**原始的 `raw` 距离**（没混合过的那个)，不是已经被②处理过的 `blended` 值——注释解释了为什么（[456-461]）："RAW 决定'要不要参与'，BLENDED 决定'参与之后具体值是多少'——因为混合函数在 `feedback_influence=0` 时会直接短路返回,根本不会去检查范围,如果反过来用 `blended` 的值做合法性判断,反馈强度为零时所有判断都会失真"。

**最终加总，取最小的 k 条** [469-505]：

```python
def score(edge):
    importances = []
    for element, label in [(edge.node1, ...), (edge.node2, ...), (edge, ...)]:
        ...算出这个元素经过①②③处理后的最终距离...
        importances.append(...)
    return sum(importances)   # ← node1 + node2 + edge 三者的距离相加

return heapq.nsmallest(k, self.edges, key=score)
```

**一条边的最终得分 = 起点距离 + 终点距离 + 边本身距离,三者相加**，用最小堆取**最小的 `k` 条**（距离越小=越相关）。这意味着**一条边要想排名靠前,不是只看边本身的相关性,起点和终点节点各自的相关性也同等重要地计入总分**。




---

## 二、`HybridRetriever` —— 两条独立产线并行生产，最后拼成一个"综合礤盒"

### 通俗比喻

如果 `GraphCompletionRetriever` 是"单一渔场精细称重"，`HybridRetriever` 更像是**两条完全独立的流水线同时开工,最后把两条线的产出拼进同一个礤盒**：

- **流水线 A（chunk 产线）**：去"原文片段仓库"和"摘要仓库"各捞一批货,把摘要和它对应的原文配成对,缺原文的再单独去补货,最后按"重要性+真实性+个人偏好"综合排一次序。
- **流水线 B（实体+关系产线）**：同时去"实体名字仓库"和"关系类型仓库"各捞一批,捞到实体后**顺着图把每个实体最多展开 `max_edges_per_entity` 条边**，最后把这些边汇总成"事实列表"。

**两条产线是真正并发开工的（`asyncio.gather`），互不等待**，最后把两条线的产出直接拼进一个字典。

### 专业解析

**顶层调度——`_retrieve_one()`** [hybrid_retriever.py:103-144]：

```python
query_vector = ...embed_text([query])
truth = await build_truth_context(...)                      # 真实性子空间上下文（本次未展开）
personal_weights = await load_preference_weights()           # 个人偏好权重，fail-open，取不到就是空字典
chunk_objects, (entities, facts) = await asyncio.gather(
    retrieve_hybrid_chunks(..., personal_weights=personal_weights, personal_influence=get_base_config().personalization_influence),
    self._retrieve_entities_and_facts(query, query_vector),
)
return {**chunk_objects, "entities": entities, "facts": facts}
```

**chunk 产线和实体产线是真正并发跑的**（`asyncio.gather`）——这和 `GraphCompletionRetriever` 的单一流程形成对比。

**流水线 A：`retrieve_hybrid_chunks()`** [hybrid/chunks.py:24-84]

```python
vector_chunks, summary_hits = await asyncio.gather(
    search_collection(vector_engine, "DocumentChunk_text", query, candidate_limit, ...),
    search_collection(vector_engine, "TextSummary_text", query, summary_limit, ...),
)
pairs = chunk_summary_pairs(vector_chunks, summary_hits, ...)
missing_source_chunk_ids = source_chunk_ids_to_load(pairs)
if missing_source_chunk_ids:
    source_chunks = await load_source_chunks_for_summaries(vector_engine, missing_source_chunk_ids, ...)
    attach_source_chunks(pairs, source_chunks)
ranked_pairs = rank_chunk_summary_pairs(pairs, chunks_top_k, use_importance_weight, use_truth_weight=..., q_coords=..., ...)
```

**内部还是两路并发向量检索**（原文片段集合 + 摘要集合）,**巧妙之处在于"配对补货"这一步**：如果搜到一条摘要,但它对应的原始 chunk 不在这次搜索结果里（`missing_source_chunk_ids`）,会**单独再发一次请求去把原文补回来**——保证每条摘要展示时都能配上它的原文出处,而不是摘要和原文各自散落、对不上号。最后 `rank_chunk_summary_pairs` 按 `use_importance_weight`/`use_truth_weight`/个人权重综合排序（内部公式本次未继续拆到最底层,如实说明）。

**流水线 B：`_retrieve_entities_and_facts()`** [hybrid_retriever.py:146-190]

```python
max_ranked_bullets = self.entities_top_k * max(0, self.max_edges_per_entity)
entity_hits, edge_hits = await asyncio.gather(
    search_entities(self._unified_engine.vector, query, self.entities_top_k, ...),
    search_collection(self._unified_engine.vector, "EdgeType_relationship_name", query, max_ranked_bullets + self.facts_top_k, ..., apply_node_filter=False, ...),
)
entities, reachable_ids = await build_entities(self._unified_engine.graph, entity_hits, self.max_edges_per_entity, edge_rank_by_id(edge_hits), ...)
return entities, select_facts_for_entities(edge_hits, entities, reachable_ids, resolve_facts_top_k(...), node_scoped)
```

注释点明了这条产线的并发设计用意（[147-148]）："实体这条车道和 chunk 车道并发跑,这样'为边条目做图数据库往返查询'这部分开销,能和 chunk 流水线的排序+摘要加载重叠起来"——**这是一个很具体的性能优化描述：两条车道各自的"慢步骤"刚好能互相掩盖**。`build_entities()` 负责真正的图扩展——**每个命中的实体最多展开 `max_edges_per_entity` 条边**（硬性上限,防止一个连接度极高的实体把结果集撑爆),`select_facts_for_entities()` 最后再从这些边里按 `resolve_facts_top_k()` 算出的实际配额挑出最终的"事实列表"。

**最终产出** [144]：

```python
return {**chunk_objects, "entities": entities, "facts": facts}
```

chunk 结果字典、实体列表、事实列表,三者**平级拼进同一个字典**——这解释了我们之前描述"HybridRetriever 打包进一个字典返回"这句话的确切含义：**不是三者融合成一个统一打分的排序列表,而是三个独立维度的结果并列放在一起**，真正的"融合"发生在下一步 `get_context_from_objects()` 把它们一起渲染进同一段 prompt 文本时。

---

## 两者的核心差异对照

|维度|`GraphCompletionRetriever`|`HybridRetriever`|
|---|---|---|
|核心产出单位|单一的、统一打分排序的 `Edge` 列表|三个并列的结果维度（chunks/entities/facts），不做跨维度统一打分|
|打分公式|单条边 = node1距离+node2距离+边距离,每个距离都经过 importance_weight 修正→feedback_weight 混合→personal_weight 缩放三级处理|chunk 车道和实体车道各自独立排序（chunk 车道有自己的 importance/truth/personal 加权,实体车道靠图扩展的边数硬上限控制规模）|
|未命中向量检索的候选|贴默认惩罚值 6.5,排在真实命中之后（邻域模式下会补一次向量检索挽救）|没有"图扩展候选"这个概念——entities 来自向量命中,facts 来自对这些实体的图扩展,规模由 `max_edges_per_entity` 硬控制,不需要惩罚值机制|
|并发粒度|单线流程（先投影图,再统一打分）|两条产线级并发（chunk vs 实体），各产线内部又各自有一层并发向量检索|

需要我继续深挖哪一块？比如 `rank_chunk_summary_pairs()` 内部"importance_weight/truth_weight/personal_weights"具体怎么组合成最终排序分（和 `GraphCompletionRetriever` 的公式对比一下异同），或者 `resolve_facts_top_k()` 具体怎么决定"这次到底该挑多少条事实"这个动态配额？