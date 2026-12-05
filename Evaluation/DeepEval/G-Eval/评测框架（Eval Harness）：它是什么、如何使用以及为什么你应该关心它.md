https://deepeval.com/blog/what-is-an-eval-harness

在 2026 年，对你我而言，代理框架（Agent harness）几乎代表了**一切**。对于 AI 代理来说，代理框架就是代理中除了大模型本身之外的所有东西——想想内存、工具调用、API 函数，以及最最重要的：**评测（evals）**。换句话说，它是让 AI 代理得以运行的“模型外围基础设施”。

通过简单的推导，你可能会觉得评测框架就像代理的“评估层”那么简单，对吧？嗯，并不完全是。这就是今天要讨论的核心内容。

---

## 什么是评测框架？

**评估框架是 AI 代理的验证层。** 注意，它是专门为 AI 代理服务的，而不单单是针对模型。这可能会引起矛盾：我们刚才不是才说过评测框架是代理框架的一部分，而代理框架包裹着模型(wraps around the model)吗？

澄清一下：代理框架并不是包裹在模型外面的一层单一外壳(wrapper)，而是分为多个层次，在代理的整个生命周期中处理工具编排、状态持久化(state persistence)、错误恢复(error recovery)、验证循环以及安全性强制执行。

这些层分为三个级别：
* **运行时（Runtime）**：保持模型运行的核心循环，包括提示词构建(prompt construction)、输出解析和错误处理。
* **能力（Capabilities）**：代理实际能做什么，例如工具、内存、状态和上下文管理。
* **保障（Assurance）**：最外层的护栏，包括子代理编排和验证循环。

保障层中的验证循环，正是**评测框架栖息的地方**(where the eval harness lives)。

---

## 评测框架(the eval harness) 并非你想象的那样

在继续之前，必须澄清一件事：一个评测（相同的数据集、相同的指标）可以出现在两个不同的地方( in two places)：

* **离线 / 开发期（Offline / dev-time）**：针对固定数据集运行，不针对线上真实流量。这就是 DeepEval 循环和 CI 门禁。它不在提供给用户的代理运行时路径上(in the runtime path of the agent serving a user)，真实用户发送的任何内容都不会触及它。这才是纯粹意义上(in the pure sense)的“评测”：在带外（out of band）对照真实标准（ground truth）衡量行为。
	 out of band : **使用一条与主数据传输通道相隔离的、独立的通道来进行控制、管理、测试或通信**
* **线上 / 运行时（Online / runtime）**：在代理服务用户的同时，对实际的请求/响应进行运行，并可以根据结果采取行动——阻止输出、重试、升级、回退。一旦它处于实时路径上并对响应进行把关，那它就是**护栏（Guardrail），而不是评测**。评分机制可能完全相同（比如大模型裁判、忠实度检查），但它的角色变了。它不再是为了你的利益进行测量，而是为了用户的安全进行拦截。

在实践中，运行时版本——即护栏——正在变成一种商品(a commodity)：拦截不良输出并进行重试或回退越来越现成(off-the-shelf)，它其实属于运行时层的错误处理部分，而不是这里讨论的内容。

既然我们已经确定了评测框架专属于离线/开发期验证，接下来看看它是如何工作的。

---

## 评测框架由指标和数据集组成

评测框架的核心是**基准测试（Benchmark）**的概念。传统上，像 MMLU 和 Big Bench Hard 这样的学术基准是针对基础模型的。它们是为学术研究人员通过流行项目（如 LM Eleuther 和 Stanford HELM）查看模型性能而构建的，而不是供 AI 工程师循环迭代其 AI agents 的。

但这并不意味着基准测试的概念不能应用于 AI agents。当使用评测框架对 AI agent 进行基准测试时，我们需要两样东西：
1. [指标（Metrics）](https://deepeval.com/docs/metrics-introduction)
2. [数据集（Datasets）](https://deepeval.com/docs/evaluation-datasets)

这两者都是针对你的代理用例定制的。评测框架内的一个验证循环通常涉及：
1. 遍历你的金标准数据集。
2. 对于数据集中的每一个金标准：
   * 调用你的代理。
   * 收集响应，以及可用的执行追踪轨迹（Trace）。
3. 使用所有收集到的响应和轨迹在其上运行你的指标套件。

一旦完成，你就会获得一组关于代理在特定数据集上表现的初始得分。在多个代理版本上运行此操作，你就能清楚地了解哪个代理表现最好。

### 设置评测框架

**DeepEval *就是* AI 代理的评测框架**，它自然包含为你生成或从知识库加载现有数据集的手段，同时提供了 50 多个开箱即用(50+ ready to use)的 LLM-as-a-judge 指标。

你可以使用 DeepEval 原生的 Pytest 集成将其作为测试文件包含在内，该测试 100% 在 CI 中运行，并在出现失败时阻止发布。以下是 LangChain 代理评测框架的示例：

```python title="test_langchain_agent.py"
import pytest
from langchain.agents import create_agent
from deepeval import assert_test
from deepeval.integrations.langchain import CallbackHandler
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.metrics import TaskCompletionMetric

def multiply(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b

agent = create_agent(model="openai:gpt-4o-mini", tools=[multiply], system_prompt="Be concise.")
dataset = EvaluationDataset(goldens=[
    Golden(input="What is 8 multiplied by 6?"),
    Golden(input="What is 7 multiplied by 9?"),
])

@pytest.mark.parametrize("golden", dataset.goldens)
def test_langchain_agent(golden: Golden):
    agent.invoke(
        {"messages": [{"role": "user", "content": golden.input}]},
        config={"callbacks": [CallbackHandler()]},
    )
    assert_test(golden=golden, metrics=[TaskCompletionMetric()])
```

```bash
deepeval test run test_langchain_agent.py
```

https://deepeval.com/docs/getting-started

---

## 评测框架的行为随使用者而异

这里的“使用者”指的不是实习生、工程经理，而是像 **Claude Code 这样的编程助手（Coding agents）**。

> **提示**：在进入下一部分之前，我们先做一个小小的思维发散（Quick detour），因为接下来的内容会借用 Claude Code 的专业词汇，我们最好先把这些概念理清楚。如果你想看完整版，Anthropic 官方对此有一篇很好的文章。

https://claude.com/resources/articles/how-claude-code-works-in-large-codebases-best-practices-and-where-to-start

还记得我们前面说过，**代理框架（Agent harness）**是指模型周围所有让它得以运转的组件吗？Claude Code 也有它自己的专属版本——也就是 Anthropic 围绕大模型包裹的**脚手架（Scaffolding）**，正是这层外壳让大模型能够自如地浏览代码库并编写出优秀的代码。

他们的观点非常直白、毫不避讳：**框架（Harness）的重要性与模型本身不相上下。** 一个能力较弱的模型，如果配上一个精心构建的框架，也能轻松击败一个“裸跑”（即没有任何外围工具和脚手架辅助）的更强模型。
### 理解 Claude Code 的框架

Anthropic 的脚手架（Scaffolding）将模型包裹其中，使其能够浏览代码库并编写优秀的代码。弱模型配合优秀的框架，可以击败裸跑的强模型。

这个框架由少数几个命名扩展点构建而成，每个扩展点在不同时间加载：

| 组件 | 是什么 | 加载时机 |
| :--- | :--- | :--- |
| `CLAUDE.md` | Claude 自动读取的上下文文件——项目规范、注意事项 | 每个会话（Session） |
| Hooks | 在特定时刻触发的脚本；以确定性方式强制执行规则 | 由事件触发 |
| Skills | 针对特定任务类型的打包指令，仅在相关时加载 | 按需加载 |
| Plugins | Skills + hooks + MCP 配置打包成一个可安装的包 | 安装后始终可用 |
| MCP servers | 模型无法直接触及的外部工具和数据的连接 | 配置后始终可用 |




### 一、 Claude Code 会话的完整生命周期

1. **Session starts → `CLAUDE.md` loads（会话开始 → 加载 `CLAUDE.md`）**
   * **机制**：在你输入任何任务之前，Claude 会自动读取根目录的全局 `CLAUDE.md` 文件以获取宏观全局观，并向下遍历子目录寻找局部规范。
2. **Start hook fires (optional)（启动钩子触发 - 可选）**
   * **机制**：启动钩子（Start hook）可以动态注入团队或模块特定的上下文，无需手动配置即可将会话引导至代码库的正确部分。
3. **You prompt → skills load on demand（你输入提示词 → 按需加载 Skills）**
   * **机制**：Claude 将你的任务与相关的 Skill 进行匹配，仅在需要时才引入专门的工作流——例如用于漏洞检查的安全审查 Skill、针对支付目录的部署 Skill 等。
4. **Claude works → LSP + MCP servers do the reaching（Claude 工作 → LSP + MCP 服务器进行外部触达）**
   * **机制**：在导航时，LSP 提供符号级精度（“跳转到定义”、“查找引用”），而不是靠文本盲目猜测；MCP 服务器则让 Claude 能够访问它原本无法触及的内部工具、文档或搜索。繁重的探索工作可以交由子代理（Subagent）处理，它只向父代理返回最终发现。
5. **Action happens → hooks enforce（动作发生 → Hooks 强制执行）**
   * **机制**：在文件写入或提交等事件发生时，Hooks 会运行确定性检查（lint、format、tests）——无论 Claude 是否记住了这些规则，它们都会强制执行。
6. **Session ends → stop hook reflects（会话结束 → 停止钩子反思）**
   * **机制**：停止钩子（Stop hook）可以在上下文依然新鲜的时候，回顾会话期间发生的事情并提议更新 `CLAUDE.md`，使整个设置在下一次会话时实现“自我进化”。




### 二、 核心痛点：为什么“没有评测框架（Eval Harness）”值得担忧？

**注意看这个表中没有的是什么：任何类似于“评测”的东西。** Claude Code 的框架旨在将正确的上下文输入模型并塑造其行为。它没有针对真实标准（ground truth）衡量输出的原生概念。

这段文字话锋一转，点出了一个关键事实：
> **请注意表格中没有出现的东西：任何类似于“评测（Eval）”的东西。**  
> Claude Code 自身的框架（Harness）旨在将正确的上下文输入模型并塑造其行为。它**没有内置的、针对真实标准（Ground Truth）衡量输出的概念**。

#### 为什么这对“Vibe Coding AI 代理”的人来说是个严重的问题？
* **传统软件是确定性的（Deterministic）**：
  Claude Code 自带的 Hooks 能够通过跑单元测试（Unit Tests）、Lint 检查来验证它写出来的普通软件（比如写个网页、写个 API）。测试绿了就是绿了，红了就是红了。
* **但 AI 代理（AI Agent）是非确定性的（Non-deterministic）**：
  如果你用 Claude Code 去写一个 **AI 代理本身**（例如让它去规划任务、调用工具、多步推理），**没有任何一个现成的单元测试或 Linter 能告诉你：“这个代理刚才的表现究竟忠不忠实？它的推理计划是不是最优的？”**
  * 你无法用一个简单的 `assertEqual` 去断言一个代理的思维过程。
  * Claude Code 可以帮你在代码里写出这个代理的框架，但它**无法在开发过程中自动评判这个代理智商高不高、有没有产生幻觉、工具调用参数对不对**。

因此，对于那些正通过“氛围编程（Vibe Coding）”让 AI 去创造另一个 AI 代理的开发者而言——如果缺乏像 DeepEval 这样专门针对 AI 行为进行灰度评测的 **Eval Harness（评测框架）**，你写出来的代理大概率会在复杂的生产环境中频频翻车。


对于那些使用“Vibe Coding”（氛围编程）构建 AI 代理的人来说，这应该引起中度担忧（moderately concerning）。

>开发者完全退居幕后，变成了一个“产品经理”或“总指挥”**。你只需要用大白话（自然语言）向 AI 描述你想要什么功能，AI 就会全盘接管并生成所有的源代码。你甚至不用去逐行检查底层代码写了什么，只需运行它、看效果，然后凭“直觉（Vibe）”告诉 AI：“这里改得酷一点”、“那个按钮再往左挪点”.
>Karpathy 当时发推文形容，有了强大的大模型后，写代码的感觉变了——你不再需要关注底层的语法细节，而是去感受整个项目的“氛围（Vibe）”，像指挥家一样通过不断的对话引导 AI 拼凑出整个应用
---

## 将 DeepEval 用作 Claude Code（或任何编程助手）的评测框架

对于 Claude Code 编写的大多数代码来说，这没问题——输出是确定性的。测试是绿的或红的；钩子（hook）可以检查它。但构建 AI 代理打破了这一点。

对于“这个响应是否忠实？”并没有现成的 `assertEqual`。输出是非确定性的——这是钩子和代码检查工具（lint）无法捕获的唯一东西。Claude Code 的框架可以验证它编写的软件，但无法验证它编写的代理。

将 DeepEval 提供的常规评测框架映射到 Claude Code 的框架中：

| Claude Code 组件 | 在 CC 框架中的工作 | DeepEval 在这里提供什么 | 是评测还是护栏？ |
| :--- | :--- | :--- | :--- |
| Skill | 任务需要时按需加载专业专长 | **DeepEval Skill**——模板、50+ 指标目录，以及当你输入“添加评测并修复失败项”时代理遵循的迭代循环护栏。 | **评测** — 离线、代理驱动 |
| Hook | 在事件发生时确定性触发 | 绑定到停止或提交前钩子（stop/pre-commit hook）的 `deepeval test run`，使绿色的指标成为门禁而非建议。 | **评测** — 离线、强制执行 |
| Plugin | 将 skills + hooks + MCP 配置打包分发给团队 | 打包好的 skill + eval 钩子 + 数据集，团队全员安装，使循环不再是部落知识。 | **评测** — 分布式 |

设置评测框架只需[安装 DeepEval 技能](/docs/vibe-coder-quickstart)：
```bash
npx skills add confident-ai/deepeval --skill "deepeval"
```

在底层，DeepEval 串联了一系列 CLI 命令，构成了 Claude Code 框架可以利用的评测框架。这包括用于生成数据集的 `deepeval generate`，以及根据你偏好的指标运行评测套件的 `deepeval test run`。

**追踪轨迹也会自动捕获**在本地 `.json` 文件中。CC 可以运行 `deepeval inspect` 直接查看追踪，以避免指标过拟合（overfitting）。
![[Pasted image 20261128150944.png]]

---

## 结论：构建评测框架的框架

我们最初的定义是代理框架是模型周围的一切——内存、工具、评测，然后将评测框架称为该代理框架所产生代理的验证层。当 Claude Code 借助 DeepEval 来构建代理时，这两个定义坍缩到了一起：一个编程助手正在使用一个框架来检查它正在编写的代理。

这与其他一切不同。其框架的其余部分都是关于输入正确的上下文和输出好的代码。没有一个对生成的代理是否真正表现良好有看法。这就是评测框架填补的空白，而且恰恰是在这里，一个通过的测试无法告诉你任何信息，因为“这个响应是否忠实？”并不是 lint 或单元测试能够回答的问题。

随着模型趋同，这一点更加重要。当每个人都可以访问大致相同的最前沿模型时，其周围的框架就是差异化的所在，而评测正是该框架中决定你实际发布什么的部分。你发布的不是模型第一版写出的东西，而是**经受住评测考验的版本**——这是一个深思熟虑的选择，而不是模型聪明的副作用。

DeepEval 是免费且 100% [在 GitHub 上开源的](https://github.com/confident-ai/deepeval)。

---

## 常见问题 (FAQs)

- **什么是评测框架？**
  评测框架是 AI 代理的验证层——负责端到端运行评估的基础设施。它遍历金标准数据集，在每个金标准上调用你的代理，收集响应和执行追踪，并使用一套指标对其进行评分。它位于离线/开发期路径中，而不是实时的请求路径中。
- **评测（Eval）和护栏（Guardrail）有什么区别？**
  评分机制可以完全相同——相同的大模型裁判或忠实度检查。改变的是它运行的**地方**。评测离线针对固定数据集运行，以对照真实标准衡量行为。护栏在线上实时的请求路径中运行，并对结果采取行动（阻止、重试、升级、回退）。一旦检查对真实用户的响应进行了把关，它就是护栏，而不是评测。
- **评测框架与代理框架有什么区别？**
  代理框架是模型周围使代理工作的的一切——运行时循环、工具、内存、状态和护栏。评测框架是保障层中的一个特定部分：告诉你代理产生的东西是否真的好的验证循环。因此，评测框架是更广泛的代理框架的一部分，而不是替代品。
- **Claude Code 有内置的评测框架吗？**
  没有。Claude Code 的框架——`CLAUDE.md`、hooks、skills、plugins 和 MCP 服务器——旨在将正确的上下文输入模型并塑造其行为。它没有对照真实标准衡量输出的原生概念。这对于确定性代码没问题，但它无法回答诸如“这个响应是否忠实？”之类的非确定性问题——这正是 DeepEval 这样的评测框架所填补的空白。
- **如何将 DeepEval 作为评测框架添加到编程助手中？**
  Skill 是按需加载的，因此安装 DeepEval 技能就足以赋予编程助手一个它可以驱动的评测框架：运行 `npx skills add confident-ai/deepeval --skill "deepeval"`。在底层，它串联了 CLI 命令——用于数据集的 `deepeval generate`、用于指标套件的 `deepeval test run`、以及用于查看本地捕获追踪的 `deepeval inspect`。
- **我需要 Confident AI 才能使用 DeepEval 吗？**
  不需要。DeepEval 是免费且 [100% 开源的](https://github.com/confident-ai/deepeval)，完全在你的机器上运行——追踪在本地的 `.json` 文件中捕获。Confident AI 是一个独立的可选产品，用于进入生产环境之后：它浮现失败的生产追踪，并将其转化为下一次评测的金标准。