

下面直接给出 LangGraph `Command` 的用法说明和示例代码。

## 核心概念

`Command` 是一个对象，可以**同时**做状态更新（`update`）和控制流跳转（`goto`），比单独用 `return` 状态字典 + 条件边（conditional edge）更紧凑。它有 4 个参数，用在 3 种不同场景里。

---

## 场景一：从节点（node）中返回 —— 用 `update` + `goto`

最常见用法：节点执行完，既要更新 state，又要决定下一步去哪个节点，等价于把"节点逻辑"和"条件边"合并成一步。

```python
from typing import Literal, TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command


class State(TypedDict):
    input: str
    result: str


def classify_node(state: State) -> Command[Literal["handle_a", "handle_b"]]:
    # 根据业务逻辑决定去哪个节点，同时更新 state
    if "urgent" in state["input"]:
        return Command(
            update={"result": "分类为紧急"},
            goto="handle_a",
        )
    else:
        return Command(
            update={"result": "分类为普通"},
            goto="handle_b",
        )


def handle_a(state: State) -> Command[Literal[END]]:
    return Command(update={"result": state["result"] + " -> 已按紧急流程处理"}, goto=END)


def handle_b(state: State) -> Command[Literal[END]]:
    return Command(update={"result": state["result"] + " -> 已按普通流程处理"}, goto=END)


builder = StateGraph(State)
builder.add_node("classify_node", classify_node)
builder.add_node("handle_a", handle_a)
builder.add_node("handle_b", handle_b)
builder.add_edge(START, "classify_node")
# 注意：因为节点内部用 Command(goto=...) 决定路由，不需要再显式加 add_conditional_edges

graph = builder.compile()
print(graph.invoke({"input": "urgent: server down"}))
# {'input': 'urgent: server down', 'result': '分类为紧急 -> 已按紧急流程处理'}
```

要点：

- `goto` 可以是单个节点名字符串，也可以是节点名列表（并行触发多个节点）。
- 使用 `Command(goto=...)` 路由的节点，**不需要**再用 `add_conditional_edges` 声明边，但 LangGraph 静态图分析时建议在类型标注里写清 `Command[Literal[...]]`，方便可视化和校验。

---

## 场景二：`graph=Command.PARENT` —— 从子图（subgraph）跳到父图

多智能体架构里，子图（比如某个 agent 自己的图）执行完，想直接控制父图的走向，而不是把控制权简单地交还给调用它的父节点。

```python
from typing import Literal, TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command


class ParentState(TypedDict):
    messages: list[str]
    next_agent: str


class SubState(TypedDict):
    messages: list[str]


# ---- 子图：某个 agent 内部逻辑 ----
def agent_logic(state: SubState) -> Command[Literal["other_agent"]]:
    last = state["messages"][-1]
    decision = "other_agent" if "转交" in last else END

    return Command(
        update={"messages": state["messages"] + ["agent_1 处理完毕"]},
        goto=decision,
        graph=Command.PARENT,  # 关键：跳转目标是父图里的节点，不是子图内部
    )


sub_builder = StateGraph(SubState)
sub_builder.add_node("agent_logic", agent_logic)
sub_builder.add_edge(START, "agent_logic")
sub_graph = sub_builder.compile()


# ---- 父图 ----
def other_agent(state: ParentState) -> Command[Literal[END]]:
    return Command(update={"messages": state["messages"] + ["other_agent 收尾"]}, goto=END)


parent_builder = StateGraph(ParentState)
parent_builder.add_node("agent_1", sub_graph)  # 子图作为父图的一个节点
parent_builder.add_node("other_agent", other_agent)
parent_builder.add_edge(START, "agent_1")

parent_graph = parent_builder.compile()
result = parent_graph.invoke({"messages": ["用户: 请转交给 other_agent"], "next_agent": ""})
print(result)
```

要点：

- 不加 `graph=Command.PARENT` 时，`goto` 只能跳转到**当前图**（这里是子图）内部的节点名；子图执行完会自动把控制权还给父图中调用它的那个节点之后的边。
- 加上 `graph=Command.PARENT` 后，`goto="other_agent"` 指的是**父图**里名为 `other_agent` 的节点，实现"子图直接决定父图下一步"的效果，常用于 supervisor / multi-agent handoff 模式。
- `update` 里更新的字段必须是父图 state schema 里也存在的键，才能正确合并。

---

## 场景三：`resume` —— 作为 `invoke`/`stream` 的输入，配合 `interrupt()` 恢复执行

`interrupt()` 会暂停图执行，等待外部（比如人工审核）提供输入后继续。这时候不是在节点里 `return Command(...)`，而是**从外部调用图**时传入 `Command(resume=...)`。

```python
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langgraph.checkpoint.memory import MemorySaver


class State(TypedDict):
    input: str
    approved: bool
    result: str


def human_review_node(state: State) -> dict:
    # 执行到这里会暂停，把值抛给外部调用方（人工审核界面/CLI等）
    decision = interrupt(
        {"question": "是否批准该操作？", "input": state["input"]}
    )
    # 图恢复执行后，interrupt() 的返回值就是外部传入的 resume 值
    return {"approved": decision}


def act_node(state: State) -> dict:
    if state["approved"]:
        return {"result": "操作已执行"}
    return {"result": "操作被拒绝"}


builder = StateGraph(State)
builder.add_node("human_review_node", human_review_node)
builder.add_node("act_node", act_node)
builder.add_edge(START, "human_review_node")
builder.add_edge("human_review_node", "act_node")
builder.add_edge("act_node", END)

# interrupt/resume 依赖 checkpointer 来持久化执行状态
graph = builder.compile(checkpointer=MemorySaver())

config = {"configurable": {"thread_id": "thread-1"}}

# 第一次调用：跑到 interrupt() 就会停下
first = graph.invoke({"input": "删除生产数据库", "approved": False, "result": ""}, config=config)
print(first)
# {'__interrupt__': [Interrupt(value={'question': '是否批准该操作？', ...}, ...)]}

# 外部（人工）给出决定后，用 Command(resume=...) 恢复执行
final = graph.invoke(Command(resume=True), config=config)
print(final)
# {'input': '删除生产数据库', 'approved': True, 'result': '操作已执行'}
```

要点：

- `resume` 只在 `invoke`/`stream` 的**输入**里使用，且必须搭配同一个 `thread_id` 的 `config`，因为 LangGraph 靠 checkpointer 找到暂停的位置继续执行。
- 图里必须有 `interrupt()` 调用，否则 `Command(resume=...)` 无意义。
- `interrupt()` 的返回值 = 上一次外部传入的 `resume` 值。

---

## 场景四：从工具（tool）中返回 —— 结合 `update` + `goto`

在 ReAct 风格的 agent 中，工具函数也可以返回 `Command`，直接修改 state（比如把某个 `ToolMessage` 写回 `messages`）并决定跳转到哪个节点，而不只是返回一个字符串结果。

```python
from typing import Annotated
from langchain_core.tools import tool, InjectedToolCallId
from langchain_core.messages import ToolMessage
from langgraph.types import Command
from langgraph.prebuilt import InjectedState


@tool
def transfer_to_billing_agent(
    reason: str,
    state: Annotated[dict, InjectedState],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """当用户问题涉及账单时，转交给 billing agent 处理。"""
    return Command(
        update={
            "messages": state["messages"] + [
                ToolMessage(
                    content=f"已转交给账单团队，原因：{reason}",
                    tool_call_id=tool_call_id,
                )
            ],
            "active_agent": "billing_agent",
        },
        goto="billing_agent",  # 控制流：直接跳到 billing_agent 节点
        graph=Command.PARENT,  # 如果这个工具是在子图（某个 agent）里被调用，通常也要指定父图
    )
```

要点：

- 工具函数返回 `Command` 时，`ToolNode`（LangGraph 预置的工具执行节点）会识别并按 `update`/`goto` 处理，而不是把返回值直接塞进 `ToolMessage.content`。
- 必须用 `InjectedToolCallId` 拿到 `tool_call_id`，手动构造 `ToolMessage`，否则 `messages` 历史里会缺少对应的工具调用回执，导致某些 LLM provider 报错。
- 如果该工具运行在子图 agent 内部而想跳转到父图的其他 agent 节点，同样要加 `graph=Command.PARENT`。

---

## 速查表

|参数|作用|使用位置|
|---|---|---|
|`update`|更新 state（合并到当前 state）|节点返回值 / 工具返回值|
|`goto`|跳转到指定节点（字符串或列表）|节点返回值 / 工具返回值|
|`graph`|设为 `Command.PARENT` 时，`goto` 目标改为父图节点|子图节点或子图内工具返回值|
|`resume`|提供 `interrupt()` 等待的外部输入|`graph.invoke(Command(resume=...), config)`|