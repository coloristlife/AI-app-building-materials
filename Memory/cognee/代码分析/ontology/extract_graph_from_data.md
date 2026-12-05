它是整个 Cognee 抽图任务的“总调度室 + 核心装配线”**。

如果把整件事比作开一家图书加工厂：
* 上游只管把书撕成一页页纸（`data_chunks`）；
* 这份代码负责：**安排大模型并发读每一页纸抽出草稿图** → **拿去和 OWL 词典对齐** → **防止重复建边** → **给所有成品打上“生产批号（血缘）”** → 最后把成品挂回每一页纸上，送去下一站存入数据库。

下面按**时间执行顺序**，把两大核心函数和里面的精妙细节拆开讲透：

---

### 一、 外层总控台：`extract_graph_from_data`

它是流水线任务（Task）的入口，干了 4 件很干脆的事：

1. **进门安检**：检查 `data_chunks` 必须是非空列表且每块都有 `.text` 文本，检查 `graph_model` 必须是合法的 Pydantic 模型类。

	代码里的那两行检查其实就是在 **“开工前检查材料齐不齐”**：
	
	**你交过来的东西得是“一叠切好的文章片段”，而且不能是空的**：  
    之前把一篇文章切成了好几段（就是 data_chunks）。这里先检查两件事：第一，你确实交给了一个“列表”（一叠片段），而不是别的东西；第二，里面至少得有 1 段话，不能传个空盒子过来，否则大模型没东西可读。
    
	**每一段里都必须找得到“正文文字”**：  
    程序接下来要把文字喂给大模型去读，所以它挨个检查这每一小段，看看里面是不是真的带有“文字内容”（在代码的数据结构里，规定这段文字要放在一个叫 text 的属性字段里）。如果某个片段是个没有文字字段的残次品，就直接报错拦截，不往下跑了。
4. **让大模型“并发”抽图**：
   * 默认情况下，它用 `asyncio.gather(...)` 把所有文本块**同时发给 LLM**（调用 `extract_content_graph`），大大加快抽取速度。
   * *(如果调用方传了自定义函数 `calculate_chunk_graphs`，就走自定义抽取逻辑方便测试或扩展。)*
   * **注意**：这一步抽出来的 `chunk_graphs` 是纯野生草稿，**完全还没用到 Ontology**。
3. **取出本体配置**：调用 `get_configured_ontology_resolver(config)` 和 `get_configured_ontology_mode(config)`，拿到咱们之前看过的 `RDFLibOntologyResolver` 和模式（比如 `"strict"` 或 `"annotate"`）。
4. **移交装配线**：把原文块、草稿图、本体配置全部打包，交给下面的 `integrate_chunk_graphs()`。

---

### 二、 核心装配线：`integrate_chunk_graphs`

这里是整份代码逻辑最密集的地方，负责把大模型抽出来的“草稿”，变成能存进图数据库的正式 `DataPoint` 对象。它内部有两条路：

#### 分岔口 1：如果你用的是自定义模型（非 `KnowledgeGraph`）
```python
if not issubclass(graph_model, KnowledgeGraph):
```
* Cognee 允许用户不用默认的 `KnowledgeGraph`（点+边），而是自己写一个业务模型（比如 `InvoiceModel` 发票模型）。
* 如果是自定义模型，它**直接跳过**后面的去重、建图和 OWL 本体流程：
  * `chunk_attachment == "all"`：把模型里嵌套的所有 `DataPoint` 全部平铺搜集出来，挂到 `chunk.contains` 上。
  * 默认（`"direct"`）：只把整个模型根节点直接挂到 `chunk.contains` 上。
  * 然后直接结束返回。

---

#### 分岔口 2：标准的 `KnowledgeGraph` 主流程（走 5 道工序）

##### 工序 1：提前“扫雷”去重（`_remove_duplicate_extracted_nodes_by_id`）
* **原因**：大模型有时抽风，在同一段文本里抽出两个 `node.id` 一模一样的节点。
* **呼应前文**：还记得你上一份代码 `_canonicalize_extracted_graph` 里有一句 `if node.id in extracted_node_ids: raise ValueError(...)` 吗？如果这里不先清理掉重复 ID，送到下一站就会直接报错崩溃！所以这里先保留第一个、丢掉重复的并记一条警告日志。

##### 工序 2：走“普通路线”还是“本体路线”
* 没有配 `ontology_resolver` → 调用 `construct_data_points_and_edges()`（纯建图）。
* 配了 `ontology_resolver` → 调用你上几轮看过的 **`construct_data_points_and_edges_with_ontology()`**（改规范名、合并重复、严格模式剪枝、嫁接 OWL 子图）。
* 不管走哪条路，最终都会吐出两个核心字典：`data_points_by_id`（所有实体和类型节点）和 `edges_by_identity`（所有关系边）。

##### 工序 3：边查重 + 保护 Chunk 所有权（非常精妙的防坑逻辑）
看这几行代码：
```python
chunk_owned_identities = ...
existing_edge_identities = await find_existing_edge_identities(
    edges_by_identity.keys(), ctx=ctx, chunk_owned=chunk_owned_identities
)
attach_new_edges_to_data_points(...)
```
它在解决两个很现实的数据库问题：
1. **别重复建边**：去图数据库里查一下，候选边里哪些其实已经存在了（`existing_edge_identities`），已经存在的就别重复挂载了。
2. **为什么专门把 `chunk_owned_identities` 挑出来？**
   * 每个文本块自己在建图时直接抽出来的边，会记在 `chunk._produced_edge_identities` 里，归属于这个 chunk（**Chunk 级所有权**）。
   * 后面存库函数（`add_data_points`）会自动给这些边打上这个 chunk 的引用标记——这样**以后如果你删除了某个文档/chunk，系统就能顺着引用标记把这些边也一起删干净**。
   * 如果这里做“文档级挂边（`attach_new_edges_to_data_points`）”时不跳过它们，就会给这些边额外安上一个“文档级主人”，导致以后哪怕删掉了 chunk，这些边也因为还有个主人而**永远变成删不掉的僵尸边**。所以这里专门把它们传给 `chunk_owned` 让流程跳过处理。

##### 工序 4：递归盖“出厂溯源章”（`_stamp_provenance_deep`）
* 遍历所有建好的 `DataPoint`，用递归一层层往里钻（包括字段里的嵌套对象、列表、元组），给每个还没贴过标签的数据点写上：
  * `source_pipeline`（哪条流水线生产的）
  * `source_task`（哪个任务生产的，这里是 `"extract_graph_from_data"`）
* **小细节**：函数里传了一个 `visited = set()` 记录看过的对象内存地址 `id(data)`。因为图谱节点之间经常相互引用（A 指向 B，B 又指回 A），加了 `visited` 就能防止递归陷入死循环。

##### 工序 5：预缓存向量 & 打包返回 `data_chunks`
* 如果配置了 `cache_entity_embeddings` 回调（注意：抽完草稿时调了一次，这里建完正式 `DataPoint` 又调了一次），会顺便提前计算或缓存实体向量。
* 最后函数返回的不是节点字典，而是 **`data_chunks`**！因为在这个过程中，所有建好的实体和连线都已经通过 `.contains` 挂载到了对应的 `chunk` 身上，下游的存储任务（如 `add_data_points`）只要顺着 `data_chunks` 一路抓下去，就能把整张图稳稳写进数据库。

---

### 总结：这几份代码合起来看的全景图

1. `extract_graph_from_data`：并发让 LLM 把文章抽成草稿 `chunk_graphs`。
2. `integrate_chunk_graphs`：先清理重复节点 ID，再根据有没有配 OWL 分流。
3. `construct_data_points_and_edges_with_ontology`：找 `RDFLibOntologyResolver` 对暗号（`FuzzyMatchingStrategy` + `BFS` 挖子图），清洗剪枝后嫁接百科树。
4. 回到 `integrate_chunk_graphs`：跳过已存在的边和 Chunk 私有边，只挂载真正的新边，盖上溯源章，挂在 `data_chunks` 上送往下游入库。

你现在基本已经把 Cognee 从“读文本 → LLM 抽图 → OWL 本体对齐增强 → 准备入库”的**核心后端主干代码**全部看通了！