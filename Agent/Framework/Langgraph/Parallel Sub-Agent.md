https://academy.langchain.com/courses/take/deep-research-with-langgraph/lessons/67650331-research-supervisor

https://github.com/langchain-ai/deep_research_from_scratch/blob/main/notebooks/4_research_supervisor.ipynb

[[4_research_supervisor.ipynb]]这段代码实现了一个非常经典的 **“主管-员工”（Supervisor-Worker）多智能体架构**。

为了让你通俗易懂地理解，我们可以把这个系统想象成一个**“包工头（Supervisor）”**和一群**“打工人（Subagents/Researchers）”**组成的调研团队。

下面将分步骤为你拆解它的实现逻辑和用到的核心技术。

---

### 一、 核心工作流程：它是如何运转的？

整个代码的运转就像一个公司的日常运作，分为以下几个步骤：

1. **项目经理接单与思考 (Node: `supervisor`)**：
   * 系统把用户的复杂问题交给“包工头”（Claude 模型）。
   * 包工头受到系统提示词（`lead_researcher_prompt`）的严格约束：它需要评估问题，决定是派一个人去查，还是把问题拆成几部分，派多个人**同时去查**。
   * 包工头通过调用 `think_tool` 来记录自己的思考过程。

2. **派发任务 (Node: `supervisor_tools`)**：
   * 如果包工头决定需要调查，他会输出一个或多个 `ConductResearch`（开展调查）的指令。
   * 如果包工头一次性输出了 3 个 `ConductResearch` 指令，代码会精准捕捉到，并**同时唤醒 3 个打工人（Subagent）**。

3. **打工人并行干活 (`asyncio.gather`)**：
   * 这 3 个打工人（`researcher_agent`）拿着各自的子问题，**同时**去查资料、总结。互相不干扰。

4. **汇报与汇总 (State Update)**：
   * 打工人查完后，把精简版的报告交回给包工头（代码中体现为存入 `ToolMessage`）。
   * 包工头拿到报告，再次思考（回到步骤1）：资料够了吗？够了就调用 `ResearchComplete` 结案；不够就继续派人去查。

---

### 二、 Multi Subagent（多子智能体）到底是怎么实现的？

实现多智能体并发协同的核心，藏在这段代码的 **`supervisor_tools`** 节点和 **Prompt（提示词）** 里。具体是这两步的完美配合：

#### 1. 靠 Prompt “骗”大模型一次性下达多个命令
在大模型的 Prompt (`lead_researcher_prompt`) 中，有一段非常关键的话：
> *"PARALLEL RESEARCH: When you identify multiple independent sub-topics... make multiple ConductResearch tool calls in a single response..."* 
> （**并行研究**：当你发现多个独立的子主题时，请在一次回答中进行多次 `ConductResearch` 工具调用...）

这告诉大模型：**你可以一次性发多个大招。** 比如大模型会一次性返回：
- 工具调用 1: 查 OpenAI 的技术
- 工具调用 2: 查 Anthropic 的技术
- 工具调用 3: 查 DeepMind 的技术

#### 2. 靠 Python 异步编程把“多个命令”变成“并发的智能体”
在代码的 `supervisor_tools` 函数中，处理并发的核心代码如下：
```python
# 1. 把所有查资料的指令收集起来
conduct_research_calls = [tool_call for tool_call in most_recent_message.tool_calls if tool_call["name"] == "ConductResearch"]

# 2. 为每个指令创建一个异步任务（召唤打工人）
coros = [
    researcher_agent.ainvoke(...) # 触发 Subagent
    for tool_call in conduct_research_calls
]

# 3. 【核心！】同时执行所有任务，并等待它们全部完成
tool_results = await asyncio.gather(*coros)
```
**`await asyncio.gather(*coros)` 是多智能体的灵魂**。如果没有这句，打工人只能排队一个一个查（串行）；有了这句，3 个打工人就在同一时间分别去查不同的资料（并行），极大地缩短了总时间。

---

### 三、 用到的核心技术点

这段代码麻雀虽小，五脏俱全，使用了当前 Agent 开发最前沿的几个技术：

1. **LangGraph (状态机图架构)**
   * **技术点**：使用图（Graph）理论来编排 Agent 的流转。定义了节点（`supervisor`, `supervisor_tools`）和边。
   * **作用**：让对话不会因为一次问答就结束，而是可以在“思考->调用工具->拿到结果->再思考”这个循环中不断流转，直到触发 `ResearchComplete` 或达到最大迭代次数（`max_researcher_iterations = 6`）才走到 `END`。

2. **Function Calling / Tool Calling (工具调用)**
   * **技术点**：`supervisor_model.bind_tools(supervisor_tools)`。
   * **作用**：大模型本来只会输出文本，通过 Tool Calling，大模型输出特定格式的 JSON，Python 代码解析这些 JSON 来触发真实的函数（如 `think_tool` 或启动子 Agent）。

3. **Python 异步编程 (Asyncio & nest_asyncio)**
   * **技术点**：`async def`, `await`, `asyncio.gather`。
   * **作用**：实现 I/O 密集型任务的并发。因为调用大模型和搜索网页都需要等待网络响应，异步编程使得在一个任务等待时，CPU 可以去处理另一个 Agent 的任务，实现真正的并发执行。代码开头引入 `nest_asyncio` 是为了解决 Jupyter 环境下异步事件循环冲突的问题。

4. **State Management (状态管理)**
   * **技术点**：定义了 `SupervisorState`（虽然在外部定义，但这里在频繁读取和更新，如 `update={"supervisor_messages": ..., "research_iterations": ...}`）。
   * **作用**：就像团队的“公共黑板”。每次包工头或者打工人做完事，都会把消息（`HumanMessage`, `ToolMessage`）贴在黑板上，保证整个团队的上下文记忆不会断裂。

5. **ReAct 范式 (Reasoning and Acting)**
   * **技术点**：强制大模型在使用搜索工具前先调用 `think_tool`。
   * **作用**：让大模型“三思而后行”。先规划怎么拆解问题，再去执行查询，拿到结果后再用 `think_tool` 总结。这能大幅降低大模型的幻觉，提高复杂任务的成功率。

**总结：**
这段代码通过 **LangGraph** 搭建了循环思考的舞台，通过 **Prompt Engineering** 让大模型学会任务拆解，最后通过 **Python 的 Asyncio** 实现了多个 Subagent 的并发执行，是一个非常优雅高效的 Multi-Agent 实现范例。



----
# Parallel Tool Calling

在代码中，`most_recent_message.tool_calls` 里能包含多个 tool call（工具调用），这是由 **大模型底层的原生能力**、**LangChain框架的封装** 以及 **Prompt（提示词）的精准控制** 共同实现的。

我们可以把这个过程拆解为以下三个核心层面来理解：

### 1. 触发层：Prompt 的明确指令（让大模型“知道”可以这么做）

大模型虽然有能力一次性调用多个工具，但它平时为了稳妥，倾向于“调用一次 -> 看结果 -> 再调用下一次”。为了让它一次性并发多个指令，代码的提示词（Prompt）里下了明确的命令：

> *"PARALLEL RESEARCH: When you identify multiple independent sub-topics that can be explored simultaneously, **make multiple ConductResearch tool calls in a single response**..."*
> （当你发现多个独立子主题时，**请在一次回答中进行多次 ConductResearch 工具调用**）

因为有了这句话，包工头（Claude 模型）就知道：“原来我可以一次性开出多张派工单啊！”

### 2. 底层支持：大模型的“Parallel Tool Calling”原生能力

现在主流的先进大模型（代码中用的是 `anthropic:claude-sonnet`，像 OpenAI 的 GPT-4o 等也一样）在 API 层面原生就支持 **并行工具调用（Parallel Function/Tool Calling）**。

当大模型决定要同时调查“苹果”、“谷歌”和“微软”时，它返回给服务器的并不是普通的文本，而是一段特殊的 **JSON 数组（Array）**。

在底层 API 中，大模型返回的数据结构大致长这样（伪代码）：
```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_1",
      "type": "function",
      "function": {"name": "ConductResearch", "arguments": "{\"research_topic\": \"苹果AI技术\"}"}
    },
    {
      "id": "call_2",
      "type": "function",
      "function": {"name": "ConductResearch", "arguments": "{\"research_topic\": \"谷歌AI技术\"}"}
    },
    {
      "id": "call_3",
      "type": "function",
      "function": {"name": "think_tool", "arguments": "{\"thought\": \"我已经派了三个人去查，等待结果。\"}"}
    }
  ]
}
```
**这就是能产生“多个 tool call”的物理基础**：大模型把多个函数的参数打包成了一个 List 一起吐了出来。

### 3. 框架层：LangChain 的自动化解析

代码中使用了 LangChain 框架（`init_chat_model`，`bind_tools`）。LangChain 作为中间人，会把上述大模型返回的原始 JSON 数据拦截下来，封装成 Python 对象。

包工头说出的最新一句话 `most_recent_message = supervisor_messages[-1]`，在 LangChain 里其实是一个 `AIMessage` 对象。LangChain 会自动解析底层的 JSON 数组，并赋值给 `AIMessage.tool_calls` 属性。

此时，在 Python 代码里，`most_recent_message.tool_calls` 就变成了一个包含多个字典的 Python 列表（List）：
```python
[
    {"name": "ConductResearch", "args": {"research_topic": "苹果AI技术"}, "id": "call_1"},
    {"name": "ConductResearch", "args": {"research_topic": "谷歌AI技术"}, "id": "call_2"},
    {"name": "think_tool", "args": {"thought": "..."}, "id": "call_3"}
]
```

### 4. 代码层怎么接住这“多个指令”并执行？

既然拿到了一个包含多个任务的列表，代码中紧接着就用 Python 的列表推导式（List Comprehension）把它们分拣出来：

```python
# 把打工人的任务分出来
conduct_research_calls = [
    tool_call for tool_call in most_recent_message.tool_calls 
    if tool_call["name"] == "ConductResearch"
]

# 把包工头自己思考的任务分出来
think_tool_calls = [
    tool_call for tool_call in most_recent_message.tool_calls 
    if tool_call["name"] == "think_tool"
]
```

**总结一下：**
这就像在餐厅点菜：
1. **Prompt** 是菜单上的提示：“您可以一次点多个菜”。
2. **大模型的能力** 是顾客，他有能力一口气对服务员说：“给我来一个宫保鸡丁、一个鱼香肉丝、再加个番茄炒蛋”（生成 JSON 数组）。
3. **LangChain** 是服务员手中的点菜机，它把这三个菜录入到了同一张订单 `tool_calls` 的列表里。
4. **后厨（代码逻辑）** 看到这张订单上是一个数组，就同时起开三口锅（异步处理 `asyncio.gather`），把三个菜一起炒了。


# tool_calls 属性
这个 `tool_calls` 属性是由 **LangChain 框架（具体是 `langchain-core` 库）** 规定的。

它的出现不是凭空捏造的，而是 LangChain 为了统一各大模型（OpenAI, Anthropic, Google等）的底层 API 而做的一个 **标准化设计**。

我们可以从“表面（代码框架）”和“底层（大模型API）”两个层面来理解它是哪里规定的：

### 1. 表面规定：LangChain 的 `AIMessage` 类
在你的代码中，包工头大模型思考后返回的结果：
```python
response = await supervisor_model_with_tools.ainvoke(messages)
```
这个 `response` 在 Python 里的类型是 **`AIMessage`**（继承自 `BaseMessage`）。

在 LangChain 官方的源码（`langchain_core/messages/ai.py`）里，开发者明确地为 `AIMessage` 类定义了这个属性。你可以把它的源码结构想象成这样：

```python
class AIMessage(BaseMessage):
    content: str | list     # 大模型说的文本内容
    tool_calls: list        # <--- 就是这里规定的！解析好的工具调用列表
    invalid_tool_calls: list # 解析失败的工具调用
    # ...其他属性
```
因为 LangChain 的底层写死了这个属性，所以你在代码里可以直接用 `most_recent_message.tool_calls` 取出那张“派工单”，而不需要像以前那样去复杂的 JSON 字典里一层层解析。

### 2. 底层来源：大模型厂商的 API 规范
LangChain 为什么要给属性起名叫 `tool_calls`？而不是叫 `functions` 或 `commands`？

这是因为 **大模型厂商的官方 API 就是这么规定的**。
在 2023 年底，OpenAI 升级了他们的 API，废弃了旧版的 `function_call`，全面推出了更强大的 `tool_calls`（允许一次性并行调用多个工具）。随后，Anthropic（Claude模型）和 Google 等公司也跟进了这个规范。

当你调用 Claude (代码中的 `anthropic:claude-sonnet-4-6`) 时，Anthropic 服务器返回的原始 HTTP 响应 JSON 大概是这样的：
```json
{
  "id": "msg_01X...",
  "role": "assistant",
  "content": [
    {
      "type": "tool_use",
      "id": "toolu_01...",
      "name": "ConductResearch",
      "input": {"research_topic": "AI技术"}
    }
  ]
}
```
*注：Anthropic 底层叫 `tool_use`，OpenAI 底层叫 `tool_calls`。*

**LangChain 做了什么？**
LangChain 作为一个“万能插座”，为了让开发者写一套代码就能无缝切换 OpenAI、Claude、Gemini，它在内部做了一层**翻译和统一**：
不管底层厂商叫 `tool_use` 还是 `tool_calls`，LangChain 只要拦截到大模型想要使用工具的意图，就会统一把它封装成 Python `AIMessage` 对象中的 **`tool_calls`** 列表。

### 总结
代码里之所以能写 `most_recent_message.tool_calls`，是因为：
1. **大模型**有调用工具的原生能力。
2. **LangChain 框架**在源码的 `AIMessage` 类中，作为统一标准，显式定义了 `tool_calls` 这个属性。