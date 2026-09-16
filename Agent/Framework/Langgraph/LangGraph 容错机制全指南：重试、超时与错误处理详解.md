https://docs.langchain.com/oss/python/langgraph/fault-tolerance

在构建基于 LangGraph 的复杂应用时，当节点运行失败（无论是外部 API 响应缓慢、短暂的网络错误，还是未处理的异常），系统该如何应对？LangGraph 为我们提供了三种强大且可组合的响应机制：

1. **重试（Retries）**：根据异常类型和退避（backoff）设置，自动重新运行失败的尝试。
2. **超时（Timeouts）**：限制单次尝试的最大运行时间。
3. **错误处理（Error handling）**：在所有重试耗尽后，执行自定义的恢复函数。

您可以通过 `set_node_defaults` 为所有节点一次性配置这些机制，无需在每次调用 `add_node` 时重复编写。这些机制按固定的执行顺序协同工作：当一次节点尝试抛出任何异常时（包括超时引发的 `NodeTimeoutError`），系统首先由**重试策略**决定是否重试；只有在所有重试次数均已耗尽后，**错误处理程序**才会介入运行。若您希望在超级步（superstep）边界干净利落地停止并在稍后恢复，请参考本文末尾的“优雅关闭（Graceful shutdown）”部分。

> **💡 注意：** 单节点维度的超时设置和错误处理程序需要 `langgraph>=1.2` 版本支持。

**执行逻辑流参考：**
- 节点尝试开始 -> 运行节点 -> **若成功**，则继续执行图的后续部分。
- **若抛出异常（包含 `NodeTimeoutError`）**：
  1. 检查 `retry_policy` 是否匹配？
  2. 若匹配且**有剩余尝试次数** -> 重新开始尝试。
  3. 若重试次数**已耗尽或未配置** -> 检查是否配置了 `error_handler`（错误处理程序）？
  4. 若配置了 `error_handler` -> 调用该处理程序并传入 `NodeError`，更新状态并通过 Command 进行路由。
  5. 若未配置 `error_handler` -> 异常向外层冒泡抛出。

---

## 一、重试机制（Retries）

重试策略可根据异常类型和时间退避设置，自动重新执行失败的节点。使用时，只需将 `retry_policy=` 参数传递给 `add_node`：

```python
from langgraph.types import RetryPolicy

builder.add_node(
    "call_api", 
    call_api, 
    retry_policy=RetryPolicy(max_attempts=3),
)
```

### 1. 默认行为
默认情况下，`retry_on` 使用的是 `default_retry_on` 逻辑，它会对除了以下异常及其子类之外的任何异常进行重试：
- `ValueError`
- `TypeError`
- `ArithmeticError`
- `ImportError`
- `LookupError`
- `NameError`
- `SyntaxError`
- `RuntimeError`
- `ReferenceError`
- `StopIteration`
- `StopAsyncIteration`
- `OSError`

对于常用的 HTTP 库（如 `requests` 和 `httpx`）抛出的异常，它仅会在遇到 5xx 服务器错误状态码时触发重试。此外，默认情况下 `NodeTimeoutError` 也是会被重试的。

### 2. 参数配置
`RetryPolicy` 支持以下参数配置：

| 参数名                | 类型                                                                            | 默认值                | 描述说明                           |
| ------------------ | ----------------------------------------------------------------------------- | ------------------ | ------------------------------ |
| `max_attempts`     | `int`                                                                         | 3                  | 最大尝试次数（包含首次尝试）。                |
| `initial_interval` | `float`                                                                       | 0.5                | 第一次重试前的等待时间（秒）。                |
| `backoff_factor`   | `float`                                                                       | 2.0                | 每次重试后应用于间隔时间的乘数。               |
| `max_interval`     | `float`                                                                       | 128.0              | 重试间隔的最大时间（秒）。                  |
| `jitter`           | `bool`                                                                        | True               | 为间隔时间添加随机抖动。                   |
| `retry_on`         | `type[Exception] \| Sequence[type[Exception]] \| Callable[[Exception], bool]` | `default_retry_on` | 指定需要重试的异常，或返回 True 以进行重试的判断函数。 |

### 3. 自定义重试逻辑
您可以向 `retry_on` 传递一个可调用函数或指定的异常类型。通过导入 `default_retry_on` 可以轻松扩展默认行为：

```python
from langgraph.types import RetryPolicy, default_retry_on

def custom_retry_on(exc: BaseException) -> bool:
    if isinstance(exc, MyCustomError):
        return False
    return default_retry_on(exc)

builder.add_node(
    "call_api", 
    call_api, 
    retry_policy=RetryPolicy(max_attempts=3, retry_on=custom_retry_on),
)
```

### 4. 检查重试状态
您可以在节点内部通过执行信息来检查当前的尝试次数（attempt number）。当主要的 API 调用一直失败时，这对于切换到备用方案（fallback）非常有用：

```python
from langgraph.graph import StateGraph, START, END
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy
from typing_extensions import TypedDict

class State(TypedDict):
    result: str

def my_node(state: State, runtime: Runtime) -> State:
    if runtime.execution_info.node_attempt > 1:
        return {"result": call_fallback_api()}
    return {"result": call_primary_api()}

builder = StateGraph(State)
builder.add_node("my_node", my_node, retry_policy=RetryPolicy(max_attempts=3))
builder.add_edge(START, "my_node")
builder.add_edge("my_node", END)
```

`execution_info` 对象暴露了以下字段信息：

| 属性名 | 类型 | 描述说明 |
| --- | --- | --- |
| `node_attempt` | `int` | 当前尝试次数（从 1 开始）。第一次尝试为 1，第一次重试为 2，依此类推。 |
| `node_first_attempt_time` | `float \| None` | 第一次尝试开始时的 Unix 时间戳，在所有重试过程中保持不变。 |
| `thread_id` | `str \| None` | 当前执行的线程 ID。如果没有检查点保护（checkpointer），则为 None。 |
| `run_id` | `str \| None` | 当前执行的 Run ID。如果没有在配置中提供，则为 None。 |
| `checkpoint_id` | `str` | 当前执行的检查点（Checkpoint）ID。 |
| `task_id` | `str` | 当前执行的任务（Task）ID。 |

> **提示：** 即使没有配置重试策略，`execution_info` 也是可用的——此时 `node_attempt` 默认始终为 1。

---

## 二、超时机制（Timeouts）

> *需要 `langgraph>=1.2` 支持。*

`add_node` 上的 `timeout=` 参数能够限制单次节点尝试的最长运行时间。您可以直接传递一个数字（单位秒）、一个 `timedelta` 对象，或者使用 `TimeoutPolicy` 以单独设定运行时间和空闲时间的限制：

```python
from datetime import timedelta
from langgraph.types import TimeoutPolicy

# 简单的挂钟时间上限配置
builder.add_node("call_model", call_model, timeout=60)
builder.add_node("call_model", call_model, timeout=timedelta(minutes=2))

# 分别配置运行限制和空闲限制
builder.add_node(
    "call_model", 
    call_model, 
    timeout=TimeoutPolicy(run_timeout=120, idle_timeout=30),
)
```

> **注意：** 节点超时机制仅适用于异步（async）节点。如果带有超时的同步（sync）节点在编译时被检测到，将被直接拒绝。如果要包装阻塞型 I/O，请在异步节点内部使用 `asyncio.to_thread`。

### 1. 运行超时（Run timeout）
`run_timeout` 是单次尝试的硬性系统挂钟上限时间。无论节点处于何种活动状态，该限制均**不会**被刷新：

```python
from langgraph.types import TimeoutPolicy

builder.add_node(
    "call_model", 
    call_model, 
    timeout=TimeoutPolicy(run_timeout=120),
)
```
当超过该限制时，LangGraph 会抛出 `NodeTimeoutError` 异常，同时清除本次失败尝试期间的所有写入内容，并交由重试策略来决定是否进行重试。

### 2. 空闲超时（Idle timeout）
`idle_timeout` 是一个可因进度而重置的时间上限。它仅在节点在规定时长内未表现出明显的“进度”时才会触发——与 `run_timeout` 不同，只要节点产生进度信号，空闲计时器就会清零重置：

```python
builder.add_node(
    "call_model", 
    call_model, 
    timeout=TimeoutPolicy(idle_timeout=30),
)
```
您可以同时设置 `run_timeout` 和 `idle_timeout`。两者中任何一个最先达到设定值，都会取消当前节点的执行尝试。

### 3. 进度信号（Progress signals）
在默认的 `refresh_on="auto"` 模式下，以下任何一种情况都会重置空闲计时钟：
- 通过 `CONFIG_KEY_SEND` 进行状态写入
- 流输出（通过 yield 生成的异步流块）
- 调度子任务
- 运行时对流写入器的调用（Runtime stream-writer calls）
- 任何由节点或其下级触发的 LangChain 回调事件（如 LLM tokens 生成、工具调用、chain start/end 等）

### 4. 心跳模式（Heartbeat mode）
您可以通过设置 `refresh_on="heartbeat"` 将计时器刷新的依据缩小为仅仅显式调用 `runtime.heartbeat()`。这在您需要定义极其严格的空闲概念，且不希望被下级产生的繁杂信息意外重置计时器时，非常有用：

```python
builder.add_node(
    "call_model", 
    call_model, 
    timeout=TimeoutPolicy(idle_timeout=30, refresh_on="heartbeat"),
)
```

### 5. 手动心跳（Manual heartbeats）
对于那些不会自然发出进度信号的长时间运行工作，您可以调用 `runtime.heartbeat()` 手动重置空闲计时钟：

```python
from langgraph.graph import StateGraph, START, END
from langgraph.runtime import Runtime
from langgraph.types import TimeoutPolicy
from typing_extensions import TypedDict

class State(TypedDict):
    result: str

async def long_running_node(state: State, runtime: Runtime) -> State:
    for batch in fetch_batches():
        process(batch)
        runtime.heartbeat()
    return {"result": "done"}

builder = StateGraph(State)
builder.add_node(
    "long_running_node", 
    long_running_node, 
    timeout=TimeoutPolicy(idle_timeout=30, refresh_on="heartbeat"),
)
builder.add_edge(START, "long_running_node")
builder.add_edge("long_running_node", END)
```
如果您在配置了空闲超时的尝试之外调用 `runtime.heartbeat()`，它只是一个空操作（no-op），因此您可以无条件地随时调用它。

### 6. NodeTimeoutError
当超时触发时，LangGraph 会引发包含关于触发了哪种限制之结构化上下文信息的 `NodeTimeoutError`：

| 属性名 | 类型 | 描述说明 |
| --- | --- | --- |
| `node` | `str` | 发生执行超时的节点名称。 |
| `elapsed` | `float` | 触发超时前消耗的秒数。 |
| `kind` | `Literal["idle", "run"]` | 触发的是哪种超时类型。 |
| `idle_timeout` | `float \| None` | 配置的空闲超时时间（以秒为单位），如果有的话。 |
| `run_timeout` | `float \| None` | 配置的运行超时时间（以秒为单位），如果有的话。 |

`NodeTimeoutError` 在默认情况下是可重试的。超时结合重试策略能够做到开箱即用——超时计时钟会在每次新尝试时重置，并且引发超时的尝试写下的状态内容在下一次重试前也会被清理掉：

```python
from langgraph.types import RetryPolicy, TimeoutPolicy

builder.add_node(
    "call_model", 
    call_model, 
    timeout=TimeoutPolicy(idle_timeout=30),
    retry_policy=RetryPolicy(max_attempts=3),
)
```

### 7. 使用 Send 设置动态超时（Dynamic timeouts with Send）
当使用 `Send` 动态分派节点（比如在 Map-Reduce 模式中）时，您可以直接在 `Send` 上传递超时参数，以针对某一次特定的分发操作，覆盖掉目标节点原本配置的静态超时时间：

```python
from langgraph.types import Send, TimeoutPolicy

def fan_out(state: OverallState):
    return [
        Send("process_item", {"item": item}, timeout=TimeoutPolicy(idle_timeout=15))
        for item in state["items"]
    ]
```
如果在 `Send` 操作中省略了超时参数，则默认应用目标节点自身（在 `add_node` 阶段配置）的超时设定。这样，您可以为节点提供一个相对宽泛的默认超时时间，同时针对极个别的调用收紧其时间限制。

---

## 三、错误处理（Error handling）

> *需要 `langgraph>=1.2` 支持。*

错误处理程序（Error handler）会在节点运行失败并且所有的重试尝试均耗尽之后运行。它可以接收系统当前状态，随后利用 `Command` 对象更新该状态并路由指向至另一个节点。这种机制非常契合 **补偿流程/Saga 模式（compensation flows / Saga patterns）** 的诉求——即在遇到严重错误时进行优雅的恢复逻辑，而不是盲目中止整个图。要配置错误处理程序，可向 `add_node` 方法传入 `error_handler=` 参数：

```python
from langgraph.errors import NodeError
from langgraph.types import Command, RetryPolicy
from langgraph.graph import StateGraph, START
from typing_extensions import TypedDict

class State(TypedDict):
    status: str

def charge_payment(state: State) -> State:
    raise RuntimeError("payment gateway timeout")

def payment_error_handler(state: State, error: NodeError) -> Command:
    return Command(
        update={"status": f"compensated: {error.error}"},
        goto="finalize",
    )

def finalize(state: State) -> State:
    return state

graph = (
    StateGraph(State)
    .add_node(
        "charge_payment",
        charge_payment,
        retry_policy=RetryPolicy(max_attempts=3, retry_on=ConnectionError),
        error_handler=payment_error_handler,
    )
    .add_node("finalize", finalize)
    .add_edge(START, "charge_payment")
    .compile()
)
```
注意，错误处理程序仅在重试策略耗尽后才会触发，或者在没有配置重试策略时即刻触发。重试策略和错误处理程序之间保持了解耦状态：您可以独立配置“何时重试”以及“何时直接进行补偿”。

### 1. 节点错误（NodeError）
错误处理程序通过 `error: NodeError` 类型参数接收上下文的失败信息（这种通过类型注解注入模式的用法，跟 `runtime: Runtime` 如出一辙）：

```python
from langgraph.errors import NodeError

def my_handler(state: State, error: NodeError) -> Command:
    print(f"Node {error.node} failed with: {error.error}")
    return Command(update={"status": "recovered"}, goto="next_step")
```

`NodeError` 是一个冻结的 dataclass（数据类），具有两个主要字段：

| 属性名 | 类型 | 描述说明 |
| --- | --- | --- |
| `node` | `str` | 执行失败的节点的名称。 |
| `error` | `BaseException` | 失败节点抛出的对应异常。 |

值得一提的是，`error: NodeError` 是可选（opt-in）参数。对于不关心失败上下文详情的处理程序，可以使用更简单的函数签名，例如单纯的 `(state)` 或 `(state, runtime)`。

### 2. 使用 Command 进行路由（Route with Command）
错误处理程序可以通过返回一个 `Command` 来修改状态并定向跳转路由，这种方法是完成 Saga 补偿模式的利器：

```python
from langgraph.errors import NodeError
from langgraph.types import Command, RetryPolicy
from langgraph.graph import StateGraph, START
from typing_extensions import TypedDict

class State(TypedDict):
    status: str

def reserve_inventory(state: State) -> State:
    return {"status": "reserved"}

def charge_payment(state: State) -> State:
    raise RuntimeError("payment timeout")

def payment_error_handler(state: State, error: NodeError) -> Command:
    return Command(
        update={"status": f"compensated_after_{error.node}: {error.error}"},
        goto="finalize",
    )

def finalize(state: State) -> State:
    return state

graph = (
    StateGraph(State)
    .add_node("reserve_inventory", reserve_inventory)
    .add_node(
        "charge_payment",
        charge_payment,
        retry_policy=RetryPolicy(max_attempts=3, retry_on=ConnectionError),
        error_handler=payment_error_handler,
    )
    .add_node("finalize", finalize)
    .add_edge(START, "reserve_inventory")
    .add_edge("reserve_inventory", "charge_payment")
    .compile()
)
```
在这个例子中，`charge_payment` 在遇到 `ConnectionError` 错误时最多会重试 3 次。一旦重试机会耗尽（或者捕获到的错误并非 `ConnectionError`），错误处理程序就会开始做补偿操作——更新相应的状态属性并跳过主线流程强制前往 `finalize`，以避免直接中止整个图的执行。

### 3. 可安全恢复的失败（Resume-safe failures）
失败来源将会被保存至检查点中。如果您在图的某节点发生错误但其对应的错误处理程序还未来得及完成的过程中遭遇了中断或进程崩溃，待下次图从检查点恢复时，该处理程序依然能够接获取相同的 `NodeError` 上下文内容。

### 4. `interrupt()` 的行为特性
若节点在执行过程中主动抛出 `interrupt()`，这并**不会被路由或拦截**给错误处理程序。中断功能依赖于 `GraphBubbleUp` 的特有机制，是为了实现“人在环路”（human-in-the-loop，人类辅助审批/交互）模式而专门设计的图形执行暂停策略，它会主动绕开所有的重试策略以及错误处理策略，像往常一样正常使图的流转停顿。

### 5. 子图失败（Subgraph failures）
如果一个节点包裹着某个子图（subgraph），当该子图引发了一个未曾处理过的异常时，那么该异常将会冒泡浮现至它的父节点层面。若相应的父节点上配有对应的错误处理程序，则此时便会由该处理程序接管，被包裹子图的原始错误信息也自然存放到了父级接收的 `error.error` 里。

---

## 四、图级别默认设置（Graph defaults）

> *需要 `langgraph>=1.2` 支持。*

与其在每个 `add_node` 调用中苦苦重复着千篇一律的 `retry_policy=`、`error_handler=`、`timeout=` 或是 `cache_policy=` 参数，不如使用 `set_node_defaults` 来集中化、全图式地部署一次配置：

```python
from langgraph.errors import NodeError
from langgraph.types import RetryPolicy, TimeoutPolicy
from langgraph.graph import StateGraph, START
from typing_extensions import TypedDict

class State(TypedDict):
    status: str

def default_error_handler(state: State, error: NodeError) -> State:
    return {"status": f"handled: {error.error}"}

graph = (
    StateGraph(State)
    .set_node_defaults(
        retry_policy=RetryPolicy(max_attempts=3),
        error_handler=default_error_handler,
        timeout=TimeoutPolicy(run_timeout=30),
    )
    .add_node("step_a", step_a)
    .add_node("step_b", step_b)
    .add_edge(START, "step_a")
    .compile()
)
```
如此一来，`step_a` 和 `step_b` 现已自动共享了相同的重试策略、处理程序以及超时限制，而没有任何恼人的代码重复现象。

### 1. 优先级（Precedence）
值得强调的是，直接对 `add_node()` 方法硬传递的逐节点值（per-node values），将**始终覆盖**由 `set_node_defaults()` 全局设定的默认值。又因默认值是在最后的 `compile()` 编译时才会统一被解析的，所以无论是先使用 `set_node_defaults()` 还是后调用它，在顺序上皆无影响：

```python
graph = (
    StateGraph(State)
    .set_node_defaults(error_handler=default_error_handler)
    .add_node("step_a", step_a) # 继承 default_error_handler
    .add_node("step_b", step_b, error_handler=custom_error_handler) # 自身值覆盖默认值，使用 custom_error_handler
    .add_edge(START, "step_a")
    .compile()
)
```

### 2. 默认错误处理程序（Default error handler）
在一些特别的业务场景中，`error_handler` 默认值设定拥有着难以置信的价值。譬如说，当每次的图运行都直接映射于一个外部进程（比如后台的一条任务记录行），而且所有未能处理成功的节点失败现象都需要将此外部记录流程打上 failed 标记，此时默认错误处理器就能极大避免在所有的 `add_node` 之中堆积冗杂的 `error_handler=`。而对某些有着自身个性化处理诉求的个别节点操作而言，专属节点自身设置的处理程序依然会保持最高优先话语权：

```python
from langgraph.errors import NodeError
from langgraph.graph import StateGraph, START
from langgraph.types import Command, RetryPolicy
from typing_extensions import TypedDict

class State(TypedDict):
    process_id: str
    status: str

def fetch_data(state: State) -> State:
    return {"status": "fetched"}

def charge_payment(state: State) -> State:
    raise RuntimeError("payment timeout")

def finalize(state: State) -> State:
    return state

def mark_process_failed(state: State, error: NodeError) -> State:
    # 以外部进程 row 的 process_id 作为 key 持久化失败状态。
    return {"status": f"failed at {error.node}: {error.error}"}

def refund_payment(state: State, error: NodeError) -> Command:
    return Command(
        update={"status": f"compensated after {error.node}"},
        goto="finalize",
    )

graph = (
    StateGraph(State)
    .set_node_defaults(
        retry_policy=RetryPolicy(max_attempts=3),
        error_handler=mark_process_failed,
    )
    .add_node("fetch_data", fetch_data) # 直接应用图默认规则 mark_process_failed
    .add_node(
        "charge_payment", 
        charge_payment, 
        error_handler=refund_payment, # 个性化配置，强行覆盖了图全局级错误处理规则
    )
    .add_node("finalize", finalize)
    .add_edge(START, "fetch_data")
    .add_edge("fetch_data", "charge_payment")
    .compile()
)
```
解析这套逻辑：一旦 `fetch_data` 在经过数次重试皆告无果，它会最终抛出 `mark_process_failed` 执行。然而假如让重试亦无效的一端变为了 `charge_payment`，由于我们在配置阶段进行了强行拦截覆盖设定，所以替代运行的变成了 `refund_payment`。这里提及的所有处理程序函数，接收着上文“错误处理”一节所介绍过的相同 `(state, error: NodeError)` 签名约定。另外值得注意，若是想获取 `thread_id` 这类的环境参数，您也可以视需求再将 `RunnableConfig` 附送用作可选的第三个接受参数：

```python
from langchain_core.runnables import RunnableConfig

def mark_process_failed(
    state: State, 
    error: NodeError, 
    config: RunnableConfig
) -> State:
    thread_id = config["configurable"].get("thread_id")
    return {"status": f"failed on thread {thread_id}: {error.error}"}
```

### 3. 适用性矩阵（Applicability matrix）
并不是所有的默认值都普遍通用于每一种形式的节点。由于安全考量，针对错误处理程序的节点（指通过 `add_node(error_handler=...)` 机制注册的关联逻辑块），部分默认配置被做了强行隔绝，以确保系统行为无风险隐患：

| `set_node_defaults` 参数项 | 是否适用于普通节点 | 是否适用于错误处理程序节点 | 根本缘由 |
| --- | --- | --- | --- |
| `retry_policy` | ✅ | ✅ | 处理程序也可能面临暂态失败，理当享有被重试的权利。 |
| `timeout` | ✅ | ✅ | 如同常规节点发生死锁般，若处理程序卡住，亦需要被强行撤销退出。 |
| `error_handler` | ✅ | ❌ | 处理程序**绝对不可**掉入处理自身的循环深渊之中。 |
| `cache_policy` | ✅ | ❌ | 缓存处理程序的结果是一项严重违背安全性原则的行为。 |

### 4. 作用域（Scope）
设置在一张父图维度级别的默认值操作，是不会被下级的子图所“遗传继承”的。每一张图都是彼此独立割裂且自主掌管其对应默认配置的存在。

---

## 五、函数式 API（Functional API）

相同的 `timeout=` 和 `retry_policy=` 配置项也能无缝集成运用到基于函数式 API 框架的 `@task` 和 `@entrypoint` 身上：

```python
from langgraph.func import entrypoint, task
from langgraph.types import RetryPolicy, TimeoutPolicy

@task(
    timeout=TimeoutPolicy(idle_timeout=30),
    retry_policy=RetryPolicy(max_attempts=3),
)
async def call_api(url: str) -> str:
    response = await fetch(url)
    return response.text

@entrypoint(timeout=60)
async def my_workflow(inputs: dict) -> str:
    result = await call_api("https://api.example.com/data")
    return result
```
它们的运作效果跟之前介绍过的 `add_node` 模式一模一样：在遭遇超时之际抛发 `NodeTimeoutError` 异常信号，所有在缓冲区里暂存着的零碎写入数据立刻随风飞灰湮灭，一切决断权利转交递送于重试策略判定以定行止。

---

## 六、优雅关闭（Graceful shutdown）

有时候，面对正在飞行期奔波着的图运行进程（in-flight graph run），协作式的关闭手段无疑显得不可或缺。这能让您耐心地守候，直到当前超级步（current superstep）走完之后顺利停车终止并即刻保存一套具备可被复原功能诉求属性的快照（checkpoint）数据。此功能非常适于用作应付 SIGTERM 信号、或应对那些随时面临需强行没收资源的任何种类外部监工看门程序（supervisor）。
> *需要 `langgraph>=1.2` 支持。*

创建并传递实例对象 `RunControl` 为 `control=` 参数项置放于对 `invoke` 或者 `stream` 的调用执行中去，您就可以随后从任何线程维度呼叫 `request_drain()`，以此对正处于进程当中的任务发出“即将收车”的明确号令信号了：

```python
from langgraph.runtime import RunControl
from langgraph.errors import GraphDrained

control = RunControl()

# 在某个信号处理程序或监控程序之中：
# control.request_drain("sigterm")

try:
    result = graph.invoke(inputs, config, control=control)
except GraphDrained as e:
    # 此时代表图在提早阶段踩了刹车停止退出并且完满地保存了一份状态快照检查点。
    # 留待未来沿用一致雷同配置（config）实现延续复刻与满血恢复。
    print(f"Drained: {e.reason}")
```

### 1. 语义表现（Semantics）
“排空关闭（Drain）”机制纯粹属于一门带有极具“协作礼节”色彩的进程退出哲学，它只愿意驻扎运作在超级步之间的阶段缝隙里，且向来奉行“决不抢夺霸占正已处在运作期之任务”的原则：

| 触发场景 | 具体行为表现 |
| --- | --- |
| 节点仍正在中途执行周期当中 | 不受影响正常跑完全程。排空指令等到下一个超级步里才会落地生效。 |
| 携带了重试策略指令并且正处在不断循环重试阶段里的节点 | 重试循环逻辑照常运行直接直至次数枯竭抑或最终成功为准。排空指令只会在此后才生效。 |
| 图与发排空排空号角处在了同一个刻度滴答频率上自然走完其归宿生命 | 自然从容返回值。您大可通过去视察 `control.drain_requested` 的手段区别此情境是否属于是一次正常结束运行。 |
| 这张图里还剩有大量的超级步节点流程等着继续开疆扩土 | 直接果断地甩出异常信号 `GraphDrained(reason)`。并且会保留下一套能供接轨复活使用的快照检查点凭证。 |
| 子图自身喊出了停止排空运行号子 | `GraphDrained` 立刻反身气泡式向着父级源头冒升，顺带一把拽住将它连带着一同卡死搁浅停留在自有的下一次超级步边界交界口。 |

### 2. 排空后的恢复起跑（Resume after drain）
用回之前相对应同号同身份关联捆绑着的 `thread_id`，利用一句简练纯粹的 `invoke(None, config)` 就可以唤醒图重新开启排空退出之前的续尾作业啦：

```python
result = graph.invoke(None, config)
```

### 3. 在节点内部读取排空状态（Read drain state inside a node）
深入探秘依靠运行时参量（runtime parameter），借势访问掌控着排空状态数据，以便能够在其撞碰触雷上界超级步终点线发生退出制裁之前，灵活地先发制人提前扭曲操控节点本身的行为逻辑：

```python
from langgraph.runtime import Runtime

async def my_node(state: State, runtime: Runtime) -> State:
    if runtime.drain_requested:
        # 直接避让规避跨越昂贵笨重的繁冗操作并敷衍塞责式地仅仅给到一个低配精简版的反馈结构
        return {"status": "skipped", "reason": runtime.drain_reason}
    return {"status": await do_work()}
```

### 4. SIGTERM 钩子模式运用（SIGTERM hook pattern）
下面奉上针对进程强杀倒地退市情形，作为正统推荐用法的钩子挂接典范案例：

```python
import signal
from langgraph.runtime import RunControl
from langgraph.errors import GraphDrained

control = RunControl()
signal.signal(signal.SIGTERM, lambda *_: control.request_drain("sigterm"))

try:
    result = graph.invoke(inputs, config, control=control)
except GraphDrained as e:
    log.info("graph drained: %s", e.reason)
    # 待下次系统扬帆起航之际继续携带着那份老配置 config 从断口处死灰复燃
```
请切记：`request_drain()` 这个指令可压根就不会自发去动手杀灭那些正跑着的 asyncio 任务也绝对不愿干涉绞杀线程存活寿命。若是确切地迫切地亟需对这一切上个无解的刚性时限紧箍咒的，烦请老老实实将排空手段与温柔体贴型的优雅超时，以及一并协同联袂上场任务取消手法（task cancellation），配合搭配套组来用罢。

---

## 七、限制条件（Limitations）

- **超时特性只能是异步场景（async-only）专宠**：凡携带超时功能的同步节点通通会在编译节点就被严厉拒之门外予以抵制。
- **只准许“一个萝卜一个坑”**：每个节点在且仅在最宽松限定阈内顶多只被配额允许挂接**至多一个**专属它的 `error_handler`（错误处理机制代码块）。
- **处理自身的反胃呕吐向上冒泡规则**：要是说错误处理机制自己在干活运作期间反常抽风抛发出了新的不可理喻错误，那这起二次衍生事件直接将会表现成犹如那节点本身赤条条原本一丝不挂并没有任何对应帮扶挽回拦截处理块那般，硬生生直接冒着泡把一切丢抛于大庭广众之中。
- **`set_node_defaults` （节点总规则默认模具）不可下沉福泽惠赐传递给子图**：不管身居何等职高辈位的父级主图立下立决过什么雷打不动成规约定铁律，子图这块藩王封地始终只遵循那自个儿辖内一亩三分地关乎的图集独立配置与私下自行裁定，两者间绝对是楚河汉界泾渭分明全权独立自我打理着。