# 深度集成：LangGraph × cognee 为智能体赋予持久化可查询记忆

**作者：** Hande Kafkas（增长工程师）
https://www.cognee.ai/langgraph-cognee-integration-build-langgraph-agents-with-persistent-cognee-memory
### 核心摘要 (TL;DR)

LangGraph 与 cognee 的集成，为 AI 智能体（Agents）配备了能够跨会话持久存在的语义记忆。智能体可以将数据存储在 cognee 基于图谱的系统中，并通过自然语言进行检索。这不仅带来了更准确的结果和无缝的连贯性，还完全免去了手动管理状态的烦恼。

LangGraph 智能体在单会话工作流中表现卓越，具备强大的状态管理能力。然而，如果要在不同独立运行的会话之间保存上下文，通常需要额外的基础设施——例如使用带有 `thread_ids` 的检查点（checkpointers）来实现短期连贯性，或者使用 LangChain Store 来实现长期记忆。

LangGraph-cognee 的集成完美地补充了这一点，它织入了一个自然契合 LangGraph 现有工具生态的语义记忆层。相比于 Store 提供的简单键值对（key-value）持久化，cognee 通过向量嵌入（embeddings）和图谱（graphs）提供了更丰富、可查询的数据层。

**开发者开箱即用即可获得以下优势：**

*   **可靠的控制：** LangGraph 确定性的边缘和条件路由，与 cognee 的工具完美结合。
*   **简化的智能体：** 使用 `create_react_agent` 即可构建基于工具驱动的流程，无需自定义编排。
*   **模块化记忆：** 使用 cognee 逐步构建记忆，支持添加、搜索、修剪和可视化操作。
*   **作用域限定的会话：** 支持多租户或单用户隔离，无需自定义智能体包装器即可保持数据纯净。

---

### 核心机制：cognee-LangGraph 工作流

此次集成基于 cognee 的核心功能，提供了会话化的记忆工具。智能体会将带有向量嵌入的数据存储在 cognee 的知识图谱中，随后进行语义化查询——在利用 LangGraph 工具调用能力的同时，新增了持久化记忆功能。

以下是基本的工作流程：

1.  **存储 (Storage)：** 使用 `add_tool` 将数据摄入 cognee 的图谱中。
2.  **处理 (Processing)：** cognee 会自动通过实体、关系和向量嵌入来结构化数据。
3.  **隔离 (Isolation)：** 每个用户会话维护着分组的节点集合（可以将其想象为关系型数据库中的 schema），从而实现有序且防泄漏的记忆。
4.  **检索 (Retrieval)：** 智能体使用 `search_tool` 通过自然语言查询存储的信息。
5.  **上下文连续性 (Context continuity)：** 知识在不同智能体实例和对话会话之间持久保留。
6.  **增量丰富 (Incremental enrichment)：** cognee 能够将先前存储的信息（例如业务数据）与新会话中摄入的信息连接起来。

---

### 真实世界演示：跨会话上下文唤起

假设我们有两个相隔数天的会话：在第一个会话中，智能体从与人类的对话中记录了合同细节；在第二个会话中，一个**不同**的智能体实例询问“医疗保健合同”，它立刻就能调出 cognee 记忆中存储的所有相关信息（甚至包括图谱中原本就已经存在的医疗保健行业合同）。

这一过程是通过以下机制实现的：

*   **事实唤起 (Fact Recall)：** cognee 独立于线程的语义记忆。
*   **决策工具循环 (Decision Tool Loop)：** LangGraph 用于决定何时添加、搜索或响应的 ReAct 模式。

该集成遵循 LangGraph 的标准工具模式，代码验证例如下：

```python
from langgraph.prebuilt import create_react_agent
from langgraph_cognee import get_sessionized_cognee_tools
from langchain_core.messages import HumanMessage

# 为特定用户会话获取记忆工具
add_tool, search_tool = get_sessionized_cognee_tools()

# 创建具备记忆能力的智能体
agent = create_react_agent(
    "openai:gpt-4o-mini",
    tools=[add_tool, search_tool],
)

# 智能体现在可以存储和检索信息了
response = agent.invoke({
    "messages": [
        HumanMessage(content="We have signed a contract with the following company:: Acme Corp, healthcare industry, $1.2M value"),
        HumanMessage(content="What healthcare contracts do we have?")
    ],
})
```

> 🔍 本示例代码展示了 LangGraph 的记忆特性，并演示了如何构建一个简单的智能体，以及如何将 cognee 添加为持久化的语义记忆层。

---

### 会话化的价值：纯净的隔离与全局访问

LangGraph 通过 `thread_id` 隔离短期状态，通过命名空间（namespaces，例如 `org_id`, `user_id`）隔离持久化记忆。cognee 在此基础上叠加了外部语义记忆，在尊重原有边界的同时简化了运维工作。

使用 `user_id` 来划定 cognee 的存储范围，可以实现：

*   **会话数据 vs. 全局数据：** 单次运行的数据（由 `thread_id` 限定范围）会与在用户命名空间下“会话外”摄入的更广泛输入（文档/数据集）保持分离。
*   **会话外添加：** 您可以随时摄入数据，并依然能将其与会话数据一起检索和可视化，从而清晰地形成“会话级聚类”与“全局输入”的对比。

您还可以启用 cognee 的用户管理功能。如果不同的用户需要独立的数据库，这样个性化数据就不会在用户或线程之间泄露（基于用户/组织的的多租户隔离）。

---

### 跨会话持久化

此次集成最大的优势在于：**能够在独立的智能体实例之间维持上下文**。下面是一个简化的代码示例，展示了创建不同的智能体实例时：

1.  没有来自前一个智能体的对话历史
2.  没有结转任何内部状态
3.  但能够访问存储在 Cognee 知识图谱中的所有信息

```python
# 会话 1：存储信息
agent_session_1 = create_react_agent(
    "openai:gpt-4o-mini",
    tools=get_sessionized_cognee_tools(),
)

agent_session_1.invoke({
    "messages": [HumanMessage(content="Remember: I'm working on the authentication module")]
})

# 会话 2：不同的智能体实例，共享相同的记忆
agent_session_2 = create_react_agent(
    "openai:gpt-4o-mini", 
    tools=get_sessionized_cognee_tools(),  # 相同的用户会话
)

response = agent_session_2.invoke({
    "messages": [HumanMessage(content="What was I working on previously?")]
})
# 智能体会从存储的记忆中检索出："authentication module"
```

在下文中，您可以通过运行相关代码环境探索作为输出的图谱示例（悬停节点即可查看节点和边缘属性）。

---

### 用户会话隔离

该集成还提供了会话隔离功能，以实现更好的记忆管理：

```python
from langgraph_cognee import get_sessionized_cognee_tools

add_tool, search_tool = get_sessionized_cognee_tools()

super_fresh_agent = create_react_agent(
    "openai:gpt-4o-mini",
    tools=[
        add_tool,
        search_tool,
    ],
)

super_fresh_agent.step_timeout = None

response = super_fresh_agent.invoke(
    {
        "messages": [
            HumanMessage(
                content="""
                We have signed a contract with the following company: "Guardian Insurance Ltd". Company is in the insurance industry. Start date is Feb 2023 and end date is Feb 2026. Contract value is £1.8M.
            """
            ),
            HumanMessage(
                content="""
                We have signed a contract with the following company: "Pioneer Assurance Group". Company is in the insurance industry. Start date is Oct 2024 and end date is Oct 2029. Contract value is £4.2M.
            """
            ),
            HumanMessage(
                content="""
                We have signed a contract with the following company: "Finovate Systems". Company is in the fintech industry. Start date is May 2024 and end date is May 2027. Contract value is £2.3M.
            """
            ),
        ],
    }
)

-----

# 让我们再添加一个输入，但这一次不作为会话的一部分——看看它会如何呈现！

await cognee.add(
    'We have signed a contract with the following company: "Pied Piper Technologies". Company is in the fintech industry. Start date is Jan 2025 and end date is Jan 2028. Contract value is £3.1M.'
)
await cognee.cognify()
```

*(上文描述了在 Langgraph 图谱可视化中 Cognee 记忆的表现)*
在执行环境的输出中，您可以清晰地观察到基于会话的数据聚类现象：

*   **会话集群 (Session Cluster)：** 所有在特定会话中处理的数据，都会围绕该会话标识符聚集在一起。
*   **全局数据 (Global Data)：** 在会话外部添加的信息会形成一个独立的集群。
*   **清晰的分离 (Clean Separation)：** 这两组数据在保持独立的同时，依然是同一个知识图谱的一部分。

这完美展示了 cognee 是如何在保持会话隔离的同时，兼顾全局知识可访问性的。

---

### 技术实现细节

此次集成处理了几个关键的技术考量。由于 LangGraph 可以并发地发起工具调用，我们需要确保 cognee 能够无缝接入。

将新数据纳入 cognee 是一个两步过程：

1.  `.add()` - 导入数据，但暂时还不重建知识图谱
2.  `.cognify()` - 实际执行知识图谱的重建

我们可以连续依次运行 `.add()` 和 `.cognify()`，也可以在多个 `.add()` 运行完成后，再统一运行一次 `.cognify()`。具体的交互方式因用户的 LangGraph 设置而异。

下面，我们将通过利用异步队列 (async queues)，并在重建数据（cognifying）前等待一段时间（此处为 2 秒）以接收队列新输入，来同时覆盖这两种场景。

#### 异步操作
```python
# 具有妥善并发处理机制的后台处理
async def _enqueue_add(*args, **kwargs):
    global _add_lock
    if _add_lock.locked():
        await _add_queue.put((args, kwargs))
        return
    async with _add_lock:
        await _add_queue.put((args, kwargs))
        while True:
            try:
                next_args, next_kwargs = await asyncio.wait_for(
                    _add_queue.get(), timeout=2
                )
                _add_queue.task_done()
            except asyncio.TimeoutError:
                break
            await cognee.add(*next_args, **next_kwargs)
        await cognee.cognify()
```

#### 线程安全
*   专属锁（Dedicated locks）可防止初始化期间的条件竞争。
*   队列管理确保了高效的批处理。

#### 工具集成
这些记忆工具严格遵循了 LangChain 的工具规范：

```python
@tool
def add_tool(data: str, node_set: Optional[List[str]] = None):
    """Store information in the knowledge base for later retrieval."""
    # 内部实现安全地处理了异步操作
    
@tool  
def search_tool(query_text: str, node_set: Optional[List[str]] = None):
    """Search previously stored information from the knowledge base."""
    # 使用 cognee 的高级检索系统返回相关的结果
```

---

### 了解 Session ID 的生成机制

让我们通过 `get_sessionized_cognee_tools()` 的源码，来看看底层是如何进行会话管理的：

```python
def get_sessionized_cognee_tools(session_id: Optional[str] = None) -> list:
    """
    Returns a list of cognee tools sessionized for a specific user.
    
    Args:
        session_id (str): The session ID to bind to all tools
        
    Returns:
        list: List of sessionized cognee tools
    """
    if session_id is None:
        import uuid
        uid = str(uuid.uuid4())
        session_id = f"cognee-test-user-{uid}"

    session_decorator = sessionised_tool(session_id)
    ...
```

顾名思义，会话化（Sessionization）需要一个独一无二的 `session_id` 来识别不同的会话。为了保持使用 LangGraph 工具的良好用户体验，我们像对待任何其他集成工具一样直接返回这些工具；但在那之前，我们会先创建 `session_id`，并使用闭包（closures）让工具能够感知到这一状态。

---

### 用例与模式 (Use Cases and Patterns)

此次集成解锁了多种极具实用性的设计模式：

**1. 知识积累** —— 智能体可以在多次交互中逐步建立起某一领域的知识：
```python
# 逐步构建对某一领域的理解
for document in knowledge_base:
    agent.invoke({"messages": [HumanMessage(content=f"Learn: {document}")]})
```

**2. 上下文感知辅助** —— 在不同的工作会话间维持用户上下文：
```python
# 星期一：设定上下文
agent.invoke({"messages": [HumanMessage(content="I'm debugging the payment flow")]})

# 星期三：智能体会记住之前的上下文
agent.invoke({"messages": [HumanMessage(content="What was I debugging?")]})
```

---

### 展望未来：扩展智能体能力

当前的初始设置仅仅触及了 cognee 潜力的冰山一角。数据的二次丰富（enrichment）、时间感知（temporal awareness）以及自研进循环（self-improving loops），未来将能够进一步拓展 LangGraph 智能体的功能和表现上限。

### 立即体验：设置集成

该集成旨在提供一种简单直接的方式，在为 LangGraph 智能体添加 cognee 语义记忆的同时，保持与现有 LangGraph 模式和最佳实践的完全兼容。

要开始在您的 LangGraph 智能体中使用持久化记忆，只需 4 步：

1.  前往集成代码仓库或安装相应的集成包。
2.  为您的应用程序配置会话管理。
3.  将 cognee 记忆工具添加到您智能体的工具列表中。
4.  在您的具体用例中测试跨会话持久化效果。

---
`langgraph_cognee` 是 **cognee 官方提供的集成模块**，而不是 LangGraph 核心团队（LangChain）开发的代码库。

具体来说：

1. **归属与维护者**：它是 Cognee 官方开源项目库（位于 GitHub 的 `topoteretes/cognee-integrations` 仓库下）的一部分。Cognee 团队专门为市面上主流的 Agent 框架开发了一系列集成包，除了针对 LangGraph 的集成，他们还提供了针对 CrewAI (`cognee-integration-crewai`)、Google ADK、Claude Agent SDK 等框架的专门集成模块。
2. **它的核心作用**：LangGraph 本身有一套关于“工具（Tools）”的严格标准定义。`langgraph_cognee` 这个模块扮演的是一个**“适配器（Adapter）”**的角色。它的底层调用的是 Cognee 的图谱存储和检索 API（如 `cognee.add()` 和 `cognee.cognify()`），然后将其包装成了 LangGraph 原生支持的工具格式（也就是代码里的 `add_tool` 和 `search_tool`）。
3. **命名规范**：在 Python 生态中，通常你可以通过 `pip install cognee-integration-langgraph` 来安装它，然后在代码中通过 `from langgraph_cognee import ...` 来调用。

**总结来说**：LangGraph 是一个通用的智能体编排“操作系统”，而 Cognee 是一个第三方的“记忆外设”。`langgraph_cognee` 则是 Cognee 官方专门为你写好的“驱动程序”，方便你把他们的记忆硬盘直接插到 LangGraph 这个系统上使用。


----
根据对这段代码和 LangGraph 智能体运行机制的理解：**这段代码本身不会直接隐式地调用 `cognee.add`，但它会让 AI 智能体“有机会”决定去调用 `add_tool`（而 `add_tool` 内部会去调用 `cognee.add`）。**

我们可以从以下几个关键逻辑来拆解：

### 1. 这段代码在干什么？
在代码中：
* 你创建了一个 `super_fresh_agent`（基于 `create_react_agent`），并把 `add_tool` 和 `search_tool` 作为工具传给了它。
* 你通过 `agent.invoke()` 向智能体输入了三条包含合同信息的 `HumanMessage`。

### 2. 它会直接触发 `cognee.add` 吗？（不会自动触发）
* **不会自动/硬编码触发**：这段代码只是把信息当作**用户的聊天输入（Messages）**喂给了大模型。
* LangGraph 的 ReAct 智能体在接收到这些消息时，会根据大模型（如 `gpt-4o-mini`）的推理能力来判断：**我该如何处理这些输入？**
* 如果大模型认为这些合同信息很重要、需要长期记住，它就会在内部生成一个**工具调用（Tool Call）**，主动去调用 `add_tool`。
* 如果大模型认为这只是普通的对话输入，它可能只是回复一句“好的，我了解了”，而**完全不调用** `add_tool`。

### 3. 与后面显式调用 `cognee.add` 的对比
在文章后面的另一段代码中：
```python
await cognee.add('We have signed a contract...')
await cognee.cognify()
```
那是**开发者在代码逻辑中硬编码、强制执行**的，只要代码跑过那里，就一定会调用 `cognee.add`。

而你提供的这一段 `super_fresh_agent.invoke(...)` 代码，主导权在 **LLM（大模型）** 手里：**是由大模型在运行时动态决定是否要调用工具来保存记忆。** 

通常情况下，配合 ReAct 智能体的设计，只要提示词或输入内容暗示了“记住这些信息”，大模型大概率会选择调用 `add_tool`，进而间接触发底层的 `cognee.add`。