
在 Cognee 中使用节点集（NodeSets）为 AI 记忆进行标签化与分组。

---

## 什么是节点集（NodeSets）？

节点集（NodeSet）允许你在**数据集级别**对 AI 记忆的一部分进行分组。

你在向 Cognee 添加数据时，可以通过一个简单的标签列表来创建它们：
```python
await cognee.remember(..., node_set=["projectA", "finance"])
```

这些标签会随着你的数据一同进入知识图谱中，在那里它们会变成**一等公民节点（First-class nodes）**，并通过 `belongs_type`（或 `belongs_to_set`）边连接起来。随后，你可以在检索时将范围过滤到仅包含这些子集。

---

## 节点集在 Cognee 中的流转过程

### 1. 记忆写入（Remember）阶段
* NodeSets 作为简单的标签附加到数据集或文档上。
* 这个过程发生在首次摄取（Ingest）数据时。
* 底层的图构建步骤会将它们携带并传递给 Documents（文档）、Chunks（数据块）以及从这些块中提取出的实体（Entities）。
* 它们在图谱中被具体化为真正的 `NodeSet` 节点，并通过 `belongs_to_set` 边进行连接。

### 2. 记忆召回（Recall）阶段
* NodeSets 有助于定义有意义的检索子集。
* 通过结合使用 `node_name` 和 `node_name_filter_operator` 参数的 `recall()`（或 `search()`），将检索范围限定到特定的节点集子集。

### 3. 图谱改进（Improve）阶段
* 默认的改进路径会运行类似于 `memify` 的丰富（enrichment）流程。
* 相关的丰富流程可以创建诸如 `coding_agent_rules` 或 `user_sessions_from_cache` 之类的节点集。

---

## 为什么节点集如此重要？

* **轻量级组织**：提供了一种轻量级的方式来组织和标记你的数据。
* **图谱过滤与增强**：支持基于图谱的过滤、遍历和报告。
* **灵活划分子集**：非常适合为你的知识图谱创建基于“项目（Project）”、“领域（Domain）”或“用户（User）”定义的子集。

---

## 实战演练示例

以下是如何在检索时使用节点集进行精确过滤的代码示例：

```python
from cognee.modules.engine.models.node_set import NodeSet

# 过滤到特定的节点集（即在 add() 期间标记了 node_set=["projectA"] 的数据）
results = await cognee.search(
    query_text="What are the key decisions?",
    node_type=NodeSet,
    node_name=["projectA"],
)

# 使用 AND 操作符 — 仅返回同时属于多个节点集的结果
results = await cognee.search(
    query_text="Cross-cutting concerns",
    node_type=NodeSet,
    node_name=["projectA", "finance"],
    node_name_filter_operator="AND",
)
```

### 核心区别：标签 vs 边界
* **NodeSets（节点集）**：是附加在数据上的**软标签（Soft tags）**，允许重叠。在读取时可以通过 `node_name` 将检索范围缩放到某个标签。
* **Datasets（数据集）**：是带有自身权限和存储机制的**硬边界（Hard boundaries）**，能够彻底防止不同业务或域之间的数据交叉污染。