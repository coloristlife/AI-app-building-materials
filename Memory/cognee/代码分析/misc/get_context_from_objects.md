Now let's find and read `format_hybrid_context()`.

# 深度解析：`get_context_from_objects`——把"一堆数据库查询结果"变成"一段 LLM 能读的文字"

> 这是检索链路里"③拼 context"那一步的真正实现。两个检索器在这一步走的是**完全不同的排版哲学**——`GraphCompletionRetriever` 把所有东西揉成一整段连续叙述；`HybridRetriever` 则是**分栏报纸**式的、按维度清楚分段。引用行号为 [graph_completion_retriever.py:230-292]、[resolve_edges_to_text.py:1-108]、[hybrid_retriever.py:192-204]、[hybrid/context.py:1-81]、[hybrid/entities.py:154-198]。

---

## 通俗比喻：两种不同的"案情汇报"风格

把检索结果想象成侦探破案收集到的线索卡片。两位侦探汇报案情的风格截然不同：

- **图谱侦探（`GraphCompletionRetriever`）**：把所有涉案人物和他们之间的关系,写成**一篇连续的叙事报告**——先介绍"案中有哪些人"（Nodes 段落,每人配一段背景资料),再讲"他们之间发生了什么"（Connections 段落,一行行"张三 --[认识]--> 李四"这种关系陈述）。整篇报告**不区分**这条线索是从监控录像（原文片段）还是从线人口供（摘要）来的,一视同仁混在一起。
- **混合侦探（`HybridRetriever`）**：**按证据类型分栏打印成一份结构化简报**——第一栏"相关原文片段"，第二栏"相关实体档案"，第三栏"相关事实清单"，**每一栏都有清晰的标题**（Markdown 二级标题),各证据类型互不混淆。

---

## 一、`GraphCompletionRetriever.get_context_from_objects`——"先判断批量/单条，再决定要不要加一段全局摘要前言"

### 第 1 步：批量查询的提前退出检查 [255-263]

```python
if query_batch:
    if not triplets or all(len(batched_triplets) == 0 for batched_triplets in triplets):
        logger.warning("Empty context was provided to the completion")
        return ["" for _ in query_batch]
    return await asyncio.gather(*[self.resolve_edges_to_text(batched_triplets) for batched_triplets in triplets])
```

**批量模式下,每一条查询各自独立渲染文本,用 `asyncio.gather` 并发跑**——如果**所有**批次的三元组都是空的,直接提前返回一批空字符串,不浪费精力去跑渲染函数。

### 第 2 步：单条查询——渲染正文 + 可选的"全局上下文前言" [265-281]

```python
graph_context = await self.resolve_edges_to_text(triplets) if triplets else ""
if not self.include_global_context_index:
    if not triplets:
        logger.warning(...)
        return ""
    return graph_context

prelude = await self._build_global_context_prelude(query)
if not prelude and not graph_context: return ""
if not prelude: return graph_context
if not graph_context: return prelude
return f"{prelude}\n\n{graph_context}"
```

**这是一个四分支的"谁有就用谁、都有就拼接"逻辑**——`include_global_context_index` 关掉时,直接只用正文（这是默认行为）；开了的话,还要额外跑一次 `_build_global_context_prelude()`，根据"前言有没有内容""正文有没有内容"两个布尔值,**排列组合出四种返回结果**：两者都空→空字符串；只有正文→只返回正文；只有前言→只返回前言；两者都有→用两个换行拼在一起。

### 第 3 步：全局前言怎么来的 [283-292]

```python
async def _build_global_context_prelude(self, query):
    if not query: return ""
    root_text = await load_root_text()
    top_summaries = await search_top_global_context_summaries(query, self.global_context_index_top_k, self._unified_engine.vector)
    return format_global_context_prelude(root_text, top_summaries)
```

这对应我们之前在"图谱怎么建立"那一轮提到过的 `GlobalContextSummary` 节点（`memify()` 可选建的那套"分桶摘要"索引）——`load_root_text()` 取根摘要,`search_top_global_context_summaries()` 另外对这个查询单独做一次向量检索,找出最相关的几个"桶摘要"，两者一起拼成前言。

### 第 4 步：**正文渲染的核心**——`resolve_edges_to_text()` [resolve_edges_to_text.py:61-107]

**先去重提取节点** [33-58]：

```python
for edge in retrieved_edges:
    for node in (edge.node1, edge.node2):
        if node.id in nodes: continue
        text = node.attributes.get("text")
        if text:
            name = _create_title_from_text(text)   # 自动生成标题
            content = text
        else:
            name = node.attributes.get("name", "Unnamed Node")
            content = node.attributes.get("description", name)
        nodes[node.id] = {"node": node, "name": name, "content": content}
```

**关键细节：节点怎么"起名字"取决于它有没有 `text` 属性**——像 `DocumentChunk` 这类携带大段原文的节点,会调用 `_create_title_from_text()` **自动生成一个标题**（而不是直接显示一大段原文当标题）；没有 `text` 属性的节点（比如 `Entity`），直接用它自己的 `name` 字段,没有就显示 `"Unnamed Node"`。

**自动起标题的具体算法** [12-30]：

```python
def _get_top_n_frequent_words(text, stop_words=DEFAULT_STOP_WORDS, top_n=3):
    words = [w.lower().strip(string.punctuation) for w in text.split()]
    words = [w for w in words if w and w not in stop_words]
    return ", ".join([w for w, freq in Counter(words).most_common(top_n)])

def _create_title_from_text(text, first_n_words=7, top_n_words=3):
    first_words = text.split()[:7]
    top_words = _get_top_n_frequent_words(text, top_n=3)
    return f"{' '.join(first_words)}... [{top_words}]"
```

**标题 = "原文开头 7 个词 + 省略号 + 方括号里的全文高频词 top 3（排除停用词）"**——比如一段文字开头是"The quarterly earnings report shows strong..."，高频词是 revenue、growth、margin，生成的标题就是 `"The quarterly earnings report shows strong... [revenue, growth, margin]"`——**这是一个纯统计、零 LLM 成本的"自动摘要式标题"算法**，既保留了开头语境,又带上了全文的关键词信号。

**渲染节点段落** [68-71]：

```python
node_section = "\n".join(f"Node: {info['name']}\n__node_content_start__\n{info['content']}\n__node_content_end__\n" for info in nodes.values())
```

**每个节点用 `__node_content_start__`/`__node_content_end__` 这种显式标记符包起来**——这大概率是为了让 LLM（或者后续的证据溯源逻辑）能清楚界定"这一段原文从哪开始到哪结束"，避免内容和标记混在一起产生歧义。

**渲染边（关系）段落** [80-97]：

```python
for edge in retrieved_edges:
    source_name = nodes[edge.node1.id]["name"]
    target_name = nodes[edge.node2.id]["name"]
    edge_label = edge.attributes.get("relationship_type") or edge.attributes.get("relationship_name") or edge.attributes.get("edge_text")
    line = f"{source_name} --[{edge_label}]--> {target_name}"
    description = edge.attributes.get("edge_text")
    if description and description != edge_label:
        line += f"  ({description})"
    connections.append(line)
```

**`edge_label` 的取值优先级：`relationship_type` > `relationship_name` > `edge_text`**——三个字段按顺序取第一个非空的。**`description` 只在"和已经显示的 label 不是同一个值"时才额外补上括号说明**——这是一个去重设计：如果 `edge_label` 已经是 `edge_text`（因为前两个字段都没有),就不会再重复显示一次相同的内容。

**最终拼成一整段**：

```python
return f"Nodes:\n{node_section}\n\nConnections:\n{connection_section}"
```

**固定两段式结构——先列出所有涉及的节点（及其内容),再列出所有关系**，这是图谱检索给 LLM 的"标准汇报格式"。

---

## 二、`HybridRetriever.get_context_from_objects`——"分栏简报"，三个独立维度各自有标题

### 入口 [192-204]

```python
async def get_context_from_objects(self, query=None, query_batch=None, retrieved_objects=None):
    if query_batch:
        global_contexts = await asyncio.gather(*[self._build_global_context_section(q) for q in query_batch])
        return format_hybrid_context_batch(global_contexts, retrieved_objects)
    global_context = await self._build_global_context_section(query)
    return format_hybrid_context(global_context, retrieved_objects)
```

批量模式下**每条查询的全局上下文段落并发构建**（`asyncio.gather`），和图谱检索器的批量处理思路一致。

### 真正的排版——`format_hybrid_context()` [hybrid/context.py:8-27]

```python
def format_hybrid_context(global_context, retrieved_objects):
    sections = []
    if global_context: sections.append(global_context)
    passages = format_passages(retrieved_objects.get("chunks", []))
    if passages: sections.append(passages)
    entities = format_entities(retrieved_objects.get("entities", []))
    if entities: sections.append(entities)
    facts = format_facts(retrieved_objects.get("facts", []))
    if facts: sections.append(facts)
    return "\n\n".join(sections)
```

**四个潜在栏目,各自独立判断"有没有内容"，有内容的才拼进最终文本,用双换行分隔**——这是一个干净的"按需拼接"模式,不会因为某一维度没查到东西就留下空白段落。

**每一栏各自的渲染格式都不一样**：

- **原文片段栏** [75-80]：`"## Relevant passages\n" + "\n---\n".join(texts)`——每段原文之间用 `---` 分隔线隔开。
- **实体栏** [154-198]：`"## Relevant entities\n" + 多个实体块`，每个实体块是：
    
    ```python
    header = f"### {name} ({entity_type})" if entity_type else f"### {name}"lines = [header, description, *[f"- {edge_text}" for edge in entity["edges"]]]
    ```
    
    **用三级标题 `###` 标出实体名+类型,description 作为正文,每条关联的边各自用一个列表项 `-` 列出**——这是一个清晰的"实体卡片"格式。
- **事实栏** [106-110]：`"## Related facts\n" + "\n".join(f"- {text}" for text in texts)`——纯列表,一条事实一行。

**对比图谱检索器那种"所有东西混在一起的 Nodes/Connections 两段式"，Hybrid 的输出是真正的 Markdown 文档结构（三级标题分层），阅读起来层次更清楚,也更容易让 LLM 区分"这段信息来自原文" vs "这段信息来自实体档案" vs "这条是提炼出的事实"**。

---

## 一处值得单独指出的设计局限——`facts` 这一维度被排除在溯源证据之外

[hybrid/context.py:37-45]

```python
def extract_context_object_ids(retrieved_objects):
    # Facts are EdgeType vector rows, not graph nodes, so they stay excluded.
    ...
    for chunk in retrieved_objects.get("chunks", []): ...
    for entity in retrieved_objects.get("entities", []): ...
    # 注意：没有遍历 retrieved_objects.get("facts", [])
```

注释直接写明了原因："Facts 是 `EdgeType` 向量行,不是图节点,所以它们被排除在外"——**这意味着当答案里引用了"facts"这一栏提供的信息时,`include_references=True` 产生的证据追溯（我们很早之前讨论过的 Edge Evidence 机制）无法覆盖到这部分内容的来源**。这是一个明确的、代码注释自己承认的**功能边界**——不是 bug，是当前实现有意识地把"facts"这类从 `EdgeType_relationship_name` 向量集合直接检索出来的条目,排除在"可精确溯源到具体图节点/边"的范围之外。

需要我继续深挖哪一块？比如 `format_global_context_prelude()` 具体怎么把根摘要和多个桶摘要拼接成一段"全局前言"，或者 `_entity_type()` 那个排除 `"IndexSchema"` 的特殊判断具体是为了防什么场景？