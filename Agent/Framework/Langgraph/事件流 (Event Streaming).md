# 深度解析 LangGraph 事件流 (Event Streaming)：从基础概念到自定义投影

https://docs.langchain.com/oss/python/langgraph/event-streaming

事件流 (Event streaming) 是构建大多数 LangGraph 应用代码时官方推荐的“进程内流式处理 (in-process streaming)”模型。它会返回一个运行流对象 (run stream object)，你可以同时以多种不同的方式来消费这些流数据。

本文将为你全面梳理 LangGraph 事件流的工作原理及完整代码实践。

---

## 快速入门 (Quickstart)

要开启事件流，只需调用 `stream_events` API：

```python
stream = graph.stream_events(
    {
        "messages": [{"role": "user", "content": "What is 42 * 17?"}],
    },
    version="v3"
)

for message in stream.messages:
    for token in message.text:
        print(token, end="", flush=True)

final_state = stream.output
```
> **提示**：要在部署于 Agent Server 后端的图上进行流式处理，请参阅 LangSmith Streaming API 相关文档。

## 各组件是如何协同工作的？

整个流处理技术栈包含两个主要层级：
1. **流 (Streaming)**：从底层 Pregel 引擎中发出图执行的原始事件。
2. **事件流 (Event streaming)**：将这些原始事件规范化，通过流转换器 (stream transformers) 过滤加工，并将其暴露为类型化的投影 (typed projections)。

其具体的事件流动过程如下：
* **Pregel engine (Pregel 引擎)** 运行图节点步骤，并发出(emits)...
* **Raw Pregel events (原始 Pregel 事件)** (如 updates, values, messages, custom, checkpoints, tasks, debug 等)，并发送至(sent to)...
* **Event router (事件路由器)**，它将每个事件路由到转换器管道，级联穿过(cascades through)...
* **Stream transformers (流转换器)**，比如 ValuesTransformer, MessagesTransformer 或你自定义的转换器，最终产生(produces)...
* **Event Stream (事件流)**，即将投影后的事件提供给应用程序代码使用。

**事件路由器 (event router)** 是连接这两层的关键桥梁。它接收标准化的 Pregel 事件，并将每个事件传递给已注册的流转换器。内置转换器会创建标准投影（例如 `stream.messages`，`stream.values`，`stream.subgraphs` 和 `stream.output`）。而自定义转换器则可以在 `stream.extensions` 下添加特定于你应用的定制投影数据。

---

## 事件流提供了什么能力？

运行流 (run stream) 在底层单一的事件流之上，为你暴露了不同维度的类型化投影：

*   `stream`：迭代遍历每一个原始协议事件。
*   `stream.messages`：流式处理聊天模型消息和 token 生成增量。
*   `stream.values`：迭代遍历每个步骤的状态快照 (state snapshots) 并等待最终的值。
*   `stream.output`：等待图执行的最终输出。
*   `stream.subgraphs`：发现并观察嵌套图的执行情况。
*   `stream.interrupts`：检查“人在回路 (human-in-the-loop)”的中断触发数据 (payloads)。
*   `stream.interrupted`：检查当前运行是否因为等待人工输入而暂停。
*   `stream.extensions`：消费来自自定义流转换器的投影数据。

**强大的并发机制**：多个消费者可以同时读取这些投影。读取 `stream.messages` 绝对不会“消耗掉” `stream.values`、`stream.subgraphs` 或 `stream.output` 所需要的事件。
**选择指导**：事件流 (event streaming) 位于底层流 (streaming) 之上，后者直接通过诸如 `updates`、`values`、`messages` 等 `stream_mode` 模式暴露原始图执行事件。当你需要对模式进行底层级访问时，请使用 streaming；当你的应用程序代码能从高度结构化的“类型化投影”中获益时，请使用 event streaming。

---

## 核心事件流操作指南

### 1. 流式处理消息 (Stream messages)
使用 `stream.messages` 可以轻松获取聊天模型的输出：

```python
stream = graph.stream_events(input, version="v3")
for message in stream.messages:
    text = str(message.text)
    usage = message.output.usage_metadata
    print(text)
    print(usage)
```
在同步代码中，`message.text` 也是可迭代的。你可以迭代它来实现逐个 Token 的输出打印，或者直接调用 `str(message.text)` 来获取完整文本。`message.reasoning` 暴露了推理的流式增量 (reasoning deltas)，而 `message.tool_calls` 则暴露了工具调用参数的代码块。如果你需要文本、推理和工具调用块以绝对精准的“到达顺序”混合输出，请迭代 message 流的原始事件，而不是单独迭代这些投影。

### 2. 流式处理子图 (Stream subgraphs)
使用 `stream.subgraphs` 可以观察嵌套图中的工作，无需费力解析命名空间字符串：

```python
stream = graph.stream_events(input, version="v3")
for subgraph in stream.subgraphs:
    print(subgraph.graph_name, subgraph.path)
    for message in subgraph.messages:
        print(message.text)
```
`subgraph.graph_name` 是编译后的子图或智能体 (Agent) 的名称。从工具中分派出来的命名 Agent（例如通过任务工具调用的 `create_agent(name=...)`）会在这里以该名称出现，同时触发该作用域开启的生命周期事件会带有一个“起因 (cause)”参数链接回原本分派它的工具调用。

### 3. 流式处理状态 (Stream state)
使用 `stream.values` 可以在图执行的每一个步骤之后，流式传输当时完整的状态快照：

```python
stream = graph.stream_events(input, version="v3")
for snapshot in stream.values:
    print(snapshot)

final_state = stream.output
```

### 4. 流式处理多个投影 (Stream multiple projections)
对于异步代码中的并发消费需求，建议搭配 `asyncio.gather` 使用 `astream_events`：

```python
import asyncio

stream = await graph.astream_events(input, version="v3")

async def consume_messages():
    async for message in stream.messages:
        print(f"[llm] node={message.node}")

async def consume_subgraphs():
    async for subgraph in stream.subgraphs:
        print(f"[subgraph] path={subgraph.path}")

await asyncio.gather(consume_messages(), consume_subgraphs())
```

对于同步代码，你可以使用 `stream.interleave(...)` 确保以严格的到达先后顺序来交错消费多个投影：

```python
stream = graph.stream_events(input, version="v3")

for name, item in stream.interleave("values", "messages", "subgraphs"):
    if name == "values":
        print(f"[state] keys={list(item)}")
    elif name == "messages":
        print(f"[llm] node={item.node}")
    elif name == "subgraphs":
        print(f"[subgraph] path={item.path}")
```

### 5. 中断后恢复 (Resume after an interrupt)
当图由于需要人工输入而发生暂停时，你可以通过检查 `stream.interrupted` 和 `stream.interrupts` 的值来获知。之后通过传入 `Command(resume=...)` 重新调用 `stream_events(..., version="v3")` 来恢复图的运行。注意：恢复操作要求图在编译时必须配置有检查点 (checkpointer)，且 config 中必须携带有 `thread_id`。

```python
from langgraph.types import Command

stream = graph.stream_events(input, version="v3")
for message in stream.messages:
    print(message.text)

if stream.interrupted:
    print(stream.interrupts)

stream = graph.stream_events(
    Command(resume={"decisions": [{"type": "approve"}]}),
    version="v3",
)
final_state = stream.output
```

---

## 进阶：流式处理所有原始协议事件

如果你希望直接接触底层的原始协议事件流，你可以迭代 `run` 对象本身：

```python
stream = graph.stream_events(
    {
        "messages": [{"role": "user", "content": "What is 42 * 17?"}],
    },
    version="v3"
)

for event in stream:
    namespace = event["params"]["namespace"]
    print(namespace, event["method"], event["params"]["data"])
```

这里的每个事件都是一个包装了特定频道的 `ProtocolEvent` 字典 (envelope)。它与转换器的 `process(event)` 接收的数据形状完全一致：

```python
class ProtocolEvent(TypedDict):
    seq: int # 在单次运行中严格递增；可用于事件排序
    method: str # 频道名称: "messages", "values", "updates", "custom", "tools", "lifecycle", ...
    params: ProtocolEventParams

class ProtocolEventParams(TypedDict):
    namespace: list[str] # 从根图出发的形如 "<name>:<runtime_id>" 的路径段；[] 代表根节点
    timestamp: int # 真实世界时钟的毫秒数；可能存在时漂，请勿严格依赖它来排序
    data: Any # 频道特定的有效载荷；具体结构取决于 `method` 字段
```

`namespace` 表示了从根图到达触发该事件的作用域层级路径。每次进入新的子执行都会添加一段 `"name:runtime_id"`。例如在子图中嵌套的工具调用会产生如 `["researcher:6f4d", "tools:91ac"]` 的层级。如果你只关心某一特定的子树，你可以利用这个 namespace 自行过滤原始事件（顺带一提，`stream.subgraphs` 内部就是依靠这个机制来过滤嵌套图执行的）。

---

## 频道与事件生命周期拆解

原始事件在各种“频道 (Channels)”上流动。频道名称会显示为事件的 `method` 字段。常见的频道如下：

*   **`values`**：完整的图状态快照。
*   **`updates`**：图节点级别的状态差值 (deltas)。
*   **`messages`**：以内容块 (content-block) 为中心的聊天模型输出。
*   **`tools`**：工具调用的开始、流式输出、结束以及错误事件。
*   **`lifecycle`**：根运行 (run)、子图及子代理的生命周期状态变更。
*   **`checkpoints`**：用于图分支或时间旅行的轻量级检查点封装。
*   **`input`**：人类在回路交互时的输入请求与响应。
*   **`tasks`**：Pregel 任务的创建与结果事件。
*   **`custom`**：来自图代码中用户自定义发出的 payloads。
*   **`custom:<name>`**：应用程序定义的流转换器输出事件。

### 细看频道内部结构：
**1. Messages (消息频道)**
该频道将输出模型化为明确边界的内容块。其 data.event 可能是：`message-start`, `content-block-start`, `content-block-delta`, `content-block-finish`, `message-finish`。内容块机制清晰隔离了文本流、推理思考过程和工具调用格式。
如果你想直接消费原始内容块事件：
```python
for event in stream:
    if event["method"] != "messages":
        continue
        
    data = event["params"]["data"][0]
    if not isinstance(data, dict):
        continue
        
    if data.get("event") != "content-block-delta":
        continue
        
    block = data.get("delta") or {}
    if block.get("type") == "text-delta":
        print(block.get("text", ""), end="", flush=True)
    elif block.get("type") == "reasoning-delta":
        print(f"[thinking]{block.get('reasoning', '')}", end="", flush=True)
```

**2. Tools (工具频道)**
包含 `tool-started`, `tool-output-delta`, `tool-finished`, `tool-error`。它们通过 tool call ID 可以反向关联到发起它的消息频道块。

**3. Lifecycle (生命周期频道)**
包含 `started`, `running`, `completed`, `failed`, `interrupted`。还会包含 `graph_name`、`error` 以及指出启动原因的 `cause` 字段。

---

## 构建属于你自己的投影 (Build your own projection)

**流转换器 (Stream transformers)** 是事件流的核心投影层。它们观察底层协议事件，维护自己的内部状态，并向外暴露派生出的业务视图，比如总 Token 计算器、工具活动日志、特定进度条等。你可以通过 `StreamChannel` 这个原语来将这些视图推送出去。

### 转换器是如何工作的？
流处理程序 (stream handler) 会为每一个协议事件执行以下操作：
1. 按顺序调用所有注册的转换器的 `process(event)` 钩子。
2. 将名为 `StreamChannel` 的输出线重新连接推送到主协议事件流上。
3. 存储该事件，除非某个转换器明确表示抑制 (suppresses) 屏蔽它。
4. 在流运行结束时，对每一个转换器调用 `finalize()` 或 `fail()` 机制。

> **提示**：转换器仅仅负责观察和推导数据，它们绝对不能“回调”图中的运行时状态。

### 转换器接口示例 (Transformer shape)
自定义转换器需实现 `StreamTransformer` 类：
```python
from langgraph.stream import ProtocolEvent, StreamTransformer

class MyTransformer(StreamTransformer):
    def init(self) -> dict: ...
    def process(self, event: ProtocolEvent) -> bool: ...
    def finalize(self) -> None: ...
    def fail(self, err: BaseException) -> None: ...
```

### 声明所需流模式 (Declaring required stream modes)
你必须声明 `required_stream_modes` 属性，以指示底层的图应该向上发送哪些类型的事件流。
```python
class CustomTransformer(StreamTransformer):
    required_stream_modes = ("custom",)
    
    def process(self, event: ProtocolEvent) -> bool:
        if event["method"] == "custom":
            ...
        return True
```

### StreamChannel 实战

**StreamChannel** 控制了流式值的传递。如果传入名字 `StreamChannel("my_name")`，推送的数据不但可以在 `stream.extensions.my_name` 读取，还会作为 `custom:my_name` 事件混入主协议事件流中（要求数据必须是可 JSON 序列化的）；如果不传名字 `StreamChannel()`，该通道仅作为侧信道运行，适合存放不可序列化的对象（例如 Promise, 实例句柄）。

**示例 1：命名频道 (Named channel)** - 监控工具执行状态
```python
from typing import TypedDict
from langgraph.stream import ProtocolEvent, StreamChannel, StreamTransformer

class ToolActivity(TypedDict):
    name: str
    status: str

class ToolActivityTransformer(StreamTransformer):
    required_stream_modes = ("tools",)

    def __init__(self, scope: tuple[str, ...] = ()) -> None:
        super().__init__(scope)
        self.activity = StreamChannel[ToolActivity]("tool_activity")

    def init(self) -> dict:
        return {"tool_activity": self.activity}

    def process(self, event: ProtocolEvent) -> bool:
        if event["method"] != "tools":
            return True
            
        data = event["params"]["data"]
        if isinstance(data, dict) and data.get("tool_name") and data.get("event"):
            status = "error" if data["event"] == "tool-error" else "started"
            self.activity.push({"name": data["tool_name"], "status": status})
            
        return True
```

**示例 2：未命名频道 (Unnamed channel)** - 与 `get_stream_writer` 结合
```python
from langgraph.config import get_stream_writer
from langgraph.stream import ProtocolEvent, StreamChannel, StreamTransformer

def node(state):
    writer = get_stream_writer()
    writer({"kind": "progress", "message": "retrieving context"})
    return state

class CustomTransformer(StreamTransformer):
    required_stream_modes = ("custom",)

    def __init__(self, scope: tuple[str, ...] = ()) -> None:
        super().__init__(scope)
        self.log = StreamChannel()

    def init(self) -> dict:
        return {"custom": self.log}

    def process(self, event: ProtocolEvent) -> bool:
        if event["method"] == "custom":
            self.log.push(event["params"]["data"])
        return True

stream = graph.stream_events(input, version="v3", transformers=[CustomTransformer])
for item in stream.extensions["custom"]:
    print(item)
```

**示例 3：最终值投影 (Final-value projection)** - 在运行结束时推送总数
```python
from langgraph.stream import ProtocolEvent, StreamChannel, StreamTransformer

class StatsTransformer(StreamTransformer):
    required_stream_modes = ("messages",)

    def __init__(self, scope: tuple[str, ...] = ()) -> None:
        super().__init__(scope)
        self.total_tokens = 0
        self.total_tokens_log = StreamChannel[int]()

    def init(self) -> dict:
        return {"total_tokens": self.total_tokens_log}

    def process(self, event: ProtocolEvent) -> bool:
        data = event["params"]["data"]
        if isinstance(data, dict):
            usage = data.get("usage") or {}
            self.total_tokens += usage.get("output_tokens") or 0
        return True

    def finalize(self) -> None:
        self.total_tokens_log.push(self.total_tokens)
        self.total_tokens_log.close()
```

### 注册转换器：调用时 vs 编译时
如果你仅用于本地单次试验，可以在执行时传递：
```python
stream = graph.stream_events(
    input, 
    version="v3", 
    transformers=[StatsTransformer, ToolActivityTransformer],
)
```
如果这是你应用的基础功能需求，则在图编译时绑定：
```python
graph = builder.compile(
    transformers=[StatsTransformer, ToolActivityTransformer],
)
```

### 官方内置转换器示例：ToolCallTransformer
LangGraph 默认内置了 `ToolCallTransformer`，在你的原版 StateGraph 注册它，就可以很方便地使用 `stream.tool_calls` 获取工具信息了：
```python
from langgraph.prebuilt import ToolCallTransformer

stream = graph.stream_events(input, version="v3", transformers=[ToolCallTransformer])
for tool_call in stream.tool_calls:
    print(tool_call.tool_name, tool_call.input)
```

---

## 相关资源延展 (Related)
本文探讨了 LangGraph 的底层流式处理原语。当结合上层生态开发时，你可以参阅官方文档的以下内容进一步拓展：
* **LangChain agent streaming**: 涵盖 ReAct 风格的智能体消息、工具调用与中间件更新。
* **Deep Agents streaming**: 涵盖子智能体 (subagents)、嵌套的消息与子智能体工具。
* **LangChain/LangGraph frontend patterns**: 介绍构建 UI 时处理流状态的有效模式。
* **LangSmith Streaming API**: 如何与部署于后端的 Agent 节点通信进行远程流式处理。
这些底层网络级的事件指令格式均在 Agent Protocol 仓库中有明确定义，并在 PyPI (langchain-protocol) 或 npm 平台提供消费依赖。