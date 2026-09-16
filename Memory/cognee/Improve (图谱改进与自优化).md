https://docs.cognee.ai/core-concepts/main-operations/improve

> 丰富现有的 Cognee 知识图谱，并将会话记忆桥接到其中。

---

## 什么是 Improve 操作？

`.improve` 操作用于在数据已经被摄取（ingested）之后，对现有的 Cognee 图谱进行丰富、优化和自适应升级。

*   **图谱丰富（Graph enrichment）**：默认情况下，`improve()` 会在现有数据集上运行 Cognee 的内置丰富遍历，添加派生出的检索结构，从而让后续的召回（recall）工作表现得更好。
*   **会话桥接（Session bridging）**：通过传入 `session_ids`，它可以将有用的会话记忆移动并固化到永久图谱中。
*   **会话蒸馏（Session distillation）**：通过传入 `session_ids`，它能将受控的会话指导意见转化为带有实体锚点的精选课程文档，并打上 `session_learnings` 标签。
*   **基于反馈（Feedback-aware）**：它可以根据在检索过程中使用过这些元素的会话答案所附带的反馈，来调高或调低图谱元素的重要性。
*   **全局上下文索引（Global context indexing）**：当设置 `build_global_context_index=True` 时，它会构建数据集级别的语义桶和根摘要，这些摘要后续可以在图谱补全检索时被前置追加。
*   **真理子空间构建（Truth-subspace build）**：当设置 `build_truth_subspace=True` 时，它可以从蒸馏出的 `session_learnings` 中构建真理子空间锚点。
*   **同步回会话（Sync back to sessions）**：在丰富完成后，它会将新的图谱关系写回会话缓存中，以便在未来的会话中实现更快的召回。

---

## Improve 适合在什么时候使用？

*   在执行完 [Remember](/core-concepts/main-operations/remember) 之后，当你想要进一步丰富现有图谱时。
*   在聊天或智能体（agent）会话结束时，用来将短期会话记忆桥接到永久记忆中。
*   当你想要执行自定义的提取（extraction）或丰富（enrichment）任务时。
*   当图谱已经存在，而你希望进行**增量丰富**，而不是把所有东西重新摄取一遍时。

---

## 背后发生了什么？（Under the Hood）

### 无 Session ID 时的流程：
1.  **运行图谱丰富（Run graph enrichment）**
    *   `improve()` 会对目标数据集运行丰富流程。
    *   默认情况下，当启用三元组向量嵌入时，这会提取并索引三元组数据点。
    *   默认的丰富流程直接从图数据库中**流式传输三元组**，而不是将整个图谱投影到内存中。这避免了全图扫描以及每次运行（包括会话结束时的自动 improve）时产生 $O(\text{graph size})$ 的内存开销。
		如果图谱非常巨大（比如有几百万个节点），以前的做法是把整个图谱一次性全部加载到内存（RAM）里去处理。这会导致图谱越大、内存吃得越多（学术上叫 O(graph size) 线性增长），很容易把服务器的内存撑爆。
	 - 解析：**Cognee 的新做法（流式传输）**：现在的默认流程改变了策略。它像流水线一样，**从图数据库里一条一条地“流式”读出三元组**，处理完一条扔一条，从不把整张图一次性全塞进内存。这让 improve()（包括聊天结束时自动触发的优化）变得极其轻量，再也不怕图谱变庞大了。

	    不过，如果你在未提供显式 `data` 的情况下提供了自定义的提取或丰富任务，图谱依然会被投影（因为这些任务可能会消费投影片段），但无论哪种方式，丰富的结果都是一样的。
	    解析：如果你是个高级用户，给 improve() 传入了**自定义的提取/丰富任务**，并且又没告诉它具体操作哪块数据。在这种情况下，因为自定义任务可能需要读取整张图的上下文结构来进行复杂的图计算，系统就会破例把图谱投影到内存里。
    
- 不过，不管是用省内存的“流式传输”，还是用全图投影，**最终优化出来的图谱结果是完全一样的**。
    * 解析：  对于编码规则检索，需要传入显式的编码规则提取和丰富任务。如果你想在 improve() 的时候顺便处理“编码规则（Coding rules）”这种特殊工作流，默认的流水线是不会自动帮你干的。你必须在代码里显式把对应的提取和丰富任务作为参数传进去，它才会执行。

[[#^8a84e3|区分data和dataset]]

2.  **可选：构建全局上下文索引**
    *   当 `build_global_context_index=True` 时，Cognee 会在现有的 `TextSummary` 节点之上构建语义摘要桶。
    *   它还会为数据集创建一个根摘要——这是一个紧凑、数据集级别的“世界摘要”。
    *   第一次构建成本最高；后续的运行只会把新添加的摘要放入其中。
    *   此索引后续可以借助 `include_global_context_index=True` 被包含在 `GRAPH_COMPLETION` 和 `HYBRID_COMPLETION` 搜索中。

### 有 Session ID 时的流程：
当传入了 `session_ids` 时，Cognee 会执行以下阶段：
1.  **应用反馈权重（Apply feedback weights）**：会话反馈会更新检索过程中使用过的图谱节点和边的 `feedback_weight`。高评分的答案会使其来源图谱元素在后续更具影响力，低评分则会降低其影响力。
2.  **持久化会话 Q&A（Persist session Q&A）**：会话中的问答内容被 cognify 并固化到永久图谱中，带有 `user_sessions_from_cache` 节点集标签。
3.  **持久化智能体追踪（Persist agent traces）**：来自智能体/工具活动的结构化追踪步骤被 cognify 到图谱中，使工具运行结果也能成为长期记忆。
4.  **提取会话上下文（Extract session context）**：在蒸馏之前，将积压的追踪窗口总结为会话上下文课程。
5.  **蒸馏会话（Distill sessions）**：加载会话 Q&A 以及活动的会话上下文指导。只有未被评价为有害且置信度通过蒸馏门槛的指导才会被采用。策展人提出持久课程，写入器/拒绝器会对其与现有课程和图谱实体进行核对，被接受的课程会被添加并 cognify 到目标数据集。蒸馏出的文档被打上 `session_learnings` 及会话专属节点集标签。
6.  **更新用户 preferences（Update user preferences）**：将这些会话中受好评的轮次和陈述的偏好折叠进调用用户的逐数据集偏好子图中（加权的 `prefers` 边加上偏好节点的文本）。仅在 `PERSONALIZATION_ENABLED` 开启时运行。
7.  **可选：构建真理子空间（Optionally build the truth subspace）**：当 `build_truth_subspace=True` 时，从蒸馏出的 `session_learnings` 中构建真理子空间锚点。
8.  **运行丰富（Run enrichment）**：数据集经历常规的丰富流程。
9.  **可选：构建全局上下文索引**：在丰富之后构建相同的检索就绪摘要层。
10. **将图谱同步回会话（Sync graph back to sessions）**：新丰富出来的图谱关系作为人类可读的上下文被复制回会话缓存中。

---

## 常用代码示例

### 1. 基础图谱丰富
```python
await cognee.improve(dataset="product_docs")
```

### 2. 构建全局上下文索引
```python
await cognee.improve(
    dataset="project_memory",
    build_global_context_index=True,
)
```

### 3. 将会话记忆桥接到图谱中
```python
await cognee.improve(
    dataset="rules_demo",
    session_ids=["chat_1", "chat_2"],
)
```

### 4. 单独蒸馏某个已完成的会话
如果你只想为一个已完成的会话单独运行蒸馏阶段：
```python
result = await cognee.session.distill_session(
    "support_chat_7",
    dataset="product_docs",
)

print(result.status)
print(result.documents)
```
*(注：`result.status` 的返回值可能为 `completed`、`no_gated_entries`、`no_proposed_lessons` 或 `no_accepted_lessons`)*

---

## 参数配置表

### 基本参数

| 选项                           | 作用说明                                                                     |
| :--------------------------- | :----------------------------------------------------------------------- |
| `dataset`                    | 要优化的数据集名称或 UUID。默认为 `main_dataset`。需要**写入**权限；共享数据集必须以 UUID 形式传入。        |
| `session_ids`                | 将这些会话桥接到永久图谱中，并将图谱上下文同步回会话。                                              |
| `run_in_background`          | 异步运行优化管道。                                                                |
| `build_global_context_index` | 在丰富之后构建语义桶摘要和根数据集摘要。在后台模式下会跳过。                                           |
| `build_truth_subspace`       | 从蒸馏出的 `session_learnings` 中构建真理子空间锚点。仅在提供 `session_ids` 时运行。             |
| `node_name`                  | 将投影的图谱片段限制在特定的命名实体或 node sets。仅在投影图谱时生效（自定义提取/enrichment 任务且无显式 `data`）。 |
| `feedback_alpha`             | 控制会话反馈改变图谱权重的强烈程度。                                                       |

### 高级参数

| 选项 | 作用说明 |
| :--- | :--- |
| `extraction_tasks` / `enrichment_tasks` | 覆盖默认的丰富任务集。 |
| `data` | 在支持的高级改进管道中提供显式数据。 |
| `node_type` | 更改丰富遍历所针对的节点类型。 |
| `user` | 在特定的用户上下文下运行 improve，影响数据集访问和会话所有权。 |
| `vector_db_config` / `graph_db_config` | 覆盖向量或图存储的数据库后端配置。 |



# 区分`data` 和 `dataset` 



`data` 和 `dataset` 是两个完全不同的参数。**

为了让你彻底分清，我们可以对比它们的定义和作用：

### 1. `dataset`（数据集名称或 UUID）
* **含义**：代表你要对**哪个知识仓库（文件柜）**进行优化。
* **类比**：就像你要整理哪个书架（例如：“财务部书架” 或 “研发部书架”）。
* **在代码中**：
  ```python
  await cognee.improve(dataset="my_project")
  ```
  这里传入的是字符串（或 UUID），用来告诉 Cognee 去找名字叫 `my_project` 的那个数据集。

### 2. `data`（具体的数据内容/对象）
* **含义**：代表你**显式提供给某项具体任务去处理的原始数据内容**（例如一段文本、一个文件对象或特定的数据结构）。
* **类比**：就像你不是去整理整个书架，而是直接塞给算法一本书（“请帮我单独分析《2025年财报》这本书”）。
* **在代码中**：
  通常只有在使用高级的自定义提取任务、需要喂给它特定的实时数据时才会用到：
  ```python
  await cognee.improve(
      dataset="my_project",
      data="这里是一段临时的补充说明文字...", # <--- 这才是 data
      extraction_tasks=[...]
  )
  ```

---

### 总结两者的区别

| 参数名称 | 它是什么？ | 作用 |
| :--- | :--- | :--- |
| **`dataset`** | 数据集的名字/ID | **定位范围**：告诉系统去哪个数据集里找图谱进行优化。 |
| **`data`** | 具体的原始数据内容 | **提供原材料**：直接塞给自定义任务去额外处理的数据。 |

在绝大多数日常使用中，你只需要指定 `dataset="my_project"` 就足够了，`data` 参数一般保持默认的 `None` 即可。