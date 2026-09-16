https://docs.cognee.ai/core-concepts/further-concepts/agent-memory-decorator

将 Cognee 记忆检索功能附加到异步智能体（async agent）函数上。

`cognee.agent_memory` 是一个装饰器，它为异步智能体函数增加了两项核心能力：第一，在函数运行前搜索 Cognee 记忆库，并将检索到的上下文提供给函数内部的模型调用；第二，将函数的输出记录为由会话支持的追踪轨迹（session-backed trace），使未来的调用可以将其作为记忆进行检索。

---

## 它是如何运作的（How It Works）

在智能体（Agent）系统中，智能体和子智能体通常只是一些异步函数——它们接收输入、调用大语言模型（LLM），然后返回结果。`cognee.agent_memory` 装饰器正是为这种模式量身定制的。

在函数执行之前，该装饰器会搜索配置好的数据集，并将结果作为上下文提供到函数内部。接着，该函数会在其模型调用中使用这段上下文（通常是通过将其包含在系统提示词中）。在函数返回结果后，如果设置了 `save_session_traces=True`，它的输入、输出以及检索到的上下文就会被保存到专门针对该智能体工作流的“会话追踪存储（session-backed trace store）”中。这意味着，**智能体自身的执行历史会变成未来调用中可被检索的记忆。**

## 执行模型调用（Making the Model Call）

需要注意的是：**装饰器本身不会去调用 LLM，调用动作是由你的函数完成的**。

当你的函数调用了 `LLMGateway.acreate_structured_output()` 时，网关（gateway）会自动将检索到的记忆前置追加（prepend）到文本输入中。这就不需要在函数体内部编写任何额外的代码——正常调用 LLMGateway 就足够了。（在官方的[智能体记忆快速入门指南](https://docs.cognee.ai/guides/agent-memory-quickstart)中可以找到完整的可运行示例）。

## 何时使用它（When to Use It）

`cognee.agent_memory` 装饰器在函数的生命周期边界上完成了两件事：
*   **检索提取 (`with_memory=True`)**：在函数运行之前，Cognee 会从数据集中提取相关的上下文，并使其可用于随后的模型调用。
*   **追踪持久化 (`save_session_traces=True`)**：在函数返回之后，Cognee 会将输入、输出和记忆上下文存储到由会话支持的追踪存储中。随后的调用可以将这些追踪记录作为记忆提取出来，这样智能体就能从自身的执行历史中累积上下文。

当你希望一个智能体或子智能体函数在每次运行时都能一致地拥有记忆、记录其执行过程，或者两者兼顾，且不想每次都在函数体内添加重复逻辑时，请为该函数应用这个装饰器。

---

## 记忆的来源（Memory Sources）

该装饰器可以读取的记忆，主要通过以下两种方式进行填充：

1.  **外部知识（External knowledge）—— 提前处理好的文档**：
    *   使用 `cognee.remember(...)` 将源数据存储起来。
    *   （可选）随后使用 `cognee.improve(...)` 来深化该数据集的知识图谱。

2.  **智能体来自追踪记录的自我记忆（Agent self-memory from traces）—— 启用 `save_session_traces=True`**：
    *   在每次调用结束后，装饰器都会将一个追踪步骤写入针对该智能体工作流的会话支持存储中。这个追踪持久化步骤不需要你再去单独调用一次 `remember()`。
    *   随后的调用可以将这些先前的追踪记录作为记忆提取出来，从而使智能体能基于其自身的执行历史构建上下文。

这两种记忆来源是可以**组合使用**的：外部知识来自于数据集，而智能体追踪记忆来自于会话追踪存储。

如果你通过 `with_memory=True` 启用了基于数据集的检索，参数 `dataset_name` 必须与存储该记忆的数据集名称相匹配。当启用了访问控制（多用户模式）时，用户需要同时拥有该数据集的**读取和写入权限**。相比之下，基于会话的追踪记忆则是通过 `user` 和 `session_id` 来划定作用域隔离的。

---

## 如何选择检索查询词（Choosing a Retrieval Query）

当启用了 `with_memory=True` 时，你需要设置以下两种检索查询选项之一：
*   **`memory_query_fixed`**：在每一次调用时都使用同一个固定的查询词。当函数总是需要提取同一种类的上下文时，使用此选项。
*   **`memory_query_from_method`**：从一个具名的函数参数中提取查询词。当检索的意图需要随着输入变化而变化时，使用此选项。

如果你两个都不设置，装饰器会默认**回退使用调用该函数时传入的第一个字符串类型的参数**（会自动忽略 `user`、`dataset_name` 和 `session_id` 等非业务参数）；如果它连字符串参数都找不到，那么它就会在本次调用中跳过检索操作。因此，只要查询词的内容很关键，都建议你明确地设置其中一个选项。

**代码示例：固定查询词 (Fixed Query)**
```python
@cognee.agent_memory(
    memory_query_fixed="What animal does the internal codename refer to?",
    dataset_name="agent_memory_demo",
)
async def answer_with_memory() -> str:
    return await ask_llm("What animal does the internal codename refer to?")
```

**代码示例：来自方法参数的查询词 (Query From Method)**
```python
@cognee.agent_memory(
    memory_query_from_method="question",
    dataset_name="agent_memory_demo",
)
async def answer(question: str) -> str:
    return await ask_llm(question)
```

---

## 参数全解析 (Parameters)

*   **`agent_session_name`** (str, 可选)：用于标识装饰器在每次调用时注册的智能体连接的稳定名称。连接 ID 是由这个名称与经过身份验证的用户 ID 组合派生而来的（具体为该名称经过清理后的前缀，加上 `agent_session_name|user_id` 的简短哈希值），因此对于特定用户而言，同一个 `agent_session_name` 总是指向同一个连接，并且可以在 Cognee Cloud 的 Connections 视图中看到。如果省略此参数，系统会在每次调用时生成一个新的 UUID，因此每一次调用都会注册一个全新且独特的连接。装饰器会在被包裹的函数运行前注册连接，并在函数返回（或抛出异常）后注销连接。
*   **`with_memory`** (bool, 默认 `True`)：启用或禁用检索功能。
*   **`with_session_memory`** (bool, 默认 `False`)：将会话追踪存储库中最近的会话追踪反馈包含在注入的记忆上下文中。
*   **`save_session_traces`** (bool, 默认 `False`)：为被装饰的函数调用持久化保存执行追踪记录。
*   **`memory_query_fixed`** (str, 可选)：每次调用时使用的固定检索查询词。
*   **`memory_query_from_method`** (str, 可选)：作为检索查询词使用的函数参数名称。
*   **`memory_system_prompt`** (str, 可选)：用于塑造下游模型调用应如何解释和理解检索到的记忆。
*   **`memory_top_k`** (int, 默认 `5`)：需要检索获取的记忆结果的数量。
*   **`memory_only_context`** (bool, 默认 `False`)：注入原始的检索上下文，而不是由 LLM 生成的完成结果，从而跳过检索阶段的答案生成调用。
*   **`session_memory_last_n`** (int, 默认 `5`)：当 `with_session_memory=True` 时，需要包含的最近会话追踪反馈条目的数量。
*   **`session_id`** (str, 可选)：用于会话追踪检索以及追踪持久化的会话密钥。**建议为每个被装饰的函数提供一个专用的会话**——如果在多个入口点重复使用同一个 `session_id`，会导致不相关的追踪历史被混合在一起。
*   **`dataset_name`** (str, 可选)：当 `with_memory=True` 时，从中检索记忆的数据集。默认值为 `main_dataset`。
*   **`user`** (User, 可选)：用于检索的用户上下文环境。在多用户模式或后台任务流中是必须提供的参数。
*   **`session_trace_summary`** (bool, 默认 `True`)：为每一个保存的追踪步骤生成一份大语言模型（LLM）的总结摘要。将其设置为 `False` 可在不调用大模型生成总结的情况下直接保存该步骤。
*   **`persist_session_trace_after`** (int, 可选)：在会话中每经过 N 个追踪步骤后，将这些会话追踪记录桥接固化到永久的知识图谱中。此功能要求必须设置 `save_session_traces=True`。
*   **`persist_session_trace_raw_content`** (bool, 默认 `False`)：在桥接到图谱时，持久化保留原始的返回值，而不是追踪的总结摘要。
*   **`persist_session_trace_node_set_name`** (str, 可选)：为持久化追踪记录指定的节点集（Node set）名称。默认值为 `agent_trace_feedbacks`。

**⚠️ 绝对遵守的红线规则：**
1. 被装饰的函数必须是**异步的 (`async`)**。
2. `memory_query_fixed` 和 `memory_query_from_method` 是**互斥的**——你最多只能设置其中一个。
3. `with_session_memory`、`save_session_traces` 以及 `persist_session_trace_after` 这三个参数要求系统必须启用了**缓存（caching）机制**（即 `CACHING=true`，默认即为开启状态）；否则，装饰器在函数定义阶段就会直接抛出错误。

------
# 实现方式
From AI

理解你的困惑。`@cognee.agent_memory` 这个装饰器看起来像变魔术一样，因为它**把很多复杂的逻辑隐藏在了后台**。

为了让你彻底明白它的作用，我们先用一个生动的比喻，然后再看一段**真实的、完整的实战代码**，剖析它到底干了什么。

---

### 一、 通俗比喻：克服“失忆症”的客服

假设你写了一个函数（智能体），它的作用是调用大模型来回答用户的问题。
* **如果不加这个装饰器**：你的智能体患有“重度失忆症”。每次用户提问，它都像第一次认识用户一样。你必须手动写很多代码：去数据库查用户的历史聊天记录 -> 去知识库查公司政策 -> 拼接到大模型的 Prompt 里 -> 调用大模型 -> 把大模型的回答再存进数据库。这非常繁琐。
* **加了 `@cognee.agent_memory` 之后**：
  就像给客服配了一个**全自动的隐形秘书**：
  1. 客服接起电话前（**函数运行前**），秘书已经把这名顾客的过往档案和公司政策查好，悄悄放在客服桌上。
  2. 客服回答完毕挂断电话后（**函数返回后**），秘书自动把这次的通话录音和总结记录在案，留作下次备用。

---

### 二、 真实的实战代码示例

下面是一个完整的代码示例，展示了如何用它实现一个**带有“外部知识库 + 自身历史记忆”**的客服智能体。

```python
import asyncio
import cognee
from cognee.infrastructure.llm.gateway import LLMGateway

# ==========================================
# 准备工作：向知识库（Dataset）存入外部规定
# ==========================================
async def setup_knowledge():
    # 存入一条退款政策，放在 "support_dataset" 这个数据集里
    await cognee.remember("公司规定：VIP会员支持7天无理由全额退款。", dataset_name="support_dataset")


# ==========================================
# 核心：定义智能体函数，并贴上记忆装饰器
# ==========================================
@cognee.agent_memory(
    memory_query_from_method="user_question", # 告诉系统：用 user_question 这个参数的内容去知识库里搜！
    dataset_name="support_dataset",           # 去哪个数据集里搜？
    session_id="user_zhangsan_001",           # 当前是谁在聊天？（保持张三的专属记忆）
    save_session_traces=True,                 # 开启“追踪记忆”：把今天的聊天记录记下来，下次还能想起来！
)
async def customer_service_agent(user_question: str) -> str:
    """
    这是一个处理客服问题的智能体函数。
    注意：在这个函数体内部，你完全看不到“搜索数据库”或“拼接历史记录”的代码！
    """
    
    # 必须使用 Cognee 提供的 LLMGateway 来调用大模型
    llm = LLMGateway()
    
    # 我们像往常一样向大模型提问，不用手动拼接任何记忆
    response = await llm.acreate_structured_output(
        text_input=user_question,
        system_prompt="你是一个贴心的客服助理。请根据系统为你提供的背景记忆来回答问题。"
    )
    
    return response.text


# ==========================================
# 模拟真实对话场景
# ==========================================
async def main():
    await setup_knowledge()
    
    print("--- 第一轮对话 ---")
    # 用户第一次提问
    q1 = "你好，我是VIP会员，我想退掉昨天买的键盘，可以吗？"
    a1 = await customer_service_agent(user_question=q1)
    print(f"用户: {q1}")
    print(f"AI: {a1}") 
    # AI 预期回答："可以的，根据公司规定，VIP会员支持7天无理由全额退款..." 
    # (因为装饰器在函数运行前，去 support_dataset 查到了政策，并塞给了 LLM)
    
    print("\n--- 第二轮对话 ---")
    # 用户第二次提问（代词追问，测试短期记忆）
    q2 = "那这个退款会退到哪里？直接退回我的微信吗？"
    a2 = await customer_service_agent(user_question=q2)
    print(f"用户: {q2}")
    print(f"AI: {a2}")
    # AI 预期回答："是的，您昨天买的键盘的退款会按原路退回微信..."
    # (因为 save_session_traces=True，装饰器把第一轮的对话自动存了，并在这次悄悄塞给了 LLM，所以 AI 知道“这个”指的是键盘)

if __name__ == "__main__":
    asyncio.run(main())
```

---

### 三、 深度剖析：这中间的“魔术”是怎么实现的？

你可能会问：**我在 `customer_service_agent` 函数里根本没写任何拼接记忆的代码，大模型是怎么知道那些背景知识的？**

这就是 `@cognee.agent_memory` 装饰器和 `LLMGateway` 配合打出的连招，具体步骤如下：

#### 阶段 1：函数即将执行（拦截与检索）
当你调用 `await customer_service_agent("我想退掉键盘")` 时，装饰器拦截了这次调用。
1. 它看到 `memory_query_from_method="user_question"`，于是提取出 `"我想退掉键盘"`。
2. 它拿着这句话，去 `support_dataset` 数据集里执行了一次隐式的图谱检索。
3. 它把检索到的知识（“VIP全额退款”），以及这个 `session_id` 之前的聊天记录，**暂存在了 Python 的后台上下文变量（Context Variables）中**。

#### 阶段 2：函数内部执行（无缝注入）
代码执行到了 `llm.acreate_structured_output(...)`。
由于你是用 Cognee 的 `LLMGateway` 调用的 LLM，网关非常聪明。它会在后台去检查：“刚刚装饰器有没有查到什么记忆？”。
如果发现了记忆，**网关会自动把这段记忆拼接到你原本的 Prompt 的最前面**（即 prepend）。
大模型实际收到的输入大概是这样的（伪代码）：
> **[系统隐藏注入的记忆]**：
> 相关背景：公司规定VIP会员支持7天无理由全额退款。
> 历史对话：无
> =====================
> **[用户的实际问题]**：我想退掉键盘

#### 阶段 3：函数执行完毕（自动留痕）
当 `response.text` 返回后，装饰器由于看到了 `save_session_traces=True`，它会在后台发起一次异步写入：
将 `[输入: 我想退掉键盘] -> [参考上下文: VIP退款政策] -> [输出: 可以的，支持退款]` 打包成一条“追踪轨迹（Trace）”，存入 `user_zhangsan_001` 这个会话中。

### 总结
`@cognee.agent_memory` 的终极作用就是**“帮你省掉写 RAG（检索增强生成）管道的脏活累活”**。你只需要专注写业务逻辑（接收输入 -> 调用 LLM -> 返回结果），检索知识、维护上下文、记录对话历史，全交给这个装饰器一行代码搞定。