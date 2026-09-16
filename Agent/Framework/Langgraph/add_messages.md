
https://docs.langchain.com/oss/python/langgraph/graph-api#messagesstate
````
from langgraph.graph.message import add_messages

class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    extra_field: int

def node(state: State):
    new_message = AIMessage("Hello!")
    return {"messages": [new_message], "extra_field": 10}

graph = StateGraph(State).add_node(node).set_entry_point("node").compile()
````
你的疑惑非常精准！初看这段代码时，`add_messages` 确实就像个“安静的花瓶”，仅仅是被放在了 `Annotated` 的括号里，并没有看到它被调用的过程。

要解开这个疑惑，我们需要结合前面讲过的 **Reducer（归约器 / 小秘书）** 概念来理解。

---

### 1. 为什么它看起来只是一次“参数传递”？
```python
messages: Annotated[list[AnyMessage], add_messages]
```
这里的核心魔法在于 Python 的 `Annotated` 类型提示，以及 LangGraph 底层的机制。
*   在普通的 Python 代码里，`Annotated` 确实只是个给人看的注释，没有任何实际作用。
*   **但在 LangGraph 中，它是一个“注册表”**。当你执行 `graph.compile()` 时，LangGraph 的底层引擎会扫描你的 `State` 定义。当它看到 `messages` 后面跟着 `add_messages` 时，它就在后台默默地把 `add_messages` 注册为了专门负责管理 `messages` 这个仓库的**“专属小秘书（Reducer）”**。

**它是怎么发挥作用的？**
在这个机制下，你**永远不需要**手动去调用 `add_messages()`。
每次只要有节点（Node）或者外部输入（Invoke）扔出 `{"messages": [...]}`，LangGraph 就会在后台**自动**拦截这个数据，并把它交给 `add_messages(旧消息列表, 新消息列表)` 去处理。

---

### 2. `add_messages` 这个小秘书到底做了什么厉害的事情？

如果你只用前面讲过的普通的合并（比如 `operator.add`），只是把两个列表简单拼在一起。但在真实的 AI 对话中，处理消息列表要复杂得多。官方文档提到了两个痛点，`add_messages` 完美解决了它们：

#### 超能力 A：自动格式转换（你能在代码里看到的明显证据！）
仔细看你提供的这段代码：
```python
# 你的输入是一个普通的字典（OpenAI 的简写格式）
input_message = {"role": "user", "content": "Hi"}
result = graph.invoke({"messages": [input_message]})

# 但打印出来的结果，却自动变成了 LangChain 的标准对象！
================================ Human Message ================================
Hi
```
**证据就在这里！** 你的代码里根本没写过把字典转成 `HumanMessage` 对象的操作。这就是 `add_messages` 在后台干的活：它发现传进来的新数据是一个简写字典，就**自动把它转换**成了标准的 LangChain 消息对象，然后再存进状态里。

#### 超能力 B：智能更新而不是傻傻追加（基于 ID 覆盖）
在高级玩法中（比如工具调用或流式传输），AI 可能会对同一条消息分批次输出。
*   如果用普通的列表相加，状态里会出现无数条重复的半截消息。
*   `add_messages` 很聪明。如果在“新消息”里发现了一个和“旧消息”具有**相同 ID** 的消息，它不会往列表最后面追加，而是会去旧列表里找到那条消息，**直接原地更新它**。

---

### 3. 终极偷懒神器：`MessagesState`

因为开发 AI 智能体时，“一个包含 `messages` 列表的状态”实在太常见了。如果让每个开发者每次都要写：
```python
from langgraph.graph.message import add_messages

class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    # 再写别的字段
```
这太繁琐了，而且容易忘掉加上 `add_messages`。

所以，官方文档最后告诉你，LangGraph 直接提供了一个**现成的底座**，叫 `MessagesState`。它里面已经把带 `add_messages` 归约器的 `messages` 字段帮你写好了。

以后你写代码，只要继承它，直接加上你自己额外需要的字段就行了：
```python
from langgraph.graph import MessagesState

# 直接继承官方写好的 MessagesState
class State(MessagesState):
    extra_field: int  # 你只需要定义你额外加的字段！
```
这样写出来的 `State`，天然就带有一个被 `add_messages` 小秘书保护的 `messages` 字段。

---

### 总结
你没有看到 `add_messages` 被调用，是因为 LangGraph 把这个过程**封装到了框架底层**。你把它写进 `Annotated` 里，就像是给系统派发了一张“委任状”。一旦图跑起来，这个小秘书就会在每次更新时自动跳出来，帮你做**格式转换、智能更新、安全追加**等所有脏活累活。