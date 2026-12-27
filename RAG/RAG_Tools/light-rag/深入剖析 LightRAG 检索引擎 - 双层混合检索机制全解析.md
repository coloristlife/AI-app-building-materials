https://neo4j.com/blog/developer/under-the-covers-with-lightrag-retrieval/



> **免责声明**：在 Neo4j，我们将 LightRAG 视为归属于 GraphRAG 范畴的一项技术。目前尚无生产级别的统计数据表明，LightRAG 能够在真实的企业级环境中带来实质性的提升。

在本系列博客的第二部分，我们将深入剖析 LightRAG 检索引擎的工作原理。如果你是直接跳转到本文的，建议先查看本系列的第一篇文章——我们在其中探讨了 LightRAG 如何将非结构化文档转化为结构化知识。这就好比在开车上路兜风之前，先了解清楚引擎是如何运转的。

---

## 核心要点（TL;DR）

* **从多个角度获取全面答案**：LightRAG 会同时运行两条检索路径——一条沿着知识图谱中的关系模式进行追踪，另一条则从向量存储中查找语义相似的内容。随后，两条检索路径都会根据获取到的信息访问键值存储，利用已存储的元数据来丰富上下文。
* **更自然地理解用户问题**：LightRAG 并不依赖于基于用户查询的简单关键词匹配或纯语义搜索，而是从用户的问题中提取两类关键词——高层次主题（即查询围绕什么核心主题展开）以及低层次细节（即查询涉及谁或什么具体事物）。这有助于系统同时把握宏观全貌与关键细节，使检索更加精准且贴合语境。
* **优先筛选知识网络中最重要的内容**：LightRAG 不仅仅满足于找到相关信息，还会根据事物在知识网络中的连接紧密度和中心性进行优先级排序。它会优先呈现出最具影响力的关系以及充当概念桥梁的实体。这确保了你获取到的是最重要的上下文，而不仅仅是最相似的文本。

---

## 检索流程：双层混合策略

![[Pasted image 20261225162218.png]]
*[图片：LightRAG 检索流水线工作流——作者制图]*

LightRAG 所采用的检索策略将图遍历与语义向量相似度相结合。这种混合方法旨在实现高准确率与可解释性，非常适合需要上下文深度和可追溯性的任务。在接下来的讨论中，我们将重点聚焦于这一混合检索策略。

### 概览：两条并行检索路径

在 LightRAG 的 `mix` 模式下，检索会沿着两条并行的路径同时进行：

**（A）`get_kg_context()`**：利用以下方式，从图谱及相关文档中检索结构化知识：
* 双层关键词语义搜索
* 针对实体与关系的图遍历

**（B）`get_vector_context()`**：利用以下方式，检索非结构化的语义匹配内容：
* 完整查询向量化（可选择附带聊天历史记录）
* 跨原始文档文本块的纯向量相似度搜索

```python
# lightrag/operate.py
kg_context, vector_context = await asyncio.gather(
    get_kg_context(), get_vector_context()
)
```

### 双层关键词提取

这一流程中最有趣的设计之一，在于 LightRAG 运用了作者称之为“双层关键词提取”的概念来处理用户查询。在这种方法中，系统会通过提示词引导大语言模型提取两组互补的关键词——高层次关键词与低层次关键词，具体提示词如下所示：

```python
# lightrag/prompts.py
PROMPTS["keywords_extraction"] = """---Role---

You are a helpful assistant tasked with identifying both high-level and low-level keywords in the user's query and conversation history.

---Goal---

Given the query and conversation history, list both high-level and low-level keywords. High-level keywords focus on overarching concepts or themes, while low-level keywords focus on specific entities, details, or concrete terms.

---Instructions---

- Consider both the current query and relevant conversation history when extracting keywords
- Output the keywords in JSON format, it will be parsed by a JSON parser, do not add any extra content in output
- The JSON should have two keys:
  - "high_level_keywords" for overarching concepts or themes
  - "low_level_keywords" for specific entities or details

######################
---Examples---
######################
{examples}

#############################
---Real Data---
######################
Conversation History:
{history}

Current Query: {query}
######################
The `Output` should be human text, not unicode characters. Keep the same language as `Query`.
Output:

"""
```

* **高层次关键词**：宽泛的概念或主题
* **低层次关键词**：具体的实体或术语

假设用户的查询是：“毁林对生物多样性有哪些环境后果？”（“What are the environmental consequences of deforestation on biodiversity?”），提取结果如下：

```json
{
  "high_level_keywords": ["Environmental consequences", "Deforestation", "Biodiversity loss"],
  "low_level_keywords": ["Species extinction", "Habitat destruction", "Carbon emissions", "Rainforest", "Ecosystem"]
}
```

高层次关键词帮助 LightRAG 理解查询“是关于什么的”，而低层次关键词则帮助 LightRAG 识别查询“涉及谁或什么具体事物”。两者结合，共同驱动了一套既具可解释性又富含语义的混合检索策略。

---

## （A）双层关键词检索

LightRAG 采用了一种混合检索方式，将语义向量搜索与图谱的强大能力融合在一起，从而实现有据可依、可解释且灵活的检索。两条路径均会：1）利用向量相似度发掘语义相关的内容；2）通过图遍历和元数据对其加以丰富。需要说明的是，下文中的讨论均基于 Neo4j 的实现版本。
![[Pasted image 20261225162355.png]]

*[图片：双层检索过程——作者制图]*

### 1. 高层次关键词——以关系为中心的上下文检索

回顾前文的双层提取过程，每条关系都会使用高层次关键词进行概括。从提取提示词来看，这些关键词指的是能够概括连接本质的抽象术语，而非停留在表面细节上。
![[Pasted image 20261225162417.png]]

#### 步骤 1：向量相似度搜索

在早前的提取流水线阶段，以下格式的拼接内容字符串就已经被索引并存入了向量存储中：

```python
# For relationship
content = f"{src_id}\t{tgt_id}\n{keywords}\n{description}"
```

随后，从用户查询中提取出的高层次关键词会被转换为查询向量，用于与上述索引内容进行向量相似度比对——即便原文中并未出现完全相同的字面关键词，也能借此找到语义相关的关系。

```python
# lightrag/operate.py
results = await relationships_vdb.query(
    keywords, top_k=query_param.top_k, ids=query_param.ids
)
```

#### 步骤 2：从知识图谱检索关系/边属性

拿到向量相似度搜索结果后，我们会使用匹配到的节点对（`src_id` 和 `tgt_id`），在知识图谱中进一步查询这两个节点之间实际存在的边。这一步会返回边的所有属性，包括 `weight`、`description`、`keywords` 和 `source_id`。

```python
# lightrag/kg/neo4j_impl.py
query = """
    MATCH (start:base {entity_id: $source_entity_id})-[r]-(end:base {entity_id: $target_entity_id})
    RETURN properties(r) as edge_properties
"""
```

#### 步骤 3a：量化关系的图重要性

查询该关系所涉及的源节点和目标节点各自的度数（即连接边的数量），并将两者的度数相加，以此代表该条边的综合中心性。

```python
# lightrag/kg/neo4j_impl.py
query = """
    MATCH (n:base {entity_id: $entity_id})
    OPTIONAL MATCH (n)-[r]-()
    RETURN COUNT(r) AS degree
"""
```

#### 步骤 3b：按 Rank 和 Weight 对关系排序

信息丰富后的关系会按照以下两个键进行降序排序：
* **`rank`**：节点的中心性有多高（即源节点与目标节点的度数之和）
* **`weight`**：关系的强度有多大（来自早前的提取阶段）

这样可以确保在图谱中连接紧密、且经大语言模型判定高度相关的关系被优先呈现出来。

需要回想一下，这里的 `weight` 属性源自早期提取的 `relationship_strength` 分数，它来自于大语言模型的理解与判断，而非硬性的统计数据。这就好比去问某个人：“你觉得这两个人的关系有多亲近？”，而不是去实际统计两人的互动次数。大语言模型本质上是基于上下文做出了一个有依据的猜测。

```python
# lightrag/operate.py
edge_datas = sorted(
    edge_datas, key=lambda x: (x["rank"], x["weight"]), reverse=True
)
```

这一过程旨在确保最终生成的答案不仅切题，而且在知识图谱中处于高度中心化的位置。

#### 步骤 3c：从知识图谱检索节点属性

对关系完成排序后，系统会检索这些排名靠前的边所涉及的每一个唯一实体的元数据，其中包括 `entity_type` 和 `description` 等属性。

```python
# lightrag/kg/neo4j_impl.py
query = "MATCH (n:base {entity_id: $entity_id}) RETURN n"

...

node = records[0]["n"]
node_dict = dict(node) # 返回节点元数据
...
return node_dict
```

同样地，系统也会为每个实体对计算节点度数（`node_degree`），用于后续排序。如果组装后的 `node_datas` 总 Token 大小超过了 `max_token_size` 的限制，结果将会被截断，以控制 Token 规模。

```python
# lightrag/operate.py
node_datas = [
    {**n, "entity_name": k, "rank": d}
    for k, n, d in zip(entity_names, node_datas, node_degrees)
    if n is not None
]
```

#### 步骤 4：从键值存储检索文本块

利用步骤 3b 中 `edge_datas` 里已排序的关系，系统会提取每条关系 `source_id` 中包含的文本块 ID（其格式可能类似于 `"chunk-001|||chunk-002"`），按分隔符拆分后，在键值存储中进行检索，以获取完整的文本块元数据。最终输出会根据已排序关系的原始顺序进行排序，若超出 `max_token_size` 则进行截断。

```python
# lightrag/operate.py
async def fetch_chunk_data(c_id, index):
    if c_id not in all_text_units_lookup:
        chunk_data = await text_chunks_db.get_by_id(c_id)
        # 仅存储有效数据
        if chunk_data is not None and "content" in chunk_data:
            all_text_units_lookup[c_id] = {
                "data": chunk_data,
                "order": index,
            }
```

#### 步骤 5：合并节点、关系与文本块上下文

在检索并获取了以下四项信息之后：
* 通过高层次关键词在语义上匹配到的关系
* 来自知识图谱的对应边元数据
* 这些边所涉及的实体（源节点和目标节点）
* 引用或支撑这些实体与关系的文档文本块

转换逻辑会将这些内容组装成一个可直接用于提示词的、分为三个部分的结构化上下文：

```python
# lightrag/operate.py
# 构建实体部分
entites_section_list.append(
    [
        i,
        n["entity_name"],
        n.get("entity_type", "UNKNOWN"),
        n.get("description", "UNKNOWN"),
        n["rank"],
        created_at,
        file_path,
    ]
)
entities_context = list_of_list_to_csv(entites_section_list)
...
# 构建关系部分
relations_section_list = [
    [
        "id",
        "source",
        "target",
        "description",
        "keywords",
        "weight",
        "rank",
        "created_at",
        "file_path",
    ]
]
relations_context = list_of_list_to_csv(relations_section_list)
...
# 构建文本块部分
text_units_section_list = [["id", "content", "file_path"]]
text_units_context = list_of_list_to_csv(text_units_section_list)
...
return entities_context, relations_context, text_units_context
```

这些内容最终会以 CSV 格式的字符串块形式返回——正如另一篇文章中所强调的那样，这种格式颇具优势，能够让模型更轻松地进行解析、推理并生成回复。

---

### 2. 低层次关键词——以实体为中心的上下文检索

同样地，在双层提取过程中，每个实体也会使用低层次关键词进行概括；这些关键词就是用户查询中直接提及的具体名词、术语或概念。这些低层次关键词负责驱动以实体为中心的检索，将知识图谱中在语义和结构上最相关的节点筛选出来。

#### 步骤 1：向量相似度搜索

在提取流水线阶段，每个实体的内容字符串已按以下格式被向量化并存入了向量存储中：

```python
# 针对实体
content = f"{entity_name}\n{description}"
# 例如："Alex\nAlex is a character..."
```

与高层次关系向量一样，这些实体向量也已预先索引到了向量存储中。在查询阶段，低层次关键词会被向量化，并与该索引进行比对，从而检索出语义相似的实体/节点。

```python
# lightrag/operate.py
results = await entities_vdb.query(
    query, top_k=query_param.top_k, ids=query_param.ids
)
```

#### 步骤 2：从知识图谱检索节点属性

一旦向量相似度搜索返回了结果，系统就会在知识图谱中逐一查找匹配到的实体/节点，以获取它们的属性信息。

```python
# lightrag/kg/neo4j_impl.py
query = "MATCH (n:base {entity_id: $entity_id}) RETURN n"

...

node = records[0]["n"]
node_dict = dict(node) # 返回节点元数据
...
return node_dict
```

#### 步骤 3a：量化实体的图重要性

正如关系会按边中心性排序一样，实体也会按节点度数进行排序，而节点度数则是根据一个节点所拥有的关系数量来计算的。

```python
# lightrag/kg/neo4j_impl.py
query = """
    MATCH (n:base {entity_id: $entity_id})
    OPTIONAL MATCH (n)-[r]-()
    RETURN COUNT(r) AS degree
"""
```

连接高度紧密的节点往往更具影响力，或在多跳推理中扮演着桥梁的角色。

#### 步骤 3b：按度数（Rank）对实体排序

系统会根据每个实体的节点度数为其分配一个 `rank` 值，随后对实体列表进行排序，并根据设定的 Token 上限进行截断。

```python
# lightrag/operate.py
node_datas = [
    {**n, "entity_name": k, "rank": d}
    for k, n, d in zip(entity_names, node_datas, node_degrees)
    if n is not None
]
```

#### 步骤 3c：从知识图谱检索相关关系

为了丰富实体上下文，系统会针对检索到的每一个实体收集其一跳关系。针对每个实体名称，系统会检索其一跳相连的边，从而得到一组节点对列表。

```python
# lightrag/kg/neo4j_impl.py
query = """MATCH (n:base {entity_id: $entity_id})
        OPTIONAL MATCH (n)-[r]-(connected:base)
        WHERE connected.entity_id IS NOT NULL
        RETURN n, r, connected"""
...
source_label = (
    source_node.get("entity_id")
    if source_node.get("entity_id")
    else None
)
target_label = (
    connected_node.get("entity_id")
    if connected_node.get("entity_id")
    else None
)
if source_label and target_label:
    edges.append((source_label, target_label))
...
return edges
```

对于每一组唯一的节点对，系统会并行获取边/关系的元数据以及边的度数信息（即源节点与目标节点的度数之和）。

```python
# lightrag/operate.py
all_edges_pack, all_edges_degree = await asyncio.gather(
    asyncio.gather(*[knowledge_graph_inst.get_edge(e[0], e[1]) for e in all_edges]),
    asyncio.gather(
        *[knowledge_graph_inst.edge_degree(e[0], e[1]) for e in all_edges]
    ),
)
```

用于检索边属性的 Cypher 查询如下所示：

```python
# lightrag/kg/neo4j_impl.py
query = """
MATCH (start:base {entity_id: $source_entity_id})-[r]-(end:base {entity_id: $target_entity_id})
RETURN properties(r) as edge_properties
"""
```

收集到边的元数据和边度数得分后，每条关系都会被表示为一个字典，其中包含源节点和目标节点、描述信息、计算出的 `rank` 值以及 `weight` 权重。随后，这些关系会按降序排列——先按 `rank`（即度中心性）排序，再按 `weight` 排序——之后被添加到最终的上下文中。

```python
# lightrag/operate.py
all_edges_data = [
    {"src_tgt": k, "rank": d, **v}
    for k, v, d in zip(all_edges, all_edges_pack, all_edges_degree)
    if v is not None
]
all_edges_data = sorted(
    all_edges_data, key=lambda x: (x["rank"], x["weight"]), reverse=True
)
```

这一排序过程对于识别出最具影响力的关系至关重要。

#### 步骤 4：从键值存储检索文本块

与基于关系的方法类似，这一套替代实现同样用于检索文本块，只不过它是从已排序的实体节点出发，而非从关系出发。两种方法遵循相同的核心模式：
* 从 source 字段中提取文本块 ID
* 从键值存储中检索完整的文本块数据
* 按相关性排序，并根据设定的 Token 上限进行截断

此实现中的关键差异在于关系分析。第一种方法直接检索关系所引用的文本块，而这一版本则会：
* 识别知识图谱中的一跳相邻实体
* 统计每个文本块中关系出现的次数
* 将这些次数作为额外的排序依据

```python
# lightrag/operate.py
# 通过批处理检索文本块
batch_size = 5
results = []
for i in range(0, len(tasks), batch_size):
    batch_tasks = tasks[i : i + batch_size]
    batch_results = await asyncio.gather(
        *[text_chunks_db.get_by_id(c_id) for c_id, _, _ in batch_tasks]
    )
    results.extend(batch_results)

# 追踪每个文本块的关系密度
for (c_id, index, this_edges), data in zip(tasks, results):
    all_text_units_lookup[c_id] = {
        "data": data,
        "order": index,
        "relation_counts": 0,  # 关系密度追踪
    }
```

最终输出会先按原始实体的排序顺序排列，再按关系密度排序，从而确保那些连接了多个实体的文本块获得优先权。

```python
# lightrag/operate.py
# 按实体顺序与关系密度排序
all_text_units = sorted(
    all_text_units, key=lambda x: (x["order"], -x["relation_counts"])
)

# 截断以遵守 Token 限制
all_text_units = truncate_list_by_token_size(
    all_text_units,
    key=lambda x: x["data"]["content"],
    max_token_size=query_param.max_token_for_text_unit,
)
```

以实体为中心的检索路径的独特之处在于，它的文本块评分机制融入了图谱邻居的重叠度考量。

#### 步骤 5：合并节点、关系与文本块上下文

无论检索是以实体还是以关系作为起点，两种方法在检索结果的后处理阶段都是相似的。这些组件最终都会被转化为结构化的、可直接用于提示词的 CSV 格式上下文。关于各组件如何被提取和组装的详细说明，请参考上文“以关系为中心的上下文检索”中的步骤 5。

---

### 合并上下文：以关系为中心与以实体为中心的融合

在分别使用低层次关键词（实体）和高层次关键词（关系）检索完上下文之后，合并后的上下文还会经过一次清洗、去重，并重新组合为 CSV 格式的字符串块。

```python
# lightrag/utils.py
def process_combine_contexts(hl: str, ll: str):
    header = None
    list_hl = csv_string_to_list(hl.strip())
    list_ll = csv_string_to_list(ll.strip())
...
    combined_sources = []
    seen = set()

    for item in list_hl + list_ll:
        if item and item not in seen:
            combined_sources.append(item)
            seen.add(item)
...
    for i, item in enumerate(combined_sources, start=1):
        combined_sources_result.append(f"{i},\t{item}")

    return "\n".join(combined_sources_result)
```

---

## （B）纯语义向量相似度检索

在（A）部分讨论的双层关键词检索专注于通过知识图谱进行检索的同时，LightRAG 还会同步并行的运行一次纯语义向量搜索。

### 步骤 1：结合对话历史进行查询增强

为了让向量搜索具备更强的对话感知能力，系统会利用对话历史来增强用户当前的查询。

```python
# lightrag/operate.py
async def get_vector_context():
    # 在向量搜索中考虑对话历史
    augmented_query = query
    if history_context:
        augmented_query = f"{history_context}\n{query}"
...
```

加入对话历史的目的是捕捉持续的意图、主题连贯性以及前几轮对话中的隐含指代，这对于多轮交互场景非常有用。

### 步骤 2：通过向量存储与键值存储进行检索

随后，增强后的查询会被向量化，用于从预先建好索引的向量存储中检索语义相似的文本块。对于每条检索结果，系统还会使用唯一的文本块 ID 从键值存储中获取其实际内容。

```python
# lightrag/operate.py
# 在混合模式下降低向量搜索的 top_k，因为我们已经从知识图谱中获取了结构化信息
mix_topk = min(10, query_param.top_k)
results = await chunks_vdb.query(
    augmented_query, top_k=mix_topk, ids=query_param.ids
)
if not results:
    return None
# 键值存储文本块查找
chunks_ids = [r["id"] for r in results]
chunks = await text_chunks_db.get_by_ids(chunks_ids)
```

在混合模式下运行时，向量搜索会采用更小的 `top_k` 值，因为知识图谱已经提供了结构化的信息。

### 步骤 3：文本块元数据丰富

随后，每个文本块都会被格式化，并补充重要的元数据信息：
* 文件路径
* 创建时间戳

```python
# lightrag/operate.py
# 在内容中包含时间信息
formatted_chunks = []
for c in maybe_trun_chunks:
    chunk_text = "File path: " + c["file_path"] + "\n" + c["content"]
    if c["created_at"]:
        chunk_text = f"[Created at: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(c['created_at']))}]\n{chunk_text}"
    formatted_chunks.append(chunk_text)
...
return "\n--New Chunk--\n".join(formatted_chunks)
```

这些文本块使用 `--New Chunk--` 分隔符进行了精心的格式化分隔，以避免跨文本块的上下文串扰，并方便基于时间戳进行追踪。

---

## 合并混合检索结果

在分别从知识图谱和文档文本块向量搜索两条路径获取结果后，这两部分检索结果会被仔细地合并在一起。这标志着在构建最终生成答案的提示词之前，检索流水线的最后阶段。

```python
# lightrag/prompts.py
sys_prompt = PROMPTS["mix_rag_response"].format(
    kg_context=kg_context or "No relevant knowledge graph information found",
    vector_context=vector_context or "No relevant text information found",
    response_type=query_param.response_type,
    history=history_context,
)

PROMPTS["mix_rag_response"] = '''
---Role---

You are a helpful assistant responding to user query about Data Sources provided below.

---Goal---

Generate a concise response based on Data Sources...

---Conversation History---
What did we discuss about deforestation last time?

---Data Sources---

1. From Knowledge Graph(KG):
Alex → Taylor: "Power dynamic conflict" [2023-10-15], weight: 7

2. From Document Chunks(DC):
[Created at: 2023-11-12 14:02:31]
File path: reports/biodiversity_impacts.txt
Deforestation disrupts ecosystems and can lead to extinction-level threats...

---Response Rules---
- Use markdown formatting with appropriate section headings
- Organize in sections like: **Causes**, **Consequences**, **Recent Observations**
- Reference up to 5 most important sources with `[KG/DC] file_path`
'''
```

这种方式同时为大语言模型提供了结构化的知识图谱信息与非结构化的向量检索内容，从互补的视角来回应用户的查询：
* **知识图谱上下文**：具有清晰结构的显式实体、关系以及支撑事实
* **向量上下文**：具备完整文本语境的更广泛语义匹配

通过将这两种方法结合起来，LightRAG 充分发挥了两种检索方式各自的优势：
* 知识图谱擅长捕捉显式关系与结构化信息。
* 向量搜索擅长捕捉语义相似性与隐含关联。

最终形成的混合上下文能够为用户提供更全面、更准确且更有上下文依据的回复。

---

## 总结

通过将基于知识图谱的推理与语义搜索结合在一起，LightRAG 或许能在学术研究场景中带来渐进式的改进，尽管具有说服力的生产级效果仍有待证明。在更为成熟且更广泛的 GraphRAG 生态系统中，LightRAG 仅仅代表了其中一种有限的实现方案。

它的独特之处在于如何利用图结构来划分信息优先级。系统不再只是把事实存入图谱中，而是利用连接模式来判断什么最为重要。这意味着系统会优先呈现处于中心地位的相关信息，而不仅仅是停留在寻找关键词匹配上。

其带来的实际收益也十分明确：凭借灵活的设计，你可以随时添加新信息，而无需推倒重建整个体系。对于知识处于不断演进之中的企业而言，这一点具有极高的价值。

---
