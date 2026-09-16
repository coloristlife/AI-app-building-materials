# 深入剖析 LangGraph 运行时：Pregel 架构与通道机制完全指南

https://docs.langchain.com/oss/python/langgraph/pregel

Pregel 是 LangGraph 运行时的底层实现，负责管理所有 LangGraph 应用程序的执行。无论是编译一个 `StateGraph`，还是使用 `@entrypoint` 装饰器，最终都会生成一个可接收输入并执行的 Pregel 实例。

这篇文章将带你从宏观视角理解该运行时的核心原理，并提供直接使用 Pregel 构建应用程序的具体指南。

> **背景提示**：Pregel 这个名字来源于 Google 的 Pregel 算法，这是一种用于图结构大规模并行计算的高效方法。

---

## 一、 运行机制总览 (Overview)

在 LangGraph 中，Pregel 架构将 **“执行者（Actors）”** 和 **“通道（Channels）”** 结合到了一个应用程序中。执行者从通道读取数据，并将处理后的数据写入通道。

Pregel 遵循“大批量同步并行（Bulk Synchronous Parallel）”模型，将应用程序的执行组织成多个**步骤（Steps）**。每一个步骤都严格包含以下三个阶段：

1. **计划（Plan）**：确定在当前步骤中需要执行哪些执行者。例如，在第一步中，系统会选择那些订阅了特殊“输入通道”的执行者；在随后的步骤中，则会选择订阅了“上一步中被更新过的通道”的执行者。
2. **执行（Execution）**：并行运行所有被选中的执行者，直到它们全部完成、或者其中一个失败、又或者达到了超时限制。**在这个阶段，任何对通道的更新操作，在进入下一个步骤之前，对执行者都是不可见的。**
3. **更新（Update）**：使用执行者在本步骤中写入的值，统一更新对应的通道。

系统会不断重复上述流程，直到没有新的执行者被选中执行，或者达到了最大步数限制为止。

---

## 二、 执行者 (Actors)

在底层，一个执行者（Actor）就是一个 `PregelNode`。它的职责是订阅通道、从中读取数据，并将数据写入通道。你可以把它看作是 Pregel 算法中的计算节点。所有的 `PregelNode` 都实现了 LangChain 的标准 `Runnable` 接口。

---

## 三、 数据通道 (Channels)

通道（Channels）专门用于在执行者（`PregelNodes`）之间进行通信。每个通道都拥有自己的：
*   **值类型（Value type）**
*   **更新类型（Update type）**
*   **更新函数（Update function）** —— 接收一系列的更新操作，并据此修改通道内存储的值。

通道可以用来将数据从一个工作链发送到另一个工作链，或者在未来的步骤中将数据发送给工作链自身。LangGraph 提供了以下几种核心通道类型：

### 1. LastValue（默认通道）
`LastValue` 是默认的通道类型。它只会存储最后一次写入的值，并直接覆盖之前的任何旧值。通常用于处理输入和输出值，或者在相邻的步骤之间传递数据。
```python
from langgraph.channels import LastValue

channel: LastValue[int] = LastValue(int)
```

### 2. Topic（主题通道）
`Topic` 是一种可配置的发布/订阅（PubSub）通道，非常适合在执行者之间发送多个值，或者跨步骤累积输出。它可以被配置为对值进行去重，或者累积在一次运行中写入的所有值。
```python
from langgraph.channels import Topic

# 跨步骤累积所有写入的值
channel: Topic[str] = Topic(str, accumulate=True)
```

### 3. BinaryOperatorAggregate（二元操作聚合通道）
该通道存储一个持久化的值，每次有新的更新时，它会通过应用一个“二元操作符（Binary Operator）”将当前值与新值结合起来。非常适合用于跨步骤计算持续变化的聚合数据。
```python
import operator
from langgraph.channels import BinaryOperatorAggregate

# 持续求和：每次写入都会加到当前总值上
total = BinaryOperatorAggregate(int, operator.add)
```

### 4. DeltaChannel (增量通道 - Beta特性)
> **注意**：`DeltaChannel` 需要 `langgraph>=1.2` 且目前处于 Beta 阶段，API 在未来版本中可能会发生变化。

与存储完整累积值的通道不同，`DeltaChannel` 在每一步**只存储增量（Delta）**。
对于那些**写入频繁且数据量随时间不断膨胀的通道**（例如：长时间运行的对话线程中的消息列表），这种机制极其有效。如果没有增量存储，系统在每次创建检查点（checkpoint）时，都不得不将整个长列表重新序列化一遍；而有了 `DeltaChannel`，每次只需存储当前步骤新写入的消息。

**何时使用？** 
如果你发现某个通道的检查点数据大小，随着对话线程的变长而呈“线性增长”，那么 `DeltaChannel` 将是你的完美选择。

使用方法与普通的 `Annotated` 归约器完全一致：
```python
from typing import Annotated, Sequence
from typing_extensions import TypedDict
from langgraph.channels import DeltaChannel

def my_reducer(state: list[str], writes: Sequence[list[str]]) -> list[str]:
    result = list(state)
    for write in writes:
        result.extend(write)
    return result

class State(TypedDict):
    messages: Annotated[list[str], DeltaChannel(my_reducer)]
```

---

## 四、 DeltaChannel 的批量归约器要求 (Bulk reducer requirement)

传递给 `DeltaChannel` 的归约器是一个**批量归约器（Bulk reducer）**：在一次调用中，它会接收当前的状态以及当前步骤的**所有写入序列**，而不是像标准归约器那样进行两两比对。这与在 `StateGraph` 中与 `Annotated` 配合使用的“单键归约器”不同（后者每个更新调用一次）。

**核心要求：必须满足结合律（Associative/Batching-invariant）**
```python
reducer(reducer(state, [xs]), [ys]) == reducer(state, [xs, ys])
```
如果你的归约器不满足结合律，那么在跨步骤分批写入时，重构出来的状态可能会有所不同，导致行为不一致。

**注意：归约器是在重构时运行，而不是在写入时运行。**
与 `BinaryOperatorAggregate`（写入时立即调用归约器，并将合并后的结果序列化进检查点）不同，`DeltaChannel` 只有在需要从持久化存储的写入记录中**重建（rebuilt）**通道值时，才会调用归约器。序列化的只有原始的每步写入数据。归约器仅在发生读取、被下一步的执行者调用、或历史回放时执行。

**设计批量归约器的 3 个实战铁律：**
1. **必须是纯函数 (Pure function)**：它只能依赖 `(state, writes)`。不要在里面引入副作用、随机数或读取现实时钟（如 `uuid.uuid4()`，`datetime.now()`）。因为它们在每次重构时都会执行，回放时会产生不同的结果，且不会被固化在持久化写入中。
2. **不要依赖对输入写入数据的修改**：如果你在归约器内部修改了一个写入对象（比如为没有 ID 的项目分配一个固定 ID），这个修改只存在于重构出的值里。持久化存储的依然是原始形状的数据，下一次重构时它依然是没有 ID 的。
3. **在上游绑定身份与元数据**：如果下游代码需要在多轮对话中通过 ID 引用某个对象（用于更新或删除），请在将值写入通道**之前**分配该 ID，绝对不要在归约器内部进行。

**最常用的两种批量归约器示例：**
```python
from typing import Any, Sequence

# 列表：按顺序追加所有写入
def list_reducer(state: list[Any], writes: Sequence[list[Any]]) -> list[Any]:
    result = list(state)
    for write in writes:
        result.extend(write)
    return result

# 字典：合并所有写入，遇到键冲突时“最后的写入生效”
def dict_reducer(
    state: dict[str, Any], writes: Sequence[dict[str, Any]]
) -> dict[str, Any]:
    result = dict(state)
    for write in writes:
        result.update(write)
    return result
```
这两个函数都满足结合律：逐个批次应用与一次性合并所有批次，产生的结果是完全相同的。

### 通过 snapshot_frequency 限制读取延迟
如果不使用快照，读取一个 `DeltaChannel` 的值需要重放完整的写入历史——对于一个有 N 步的线程来说，时间复杂度是 O(N)。
通过设置 `snapshot_frequency=K`，系统每隔 K 个 pregel 步骤就会写入一个完整的快照，从而将读取深度的延迟限制在最多 K 步之内：
```python
class State(TypedDict):
    messages: Annotated[
        list[str],
        DeltaChannel(my_reducer, snapshot_frequency=5),
    ]
```
`snapshot_frequency` 越高，存储开销越低，但读取延迟增加。较低的值能更严格地控制延迟，但代价是检查点体积变大。如果设为 `None`（默认值）则完全跳过快照——这在读取操作很少或者线程很短时非常合适。

### 版本兼容性与回滚注意事项
* **禁止切换类型**：强烈不建议将一个持久化的通道从 `DeltaChannel` 改回非增量通道。它们在检查点中的编码方式完全不同，随意更改会导致现有线程的状态重构不完整或出错。在线程的整个生命周期内，请保持通道定义稳定。如有必要，请在更改前将线程迁移至新表示，或废弃旧线程开启新线程。
* **不支持回滚**：不支持回滚到没有 `DeltaChannel` 功能的 LangGraph 版本。`langgraph>=1.2` 采用了新的格式写入增量检查点，旧版本无法读取。一旦某线程使用了 `DeltaChannel`，降级框架将导致这些检查点不可读。如果必须回滚，请在降级前使用 `delta-channel-dump` 恢复脚本迁移受影响的线程，或直接将其废弃。

---

## 五、 直接调用 Pregel API 示例

虽然绝大多数用户会通过 `StateGraph` API 或 `@entrypoint` 装饰器与 Pregel 交互，但你依然可以直接操作 Pregel 底层 API。

以下示例演示了 Pregel API 的用法（涵盖了 Single node 模式的设计，其他包括 Multiple nodes, Topic, BinaryOperatorAggregate, Cycle 等模式也可同理扩展）：

```python
from langgraph.channels import EphemeralValue
from langgraph.pregel import Pregel, NodeBuilder

# 单节点示例
node1 = (
    NodeBuilder().subscribe_only("a")
    .do(lambda x: x + x)
    .write_to("b")
)

app = Pregel(
    nodes={"node1": node1},
    channels={
        "a": EphemeralValue(str),
        "b": EphemeralValue(str),
    },
    input_channels=["a"],
    output_channels=["b"],
)

app.invoke({"a": "foo"})
# 输出: {'b': 'foofoo'}
```

---

## 六、 高级抽象 API (High-level API)

LangGraph 提供了两种创建 Pregel 应用程序的高级 API：**StateGraph (Graph API)** 和 **Functional API**。

### StateGraph (Graph API) 应用实例
`StateGraph` 是一个更高级别的抽象，极大地简化了 Pregel 应用的创建过程。它允许你直观地定义节点和边的图结构。当你调用编译方法时，API 会在后台自动为你生成 Pregel 应用程序。

```python
from typing import TypedDict
from langgraph.constants import START
from langgraph.graph import StateGraph

class Essay(TypedDict):
    topic: str
    content: str | None
    score: float | None

def write_essay(essay: Essay):
    return {
        "content": f"Essay about {essay['topic']}",
    }

def score_essay(essay: Essay):
    return {
        "score": 10
    }

builder = StateGraph(Essay)
builder.add_node(write_essay)
builder.add_node(score_essay)
builder.add_edge(START, "write_essay")
builder.add_edge("write_essay", "score_essay")

# 编译图结构。
# 这将返回一个完整的 Pregel 实例。
graph = builder.compile()
```

编译后的 Pregel 实例将关联一系列节点和通道。你可以通过打印它们来检查底层结构：

**打印节点：**
```python
print(graph.nodes)
```
输出结果类似如下：
```python
{'__start__': <langgraph.pregel.read.PregelNode at 0x7d05e3ba1810>,
 'write_essay': <langgraph.pregel.read.PregelNode at 0x7d05e3ba14d0>,
 'score_essay': <langgraph.pregel.read.PregelNode at 0x7d05e3ba1710>}
```

**打印通道：**
```python
print(graph.channels)
```
你将看到框架自动为你创建的数据流转通道：
```python
{'topic': <langgraph.channels.last_value.LastValue at 0x7d05e3294d80>,
 'content': <langgraph.channels.last_value.LastValue at 0x7d05e3295040>,
 'score': <langgraph.channels.last_value.LastValue at 0x7d05e3295980>,
 '__start__': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e3297e00>,
 'write_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e32960c0>,
 'score_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e2d8ab80>,
 'branch:__start__:__self__:write_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e32941c0>,
 'branch:__start__:__self__:score_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e2d88800>,
 'branch:write_essay:__self__:write_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e3295ec0>,
 'branch:write_essay:__self__:score_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e2d8ac00>,
 'branch:score_essay:__self__:write_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e2d89700>,
 'branch:score_essay:__self__:score_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e2d8b400>,
 'start:write_essay': <langgraph.channels.ephemeral_value.EphemeralValue at 0x7d05e2d8b280>}
```




# 什么情况下需要使用Pregel
这是一个非常好的问题！

简单来说：**对于 99% 的普通开发者，在开发常规的 AI 智能体（Agent）或业务工作流时，永远都不需要直接使用 `Pregel` 这种底层接口。** 你只需要用 `StateGraph`（自动挡）就足够了。

但是，当你的业务复杂到一定程度，`StateGraph` 这套“自动挡”开始显得笨重、卡顿或者不满足特定逻辑时，你就需要打开引擎盖，去调用 `Pregel`、`Topic` 或 `DeltaChannel` 这些“手动挡”底层接口。

通常在以下 **4 种极端的业务场景** 下，才会需要用到这些底层能力：

### 1. 遭遇严重的“性能与存储瓶颈”（需要 `DeltaChannel`）
*   **痛点**：在默认的 `StateGraph` 中，只要状态（State）更新，系统就会把**完整的状态**序列化并存入数据库（做检查点）。假设你的 AI 智能体在进行一场长达几万字的深度交流，到了第 100 轮对话时，系统为了存这 1 句新回复，不得不把前面 99 轮的几万字再完整存一遍。这会导致数据库瞬间被撑爆，读写极度缓慢（O(N) 的开销）。
*   **底层出马**：这时候你需要引入底层的 `DeltaChannel`（增量通道）。它会告诉底层引擎：“每次别全存，**只存增量（只存最新说的那句话）**”。这能让长文本处理的性能得到质的飞跃。

### 2. 传递超大文件或“阅后即焚”的临时数据（需要 `EphemeralValue`）
*   **痛点**：在 `StateGraph` 里，所有写进 State 的东西都会被持久化保存。假设节点 A 生成了一个 50MB 的高清图片矩阵或者临时缓存，它只是想顺手递给节点 B 处理一下，处理完就没用了。如果塞进 State，这 50MB 垃圾数据就会被永远留在数据库的检查点里。
*   **底层出马**：你可以直接使用底层的 `EphemeralValue`（瞬态/短暂通道）。它的特性是**“阅后即焚”**。数据从 A 传给 B 后，一旦这步跑完，数据就从内存彻底消失，绝对不会弄脏你的数据库。

### 3. 需要纯粹的“发布/订阅 (Pub-Sub)”广播模式（需要 `Topic`）
*   **痛点**：`StateGraph` 是一种“流程图”模式（A 执行完交给 B）。但有时候，你的业务是“事件驱动”的。比如节点 A 是一个监控程序，它这一秒钟内发现了 5 个异常报警，它希望把这 5 个报警同时“广播”出去，谁感兴趣谁来接。
*   **底层出马**：`StateGraph` 很难优雅地表达这种“一生多、随机触发”的逻辑。此时你需要使用 `Topic` 通道。它就像一个消息队列（Kafka），节点 A 疯狂往 Topic 里扔数据，其他多个节点可以随时订阅并消化这些数据。

### 4. 你想开发一个“自己的 LangGraph”（造轮子）
*   **痛点**：你觉得 LangGraph 的 `StateGraph` 写法太啰嗦，或者它的状态机模型不符合你们公司的业务直觉。你希望开发一套属于自己公司的 AI 编排框架（比如开发一个类似 CrewAI 或 AutoGen 的新框架）。
*   **底层出马**：因为 `StateGraph` 本质上只是包装了 `Pregel` 的一层皮，你可以完全抛弃 `StateGraph`，直接调用 `Pregel` 引擎，基于它的大批量同步并行（BSP）算法，去自定义一套全新的节点流转规则和语法糖。

---

### 总结打个比方
*   **`StateGraph` (高级 API)**：就像是一套**精装修的商品房**，水电网都给你铺好了，你直接拎包入住，填填逻辑就能跑起来，适合绝大多数人。
*   **`Pregel`、`Channels` (底层 API)**：就像是**钢筋、水泥和下水管道**。普通人不需要直接买水泥建房子，但如果有一天你要建一栋造型奇特、要求抗 10 级地震的超级大厦（极致的性能优化、极其复杂的异步事件流），你就必须跳出商品房的限制，亲自去拌水泥。