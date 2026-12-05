https://docs.cognee.ai/core-concepts/further-concepts/global-context-index

构建数据集级别的摘要，以显著提升图谱补全（graph completion）检索的效果。

## 什么是 Cognee 中的全局上下文索引？

全局上下文索引是一个可选的摘要层。它能够帮助 Cognee 回答那些不仅依赖最近的图谱事实，还需要依赖整个数据集宏观轮廓的问题。

常规的图谱检索是“局部”的：Cognee 会搜索与查询匹配的图谱边、数据块、摘要和实体。当答案就在几个具体事实的附近时，这种方式效果很好。

而全局上下文索引则增加了一张“更宏观的地图”：它由一系列 `TextSummary`（文本摘要）节点的“语义桶（buckets）”以及整个数据集的“根摘要（root summary）”组成。
*   **语义桶（bucket）**：这是一个生成的摘要，它将少量几个 `TextSummary` 节点（在更高的层级上，则是其他更小的语义桶）合并分组为一个综合摘要。
*   **根摘要（root）**：则是位于该树状结构最顶端的单一摘要，它涵盖了整个数据集的全貌。

---

## 为什么要使用它？

当系统在回答问题时，如果频繁需要依赖整篇文档或整个数据集的上下文，请使用全局上下文索引：
*   **长篇文档**：关键细节往往散落在不同的章节或段落中。
*   **不断演进的对话**：最终的结论或状态需要依赖早期的更新。
*   **项目记忆**：回答需要了解整体计划、潜在风险以及当前的状态。
*   **政策或研究语料库**：局部的细微事实需要在更宏观的框架下进行解读。

当你希望检索过程能够**同时包含**以下两方面内容时，它将发挥出最大的威力：
*   来自图谱的局部证据。
*   来自紧凑的数据集摘要的全局方向感（global orientation）。

---

## 它是如何运作的？

在常规的数据摄取和图谱丰富过程中，Cognee 会创建 `DocumentChunk` 和 `TextSummary` 数据点。全局上下文索引则是在此基础上，添加了位于虚线框内的 `GlobalContextSummary` 层级：

```text
--------------------------------------------------
根 GlobalContextSummary
-> 可选的更高级别 GlobalContextSummary 桶
  -> GlobalContextSummary 桶
--------------------------------------------------
    -> TextSummary
      -> DocumentChunk
```

*   **构建过程是自下而上的（bottom-up）**：从 `TextSummary` 节点开始向上构建。
*   **检索层级是自上而下的（top-down）**：从最顶层的根摘要开始向下检索。
*   **注意**：该索引仅仅是将 `TextSummary` 节点进行分组归类，而不是直接操作原始的 `DocumentChunk` 节点。

---

## 检索功能新增了什么内容？

有两种搜索类型能够读取该索引：`GRAPH_COMPLETION`（图谱补全）和 `HYBRID_COMPLETION`（混合补全）。其他的搜索类型（包括像 `GRAPH_COMPLETION_COT` 和 `GRAPH_COMPLETION_DECOMPOSITION` 这类图谱补全变体搜索）都会直接忽略 `include_global_context_index` 参数。

当该功能被启用时，Cognee 会在常规检索出的上下文之前，前置追加一段“全局上下文前奏（prelude）”：

```text
World summary: ... 
Relevant areas: ...

<在此之后跟随常规的图谱上下文>
```

*   **World summary（世界摘要）**：来源于最顶部的根 `GlobalContextSummary`。
*   **Relevant areas（相关区域）**：来源于与当前查询匹配度最高的非根 `GlobalContextSummary` 语义桶的文本。

这能在模型阅读局部的图谱事实之前，先给它提供一份紧凑的“全景地图”。在 `HYBRID_COMPLETION` 搜索类型中，系统会将这同一段前奏放置在其上下文内容块的最顶部，并以 `## Global context` 作为标题。

---

## 如何构建索引？

该索引是默认关闭的（opt-in）。你需要在记忆内容被创建后，显式地去构建它：

```python
await cognee.improve(
    dataset="product_docs",
    build_global_context_index=True,
)
```

`improve()` 操作会首先运行常规的图谱丰富（enrichment）流程，然后再去构建全局上下文索引。
*   **层级结构**：它在底层使用实体交集（图谱）分桶机制，每个语义桶最多合并 4 个子节点，不断往上叠加层级，直到最顶部的层级能够完全收拢在一个根节点之下。
*   **增量更新**：随后运行的 `improve()` 会以增量的方式更新该索引——只有那些新添加的、尚未分配到任何语义桶的 `TextSummary` 节点会被放入现有的语义桶中；每当底层发生了新的节点分配，系统就会重新生成根摘要。
*   **后台运行限制**：当 `run_in_background=True` 时，`build_global_context_index=True` 将被跳过，因为目前在这一步骤上尚不支持有序的后台管道链式调用。
*   **容错处理**：如果构建本身遭遇失败，`improve()` 会记录一条警告日志并依然返回成功状态——此时该索引只是缺失了而已，系统的搜索会自动回退使用常规的图谱上下文。

---

## 在搜索时使用它

通过在图谱补全检索中设置 `retriever_specific_config` 来启用它：

```python
from cognee import SearchType

results = await cognee.recall(
    query_text="What is the current state of the rollout plan?",
    query_type=SearchType.GRAPH_COMPLETION,
    datasets=["product_docs"],
    retriever_specific_config={
        "include_global_context_index": True,
        "global_context_index_top_k": 3,
    },
)
```

如果你想精准检查到底有哪些内容会作为上下文被发送给大模型，可以使用 `only_context=True`：

```python
context = await cognee.recall(
    query_text="What changed after the second meeting?",
    query_type=SearchType.GRAPH_COMPLETION,
    datasets=["product_docs"],
    only_context=True,
    retriever_specific_config={
        "include_global_context_index": True,
        "global_context_index_top_k": 3,
    },
)
```

---

## 配置参数 (Configuration)

| 选项 | 默认值 | 用在何处 | 作用说明 |
| :--- | :--- | :--- | :--- |
| `build_global_context_index` | `False` | `cognee.improve()` | 在图谱丰富流程结束后，构建语义桶和根摘要。 |
| `include_global_context_index` | `False` | `retriever_specific_config` | 在执行 `GRAPH_COMPLETION` 和 `HYBRID_COMPLETION` 检索时，预先附加全局上下文。 |
| `global_context_index_top_k` | `3` | `retriever_specific_config` | 作为“相关区域（relevant areas）”被包含进来的非根语义桶摘要的数量。 |

---

## 收益与权衡

*   **核心收益**：更好的长距离连贯性。大模型能够在推理检索到的图谱上下文之前，先看到一份紧凑的数据集摘要。这可以显著减少那些“局部检索找到了相关的片段碎片，却丢失了宏观故事全貌”的失败情况。
*   **权衡代价**：这个索引是有损的（lossy）。语义桶摘要只是一种方向性的辅助工具，它绝对不能替代原始的源数据块或图谱事实。**最可靠的答案依然来源于将全局上下文与精确提取到的证据结合起来。**
*   **计算成本**：构建索引是需要增加计算量的。Cognee 在创建或更新每一个语义桶时，无论在哪一层级，都会发起一次结构化的 LLM 调用；再加上为根摘要发起的一次调用；而且，它还会把每一个 `GlobalContextSummary` 都嵌入到其专属的向量集合中。
    *   **第一次构建成本高昂**，但由于之后的运行只会处理新添加的 `TextSummary` 节点，因此增量更新的成本要低得多。
    *   **在搜索时，开销非常小且固定**：只需要对根摘要进行一次查找，对排名靠前的 `global_context_index_top_k` 个语义桶进行一次向量检索，外加在提示词前奏中新增的一小部分 Token 开销。

---

## 何时不建议使用它

在以下情况中，你可能并不需要全局上下文索引：
*   你的数据集非常小，以至于常规的检索就已经能够提供足够完整的上下文了。
*   你的查询几乎全都是简单的事实查阅。
*   你需要尽可能最快的图谱丰富流程。
*   你希望检索到的上下文仅仅包含直接的局部图谱证据。

**建议**：对于小规模的数据集，一开始请不要开启它。当你发现你的问题开始需要宏观方向感，或者需要跨越多段记忆的连贯性时，再将其添加进来。

*(注：在官方文档中还提供了“构建全局上下文索引”和“阅读全局上下文索引”两个实战指南，分别可以演示索引的增量更新，以及该参数在 `GRAPH_COMPLETION` 检索中所添加的具体内容。)*



----
# Cognee 底层架构设计的核心
from AI

你的这两个问题切中了 Cognee 底层架构设计的核心。

答案是：**这些节点（文本摘要、语义桶、根摘要）确实都是严格针对单一 Dataset（数据集）的；而在存储上，它们并不是只存在于单一的数据库中，而是分布在“图数据库 + 向量数据库”的混合存储架构里。**

为了让你清晰地理解，我们分两部分来拆解：

### 一、 这些内容是针对单一 Dataset 的吗？

**是的，绝对隔离、严格绑定。**

在 Cognee 中，无论是底层的原始数据（`DocumentChunk`），还是由它们生成的局部摘要（`TextSummary`），乃至最高层的全局语义桶和根摘要（`GlobalContextSummary`），**全部都是在 Dataset（数据集）的边界内构建的**。

* 当你调用 `await cognee.improve(dataset="finance_docs", build_global_context_index=True)` 时，系统只会去拿 `finance_docs` 这个数据集里的实体和摘要去玩“找交集”的游戏。
* 它最终生成的这棵“金字塔摘要树（Root -> Buckets -> TextSummaries）”，它的根节点就是**代表且仅代表** `finance_docs` 这个数据集的全貌。
* 因此，你的知识图谱里会有“财务”的 Root，也会有“研发”的 Root，它们互不相干。

---

### 二、 这些信息存放在哪里？（混合存储架构）

Cognee 并不是只有一个单体数据库，它使用的是**多模态/混合存储（Hybrid Storage）**架构。这些摘要和实体信息，实际上被协同保存在了**图数据库**和**向量数据库**中：

#### 1. 图数据库（Knowledge Graph Store）—— 负责“骨架与关系”
* **存什么**：图数据库（例如 Kùzu、Neo4j 或内存中的 NetworkX）用来存储**拓扑结构**。
* **具体表现**：
  * `TextSummary`（局部摘要）、`GlobalContextSummary`（语义桶/根摘要）在这里都会被创建为**真实的图谱节点（Nodes）**。
  * 它们之间的层级关系（比如哪个小摘要属于哪个中桶、哪个中桶指向根节点），以及它们和实体（Entities）之间的关联，都会变成图谱里的**边（Edges）**。
* **为什么存这**：正是因为它们在图谱里有边相连，Cognee 才能通过图算法去计算“实体交集”，从而决定把谁和谁放进同一个桶里。

#### 2. 向量数据库（Vector Data Store）—— 负责“血肉与语义”
* **存什么**：向量数据库（例如 LanceDB、Qdrant、Milvus 等）用来存储这些摘要文本的**向量嵌入（Embeddings）**。
* **具体表现**：
  在之前的官方文档中有提到一句关键的话：*“它还会把每一个 `GlobalContextSummary` 都嵌入到其专属的向量集合中。”*
* **为什么存这**：当你在搜索时（设置了 `global_context_index_top_k=3`），系统要在成百上千个“语义桶”里，瞬间找出与你的提问最相关的 3 个桶。图数据库不擅长做这种自然语言的模糊语义匹配，而向量数据库可以做到毫秒级检索。

### 总结画面
你可以把 Cognee 想象成一个精密的现代化图书馆：
* **数据集（Dataset）**：就是图书馆里的一个个独立阅览室。
* **图数据库（Graph Store）**：就像是阅览室里的“卡片索引柜”，记录着哪本书、哪篇摘要、哪个语义桶、哪个作者（实体）之间有着互相交叉的网络关系。
* **向量数据库（Vector Store）**：就像是具备超级语义理解能力的“图书管理员大模型”，当你用白话提问时，它能瞬间通过向量匹配，把你带到那 3 个最相关的“语义桶”面前。

这就是 Cognee 能同时做到“逻辑严密（靠图）”与“语义灵活（靠向量）”的根本原因。


# 跨dataset 查找
From AI


在 Cognee 中，`datasets` 参数在设计上就是一个列表（`List`）。这意味着你可以非常简单地在一次检索调用中，同时传入多个数据集的名称进行“联邦搜索”。

### 代码示例

```python
from cognee import SearchType

# 同时在“财务数据集”和“技术数据集”中查找内容
results = await cognee.recall(
    query_text="去年的总营收是多少？这个营收是由哪个核心技术架构支撑的？",
    query_type=SearchType.GRAPH_COMPLETION,
    datasets=["finance_dataset", "tech_dataset"],  # <--- 在这里传入多个数据集
    session_id="cross_domain_query_001" # 强烈建议加上独立的 session_id
)
```

当你这样做时，Cognee 会分别潜入这两个数据集中捞取相关事实（无论是查向量块还是查图谱节点），然后把它们合并成一个统一的上下文，打包发送给大模型（LLM），从而回答你的复合问题。

---

### ⚠️ 跨数据集检索的 3 个核心注意事项

虽然“同时查”很容易，但在 Cognee 的底层架构中，你必须理解以下几个关键的运作逻辑：

#### 1. 图谱的“硬边界”依然存在（实体不互通）
即便你同时搜索了这两个数据集，**这两个数据集底层的知识图谱依然是物理隔离的**。
* 假设 `finance_dataset` 里有个节点叫 `[项目X]`，`tech_dataset` 里也有个节点叫 `[项目X]`。
* 在 Cognee 中，它们是两个**完全孤立的节点**，系统**不会**在它们之间自动生成跨数据集的“连边（Edges）”。
* 之前提到的“实体整合（Entity consolidation）”和“交叉连接（Cross-connect）”等图谱丰富管道，都**只能在单一数据集内部运行**，无法跨数据集起作用。

#### 2. 会话缓存（Session）的降级风险
还记得我们前面讨论的 `default_session_<dataset_id>` 隔离机制吗？
如果你在 `recall()` 时同时传入了多个数据集，且**没有指定** `session_id`，Cognee 就不知道该用哪个数据集的 ID 来生成默认会话名了。此时，它通常会无奈退回到那个存在污染风险的全局 `default_session` 中。
**最佳实践**：当你执行跨数据集搜索时，**一定要显式指定一个专属的 `session_id`**，确保这次特殊的会话缓存被安全隔离。

#### 3. 根摘要（Global Context）会如何表现？
如果你开启了全局上下文索引（`include_global_context_index=True`），Cognee 会分别去 `finance_dataset` 和 `tech_dataset` 提取它们各自的“根摘要（Root Summary）”，并将两者的世界观拼凑在提示词的前奏（prelude）中发给大模型。

---

### 💡 架构建议：选 Dataset 还是选 NodeSet？

如果你发现自己频繁需要同时查询多个领域的知识，你需要重新审视一下数据建模方案：

* **方案 A：使用单一 Dataset + 多个 NodeSets（推荐用于强关联业务）**
  如果你希望“财务”和“技术”的数据能够产生交集（比如想让 AI 推理出某个技术故障是如何导致财务损失的），你应该把它们放进**同一个 Dataset** 中，然后用软标签（NodeSets = `["finance"]` 和 `["tech"]`）来区分它们。这样图谱中的实体就可以互相连接。
* **方案 B：使用多个 Datasets（推荐用于完全独立的知识库）**
  如果你只是想打造一个超级搜索框，去不同部门的独立资料库里查规章制度（比如既查“人事规定”，又查“报销政策”），并不需要它们在底层图谱上产生连线，那么保持**多 Dataset 隔离 + 跨库联合 `recall()`** 就是最完美、最安全的做法。
