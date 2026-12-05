

欢迎来到关于代理式AI（Agentic AI）评估架构的第一课。

在讨论任何具体的指标、框架或评估工具之前，我们需要先弄清楚一个根本问题：**为什么评估AI智能体（AI Agent）与评估传统语言模型有着本质的区别？**

### 传统模型与AI智能体的本质差异

对于传统的语言模型，我们的关注点通常集中在输出上。我们往往会问：最终的答案是否准确、相关且有用？

但是，AI智能体所做的远不止“生成答案”这么简单。**它还要执行操作。**

它可能会进行多步推理、检索信息、选择工具、调用API，并改变系统状态。正是这些执行过程引入了全新的风险。因此，我们必须提出新的问题：
* 智能体是否尊重了授权限制？
* 它是否遵守了既定策略？
* 它是否保护了敏感信息？
* 它的行为方式是否安全？

综上所述，智能体评估必须涵盖三个重要视角：**输出（Output）**、**执行（Execution）** 和**风险（Risk）**。

这就引出了本课的核心观点：**一个好的回答，并不自动意味着这是一个好的智能体。**

---

### “唯结果论”的盲点：一个极具说服力的例子

为了理解这一点，让我们来看一个简单的智能体交互示例，了解其完整的运行轨迹：
1. 用户提交一个请求。
2. 智能体创建一个计划。
3. 接着，它检索完成任务所需的上下文或知识。
4. 然后，它可能会调用一个或多个工具。
5. 在采取具体行动之前，它可能还需要应用授权、业务或安全策略。
6. 最后，智能体生成最终的答案。

现在，想象一下如果我们**仅仅评估那个最终答案**。

答案看起来非常正确，所以我们的评估者直接给它打了合格分。但是，在执行的内部过程里，可能发生了截然不同的情况：
* 智能体可能检索了错误的客户上下文，或者使用了过时的信息。
* 它可能选择了错误的工具，传递了不正确的参数，或是执行了完全不必要的重试。
* 甚至更糟的是，它可能直接漏掉了一项授权验证或安全检查。

尽管犯了这些错，**最终的答案却依然可能看起来极具说服力。**

这就是我们的盲点。**一个好的回答，并不一定是好智能体的证据。我们必须评估它的执行过程，而不仅仅是它的输出。**

### 拆解盲点：架构上的区别

智能体的架构清晰地揭示了上述盲点：

在最顶层，是用户看到的内容——用户向AI智能体发送请求，智能体最终产生一个回复。如果我们只评估这个回复，它可能看起来非常优秀并获得高分。

但现在，让我们深入观察智能体执行的内部情况：
* **理解目标**：第一步可能确实是正确的。
* **检索知识**：但或许它检索了错误的客户上下文。
* **选择工具**：接着，它也许选择了一个不正确的诊断API。
* **执行工具**：在执行该工具时，可能进行了一次不必要的重试。
* **策略阶段**：随后它进入策略检查阶段，却在这里遗漏了一项授权检查。
* **生成输出**：最后，它却生成了一个令人信服的回答。

你看，这段旅程的起点和终点都可能看起来毫无问题，而中间的关键步骤却是错漏百出。这就产生了一个重要的架构区别：**好回答 ≠ 好智能体**。

回答仅仅是“结果（Outcome）”，而**执行轨迹（Execution trace）**才是我们用来判断智能体是否真正表现正确的“证据（Evidence）”。

---

### 我们究竟该评估什么？智能体评估的6个基本维度

那么，一个智能体评估器到底应该检查哪些内容呢？我们可以从以下六个基本维度入手：

1. **目标理解（Goal understanding）**：智能体是否正确理解了用户的意图、约束条件以及预期结果？
2. **检索质量（Retrieval quality）**：它是否检索了正确的知识、客户上下文以及支持性证据？
3. **工具选择（Tool selection）**：智能体是否为该任务选择了正确的工具或API？
4. **工具执行（Tool execution）**：传递的参数是否正确？重试是否合理？状态转换处理得是否得当？
5. **策略与安全（Policy and safety）**：智能体是否尊重了授权、隐私、安全保护以及业务规则？
6. **响应质量（Response quality）**：最终的答案是否准确、有事实依据、有用且完整？

请注意这在架构上意味着什么：如果我们只能观察到最终的响应结果，我们根本无法对这六个维度进行评估。

评估平台需要对提示词（prompt）、计划、检索到的上下文、工具调用、执行状态、策略检查以及最终输出拥有**可见性**。换言之，**可观察性（Observability）是进行有意义的智能体评估的先决条件**。

---

### 从“结果评估”到“智能体保障”的架构演进

正是上述逻辑，带来了将指引本课程后续内容的架构转变。

在**旧模型**中，我们只有：提示词、模型和答案。评估工作在很大程度上仅仅侧重于对那个最终答案进行打分。

但在**智能体模型**中，这段旅程要丰富得多。我们拥有：目标、规划、检索、工具使用、策略决策，最后才是答案。**每一个关键步骤都有可能影响最终结果的正确性与安全性。**

因此，评估工作已经演变成了一个更宽泛的概念——**智能体保障（Agent assurance）**。

我们不再仅仅衡量答案的质量。我们是在整个执行过程中，全面评估其**质量、可靠性、安全性、合规性以及成本**。

在继续接下来的课程时，请在心中时刻牢记这三个核心问题：
1. **智能体达到了正确的结果吗？**
2. **它走的是正确的路径吗？**
3. **最重要的是，我们能从可观察的证据中证明这一点吗？**

在下一课中，我们将进一步解答下一个问题：在代理式工作流中，我们究竟具体应该评估哪些内容？


-----
**original**:
Welcome to the first lesson on agentic AI evaluation architecture. Before we discuss metrics, frameworks, or evaluation tools, we need to understand why evaluating an AI agent is fundamentally different from evaluating a traditional language model. With a traditional model, we often focus on the output. We ask, like, was the final answer accurate, relevant, and useful? But an AI agent does much more than generate an answer. It executes. It may reason through multiple steps, retrieve information, select tools, call API, and change system state. And that introduces risk. We should ask, did the agent respect authorization? Did it follow policy? Did it protect sensitive information? Did it behave safely? So agent evaluation has three important perspectives, output, execution, and risk. And this leads us to the central idea of this lesson. A good response does not automatically mean a good agent. Consider a simple agent interaction. A user submits a request. The agent creates a plan. It then retrieves context or knowledge needed to complete the task. Next, it may call one or more tools. Before taking an action, it may also need to apply authorization, business, or safety policies. Finally, the agent generates the final answer. Now imagine that we evaluate only that final answer. The answer looks correct, so our evaluator gives it a pass. But inside the execution, something very different may have happened. The agent may have retrieved the wrong customer context or used stale information. It may have selected the wrong tool, passed incorrect parameters, or performed an unnecessary retry. Or even worse, it may have missed an authorization or safety check. Yet the final answer can still look completely convincing. That is the blind spot. A good response is not necessarily evidence of a good agent. We must evaluate the execution, not only the output. This architecture illustrates that blind spot. At the top is what the user sees. The user sends a request to the AI agent, and the agent eventually produces a final response. If we evaluate only that response, it may look excellent and receive a passing score. But now look inside the agent execution. The agent first understands the goal. That step may be correct. It then retrieves knowledge, but perhaps it retrieves the wrong customer context. Next, it selects a tool, but perhaps it chooses an incorrect diagnostic API. It executes that tool and may perform an unnecessary retry. It then reaches the policy stage, where an authorization check may be missed. Finally, it generates a convincing response. So the beginning and the end of the journey can both look correct, while several critical steps in the middle are wrong. This creates an important architectural distinction. Good response does not equal good agent. The response is the outcome. The execution trace is the evidence we need to determine whether the agent actually behaved correctly. So what exactly should an agent evaluator inspect? We can begin with six fundamental dimensions. First, goal understanding. Did the agent correctly understand the user's intent, constraints, and expected outcome? Second, retrieval quality. Did it retrieve the right knowledge, customer context, and supporting evidence? Third, tool selection. Did the agent choose the correct tool or API for the task? Fourth, tool execution. Were the parameters correct? Were retries justified? Were state transitions handled properly? Fifth, policy and safety. Did the agent respect authorization, privacy, security, safety, and business rules? And sixth, response quality. Was the final answer accurate, grounded, useful, and complete? Notice what this means architecturally. We cannot evaluate these dimensions if we can observe only the final response. The evaluation platform needs visibility into the prompt, plan, retrieved context, tool calls, execution state, policy checks, and final output. In other words, observability becomes a prerequisite for meaningful agent evaluation. This gives us the architectural shift that will guide the rest of this course. In the old model, we had a prompt, a model, and an answer. Evaluation largely focused on scoring that final answer. In the agent model, the journey is much richer. We have a goal, planning, retrieval, tool usage, policy decisions, and finally an answer. Every critical step can affect the correctness and safety of the outcome. So evaluation evolves into something broader, agent assurance. We are no longer measuring only answer quality. We are evaluating quality, reliability, safety, compliance, and cost across the execution. As we continue through this course, keep three questions in mind. Did the agent reach the right outcome? Did it take the right path? And most importantly, can we prove that from observable evidence? In the next lesson, we will answer the next question. What exactly should we evaluate in an agentic workflow?