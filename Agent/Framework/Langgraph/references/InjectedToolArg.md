https://zalt.me/blog/invisible-arguments-tools
https://reference.langchain.com/python/langchain-core/tools/base/InjectedToolArg

```
@tool(parse_docstring=True)
def tavily_search(
    query: str,
    max_results: Annotated[int, InjectedToolArg] = 3,
    topic: Annotated[Literal["general", "news", "finance"], InjectedToolArg] = "general",
) -> str:
```
这个 `tavily_search` 函数的签名（Signature）非常巧妙，它应用了现代 LangChain / LangGraph 框架中非常高级的一个特性：**将参数区分为“给大模型看的（LLM-facing）”和“由系统框架在运行时自动注入的（Injected）”**。

我们可以逐个参数、逐个语法细节来深度拆解它：

---

### 1. 函数整体结构
```python
def tavily_search(
    query: str,
    max_results: Annotated[int, InjectedToolArg] = 3,
    topic: Annotated[Literal["general", "news", "finance"], InjectedToolArg] = "general",
) -> str:
```
* **功能**：这是一个网络搜索工具（基于 Tavily API），接收一个搜索查询，返回搜索结果（字符串格式）。
* **返回值**：`-> str`，返回搜索结果的字符串文本。

---

### 2. 逐个参数拆解（核心考点：`InjectedToolArg`）

#### ① `query: str` —— **唯一需要大模型（LLM）决定的参数**
* **含义**：搜索关键词。
* **特点**：它**没有**被 `Annotated` 和 `InjectedToolArg` 修饰。
* **作用**：当大模型决定调用这个工具时，它**必须**自己决定并生成这个 `query`（例如：`tavily_search(query="2026 AI Agent trends")`）。

#### ② `max_results: Annotated[int, InjectedToolArg] = 3` —— **被框架隐藏的注入参数**
* **`Annotated[int, InjectedToolArg]`**：这是 LangChain 的核心语法。`InjectedToolArg`（注入参数标记）告诉框架：**这个参数不需要让大模型去填写，也不应该暴露给大模型。**
* **默认值 `= 3`**：如果系统在运行时没有传入该值，则默认获取 3 条结果。
* **背后逻辑**：大模型在生成 Tool Call 时，**看不到** `max_results` 这个参数的存在。它是在代码运行阶段（Runtime），由外层框架（如 LangGraph 的运行时或硬编码逻辑）自动注入进去的。这样可以防止大模型胡乱修改返回条数（比如一次性请求 1000 条把上下文撑爆）。

#### ③ `topic: Annotated[Literal["general", "news", "finance"], InjectedToolArg] = "general"` —— **受限的注入参数**
* **`Literal[...]`**：限制了该参数只能从 `"general"`（综合）、`"news"`（新闻）、`"finance"`（金融）这三个字符串中选择。
* **`InjectedToolArg`**：同样带有注入标记，意味着大模型无法自主选择搜索哪个频道。
* **实际意义**：这通常用于**权限控制或环境隔离**。例如，如果当前 Agent 正在执行一个“金融研究”的任务，系统框架可以在运行时强制注入 `topic="finance"`，确保大模型无论怎么搜，都只能在金融垂直领域内获取信息，而不会跑题。

---

### 3. 这种设计有什么深远的好处？

在 Agent 开发中，这种签名的设计解决了两个痛点：

1. **“把决策权和配置权剥离”**：
   * **大模型只负责“想搜什么”**（即决定 `query` 是什么）。
   * **开发者/系统负责“怎么搜、搜多少、搜什么垂直领域”**（通过 `InjectedToolArg` 在后端代码中写死或动态控制）。
2. **净化大模型的提示词（Schema）**：
   如果把 `max_results` 和 `topic` 也暴露给大模型，大模型的工具调用清单会变得很臃肿，它有时会产生选择困难症，或者填入一些非法的参数。通过 `InjectedToolArg` 过滤后，发给大模型的 Tool Schema 里永远只有清爽的 `query: str`，大大提高了工具调用的成功率和鲁棒性。