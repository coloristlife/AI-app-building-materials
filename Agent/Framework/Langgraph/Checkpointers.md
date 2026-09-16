# 深入理解 LangGraph Checkpointers：状态持久化与容错执行全指南
https://docs.langchain.com/oss/python/langgraph/checkpointers

在构建复杂的 AI 代理（Agents）和工作流时，如何保存和管理每一步的状态是一个核心问题。LangGraph 的 Checkpointers（检查点机制）正为此而生，它能在每一步操作中将图（Graph）的状态作为检查点保存下来，从而实现持久化、人类介入循环（human-in-the-loop）以及容错执行。

> **提示**：如果您使用的是 Agent Server，它会自动在后台处理所有的检查点和持久化基础设施，您无需手动配置。同时，您可以通过 LangSmith 追踪状态，调试代理在不同会话中的恢复情况。

以下是全面了解和使用 LangGraph Checkpointers 的详细指南。

---

## 为什么要使用 Checkpointers？

Checkpointers 是实现以下高级特性的必备组件：

1. **让人类介入循环 (Human-in-the-loop)**：允许人类审查、中断和批准工作流步骤。这就要求人们能够在任何时间点查看图的状态，并且在做出状态更新后，图还能继续恢复执行。
2. **记忆功能 (Memory)**：在多次交互（如对话）之间保留记忆。后续的所有消息都会发送到同一个“线程”中，系统借此保留以往对话的记忆。
3. **时间旅行 (Time travel)**：允许用户回放之前执行的步骤，用于审查或调试。此外，它还能让你在任意的检查点上“分叉”（fork）状态，去探索不同的执行轨迹。
4. **容错能力 (Fault-tolerance)**：提供错误恢复机制。如果在一个“超步”（super-step）中有一个或多个节点发生故障，你可以从上一个成功的步骤重新启动图。
5. **挂起的写入 (Pending writes)**：当节点在给定的超步中途执行失败时，LangGraph 会存储同一超步中其他成功节点的挂起写入。当你重新恢复图的执行时，那些已经成功的节点不需要再次运行。

---

## 核心概念

### 1. 线程 (Threads)
线程是 Checkpointer 为每个保存的检查点分配的唯一 ID 或标识符。它包含了在一系列运行中累积的状态。当运行发生时，底层的图状态会被持久化到该线程。

在启用 Checkpointer 调用图时，必须在配置（config）的 `configurable` 部分指定 `thread_id`：

```python
{"configurable": {"thread_id": "1"}}
```

你可以检索线程的当前状态和历史状态。为了持久化，必须在执行之前创建好线程。由于 Checkpointer 使用 `thread_id` 作为存储和检索的主键，如果没有它，系统将无法保存状态或在中断后恢复执行。

### 2. 检查点 (Checkpoints)
线程在特定时间点的状态被称为检查点。它是每次“超步”时保存的图状态快照，在代码中表现为 `StateSnapshot` 对象。

### 3. 超步 (Super-steps)
LangGraph 会在每个“超步”边界创建一个检查点。所谓超步，是图的单次“滴答”（tick），在这一步计划执行的所有节点都会运行（可能并行）。

例如，在 `START -> A -> B -> END` 的顺序图中，对于 input、节点 A 和 节点 B 都有独立的超步——每个超步完成后都会生成一个检查点。

>到底什么是“超步 (Super-step)”？
>我们可以把图的执行过程想象成**回合制游戏**，或者**时钟的“滴答（Tick）”声**。
>
   每一次“滴答”（即一个超步），LangGraph 都会做以下几件事：
>
>1. **盘点**：看看当前状态下，有哪些节点是“准备就绪，该轮到它执行了”的。
  >  
>2. **执行**：让所有准备就绪的节点开始工作（如果同时有多个节点，它们会**并行**工作）。
  >  
>3. **结算**：等待这一批节点**全部**执行完毕，收集它们的输出。
>    
>4. **存档**：把收集到的输出更新到总状态中，并**拍下一张快照（生成一个检查点 Checkpoint）**。 
>
> 因此，**超步的本质是图的一次“状态结算与存档”**。无论这个超步里跑了一个节点还是十个并行节点，只要它们是在同一个“回合”里被触发的，它们就同属一个超步，并在结束时共同生成**一个**检查点。

理解超步对于“时间旅行”非常重要，因为你只能从检查点（即超步边界）恢复执行。除了完整的超步检查点，LangGraph 还会持久化节点（任务）级别的写入操作：
- 当一个超步内的节点完成时，它的输出会被写入 `checkpoint_writes` 表。
- 这些每个任务的写入操作是实现**容错**和**挂起写入恢复**的关键。如果同一步骤的其他节点失败，成功的节点结果已被持久化，恢复时无需重复计算。

**示例：简单图生成了哪些检查点**

```python
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.runnables import RunnableConfig
from typing import Annotated
from typing_extensions import TypedDict
from operator import add

class State(TypedDict):
    foo: str
    bar: Annotated[list[str], add]

def node_a(state: State):
    return {"foo": "a", "bar": ["a"]}

def node_b(state: State):
    return {"foo": "b", "bar": ["b"]}

workflow = StateGraph(State)
workflow.add_node(node_a)
workflow.add_node(node_b)
workflow.add_edge(START, "node_a")
workflow.add_edge("node_a", "node_b")
workflow.add_edge("node_b", END)

checkpointer = InMemorySaver()
graph = workflow.compile(checkpointer=checkpointer)

config: RunnableConfig = {"configurable": {"thread_id": "1"}}
graph.invoke({"foo": "", "bar":[]}, config)
```
运行该图后，将严格生成 4 个检查点：
1. **空检查点**：`START` 作为下一个要执行的节点。
2. **带用户输入的检查点**：`{'foo': '', 'bar': []}`，`node_a` 作为下一节点。
3. **带 node_a 输出的检查点**：`{'foo': 'a', 'bar': ['a']}`，`node_b` 作为下一节点。
4. **带 node_b 输出的检查点**：`{'foo': 'b', 'bar': ['a', 'b']}`，没有下一节点需要执行。
*(注意：因为 `bar` 频道配置了加法（add）聚合器，它的值包含了两个节点的输出汇总。)*

### 4. 检查点命名空间 (Checkpoint namespace)
每个检查点都有一个 `checkpoint_ns` 字段，用于标识它属于哪一个图或子图：
- `""`（空字符串）：该检查点属于父（根）图。
- `"node_name:uuid"`：属于子图。对于多层嵌套的子图，命名空间会使用 `|` 拼接（如 `"outer_node:uuid|inner_node:uuid"`）。

你可以在节点内部通过 config 获取命名空间：
```python
from langchain_core.runnables import RunnableConfig

def my_node(state: State, config: RunnableConfig):
    checkpoint_ns = config["configurable"]["checkpoint_ns"] 
    # 父图为 ""，子图为 "node_name:uuid"
```

---

## 获取与更新状态

### 获取最新状态
使用 `graph.get_state(config)` 传入包含 `thread_id` 的配置，可以获取图的最新状态。如果配置中提供了 `checkpoint_id`，则返回对应版本的检查点快照。

```python
# 获取最新状态快照
config = {"configurable": {"thread_id": "1"}}
graph.get_state(config)

# 获取特定 checkpoint_id 的状态快照
config = {"configurable": {"thread_id": "1", "checkpoint_id": "1ef663ba-28fe-6528-8002-5a559208592c"}}
graph.get_state(config)
```

输出的 `StateSnapshot` 对象长这样：
```python
StateSnapshot(
    values={'foo': 'b', 'bar': ['a', 'b']},
    next=(),
    config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28fe-6528-8002-5a559208592c'}},
    metadata={'source': 'loop', 'writes': {'node_b': {'foo': 'b', 'bar': ['b']}}, 'step': 2},
    created_at='2024-08-29T19:19:38.821749+00:00',
    parent_config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f9-6ec4-8001-31981c2c39f8'}},
    tasks=()
)
```

### StateSnapshot 字段全解
| 字段 | 类型 | 描述 |
| :--- | :--- | :--- |
| `values` | dict | 该检查点处的状态频道值。 |
| `next` | tuple[str, ...] | 接下来要执行的节点名称。为空 `()` 表示图已执行完毕。 |
| `config` | dict | 包含 `thread_id`、`checkpoint_ns` 和 `checkpoint_id`。 |
| `metadata` | dict | 执行元数据。包含 `source`（"input"、"loop" 或 "update"）、`writes`（节点输出），以及 `step`（超步计数器）。 |
| `created_at`| str | ISO 8601 格式的时间戳，表示检查点创建时间。 |
| `parent_config`| dict \| None | 上一个检查点的配置。第一个检查点为 None。 |
| `tasks` | tuple[PregelTask, ...] | 此步骤要执行的任务。每个任务包含 `id`、`name`、`error`、`interrupts` 以及可选的 `state`（使用 subgraphs=True 时的子图快照）。 |

### 获取状态历史
调用 `graph.get_state_history(config)` 可以获取线程的历史记录。返回的列表按时间**倒序排列**（最新的状态排在第一位）。

```python
config = {"configurable": {"thread_id": "1"}}
list(graph.get_state_history(config))
```
返回结果示例完整再现了该线程所有的经历步骤：
```python
[
    StateSnapshot(
        values={'foo': 'b', 'bar': ['a', 'b']},
        next=(),
        config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28fe-6528-8002-5a559208592c'}},
        metadata={'source': 'loop', 'writes': {'node_b': {'foo': 'b', 'bar': ['b']}}, 'step': 2},
        created_at='2024-08-29T19:19:38.821749+00:00',
        parent_config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f9-6ec4-8001-31981c2c39f8'}},
        tasks=(),
    ),
    StateSnapshot(
        values={'foo': 'a', 'bar': ['a']},
        next=('node_b',),
        config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f9-6ec4-8001-31981c2c39f8'}},
        metadata={'source': 'loop', 'writes': {'node_a': {'foo': 'a', 'bar': ['a']}}, 'step': 1},
        created_at='2024-08-29T19:19:38.819946+00:00',
        parent_config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f4-6b4a-8000-ca575a13d36a'}},
        tasks=(PregelTask(id='6fb7314f-f114-5413-a1f3-d37dfe98ff44', name='node_b', error=None, interrupts=()),),
    ),
    StateSnapshot(
        values={'foo': '', 'bar': []},
        next=('node_a',),
        config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f4-6b4a-8000-ca575a13d36a'}},
        metadata={'source': 'loop', 'writes': None, 'step': 0},
        created_at='2024-08-29T19:19:38.817813+00:00',
        parent_config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f0-6c66-bfff-6723431e8481'}},
        tasks=(PregelTask(id='f1b14528-5ee5-579c-949b-23ef9bfbed58', name='node_a', error=None, interrupts=()),),
    ),
    StateSnapshot(
        values={'bar': []},
        next=('__start__',),
        config={'configurable': {'thread_id': '1', 'checkpoint_ns': '', 'checkpoint_id': '1ef663ba-28f0-6c66-bfff-6723431e8481'}},
        metadata={'source': 'input', 'writes': {'foo': ''}, 'step': -1},
        created_at='2024-08-29T19:19:38.816205+00:00',
        parent_config=None,
        tasks=(PregelTask(id='6d27aa2e-d72b-5504-a36f-8620e54a76dd', name='__start__', error=None, interrupts=()),),
    )
]
```

### 查找特定检查点
你可以通过过滤列表来找到满足条件的检查点：
```python
history = list(graph.get_state_history(config))

# 查找某个特定节点执行前的检查点
before_node_b = next(s for s in history if s.next == ("node_b",))

# 通过步数(step)查找检查点
step_2 = next(s for s in history if s.metadata["step"] == 2)

# 查找由 update_state 创建的检查点
forks = [s for s in history if s.metadata["source"] == "update"]

# 查找发生中断的检查点
interrupted = next(
    s for s in history if s.tasks and any(t.interrupts for t in s.tasks)
)
```

### 重放与更新状态
- **重放 (Replay)**：带上过去的 `checkpoint_id` 调用图，之前的节点将被跳过（因为结果已保存），而检查点之后的节点会重新执行，包括所有的 LLM 调用、API 请求或中断，这些在重放期间都会强制重新触发。
- **更新状态 (Update state)**：使用 `update_state` 不会修改原始检查点，而是创建一个包含了更新值的新检查点。这等同于节点发出的更新，配置了聚合器（reducer）的频道会累加值而不是覆盖。你可以使用 `as_node` 指定该更新等同于由哪个节点发出，从而影响图接下来的执行逻辑。

---

## 性能与架构进阶配置

### 1. 持久化模式 (Durability modes)
LangGraph 提供了三种持久化模式，供你在性能和数据一致性间做权衡：

```python
graph.stream(
    {"input": "test"},
    durability="sync"
)
```

从最低到最高持久性排列：
- `"exit"`：只在图执行退出时持久化（成功、出错或由于交互中断时退出）。性能最好，但不保存中间状态，进程崩溃等系统故障会导致中间状态无法恢复。
- `"async"`：在下一步执行时异步持久化。提供良好的性能和持久化，但在执行期间崩溃有小概率丢失尚未写入的检查点。
- `"sync"`：在下一步开始前同步保存。确保每一个检查点写入后才往下走，拥有最高持久性，但附带一定的性能开销。

### 2. 优化检查点存储
默认情况下，检查点会在每个超步中保存所有状态频道的**完整值**。对于累积大量数据的长期线程（比如多轮对话），存储体积会迅速膨胀。
引入 `DeltaChannel`（Beta 功能，需 `langgraph>=1.2`），可以将大量追加写入频道的更新改为仅存储**增量 (Deltas)**，从而大幅降低检查点的存储占用。

### 3. Checkpointer 核心库推荐
通过提供不同底层存储引擎的单独库来实现：
- `langgraph-checkpoint`：基础接口库（含实验用的 `InMemorySaver`），默认附带在 LangGraph 中。
- `langgraph-checkpoint-sqlite`：基于 SQLite（`SqliteSaver` / `AsyncSqliteSaver`），极其适合实验和本地工作流。需单独安装。
- `langgraph-checkpoint-postgres`：基于 Postgres（`PostgresSaver` / `AsyncPostgresSaver`），用于 LangSmith 等高级生产环境。需单独安装。
- `langchain-azure-cosmosdb`：基于 Azure Cosmos DB for NoSQL，提供强悍的同步/异步操作和 Microsoft Entra ID 验证支持，Azure 生态首选。需单独安装。

### 4. 接口 (Checkpointer interface)
所有的 Checkpointer 都遵循 `BaseCheckpointSaver` 协议并实现了以下方法：
- `.put`：存储检查点及其配置与元数据。
- `.put_writes`：存储关联该检查点的中间写入（即挂起的写入）。
- `.get_tuple`：为特定配置提取检查点元组以填充 `StateSnapshot`。
- `.list`：提取匹配过滤条件的检查点列表。

如果用 `.ainvoke` 等进行异步调用，Checkpointer 将使用其对应的异步版本方法（`.aput`, `.aput_writes` 等）。

### 5. 序列化器 (Serializer)
Checkpointer 保存图状态时，需要使用序列化器处理数据。
LangGraph 提供了 `JsonPlusSerializer` 作为默认选项，它可以轻松应对各种类型（LangChain/LangGraph 基本类型、datetimes, enums 等）。

**使用 Pickle 回退：**
如果遇到默认的 msgpack / JSON 不支持的对象（比如 Pandas dataframes），可以使用 `pickle_fallback` 开启 Pickle 处理：
```python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

# ... Define the graph ...
graph.compile(
    checkpointer=InMemorySaver(serde=JsonPlusSerializer(pickle_fallback=True))
)
```

### 6. 加密状态 (Encryption)
你可以加密所有的持久化状态，只需给实现 Checkpointer 时传入 `EncryptedSerializer`。
最简单的做法是从环境变量 `LANGGRAPH_AES_KEY` 读取 AES 密钥：

**SQLite 示例：**
```python
import sqlite3
from langgraph.checkpoint.serde.encrypted import EncryptedSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

serde = EncryptedSerializer.from_pycryptodome_aes() # 自动读取 LANGGRAPH_AES_KEY
checkpointer = SqliteSaver(sqlite3.connect("checkpoint.db"), serde=serde)
```

**Postgres 示例：**
```python
from langgraph.checkpoint.serde.encrypted import EncryptedSerializer
from langgraph.checkpoint.postgres import PostgresSaver

serde = EncryptedSerializer.from_pycryptodome_aes()
checkpointer = PostgresSaver.from_conn_string("postgresql://...", serde=serde)
checkpointer.setup()
```
*(在 LangSmith 上运行只要提供此环境变量就会自动启用加密。也可以通过实现 `CipherProtocol` 扩展使用其他的加密方案。)*

---

## 构建自定义 Checkpointer

如果你正在为自定义的存储后端编写 Checkpointer，建议使用自带的一致性测试套件来验证所有基础方法及 Delta 通道扩展能力的实现。

### 架构概览
LangGraph 的持久化层建立在两层存储抽象之上：
1. **Checkpoints 表**：每个超步一行；存储序列化后的图状态（`channel_values`, `channel_versions`, `versions_seen`）并链接到父级检查点。
2. **Writes 表**：在一个超步中每个节点输出一行；存储链接到对应检查点的 `(task_id, channel, value)` 写入记录。

你的 Checkpointer 需管理这两张表：用 `put` 写检查点行，`put_writes` 写节点输出行，`get_tuple` 则是将两者读取出来组装成一个 `CheckpointTuple`。

### 基础契约 (Base contract)
自定义时需继承 `BaseCheckpointSaver` 及其规定的五个必须方法。如果遗漏会抛出 `NotImplementedError`：

```python
from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig

from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    # ...
```

*(在此基础上完成相应的存储协议，便可自建最适合自身企业基础架构的 LangGraph 持久化支持！)*