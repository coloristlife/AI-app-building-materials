https://github.com/UKGovernmentBEIS/inspect_ai

https://www.youtube.com/watch?v=3W_VOUadcqU


**Inspect AI** 是一款由**英国人工智能安全研究所（UK AI Safety Institute, 简称 UK AISI）**开发，并于 2024 年 5 月开源的**大语言模型（LLM）与 AI 智能体（Agent）评测框架**。

它目前已经成为前沿 AI 实验室（如 Anthropic、DeepMind 等）以及开源社区评估大模型能力与安全性的**行业标准工具之一**。它旨在为学术界和工业界提供一个标准化、可扩展且灵活的平台，用于衡量模型在逻辑推理、代码编写、多模态理解，特别是**自主智能体（Agentic）工作流**方面的表现。

### 为什么前沿评测（如 HLE）都倾向于使用 Inspect AI？

与过去只能做“单轮多选题打分”的传统评测框架不同，Inspect AI 是专为**复杂、多步、长程任务**设计的。它的核心优势包括：

#### 1. 经典且灵活的三段式架构
Inspect 将评测过程抽象为三个解耦的核心组件：
*   **Dataset（数据集）**：输入测试用例。
*   **Solver（求解器）**：定义模型或 Agent 如何解决问题。你可以配置提示词策略（如思维链 Chain-of-Thought）、赋予模型哪些外部工具（如计算器、Python 执行器、网页浏览器），甚至可以定义多智能体（Multi-agent）协作逻辑。
*   **Scorer（评分器）**：评判模型输出正误。除了精确匹配（Exact Match）外，它还原生支持强大的“大模型作为裁判（LLM-as-a-Judge）”功能。

#### 2. 原生的工具调用与安全沙盒（Sandboxing）
当你在评估高难度任务（如需要复杂数学计算或系统级操作的任务）时，模型往往需要编写并执行代码。Inspect 内置了强大的沙盒机制（支持 Docker、Kubernetes 等），可以安全隔离地运行模型生成的不可信代码，防止其破坏宿主机环境。

#### 3. 强大的可视化看板（Inspect View）
它内置了一个名为 `Inspect View` 的本地 Web 界面。当你的 Agent 尝试解决一道难题时，看板不仅会显示最终结果对错，还会**记录下模型思考的每一步、工具调用的请求和返回日志（Trace）**。这对研究人员分析模型为何失败、评估其可靠性至关重要。

#### 4. 模型无关的统一接口
无论是 OpenAI 的 GPT、Anthropic 的 Claude、Google 的 Gemini，还是本地部署的开源模型，都可以通过更改一行配置直接接入评测。

### Inspect AI 在 HLE (Humanity's Last Exam) 中的作用

在你提到的 **HLE（人类终极考试）**项目中，使用 Inspect AI 是非常标准的做法。

*   **社区集成（Inspect Evals）**：目前，UK AISI 维护着一个名为 **Inspect Evals** 的开源评测集仓库，HLE、SWE-bench（软件工程评测）、GAIA（通用 Agent 评测）等当前难度极高的新一代 Benchmark 都已经被社区用 Inspect 框架写好了标准化实现。
*   **权威性与可复现性**：在论文或报告中声明“使用 Inspect AI 运行了 HLE”，等于向业界释放了一个信号——你们的评测不仅测试了结果的对错，还使用了目前全球顶尖 AI 安全机构认可的标准，其过程（如 Prompt 设定、环境配置、裁判打分机制）是**严谨、可追溯、防污染且可复现的**。


# references 
https://ai-tldr.dev/learn/evaluation-safety/evaluation-basics/what-is-inspect-aisi/
