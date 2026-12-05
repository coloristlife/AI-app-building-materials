
在上一节课中，我们确立了一个重要的原则：**一个好的回答，并不一定意味着我们拥有一个好的智能体（Agent）。**

顺着这个逻辑，一个显而易见的问题摆在了我们面前：**我们究竟应该评估什么？**

AI智能体绝不仅仅是一个只会“生成文本”的模型，它本质上是**一系列决策与行动的组合**。
首先，它必须理解用户到底想要什么；然后，它必须决定如何达成这个目标。接着，它可能会通过检索信息、调用工具或改变系统状态来采取行动。此外，所有这些行动都必须在适当的控制之下进行，包括遵守授权限制、安全规范、隐私保护以及业务策略。最后，智能体才返回一个有用且正确的结果。

上述任何一个阶段都有可能独立发生故障。这意味着，**评估工作必须紧紧跟随整个工作流的每一步，而不是等到工作流彻底结束后才去检查最终结果。**

在本节课中，我们将定义在后续课程中会一直使用的“评估面（Evaluation surface）”。

---

### 一、 拆解AI智能体评估的五大核心层

我们可以将智能体评估系统性地划分为五个主要层级：

1. **意图与规划（Intent and planning）**
   智能体是否正确理解了目标？是否识别出了约束条件？是否创建了一个合适的计划？
2. **知识与上下文（Knowledge and context）**
   智能体检索到相关信息了吗？对于当前这个特定的请求，这些信息是否有事实依据（grounded）、是否最新（current）且恰当？
3. **工具与行动评估（Tool and action evaluation）**
   智能体选择了正确的工具吗？传递的参数（arguments）正确吗？工具是否执行成功了？重试机制和系统状态的改变处理得当吗？
4. **策略与安全（Policy and safety）**
   在智能体执行任何行动之前，我们需要知道：该行动是否获得了授权？是否符合业务规则、隐私要求、安全控制机制以及安全策略？
5. **结果与用户体验（Outcome and user experience）**
   最终的回复是否正确、完整且有用？这段执行旅程花费了多长时间（延迟）？它的成本是多少？

这五个层级向我们揭示了一个极其重要的真相：**智能体的质量是多维度的。**如果仅仅给出一个简单的“通过”或“失败”的分数，极容易掩盖智能体真正在哪里取得了成功，又在哪里遭遇了失败。

---

### 二、 评估证据与执行轨迹：底层的架构要求

现在，让我们将这些评估维度映射到智能体的实际执行过程中。

一个智能体从**目标**开始，创建**计划**，检索**知识**，选择并执行**工具**，应用必要的**策略**控制，最终生成**回复**。
但在这个工作流的底层，潜伏着同等重要的东西：**评估证据（Evaluation evidence）。**

*   从**目标理解与规划**中，我们可以捕获智能体是否理解了意图，以及计划是否有效。
*   从**检索过程**中，我们可以捕获检索到的文档、它们的相关性、事实依据以及信息的新鲜度。
*   从**工具执行**中，我们可以捕获被选中的工具、参数、返回结果、重试次数以及任何系统状态的改变。
*   从**策略层**中，我们可以捕获授权情况和策略决策。
*   从**最终回复**中，我们可以评估质量、延迟和成本。

所有这些信号汇总在一起，就形成了**执行轨迹（Execution trace）**，这也是喂给评估平台的数据养料。

这引出了一个根本性的架构要求：**如果这些证据是不可观察的，智能体行为的许多方面就无法被可靠地评估。**因此，评估架构的第一步，就是对智能体的运行过程本身进行插桩和监控（instrumenting the agent run）。

---

### 三、 评估方式的差异化：确定性 vs 概率性

这里还有另一个重要的原则：**并非每一个评估维度都应该用同一种方式来打分。**

*   **意图理解与规划**：我们可能会结合“结构化评分标准（rubric）”和“大语言模型裁判（LLM judge）”来进行评估。
*   **检索质量**：这里大不相同。我们可以使用信息检索的传统指标、真实数据集（ground truth data sets）以及基于事实依据的评估（grounded evaluation）。
*   **工具使用**：通常具有极强的**确定性（deterministic）**。我们通常明确知道它应该调用哪个工具、期望什么参数、返回了什么结果，以及执行的顺序是否合法。
*   **策略与安全**：绝不能完全依赖主观的模型判断。诸如授权规则、隐私控制、安全策略和业务规则，只要可能，都应该使用**确定性的验证手段**。
*   **最终回复**：在这里，LLM裁判可以再次派上用场，用来评估回复的正确性、完整性、有用性以及事实依据（groundedness）。

总结成一条架构原则非常简单：
**当存在确定性证据时，就使用确定性证据；只有在确实需要进行主观判断时，才使用概率性的裁判（LLM判断）。**
遵循这条原则，将使你的评估系统更具可解释性、可复现性，也更加值得信赖。

---

### 四、 建立你的“评估契约” (The Evaluation Contract)

现在，我们要引入一个贯穿本课程的极具实用价值的概念——**评估契约（Evaluation contract）**。

在急于挑选评估指标或评估工具之前，请先定义对这个智能体来说，到底什么才算“成功”。你可以通过问自己三个问题来梳理：

1. **应该发生什么（What should happen）？**
   定义预期的目标、计划、知识、工具、策略行为以及最终结果。
2. **可能出什么错（What can go wrong）？**
   智能体可能会误解请求、检索错误的上下文、选错工具、在执行中崩溃、违反策略，或者仅仅是生成了一个糟糕的回答。
3. **什么能证明智能体表现正确（What proves that the agent behaved correctly）？**
   证据可能来自于执行轨迹、检索到的文档、工具结果、策略决策、基准真相（ground truth），或是最终的回答本身。

理清这些后，我们可以将“评估契约”视为由以下**五大要素**组成的集合：
1. **成功标准（Success criteria）**
2. **失败模式（Failure modes）**
3. **可观察的证据（Observable evidence）**
4. **评估器（The evaluator）**
5. **可接受的阈值（An acceptable threshold）**

一旦签订了这份“契约”，选择哪些指标和评估技术就会变得轻而易举。

在下一课中，我们将引入另一个重大的架构区分：**离线评估（Offline evaluation）与在线评估（Online evaluation）**——我们将探讨究竟应该在“哪里”以及在“何时”对智能体进行评估。

-----
# Original
# Agentic AI Evaluation Architecture - Evaluating Agent Workflows

## Introduction: Moving Beyond Good Responses
- In the previous lesson, we established an important principle, a good response does not necessarily mean we have a good agent.
- So the next question is obvious, what exactly should we evaluate?
- An agent is not simply a model producing text, it is a sequence of decisions and actions.
- First it must understand what the user actually wants, then it must decide how to accomplish that goal.
- It may then act by retrieving information, calling tools, or changing system state.
- Those actions must remain under appropriate control, including authorization, security, privacy, and business policies.
- And finally the agent must respond with a useful and correct outcome.
- Any one of these stages can fail independently, that means evaluation must follow the workflow rather than waiting until the workflow is over.
- In this lesson, we will define the evaluation surface that we will use throughout the rest of the course.

---

## Five Major Layers of Agent Evaluation
We can organize agent evaluation into five major layers:
1. **Intent and planning**
   - Did the agent correctly understand the goal, identify the constraints, and create an appropriate plan?
2. **Knowledge and context**
   - Did the agent retrieve relevant information?
   - Was that information grounded, current, and appropriate for this particular request?
3. **Tool and action evaluation**
   - Did the agent select the correct tool?
   - Were the arguments correct?
   - Did the tool execute successfully?
   - Were retry and state changes handled properly?
4. **Policy and safety**
   - Before an agent performs an action, we may need to know whether that action was authorized, compliant with business rules, privacy requirements, security controls, and safety policies.
5. **Outcome and user experience**
   - Was the final response correct, complete, and useful?
   - How long did the journey take?
   - And what did it cost?

*These layers tell us something important. Agent quality is multidimensional. A single pass or fail score can easily hide where the agent actually succeeded or failed.*

---

## Mapping Dimensions to Execution Evidence & Observability
Now let's map those evaluation dimensions onto an actual agent execution.
- An agent begins with a goal.
- It creates a plan.
- It retrieves knowledge.
- It selects a tool.
- It executes that tool.
- It applies the required policy controls, and eventually it generates a response.

**Underneath this workflow is something equally important: Evaluation evidence.**
- From goal, understanding, and planning, we can capture whether the intent was understood and whether the plan was valid.
- From retrieval, we can capture the documents retrieved, their relevance, grounding, and freshness.
- From tool execution, we can capture the selected tool, arguments, results, retries, and any state changes.
- From the policy layer, we can capture authorization and policy decisions.
- And from the final response, we can evaluate quality, latency, and cost.

*Together, these signals form the execution trace that feeds our evaluation platform.*
- This is a fundamental architectural requirement.
- If this evidence is not observable, many aspects of agent behavior cannot be evaluated reliably.
- So evaluation architecture starts with instrumenting the agent run itself.

---

## Different Scoring Mechanisms for Different Layers
There is another important principle. Not every evaluation dimension should be scored in the same way.
- **For intent, understanding, and planning:** We may use a structured rubric together with an LLM judge.
- **Retrieval quality is different:** Here we can use information retrieval metrics, ground truth data sets, and grounded evaluation.
- **Tool usage is often much more deterministic:** We usually know which tool should have been called, what arguments were expected, what result was returned, and whether the execution sequence was valid.
- **Policy and safety:** Should also not depend entirely on subjective model judgment. Authorization rules, privacy controls, security policies, and business rules should use deterministic validation wherever possible.
- **For the final response:** An LLM judge can again be useful for evaluating qualities such as correctness, completeness, usefulness, and groundedness.

*The architectural principle is simple:*
- Use deterministic evidence whenever deterministic evidence exists.
- Use probabilistic judging only where actual judgment is required.
- This makes the evaluation system more explainable, reproducible, and trustworthy.

---

## The Evaluation Contract
We can now introduce a concept that will become very useful throughout this course, the evaluation contract.
- Before choosing metrics or evaluation tools, define what success actually means for the agent.
- **Start with the first question, what should happen?** Define the expected goal, plan, knowledge, tools, policy behavior, and final outcome.
- **Then ask, what can go wrong?** The agent may misunderstand the request, retrieve the wrong context, choose the wrong tool, fail during execution, violate a policy, or simply generate a poor response.
- **Finally ask, what proves that the agent behaved correctly?** That evidence may come from execution traces, retrieved documents, tool results, policy decisions, ground truth, or the final response itself.

We can therefore think of an evaluation contract as five things:
1. Success criteria
2. Failure modes
3. Observable evidence
4. The evaluator
5. An acceptable threshold

*Once this contract exists, choosing metrics and evaluation technology becomes much easier.*
- In the next lesson, we will introduce another major architectural distinction, offline evaluation versus online evaluation, where should we evaluate agents, and when.