这段官方文档主要讲解了 LangGraph 中的两个高级特性：**运行时上下文（Runtime context）** 和 **递归限制与步数监控（Recursion limit）**。

https://docs.langchain.com/oss/python/langgraph/graph-api#runtime-context

---

### 一、 运行时上下文 (Runtime context)

在构建图时，你可能会遇到一种需求：有些数据**属于外部依赖（比如大模型的提供商名字、数据库连接对象、API 密钥等）**，它们并不适合塞进图的全局状态（State）里长期保存，但节点在运行又确实需要用到它们。

*   **怎么做**：
    1. 在定义图时，通过 `context_schema` 传入一个结构体（比如 dataclass）定义好需要的上下文格式：
       ```python
       @dataclass
       class ContextSchema:
           llm_provider: str = "openai"

       graph = StateGraph(State, context_schema=ContextSchema)
       ```
    2. 在每次调用 `invoke` 时，通过 `context` 参数把具体的值传进去：
       ```python
       graph.invoke(inputs, context={"llm_provider": "anthropic"})
       ```
    3. 在节点（Node）或条件边内部，通过 `runtime` 参数直接安全地读取这些外部依赖：
       ```python
       from langgraph.runtime import Runtime

       def node_a(state: State, runtime: Runtime[ContextSchema]):
           llm = get_llm(runtime.context.llm_provider)
       ```
*   **作用**：实现了“业务状态（State）”与“环境配置/外部依赖（Context）”的解耦。

---

### 二、 递归限制 (Recursion limit)

LangGraph 防止 Agent 陷入“无限死循环”的保护机制。

*   **什么是递归限制**：它限制了图在单次执行中最多能运行多少个“超级步（super-steps）”。一旦超过这个限制，LangGraph 就会抛出 `GraphRecursionError` 异常。从 1.0.6 版本开始，**默认的限制是 1000 步**。
*   **怎么设置**：通过 `invoke` 或 `stream` 的 `config` 字典传入。
    ```python
    graph.invoke(inputs, config={"recursion_limit": 5}, context={"llm": "anthropic"})
    ```
    *注意：`recursion_limit` 是一个独立的配置键，千万不要把它放进 `configurable` 里面。*

---

### 三、 访问和处理递归计数器 (Accessing and handling the recursion counter)

如果图因为超过步数限制而直接报错崩溃，用户体验会很差。LangGraph 允许你在节点内部**主动监控当前的执行步数**，实现“优雅降级（Graceful degradation）”。

#### 1. 监控当前的步数
你可以通过任意节点里的 `config["metadata"]["langgraph_step"]` 拿到当前是第几步：
```python
def my_node(state: dict, config: RunnableConfig) -> dict:
    current_step = config["metadata"]["langgraph_step"]
    print(f"Currently on step: {current_step}")
    return state
```

#### 2. 主动式递归处理：`RemainingSteps`
LangGraph 提供了一个叫 `RemainingSteps` 的托管值（Managed value），它可以自动追踪**距离触及递归上限还剩多少步**。

你可以利用它在快要超限时让 Agent 提前收尾：
```python
from langgraph.managed import RemainingSteps

class State(TypedDict):
    messages: Annotated[list, lambda x, y: x + y]
    remaining_steps: RemainingSteps  # 自动追踪剩余步数

def reasoning_node(state: State) -> dict:
    remaining = state["remaining_steps"]
    # 如果步数不多了，提前收尾
    if remaining <= 2:
        return {"messages": ["Approaching limit, wrapping up..."]}
    return {"messages": ["thinking..."]}
```
你还可以在条件边（Conditional edge）里根据 `remaining_steps` 决定是继续循环推理，还是直接路由到降级节点（Fallback node）。

---

### 四、 主动式 (Proactive) vs 被动式 (Reactive) 处理方法

处理递归超限有两种主流策略：

| 维度 | 主动式 (Proactive，推荐) | 被动式 (Reactive) |
| :--- | :--- | :--- |
| **检测时机** | 在达到限制**之前**（通过 `RemainingSteps`） | 在超出限制**之后**（通过捕获异常） |
| **如何处理** | 在图内部通过条件路由平滑处理 | 在图外部通过 `try...except` 捕获 |
| **控制流** | 图会平稳运行到结束节点（END） | 图的执行会被直接强制终止 |
| **优点** | 用户体验好、能保存中间检查点、图正常完成 | 实现简单、无需修改图的内部逻辑 |

*   **主动式代码示例**：快超限时，路由直接导向 `END` 或者收尾节点，不报错，优雅退出。
*   **被动式代码示例**：
    ```python
    try:
        result = graph.invoke(inputs, {"recursion_limit": 10})
    except GraphRecursionError as e:
        result = {"messages": ["Fallback: recursion limit exceeded"]}
    ```

---

### 五、 其他可用的元数据 (Other available metadata)

除了 `langgraph_step`，LangGraph 还会把许多底层的运行元数据自动塞进 `config["metadata"]` 中，供你在节点内部随时检查：

```python
def inspect_metadata(state: dict, config: RunnableConfig) -> dict:
    metadata = config["metadata"]

    print(f"Step (当前步数): {metadata['langgraph_step']}")
    print(f"Node (当前节点名): {metadata['langgraph_node']}")
    print(f"Triggers (触发来源): {metadata['langgraph_triggers']}")
    print(f"Path (执行路径): {metadata['langgraph_path']}")
    print(f"Checkpoint NS (检查点命名空间): {metadata['langgraph_checkpoint_ns']}")

    return state
```
这对于开发者在复杂图中进行**调试（Debugging）**和**日志记录**非常有用。