# LangGraph 核心概念深度解析：State 中的 Reducer（归约器）完全指南

https://docs.langchain.com/oss/python/langgraph/graph-api#reducers

归约器（Reducers）是理解节点（Nodes）的更新如何应用到状态（State）的关键所在。在 State 中，每一个键（key）都拥有自己独立的归约器函数。如果没有明确指定归约器函数，系统会默认所有对该键的更新都应该覆盖（override）旧值。

归约器有几种不同的类型，让我们从了解它的核心参数开始，一步步深入了解它的工作原理。


## 通俗解释
用最通俗的大白话来解释，LangGraph 中的 **Reducer（归约器）**，其实就是一个**“数据合并小秘书”**。

要想理解它，我们先来看看如果没有它，AI 智能体（Agent）在多步运行中会遇到什么惨剧。

---

### 一、 为什么需要 Reducer？（没有小秘书的痛点）

想象一下，你让一个 AI 帮你在网上找资料。
*   **第 1 步（搜索节点）**：AI 找到了 3 篇关于“AI芯片”的文章，它想把这 3 篇文章存进全局状态（State）的 `articles` 仓库里。
*   **第 2 步（分析节点）**：AI 又找了另外 2 篇关于“光刻机”的文章，它也想把这 2 篇文章放进 `articles` 仓库。

如果没有 Reducer（也就是**默认情况**）：
当第 2 步把数据写进仓库时，**它会直接把第 1 步的数据全部覆盖（覆盖掉）！** 
结果就是：仓库里只剩下了光刻机的 2 篇文章，刚才好不容易找到的芯片文章全丢了。这在多步骤、多节点的复杂 AI 应用中是致命的。

为了解决这个问题，LangGraph 推出了 **Reducer（归约器 / 合并小秘书）**。

---

### 二、 归约器是怎么工作的？（小秘书的运作规则）

当一个节点（Node）干完活，想往仓库（State）里写数据时，这个“小秘书”就会跳出来。小秘书手里永远拿着两个账本：
1. **左参数（Left）**：仓库里**原本已经存好**的旧数据。
2. **右参数（Right）**：刚干完活的节点**新交上来的**更新数据。

小秘书拿到这两份数据后，会根据你给它的“规则”进行处理，最后把处理完的结果重新存回仓库：
$$\text{新数据} = \text{小秘书（旧数据, 新数据）}$$

根据小秘书处理规则的不同，主要分为两类：

#### 1. 默认归约器（粗暴的“直接覆盖”派）
*   **规则**：眼里揉不得沙子，**直接扔掉旧数据（Left），只留下新数据（Right）。**
*   **通俗比喻**：就像你电脑里另存为一个同名文件，直接把老文件覆盖了。前面例子里丢文章的情况，就是因为用的是默认归约器。

#### 2. 自定义归约器（贴心的“合并/累加”派）
*   **规则**：把新数据和旧数据**结合起来**。如果是列表（List），它通常会把两拨数据**拼在一起（拼接）**。
*   **通俗比喻**：就像一个记账本，今天记了 3 笔，明天又记了 2 笔，小秘书不会擦掉昨天的，而是把账本往后翻一页，把今天的 2 笔**追加**上去，变成总共 5 笔。
*   在 Python 里最常用的自定义归约器就是 `operator.add`（列表相加）。

---

### 三、 Reducer 的两个“大坑”与高级玩法

文档后半部分提到的 `Overwrite`，其实是为了解决一个实际开发中的小麻烦：

#### 1. 归约器的“顽固”：清空不了字段
如果你用了像 `operator.add` 这种“合并派”小秘书，当你某一天想清空某个字段（比如清空错误日志 `errors`）时，如果你让节点返回一个空列表 `{"errors": []}`：
*   小秘书的心态是：“好嘞，老主人让我把新列表 `[]` 合并到老列表里。”
*   结果：`["之前的错误SQL"] + []` 算下来，错误依然稳稳地躺在仓库里，**根本清空不掉！**

#### 2. 怎么破？请出特权道具 `Overwrite`（强行重置）
如果你不仅想用小秘书帮你日常累加数据，又偶尔想在某一步**强行清空重置**它，你就需要给小秘书下达一个“特权指令”——**`Overwrite`（覆盖/重置）**。
*   代码写法类似于：`return {"errors": Overwrite([])}`
*   这相当于直接告诉小秘书：“**别管外面那套合并规则了！听我的，立刻把仓库里这栏东西全抹掉，换成空的！**”

---

### 💡 终极一句话总结
State 里的 **Reducer（归约器）** 就是用来规定：**“当新的节点数据流进来时，它是应该把旧数据一巴掌覆盖掉（默认），还是应该乖乖跟旧数据拼接累加在一起（自定义），或者需要开特权强行清空（Overwrite）。”**

---

## 1. 归约器的参数 (Reducer arguments)

每一个归约器都是一个带有两个位置参数的二元函数：
*   **左参数 (Left argument)**：当前已经存储在该键的 State 中的现有值。
*   **右参数 (Right argument)**：节点返回的、针对该键的最新更新值。

当节点返回一个局部更新时，LangGraph 会为每一个被更新的键调用对应的归约器，并将它的返回值保存为全新的状态值。其底层逻辑公式如下：
```python
new_value = reducer(left=current_state[key], right=node_update[key])
```

核心原则是：**左参数永远来自于已经累积的状态（accumulated state），而右参数永远来自于最新的节点更新。**

下面的代码示例通过明确命名这两个参数，为你展示了其工作原理：

```python
from typing import Annotated
from typing_extensions import TypedDict

def append_strings(left: list[str], right: list[str]) -> list[str]:
    """将现有的状态值（左参数）与节点的更新值（右参数）合并在一起。"""
    return left + right

class State(TypedDict):
    tags: Annotated[list[str], append_strings]
```

**运行过程拆解：**
假设当前的状态是 `{"tags": ["draft"]}`，此时一个节点运行完毕并返回了 `{"tags": ["review"]}`。LangGraph 会在底层这样调用：
```python
append_strings(left=["draft"], right=["review"])  # 返回 ["draft", "review"]
```
最终，`tags` 的新状态值就变成了 `["draft", "review"]`。

> **小结：** 自定义归约器会将左参数和右参数结合起来。而默认归约器则会直接丢弃左参数，只保留右参数。

---

## 2. 默认归约器 (Default reducer)

默认归约器会忽略左参数，直接用右参数（即节点的更新值）完全替换掉现有的状态值。下面展示了如何使用默认归约器：

```python
from typing_extensions import TypedDict

class State(TypedDict):
    foo: int
    bar: list[str]
```

在这个例子中，我们没有为任何键指定归约器函数，因此它们都采用默认行为。

**运行过程拆解：**
1. 假设图（graph）的初始输入是：`{"foo": 1, "bar": ["hi"]}`。
2. 接着，假设第一个节点返回了 `{"foo": 2}`。这被视为对状态的一次更新。请特别注意：**节点不需要返回完整的 State 结构（schema）——只需返回发生更新的部分即可。**
3. 在应用这次更新后，State 变成了 `{"foo": 2, "bar": ["hi"]}`。
4. 如果第二个节点接着返回 `{"bar": ["bye"]}`，那么 State 将会被替换为 `{"foo": 2, "bar": ["bye"]}`。


这段代码表面上看**没有任何地方写了 Reducer（归约器）**，但它恰恰是理解 Reducer 的起点：**它使用的是 LangGraph 的“默认归约器”规则。**

我们可以分两步来通俗理解这段代码和 Reducer 的关系：

### 2-1. 为什么说它默认就带了 Reducer？
在 LangGraph 中，State 里的每一个键（Key），**都必须有一个对应的 Reducer**。

如果你写了一个像上面这样的普通 `TypedDict`，并且**没有**做任何特殊标记（比如没用 `Annotated` 去指定规则），LangGraph 就会自动为 `foo` 和 `bar` 这两个键分配**“默认归约器”**。

### 2-2. 这个“默认归约器”对它们做了什么？
因为用的是默认归约器，所以前面提到的那个“合并小秘书”在这里的行为非常**粗暴（直接覆盖）**。

我们可以看看如果节点去更新它们，会发生什么：

*   **对于 `foo`（整数）**：
    *   初始状态：`{"foo": 1, "bar": ["hi"]}`
    *   如果某个节点返回：`{"foo": 5}`
    *   **结果**：旧的 `1` 直接被丢弃，`foo` 变成了 `5`。
*   **对于 `bar`（字符串列表）**：
    *   初始状态：`{"foo": 1, "bar": ["hi"]}`
    *   如果某个节点返回：`{"bar": ["bye"]}`
    *   **结果**：你可能希望它变成 `["hi", "bye"]`（像聊天记录一样累加），但因为用的是默认归约器，旧的 `["hi"]` 会被**无情覆盖**，`bar` 最终只剩下 `["bye"]`。

---

### 对比：怎么把它们换成“自定义归约器”？

如果你希望 `bar` 不要被覆盖，而是像累加列表那样把新旧内容拼起来，你就需要修改这段代码，引入 `Annotated` 和 `operator.add`（这就是换掉默认归约器）：

```python
from operator import add
from typing import Annotated
from typing_extensions import TypedDict

class State(TypedDict):
    foo: int
    bar: Annotated[list[str], add]  # <--- 这里的 Annotated 就是在显式指定 Reducer！
```
*   **`foo`**：因为没指定，依然走**默认归约器**（新值覆盖旧值）。
*   **`bar`**：通过 `Annotated[..., add]` 明确告诉 LangGraph：“请用 `add`（合并派小秘书）来管理它，每次更新时把新列表拼到老列表后面！”

**总结：**
你给出的这段代码，其实就是**“全员走默认归约器（覆盖逻辑）”**的标准写法。

---

## 3. 自定义归约器 (Custom reducers)

自定义归约器会将左参数和右参数结合在一起，而不是简单地替换掉状态值。这在需要累积数据（例如将新的更新追加到一个列表后面）时非常有用。下面的例子展示了如何指定自定义归约器：

```python
from operator import add
from typing import Annotated
from typing_extensions import TypedDict

class State(TypedDict):
    foo: int
    bar: Annotated[list[str], add]
```

在这个例子中，我们使用了 `Annotated` 类型为第二个键（`bar`）指定了一个内置的合并归约器函数（`operator.add`）。注意，第一个键 `foo` 仍然保持默认行为不变。

**运行过程拆解：**
1. 假设图的初始输入是 `{"foo": 1, "bar": ["hi"]}`。
2. 假设第一个节点返回 `{"foo": 2}`。作为状态更新应用后，State 变成了 `{"foo": 2, "bar": ["hi"]}`。（同样，节点只需返回更新的部分）。
3. 如果第二个节点返回 `{"bar": ["bye"]}`，那么 State 此时会变成 `{"foo": 2, "bar": ["hi", "bye"]}`。
**注意这里的细节：** 因为我们指定了自定义归约器，所以 `bar` 键是通过将两个列表相加（合并）来进行更新的。

---

## 4. 强制覆盖 (Overwrite)

在某些情况下，你可能会遇到即使配置了自定义归约器，依然想要绕过（bypass）它并直接覆盖现有状态值的需求。为了满足这个目的，LangGraph 专门提供了 `Overwrite` 类型。

---

## 5. 重置归约器字段 (Resetting a reducer field)

关于归约器，开发者最常碰到的一个困惑点是：**在使用“合并型”归约器时，返回一个空值（empty value）并不能清空该字段。**

这是因为归约器会将右参数合并进左参数中。一个“空的更新”被合并进去后，之前累积的旧值依然会被完整保留下来。这种机制特点在处理需要在重试（retry）之间清空的“错误缓冲区（error buffers）”或“重试计数器”时显得尤为重要：

```python
from operator import add
from typing import Annotated
from typing_extensions import TypedDict

class State(TypedDict):
    errors: Annotated[list[str], add]

# 假设节点 A 返回 {"errors": ["bad sql"]}
# 假设节点 B 返回 {"errors": []}
# 此时 state["errors"] 依然是 ["bad sql"]；空列表被合并进去了，但原有的错误并没有被清空
```

如果你既想保留合并型归约器的累积特性，又想在特定时刻彻底清空该字段，你就需要使用上文提到的 `Overwrite` 来包裹你的更新值：

```python
from operator import add
from typing import Annotated
from langgraph.types import Overwrite
from typing_extensions import TypedDict

class State(TypedDict):
    errors: Annotated[list[str], add]

def clear_errors(state: State):
    # 绕过合并型归约器，彻底清空该字段
    return {"errors": Overwrite([])}
```
通过这种方式，你就能完美打破合并归约器的限制，实现局部重置。


这段代码展示了如何使用 LangGraph 中的 **`Overwrite`** 特性来 **“强行清空”一个被合并型归约器（Merging Reducer）锁定的字段**。

为了让你彻底看懂，我们把代码拆开，结合前面讲过的“小秘书”规则来通俗解释：

### 5-1. 状态定义部分
```python
class State(TypedDict):
    errors: Annotated[list[str], add]
```
*   这里定义了一个状态（State），里面只有一个字段叫 `errors`（错误日志列表）。
*   通过 `Annotated[..., add]`，我们给这个字段指定了一个**合并型归约器**（即 `operator.add` 列表相加）。
*   **它的正常行为是**：当某个节点返回 `{"errors": ["新的报错"]}` 时，“合并小秘书”会自动把新报错**拼接到**旧错误后面（例如：`["旧报错", "新的报错"]`）。

### 5-2. 清空函数部分
```python
def clear_errors(state: State):
    # 绕过合并型归约器，彻底清空该字段
    return {"errors": Overwrite([])}
```
*   这是一个普通的图节点函数（Node function），它的名字叫 `clear_errors`（清除错误）。
*   **它的目标**：当系统重试成功或者错误被修复后，我们需要把 `errors` 列表彻底清空（恢复成空列表 `[]`）。
### 5-2-1. `clear_errors` 什么时候被调用？

`clear_errors` 是你定义的一个**图节点函数（Node function）**。它什么时候被调用，**完全取决于你在构建图（StateGraph）时，是如何通过边（Edges）去连接它的。**

LangGraph 是一个由节点和边组成的有向图。它不会凭空自动运行某个函数，除非你把它加到图里并配置了路由。

**常见的调用场景举例：**
你可能会在工作流中设计一个“错误检查/重试”的逻辑。比如：
1. 节点 A（执行某项任务）报错了，向 `errors` 里追加了一条错误信息。
2. 节点 B（检查节点）判断当前的错误是否可以重试：
   * 如果**不能重试**，直接走向结束（END）。
   * 如果**可以重试**，通过条件边（Conditional Edge）把它引导到 **`clear_errors` 节点**。
3. `clear_errors` 节点运行，执行了 `return {"errors": Overwrite([])}` 把错误清空。
4. 接着再流转回节点 A，开始干净的重试。

代码层面的配置大致长这样：
```python
from langgraph.graph import StateGraph, START, END

builder = StateGraph(State)
builder.add_node("task_node", task_node)
builder.add_node("clear_errors", clear_errors) # 把你的函数加为节点

# 比如通过条件边来决定什么时候调用它
builder.add_conditional_edges("task_node", should_retry_or_clear, {
    "retry_and_clear": "clear_errors", # 触发清空
    "fail": END
})
builder.add_edge("clear_errors", "task_node") # 清空后重新去执行任务
```
所以，它不是在某个固定时间点自动调用的，而是**当你的图运行到这个节点时**被调用的。

### 5-3. 为什么必须要用 `Overwrite([])`？
如果不加 `Overwrite`，仅仅返回 `{"errors": []}` 会发生什么？
*   因为有 `add` 这个“合并小秘书”在，它会把你的空列表 `[]` 和仓库里原有的错误列表做加法：`["旧报错"] + []`。
*   结果就是：**根本清空不掉！** 原有的错误依然顽固地留在 `errors` 里面。

**`Overwrite([])` 的作用：**
它就像是给系统下达了一道**“特权清空令”**。当小秘书看到返回值外面套了一层 `Overwrite(...)` 时，它会立刻闭嘴，** 跳过“合并”的规则**，直接把仓库里的 `errors` 强行覆盖、重置为 `[]`。
### 5-3-1. `Overwrite` 是 Python 的内置（builtin）函数吗？

**不是的。** `Overwrite` **不是** Python 的内置函数（就像 `print()`、`len()` 那样）。

它是由 **LangGraph 框架**专门提供的一个工具类型。
*   你需要从它的包里显式导入：
    ```python
    from langgraph.types import Overwrite
    ```
*   **它的本质**：它是一个类（Class）或标志类型。当你把它包裹在一个值外面（比如 `Overwrite([])`）返回给 LangGraph 时，LangGraph 的底层引擎在处理状态更新（Reducer）时，看到这个特殊的标志，就会触发特殊的“强行覆盖”逻辑，从而绕过原本合并的规则。
### 总结
这段代码的意思是：**在一个平时会自动累加错误日志的智能体（Agent）中，定义一个特殊的“清空节点”，利用 `Overwrite` 强行打破累加规则，把错误列表彻底归零。**




