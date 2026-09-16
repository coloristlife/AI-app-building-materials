# （第 2 部分）

https://dev.to/sreeni5018/five-agent-memory-types-in-langgraph-a-deep-code-walkthrough-part-2-17kb

在第 1 部分中，我们讨论了五种记忆类型，探讨了为什么大语言模型（LLM）在设计上是无状态的，以及为什么“记忆”始终是一个基础设施层面的问题。
![[Pasted image 20260904214943.png]]

这篇文章将带你了解“如何实现”。我们将继续围绕这同样的五种记忆类型展开，但这一次，我们会把它们逐一与 LangGraph 连接起来，剖析每一行代码，指出潜在的陷阱，并最终为你提供一个今天就可以直接运行的完整脚本。

---

## 动笔写代码前：你必须理解的两件事

### 1. 上下文窗口是唯一的现实
请像念咒语一样在心里重复这句话：**模型只知道在推理时其上下文窗口中存在的内容。**
你的消息、检索到的事实、对话历史、工具调用结果、系统指令——每一个 Token 都必须在调用的那一刻物理存在于该窗口中。如果它不在那里，模型就根本不知道它的存在。你的记忆基础设施的全部工作，就是决定什么内容、在什么时间、以什么形式进入这个窗口。

### 2. 检查点（Checkpointer） ≠ 存储（Store）：这种混淆会毁了你的设计
LangGraph 提供了两个截然不同的持久化钩子（Persistence hooks），把它们混为一谈是初学者在架构设计中最常犯的错误。

实际后果是：如果你将用户的偏好设置保存在“检查点”中（即保存在 `state["messages"]` 中），那么当你启动一个新的 `thread_id`（线程 ID）时，它瞬间就会消失。如果你把它保存在“存储（Store）”中，无论用户在哪个线程上返回，它都会存在。请谨慎做出你的选择。

对于本地生产环境，你通常使用 SQLite 来处理这两者，它们会作为两个单独的文件：
*   **SqliteSaver** → 用于线程内的持久化历史记录（检查点）
*   **SqliteStore** → 用于跨线程的长期记忆（LTM）和情景记录持久化

下面的演示使用了 `InMemory*`（内存）后端，以便你可以“零配置”直接运行。这仅是为了教学方便，**不推荐**用于生产环境。

---

## 环境设置

你需要安装以下依赖：
```bash
pip install langgraph langchain-openai langchain-community faiss-cpu python-dotenv
```

然后配置环境变量：
```bash
export OPENAI_API_KEY=sk-...
export OPENAI_CHAT_MODEL=gpt-4o-mini # 可选，这是默认值
```

> **macOS 注意事项**：如果你在安装 FAISS 的同时安装了 PyTorch，可能会加载两个 OpenMP 运行时，Python 会在导入时直接崩溃中止。修复方法只有一行代码：`os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")` —— 请确保在导入 FAISS 之前设置它。文章末尾的完整脚本已经自动处理了这一点。

**基础导入代码：**
```python
from __future__ import annotations
import os
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")  # 必须在导入 FAISS 之前

import operator
import sys
import uuid
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_store
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.store.memory import InMemoryStore
```

---

## 记忆类型 1：短期记忆 (STM) —— 对话缓冲

### 这是什么？
短期记忆（STM）是当前对话的滚动文字记录。它让模型能够理解“把它缩短一点”这种指令，而不需要你明确指出“它”指的是什么。会话中的每一条历史消息都会在随后的每次调用中被组装到上下文窗口中。

### 代码实现
```python
def demo_short_term_memory(llm: ChatOpenAI) -> None:
    """
    短期记忆 = 当前线程的消息列表，由检查点（checkpointer）恢复。
    每次 invoke 时使用相同的 thread_id 会将先前的对话轮次重新加载到 state["messages"] 中，
    从而使模型看到上下文连贯性，无需你手动合并历史记录。
    """
    def chat(state: MessagesState) -> dict:
        # state["messages"] 已经包含了该 thread_id 的所有先前轮次，
        # 它们是通过 checkpoint 恢复的。我们将完整列表传给 LLM。
        return {"messages": [llm.invoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", chat)
    graph.add_edge(START, "model")
    graph.add_edge("model", END)

    # 必须带着 checkpointer 编译。如果没有它，每次 invoke 之间不会保存状态。
    app = graph.compile(checkpointer=InMemorySaver())

    tid = "session-stm-demo"
    cfg: dict = {"configurable": {"thread_id": tid}}

    # 第一轮：存储代号。
    app.invoke({"messages": [HumanMessage("我这次会话的代号是 Bluejay。")]}, cfg)

    # 第二轮：我们只传入了新消息。
    # 检查点会自动重新加载第一轮的对话。
    out = app.invoke({"messages": [HumanMessage("我给的代号是什么？")]}, cfg)
    print("[STM] Last reply:", out["messages"][-1].content)
```

### 逐行代码拆解

*   `def chat(state: MessagesState) -> dict:`
    这是图中唯一的节点。`MessagesState` 是一个仅包含一个键 `messages` 的 TypedDict。当此函数在第二次 `invoke` 被执行时，`state["messages"]` 已经包含了前两轮消息——最初的“我的代号…”消息、模型对此的回复，以及新的“我给的代号是什么？”消息。检查点加载了先前的记录，并且 `add_messages` 归约器（reducer）将新输入合并了上去。
*   `app = graph.compile(checkpointer=InMemorySaver())`
    这是至关重要的一行。如果没有 `checkpointer=`，每次调用都会以空状态开始。有了它，LangGraph 会在每个节点完成任务后保存一个快照，并在对相同 `thread_id` 进行下一次调用开始时恢复它。
*   `cfg: dict = {"configurable": {"thread_id": tid}}`
    这个配置字典用于标识本次调用属于哪个对话线程。**相同的 thread_id = 相同的检查点 = 上下文连贯。不同的 thread_id = 状态清空。** 这种设计是有意为之的——你可以通过为每个用户分配一个唯一的 `thread_id` 来支持多个并发用户。
*   `app.invoke({"messages": [HumanMessage("What codename did I give?")]}, cfg)`
    请注意，我们仅仅传入了新消息。我们并没有手动去重建历史记录，检查点和 `add_messages` 归约器已经替我们完成了这一工作。

### Token 预算问题及其处理方法
STM 有一个根本性的弱点：随着对话的增加，上下文窗口会被填满。对于生产系统，你通常有两种标准策略：
1.  **截断 (Truncation)** — 一旦超过 Token 阈值，就丢弃最老的消息。这很简单，但模型会丢失早期的上下文。
2.  **总结 (Summarization)** — 定期要求 LLM 编写当前对话的滚动摘要，然后用该摘要替换旧消息。成本更高，但能保留核心思想。

LangGraph 不会自动为你执行这些操作。你需要添加一个总结节点，当 `len(state["messages"])` 超过阈值时条件触发该节点。

### 生产环境升级建议
将 `InMemorySaver()` 替换为 `SqliteSaver.from_conn_string("checkpoints.db")`，线程历史记录就能在进程重启后存活下来。对于云端部署的多实例环境，可替换为 `AsyncPostgresSaver`。

---

## 记忆类型 2：长期记忆 (LTM) —— 跨线程持久化

### 这是什么？
长期记忆（LTM）解决了检查点无法解决的问题：跨越不同的 `thread_id` 值进行状态持久化。当用户下周在全新的会话（新的 `thread_id`）中返回时，他们的偏好、限制条件和事实信息仍应可用。这就需要用到**存储（Store）**。

### 代码实现
```python
def demo_long_term_memory(llm: ChatOpenAI) -> None:
    """
    长期记忆 = LangGraph Store：跨 thread_ids 共享的键值数据。
    检查点每个线程都会重置；但 store.put / get 可以跨越这个边界留存。
    """
    def remember_node(state: MessagesState) -> dict:
        # get_store() 是在运行时由 LangGraph 注入的，因为图在编译时传入了 store=。
        # 不要将 store 作为函数参数传递。
        store = get_store()

        # Namespace（命名空间）是一个字符串元组 — 就像数据的文件夹路径。
        # ("users", "demo-user", "facts") 将这条记录的作用域限定为特定用户。
        ns = ("users", "demo-user", "facts")

        last = state["messages"][-1]
        text = last.content if isinstance(last.content, str) else str(last.content)

        if text.lower().startswith("remember:"):
            # 提取事实，并将其存储在该命名空间下的键 "profile" 中。
            fact = text.split(":", 1)[1].strip()
            store.put(ns, "profile", {"text": fact})
            return {"messages": [AIMessage(content=f"Stored: {fact}")]}

        # 对于任何其他查询，检索存储的事实并将其作为上下文注入。
        item = store.get(ns, "profile")
        fact = item.value.get("text", "") if item else ""

        # 检索到的事实被放入 SystemMessage，这样它可以条件化回复，
        # 又不会表现为用户自身消息的一部分。
        msg = llm.invoke([
            SystemMessage(content=f"Stored user fact (long-term): {fact or 'none'}"),
            HumanMessage(content=text),
        ])
        return {"messages": [msg]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", remember_node)
    graph.add_edge(START, "agent")
    graph.add_edge("agent", END)

    store = InMemoryStore()
    app = graph.compile(checkpointer=InMemorySaver(), store=store)

    # 线程 A：存储用户偏好。
    app.invoke(
        {"messages": [HumanMessage("Remember: I always want concise bullet answers.")]},
        {"configurable": {"thread_id": "ltm-a"}},
    )

    # 线程 B：完全不同的 thread_id。没有共享的检查点历史。
    # 但是 store.get 仍然可以找到存储在同一命名空间下的偏好。
    out = app.invoke(
        {"messages": [HumanMessage("What style do I prefer?")]},
        {"configurable": {"thread_id": "ltm-b"}},
    )
    print("[LTM] Reply on a *different* thread_id:", out["messages"][-1].content)
```

### 逐行代码拆解

*   `store = get_store()`
    这并不是传统意义上的模块级导入 `get_store`，它是在运行时于节点函数内部被调用的。LangGraph 的执行引擎通过此调用使编译后的 store 变得可用。如果你在这个简单的例子中试图直接在节点内部使用外层作用域的 `store` 对象，也是可以跑通的，但是使用 `get_store()` 才是生产环境的正确模式，因为它能正确处理异步上下文和子图注入。
*   `ns = ("users", "demo-user", "facts")`
    命名空间是字符串的元组（Tuples）。你可以将它们视为键值对层级结构中的路径。对于事实，你可以使用 `("users", user_id, "facts")`，对于事件使用 `("users", user_id, "episodes")`，对于共享配置使用 `("global", "config")`。Store 后端不会强制要求任何特定的 Schema（模式） —— 结构完全由你做主。
*   `store.put(ns, "profile", {"text": fact})`
    三个参数：命名空间元组、键字符串、值字典。这个值必须是 JSON 可序列化的。这里我们只使用了一个单一的 `"profile"` 键，它每次都会被覆盖。对于多事实存储，你需要为每个事实使用唯一的键（比如事实文本的哈希值或 UUID）。
*   `item = store.get(ns, "profile")`
    返回一个 Item 对象（如果键不存在则返回 None）。你存储的字典可以通过 `item.value` 访问。在访问 `.value` 前务必检查是否为 None —— 缺失键返回的是 None，而不是抛出异常。

	当代码执行 store.put(ns, "profile", {"text": "我永远需要简短的回答"}) 时，它的完整内部潜台词是：
	 > 	“请去 ("users", "demo-user", "facts") 这个专属目录下，找到（或新建）一个名为 "profile" 的数据位，把它里面的内容更新为 {"text": "我永远需要简短的回答"}。” 
	 
	等下次你要读取这个用户的偏好时，只需要用 store.get(ns, "profile")，系统就会顺着这条路径，把这个字典原封不动地取出来给大模型看。

### SystemMessage 注入模式
检索到的 LTM 事实几乎总是被放入 `SystemMessage`，而不是 `HumanMessage`。这是有意为之的：你要在模型读取用户的实际查询之前，为其提供背景上下文。将其放入系统提示词中，可以在概念上使其与用户的真实对话保持分离。

### “基于向量的 LTM”是什么样的
在我们的演示中，检索是直接进行键查找：`store.get(ns, "profile")`。但在生产环境中，你通常需要的是语义检索 —— 给定用户当前的查询，找到最相关的存储事实，而不是所有事实。这种模式是：
*   **写入时**：对事实文本进行向量化处理（Embedding），存储向量 + 文本 + 元数据。
*   **读取时**：对当前查询进行向量化处理，运行相似度搜索，注入排名前 k 的结果。

当配置了 Embedding 函数时，LangGraph 的 `SqliteStore` 和 `InMemoryStore` 都支持 `search(namespace, query=..., limit=k)` 调用。对于更大规模的需求，可以将存储后端切换为 Pinecone、Weaviate 或 ChromaDB，它们具有相同的 put/get/search 接口模式。

### 生产环境升级建议
将 `InMemoryStore()` 替换为 `SqliteStore.from_conn_string("ltm.db")`，以实现本地持久化；对于多实例部署，则可使用云向量存储。

---

## 记忆类型 3：工作记忆 —— 推理暂存盘

### 这是什么？
工作记忆是指在一次图运行过程中，跨多个节点累积的临时状态。当 Agent 需要在回答一个问题之前搜索五件事时，中间结果需要在这些步骤之间找个地方留存。这个地方就是图状态（Graph state）中的一个额外字段，当本次运行结束时，它会被清除。

### 代码实现
```python
class WorkingState(TypedDict):
    """
    自定义状态结构：messages + 一个暂存盘 notes 列表。
    Annotated[list[str], operator.add] 声明告诉 LangGraph：
    当多个节点返回 'notes' 键时，请拼接这些列表，而不是替换该字段。这就是“reducer（归约器）”模式。
    """
    messages: Annotated[list[BaseMessage], add_messages]
    notes: Annotated[list[str], operator.add]

def research_step(_: WorkingState) -> dict:
    """
    模拟研究/工具调用的节点。在真实的 Agent 中，这会调用 API、数据库或搜索工具。
    返回局部的状态更新 — 只有 'notes' 字段。
    """
    return {"notes": ["Competitor A monthly price = $49", "Competitor B monthly price = $39"]}

def demo_working_memory(llm: ChatOpenAI) -> None:
    """工作记忆：research 节点填充 notes，answer 节点在同一次运行中读取它们。"""
    
    def answer_from_notes(state: WorkingState) -> dict:
        # 当该节点运行时，state["notes"] 包含由 research_step (以及任何其他上游节点) 追加的所有内容。
        notes = "\n".join(state["notes"])
        msg = llm.invoke([
            SystemMessage(
                content="Answer using only the working notes below.\n## Working notes\n" + notes
            ),
            HumanMessage(content="Which competitor is cheaper and by how much?"),
        ])
        return {"messages": [msg]}

    graph = StateGraph(WorkingState)
    graph.add_node("research", research_step)
    graph.add_node("answer", answer_from_notes)

    graph.add_edge(START, "research")
    graph.add_edge("research", "answer")
    graph.add_edge("answer", END)

    # 工作记忆不需要检查点。
    # 这个暂存盘仅在这单次 invoke 调用的持续时间内存活。
    app = graph.compile()

    out = app.invoke({"messages": [], "notes": []})
    print("[Working] Final:", out["messages"][-1].content)
```

### 逐行代码拆解

*   `notes: Annotated[list[str], operator.add]`
    这是关键的架构决策。如果没有 `operator.add` 归约器，如果两个节点都返回 `{"notes": [...]}`，第二次写入将会覆盖第一次的内容。有了 `operator.add`，LangGraph 会调用 `operator.add(current_notes, new_notes)` —— 对于列表来说就是拼接（合并）。因此，多个研究节点可以同时写入笔记，并且它们能够正确累积。
*   `graph.add_edge(START, "research")` 和 `graph.add_edge("research", "answer")`
    这创建了一个顺序的两步管道。`research` 节点首先运行，填充 `notes`。然后 `answer` 节点运行并读取积累的笔记。这仅仅是一条简单的线性链 —— 真实的 Agent 可能会有散开（Fan-out）的机制（多个并行研究节点）汇聚到一个单一的综合节点。
*   `app = graph.compile()` (无检查点)
    工作记忆是刻意设计为短暂（ephemeral）的。你不需要为它设置检查点。如果你强行加入，它也会将暂存盘状态存入检查点，这有时对调试有用，但对于该模式的运行而言不是必需的。
*   `app.invoke({"messages": [], "notes": []})`
    两个字段都必须初始化。如果你省略 `"notes": []`，LangGraph 会报错，因为状态 Schema 声明 `notes` 是必须的。初始的空列表是 `operator.add` 归约器的起点。

### 多节点分散聚合 (Fan-out) 模式
当你在并行运行时，工作记忆的真正威力才会显现出来：
`START → [research_a, research_b, research_c] → synthesize → END`
每个研究节点都向 `notes` 追加内容。因为它们都使用了 `operator.add`，这些结果将以它们完成的任意顺序进行累积。`synthesize`（综合）节点会看到所有的结果。接线的代码会像这样：
```python
graph.add_edge(START, "research_a")
graph.add_edge(START, "research_b")
graph.add_edge(START, "research_c")
graph.add_edge("research_a", "synthesize")
graph.add_edge("research_b", "synthesize")
graph.add_edge("research_c", "synthesize")
```

### 工作记忆 vs 长期记忆 —— 核心区别

| 比较维度 | 工作记忆 (Working Memory) | 长期记忆 (Long-Term Memory) |
| --- | --- | --- |
| **生命周期 (Lifespan)** | 单次 `invoke` 调用期间 | 无限期，跨越不同会话 |
| **存储位置 (Storage)** | 图状态 (Graph state，进程内) | 存储后端 (内存或持久化) |
| **核心用途 (Purpose)** | 累积中间结果 | 持久化用户事实与偏好 |
| **何时清除 (Cleared when)** | `invoke` 返回时即被清除 | 显式删除，或者永远不删除 |

---

## 记忆类型 4：情景记忆 —— 事件日志

### 这是什么？
情景记忆不仅存储什么是“真实的”，也存储发生了什么事。长期记忆保留的是偏好（“我喜欢项目符号格式”），而情景记忆保留的是事件（“上周二我们审查了三个报价并选择了方案B”）。它是 Agent 的日记 —— 结构化的、带时间戳的，并且可被查询。

### 代码实现
```python
def demo_episodic_memory() -> None:
    """
    情景记忆 = 仅追加的事件（任务、结果...），通过搜索召回。
    在生产环境中：添加时间戳、对事件摘要进行语义搜索，并按日期范围、任务类型或用户 ID 过滤。
    """
    store = InMemoryStore()

    # 命名空间：作用域被限定为该用户的情节日志。
    ns = ("users", "demo-user", "episodes")

    # 每个情节获取一个 UUID，以便记录唯一可寻址。
    # 如果稍后需要更新同一事件（比如，结果发生了变化），使用相同的键。
    # 对于仅追加（append-only）日志，应始终生成新的 UUID。
    eid = str(uuid.uuid4())

    store.put(
        ns,
        eid,
        {
            "task": "pricing_review",
            "outcome": "Chose plan B after comparing three quotes",
            # 在生产环境中，请添加：
            # "timestamp": datetime.utcnow().isoformat()
            # 并对结果文本进行向量化（embed），以便实现语义搜索。
        },
    )

    # 检索近期情节。在生产环境中，按时间戳过滤或者
    # 使用 store.search(ns, query="pricing decision", limit=5) 进行语义召回。
    results = store.search(ns, limit=5)
    print("[Episodic] Stored episodes:", [r.value for r in results])
```

### 逐行代码拆解

*   `eid = str(uuid.uuid4())`
    每个情节都是一条带有唯一键的独立记录。这就是仅追加 (append-only) 模式：你永远不要覆盖现有的情节，而是始终创建一个新的。如果你需要将一个情节标记为已完成或更新其结果，你可以使用相同的 UUID 作为键（`put` 调用将会覆盖它）。具体选择取决于你想要完整的审计跟踪，还是仅仅需要每个事件的最新状态。
*   `store.put(ns, eid, {...})`
    Value 字典可以包含任何 JSON 可序列化的数据。在生产环境中，你应始终包含时间戳，以便可以按日期范围进行过滤。你还可以存储完整的对话摘要、触发该事件的用户、发起过的工具调用以及结构化结果。
*   `store.search(ns, limit=5)`
    在没有 query 参数的情况下，`search` 会返回最近写入的至多 `limit` 条记录。如果提供 query 字符串，并且 Store 配置了 Embedding 函数，它将针对存储的记录执行语义相似度搜索。演示中仅用了简单的列表枚举；真实的召回将会像这样：
    ```python
    # 生产风格的情景召回（伪代码）：
    results = store.search(
        ns,
        query="what pricing decisions did we make?",
        limit=5
    )
    ```
*   `r.value` 访问
    `store.search` 返回一系列 `SearchItem` 对象。每一个都有 `.key`、`.namespace`，以及 `.value`（你存储的字典）。你可以根据需要对它们进行过滤和处理后再注入上下文中。

### 将情景记忆连接到对话中
情景演示为了简单起见是独立的 —— 它展示了存储模式，而没有搭建完整的图结构。但在真实的 Agent 中，你会在每个任务完成之后触发的一个 after-action 节点中写入情节；并在新会话开始时负责构建上下文的节点中展示出来：
`START → retrieve_episodes → main_agent → [task] → log_episode → END`

---

## 记忆类型 5：语义记忆 —— 检索增强生成 (RAG)

### 这是什么？
语义记忆是 Agent 基于经过验证的文本语料库建立的领域知识层。这些知识是动态检索的，而不是由模型通过训练权重产生幻觉猜出来的。该模式为：向量化用户的查询，寻找最相关的文档块，将这些块作为工具输出注入上下文，最后让模型基于检索到的证据进行回答。

### 代码实现
```python
def build_kb() -> FAISS:
    """
    利用 FAISS 建立关于个人资料的小型向量索引。
    在生产环境中：可从 PDF、数据库或网页抓取中加载。
    请使用持久化的向量存储库（Pinecone, Weaviate, ChromaDB）代替 FAISS，
    以便索引在进程重启后依然存在。
    """
    return FAISS.from_documents(
        [
            Document(
                page_content=(
                    "Seenivasa Ramadurai works at Provizient. He architects cloud-native software — "
                    "microservices, gRPC, REST — and delivers GenAI, LLMs, and agentic patterns."
                )
            ),
            Document(
                page_content=(
                    "At Provizient, skills include C#, Python, Java, Scala, TypeScript; LLMs, RAG, "
                    "orchestration; ML and MLOps; vector databases; APIs; Kubernetes and Docker."
                )
            ),
        ],
        OpenAIEmbeddings(),
    )

def _bind_tools(model: ChatOpenAI, tools: list):
    """
    节点工厂：将工具列表绑定到 LLM 并返回图的节点函数。
    bind_tools() 会告诉模型有哪些工具可用以及如何调用它们。
    模型的回复可以是一个普通的 AIMessage 或一个填充了 tool_calls 的 AIMessage。
    """
    bound = model.bind_tools(tools)
    def node(state: MessagesState) -> dict:
        # 将完整的消息历史（包括之前的工具结果）传递给模型。
        return {"messages": [bound.invoke(state["messages"])]}
    return node

def demo_semantic_memory(llm: ChatOpenAI) -> None:
    """
    语义记忆：模型调用 KB 搜索工具，ToolNode 执行搜索，结果追加到消息中，模型阅读结果后作答。
    这就是标准的 ReAct（Reason + Act，推理+行动）循环。
    """
    kb = build_kb()

    @tool
    def profile_kb_search(query: str) -> str:
        """
        从个人资料知识库中检索排名靠前的文档块。
        文档字符串 (Docstring) 会作为工具描述显示给 LLM — 
        一定要写清楚，让模型知道何时以及如何使用此工具。
        """
        docs = kb.similarity_search(query, k=2)
        return "\n".join(d.page_content for d in docs)

    tools = [profile_kb_search]
    graph = StateGraph(MessagesState)

    # 两个节点：LLM 智能体 和 工具执行器。
    graph.add_node("agent", _bind_tools(llm, tools))
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "agent")

    # 条件路由：如果智能体发出了工具调用 → 运行 ToolNode。
    # 如果智能体给出了最终答案 → 到达 END。
    graph.add_conditional_edges(
        "agent", tools_condition, {"tools": "tools", "__end__": END}
    )

    # ToolNode 运行完后，返回 agent 让其阅读工具执行结果。
    graph.add_edge("tools", "agent")

    # 这个演示不需要 checkpointer，但在生产环境中你需要添加它。
    app = graph.compile()

    out = app.invoke({
        "messages": [
            HumanMessage(
                "Which company does Seenivasa work for, and what are some of his skills? "
                "Use the knowledge tool."
            )
        ]
    })
    print("[Semantic] Last message:", out["messages"][-1].content)
```

### 逐行代码拆解

*   `FAISS.from_documents([...], OpenAIEmbeddings())`
    FAISS (Facebook AI Similarity Search) 会建立一个内存向量索引。`OpenAIEmbeddings()` 调用了 text-embedding-ada-002（或最新的嵌入模型）将每个文档块转化为向量。`from_documents` 是一个类方法，一次调用即可处理向量化和索引两项任务。在生产环境中，请用持久化向量存储库替换掉 FAISS —— 因为 FAISS 仅在内存中有效，每次进程启动时都要重新构建。
*   `@tool` 装饰器
    `langchain_core.tools` 中的 `@tool` 装饰器做了三件事：(1) 对 Python 函数进行包装，使其能够被 `ToolNode` 调用；(2) 提取函数签名以为工具参数建立 JSON schema；(3) 利用该函数的 docstring 作为工具描述发送给 LLM。**请务必写出清晰的文档说明 —— 模型正是阅读这些文档来决定该调用哪个工具、何时调用。**
*   `model.bind_tools(tools)`
    这将按照 OpenAI 函数调用 API 所需的格式把工具定义附着于模型上。当你调用 `bound.invoke(messages)` 时，模型现在除了可以返回纯文本内容，还可以额外返回（或完全替代为返回）一个包含 `tool_calls` 列表的 `AIMessage`。
*   `tools_condition`
    这是预置的 LangGraph 路由函数。它检查 state 中最后一条消息：如果含有 `tool_calls`，则返回 `"tools"`；否则返回 `"end"`。条件边 (conditional edge) 使用它来决定流量走向。字典 `{"tools": "tools", "end": END}` 将这些返回值映射成了具体的节点名称。
*   `graph.add_edge("tools", "agent")`
    在 ToolNode 执行工具调用并作为 `ToolMessage` 追加到 state 之后，控制权返还给了 Agent。Agent 现在能从消息历史中看到工具运行的结果，并生成最终答案。这一循环将一直继续，直到 Agent 产生一个没有任何工具调用的回复。

### 详细执行流程分解
用户："Seenivasa 在哪家公司工作？"
1.  **agent 节点运行**：
    *   LLM 看到问题 + 工具定义。
    *   LLM 响应：`AIMessage(tool_calls=[{name: "profile_kb_search", args: {query: "Seenivasa company"}}])`。
    *   `tools_condition` 看到有工具调用 → 路由走向 `"tools"`。
2.  **tools 节点运行**：
    *   `ToolNode` 调用 `profile_kb_search("Seenivasa company")`。
    *   FAISS 返回最相似的两个文档块。
    *   结果作为 `ToolMessage` 追加到 `state["messages"]`。
    *   边（Edge）将控制权发回给 `"agent"`。
3.  **agent 节点再次运行**：
    *   LLM 现在看到了：原始问题 + 工具调用 + 工具返回结果。
    *   LLM 产生了一个不带 `tool_calls` 的最终 `AIMessage` 答复。
    *   `tools_condition` 看到没有工具调用 → 路由走向 `END`。
4.  **图返回** `state["messages"][-1].content` = 基于事实证据给出的答案。

### 为什么不干脆把知识放到系统提示词 (System Prompt) 中？
对于小规模的知识库，你确实可以这么做。但对于任何稍微复杂一点的场景：
*   系统提示词有严格的 Token 限制。
*   你得为所有的 Token 花钱，哪怕大部分内容目前根本无关紧要。
*   RAG 仅检索那些与当前查询相关的材料。
*   你可以随时更新知识库内容，完全不需要重新部署你的 Agent。

---

## 完整可运行脚本

复制该文件，设置好 `OPENAI_API_KEY`，然后就可以运行了。所有五种记忆模式将依次连续执行。

```python
"""
Five agent memory patterns with LangGraph (Part 2 companion script).

Memory types demonstrated:
  Short-term : MessagesState + InMemorySaver + stable thread_id
  Long-term  : InMemoryStore + get_store() across different thread_ids
  Working    : Custom WorkingState with notes merged via operator.add
  Episodic   : Append-only store rows + search (toy recall)
  Semantic   : FAISS + @tool + ReAct loop (ToolNode / tools_condition)

All demos use InMemory* backends (zero setup required).
For production: swap InMemorySaver → SqliteSaver, InMemoryStore → SqliteStore.

Dependencies:
  pip install langgraph langchain-openai langchain-community faiss-cpu python-dotenv

Environment:
  OPENAI_API_KEY (required)
  OPENAI_CHAT_MODEL (optional, defaults to gpt-4o-mini)
"""

from __future__ import annotations

import os
# Set before any FAISS import to prevent OpenMP duplicate library crash on macOS.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import operator
import sys
import uuid
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_store
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.store.memory import InMemoryStore

_ROOT = Path(__file__).resolve().parent
load_dotenv(_ROOT / ".env")

CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")

def require_api_key() -> None:
    """Exit with a clear message if the OpenAI key is missing."""
    if not os.getenv("OPENAI_API_KEY"):
        print(
            "ERROR: Set OPENAI_API_KEY in the environment or in a .env file next to this script.",
            file=sys.stderr,
        )
        sys.exit(1)


# 1. SHORT-TERM MEMORY
def demo_short_term_memory(llm: ChatOpenAI) -> None:
    """STM: conversation buffer restored per thread_id via checkpointer."""
    def chat(state: MessagesState) -> dict:
        return {"messages": [llm.invoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", chat)
    graph.add_edge(START, "model")
    graph.add_edge("model", END)

    app = graph.compile(checkpointer=InMemorySaver())

    tid = "session-stm-demo"
    cfg: dict = {"configurable": {"thread_id": tid}}

    app.invoke({"messages": [HumanMessage("My codename for this session is Bluejay.")]}, cfg)
    out = app.invoke({"messages": [HumanMessage("What codename did I give?")]}, cfg)
    print("[STM] Last reply:", out["messages"][-1].content)


# 2. LONG-TERM MEMORY
def demo_long_term_memory(llm: ChatOpenAI) -> None:
    """LTM: LangGraph Store persists facts across different thread_ids."""
    def remember_node(state: MessagesState) -> dict:
        store = get_store()
        ns = ("users", "demo-user", "facts")
        last = state["messages"][-1]
        text = last.content if isinstance(last.content, str) else str(last.content)

        if text.lower().startswith("remember:"):
            fact = text.split(":", 1)[1].strip()
            store.put(ns, "profile", {"text": fact})
            return {"messages": [AIMessage(content=f"Stored: {fact}")]}

        item = store.get(ns, "profile")
        fact = item.value.get("text", "") if item else ""
        msg = llm.invoke([
            SystemMessage(content=f"Stored user fact (long-term): {fact or 'none'}"),
            HumanMessage(content=text),
        ])
        return {"messages": [msg]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", remember_node)
    graph.add_edge(START, "agent")
    graph.add_edge("agent", END)

    store = InMemoryStore()
    app = graph.compile(checkpointer=InMemorySaver(), store=store)

    app.invoke(
        {"messages": [HumanMessage("Remember: I always want concise bullet answers.")]},
        {"configurable": {"thread_id": "ltm-a"}},
    )
    out = app.invoke(
        {"messages": [HumanMessage("What style do I prefer?")]},
        {"configurable": {"thread_id": "ltm-b"}},
    )
    print("[LTM] Reply on a *different* thread_id:", out["messages"][-1].content)


# 3. WORKING MEMORY
class WorkingState(TypedDict):
    """State with a scratchpad: notes lists from all nodes are concatenated."""
    messages: Annotated[list[BaseMessage], add_messages]
    notes: Annotated[list[str], operator.add]

def research_step(_: WorkingState) -> dict:
    """Simulated research node — returns structured data into working memory."""
    return {"notes": ["Competitor A monthly price = $49", "Competitor B monthly price = $39"]}

def demo_working_memory(llm: ChatOpenAI) -> None:
    """Working memory: research node fills notes, answer node reads them."""
    def answer_from_notes(state: WorkingState) -> dict:
        notes = "\n".join(state["notes"])
        msg = llm.invoke([
            SystemMessage(
                content="Answer using only the working notes below.\n## Working notes\n" + notes
            ),
            HumanMessage(content="Which competitor is cheaper and by how much?"),
        ])
        return {"messages": [msg]}

    graph = StateGraph(WorkingState)
    graph.add_node("research", research_step)
    graph.add_node("answer", answer_from_notes)

    graph.add_edge(START, "research")
    graph.add_edge("research", "answer")
    graph.add_edge("answer", END)

    app = graph.compile()
    out = app.invoke({"messages": [], "notes": []})
    print("[Working] Final:", out["messages"][-1].content)


# 4. EPISODIC MEMORY
def demo_episodic_memory() -> None:
    """Episodic memory: one logged event written to store, recalled via search."""
    store = InMemoryStore()
    ns = ("users", "demo-user", "episodes")
    eid = str(uuid.uuid4())

    store.put(
        ns,
        eid,
        {
            "task": "pricing_review",
            "outcome": "Chose plan B after comparing three quotes",
        },
    )

    results = store.search(ns, limit=5)
    print("[Episodic] Stored episodes:", [r.value for r in results])


# 5. SEMANTIC MEMORY (RAG)
def build_kb() -> FAISS:
    """Build an in-memory FAISS index over profile document chunks."""
    return FAISS.from_documents(
        [
            Document(
                page_content=(
                    "Seenivasa Ramadurai works at Provizient. He architects cloud-native software — "
                    "microservices, gRPC, REST — and delivers GenAI, LLMs, and agentic patterns."
                )
            ),
            Document(
                page_content=(
                    "At Provizient, skills include C#, Python, Java, Scala, TypeScript; LLMs, RAG, "
                    "orchestration; ML and MLOps; vector databases; APIs; Kubernetes and Docker."
                )
            ),
        ],
        OpenAIEmbeddings(),
    )

def _bind_tools(model: ChatOpenAI, tools: list):
    """Node factory: bind tools to the LLM and return a graph node function."""
    bound = model.bind_tools(tools)
    def node(state: MessagesState) -> dict:
        return {"messages": [bound.invoke(state["messages"])]}
    return node

def demo_semantic_memory(llm: ChatOpenAI) -> None:
    """Semantic memory: ReAct loop with FAISS retrieval tool."""
    kb = build_kb()

    @tool
    def profile_kb_search(query: str) -> str:
        """Retrieve top-k chunks from the profile knowledge base."""
        docs = kb.similarity_search(query, k=2)
        return "\n".join(d.page_content for d in docs)

    tools = [profile_kb_search]
    graph = StateGraph(MessagesState)

    graph.add_node("agent", _bind_tools(llm, tools))
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent", tools_condition, {"tools": "tools", "__end__": END}
    )
    graph.add_edge("tools", "agent")

    app = graph.compile()
    out = app.invoke({
        "messages": [
            HumanMessage(
                "Which company does Seenivasa work for, and what are some of his skills? "
                "Use the knowledge tool."
            )
        ]
    })
    print("[Semantic] Last message:", out["messages"][-1].content)


# ENTRY POINT
def main() -> None:
    """Run all five memory demos in sequence."""
    require_api_key()
    llm = ChatOpenAI(model=CHAT_MODEL, temperature=0)

    print("\n=== 1. SHORT-TERM MEMORY ===")
    demo_short_term_memory(llm)

    print("\n=== 2. LONG-TERM MEMORY ===")
    demo_long_term_memory(llm)

    print("\n=== 3. WORKING MEMORY ===")
    demo_working_memory(llm)

    print("\n=== 4. EPISODIC MEMORY ===")
    demo_episodic_memory()

    print("\n=== 5. SEMANTIC MEMORY ===")
    demo_semantic_memory(llm)

if __name__ == "__main__":
    main()
```

---
**致谢**
作者：Seenivasa Ramadurai