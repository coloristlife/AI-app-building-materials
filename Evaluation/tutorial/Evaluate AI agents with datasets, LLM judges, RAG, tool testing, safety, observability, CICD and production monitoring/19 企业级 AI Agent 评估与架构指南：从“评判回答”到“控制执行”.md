# 企业级 AI Agent 评估与架构指南：从“评判回答”到“控制执行”

在开发 AI Agent 的过程中，我们面临的最大的、也是最艰难的转变在于：**从单纯地“评判一个回答”转向“控制整个执行过程”。**

## 1. 评估整个执行过程 (Evaluating the Whole Execution)

以处理退款请求的客户支持 Agent 为例。它可能会礼貌且自信地告诉客户：“您的退款已获批准”。

如果我们仅仅检查最终的这条回复，这次运行看起来无疑是成功的。但实际上，Agent 可能检索了过时的策略、跳过了资格约束条件、使用了错误的客户 ID 调用订单工具、更改了错误的工单状态，甚至向客户暴露了本不该展示的内部推理过程。

在生产环境中，这些绝不是无关紧要的“边缘细节”，它们构成了系统的真实业务行为。这就是为什么**评估的覆盖面必须扩展到整个运行过程（Whole run）**。

* **业务目标至关重要**：因为 Agent 必须准确理解它正在追求什么样的结果。
* **执行计划至关重要**：因为 Agent 完全可能通过一条极其不安全的路径得出一个“正确”的答案。
* **知识检索至关重要**：过时的知识基础（Stale grounding）会导致策略偏离。
* **工具与工作流行为至关重要**：因为状态的变更意味着真实的业务操作动作。
* **策略与生产环境行为至关重要**：因为 Agent 是在企业真实的控制环境中运行，而不是在沙盒里玩耍。

简单测试的实际局限性在于，它将质量“冻结”在了某一个固定的时间点。然而，Agent、提示词、工具、策略和知识源都在不断变化。因此，我们面临的核心问题不再是“这个回答听起来对不对？”，而是：**随着系统的演进，我们能否持续证明这种执行过程依然是正确的？**

---

## 2. 评估的完整生命周期 (The Evaluation Life Cycle)

一旦我们接受“单次运行（Run）才是我们关注的核心单元”，评估就必须演变成一个完整的生命周期。

### 定义 (Define)
在开始测量之前，企业必须在“定义”阶段明确什么是“正确性”。对于退款 Agent 来说，这意味着必须就以下内容达成共识：退款资格规则、所需的证据、允许的工具操作、与客户沟通的边界以及可接受的结果。如果没有这份契约，目标就无法落地，团队最终只会在事后对评分结果进行无休止的争论。

### 设计 (Design)
“设计”阶段将上述契约转化为系统必须成功应对的具体测试用例。例如：
* 刚好在政策允许期限内的退款
* 超过期限的退款请求
* 部分发货的订单
* 之前已经升级处理过的工单
* 缺失订单记录的情况

每一个用例都在测试一种不同的风险。随后，系统会对这些运行过程应用适当的检查方式。有些检查是**确定性的**（例如：是否调用了正确的工具，或者必要的表单字段是否发生了变更）；而另一些检查则需要**大语言模型作为裁判（LLM as a judge）**或专业的评估器（特别是当需要对证据和客户回答进行语义比对时）。

### 发布 (Release)
“发布”阶段让这些检查产生实质性的约束力。不能仅仅因为演示中的最终回答听起来很合理，就随意发布一个提示词、模型、工具或工作流的变更。

### 大语言模型与实时运行 (LLM)
大语言模型通过链路追踪（Traces）和在线评估，将这种严谨的规范延伸到了实时的生产操作中。

### 学习与改进 (Learn and improve)
这是一个关键的闭环，它防止了“监控”沦为一个被动的展示大屏。生产环境中发现的问题会转化为新的测试用例、精炼的数据集以及校准得更好的裁判模型。因此，随着 Agent 不断遭遇真实的退款场景，评估系统本身也在不断进化。

---

## 3. 追踪一次退款请求的完整蓝图

现在，让我们跟随一个真实的退款请求，走一遍这个架构蓝图。

当真实客户要求退款时，业务目标绝不仅仅是生成一条充满同情心的回复。真正的目标是：**确定退款资格、应用最新策略、更新正确的业务记录，并恰当地沟通决策结果。**

Agent 的运行时可能包含多个协同工作的能力模块：一部分负责解释请求，另一部分检索策略知识，还有一部分调用订单和工单工具，最后一部分准备面向客户的回复。

### 核心控制边界：执行链路追踪 (The execution trace)
整个架构的关键控制边界是“执行链路追踪”。追踪记录是实际发生情况的持久化证据，包括：输入、检索到的知识、决策、工具调用、状态变更、中间输出、最终答案、时间戳以及相关上下文。
**如果没有追踪记录**，编排层就被迫只能根据最终的回答来进行评判——这正是我们极力想要摒弃的薄弱模式。
**有了追踪记录**，编排层就能为这类运行选择最合适的检查机制。

### 评估器 (Evaluators)
* **确定性评估器**：可以验证工具的使用情况、状态流转、必填字段以及是否使用了经过批准的数据源。
* **概率性或基于 LLM 的评估器**：可以评估 Agent 的解释是否有检索到的策略作为依据（Groundedness），且是否与证据保持一致。

### 评分与策略决策 (Scoring and policy decisions)
评分与策略决策是“测量”真正转化为“控制”的地方。
* 极高的“信息依据得分（Groundedness score）”无法弥补“更新了错误订单”带来的灾难。
* 极其优美的回答也不能掩盖“工作流检查失败”的事实。

引擎会根据评估契约组合所有结果，因此某些失败会直接成为发布拦截器（Release blockers）或操作警报。

### 评估存储库 (Evaluation store)
结果会被持久化保存在评估存储库中，因为团队需要进行跨时间维度的对比。当新的模型版本改变了退款行为时，之前的基线数据和回归测试用例就显得至关重要。

### 生产环境监控与反馈 (Production monitoring)
在生产环境中，监控系统会紧盯实时的链路追踪，以发现行为漂移、反复出现的故障，以及离线测试未能覆盖的新模式。因此，离线评估和在线评估必须使用完全相同的证据模型。
这个反馈循环将生产环境中的发现，反哺为改进后的测试用例、更新的阈值或重新校准的裁判模型。如果某个检查失败了，存储的追踪记录会清晰展示执行是在哪里出现偏差的，而发布门禁或警报也能精准指向被违反的控制规则。

---

## 4. 落地实施的 6 个阶段 (Practical Implementation)

真正的实操难点在于：如何在真实世界中落地这套机制，同时避免制造“虚假的安全感”。

**阶段 1：定义与数据集准备 (Define and data set work)**
明确退款契约，并收集代表核心业务风险的关键场景。这项工作虽然枯燥且不光鲜，但它为后续所有的评估器提供了具体的衡量标准。如果团队跳过这一步，后续的所有评分测量的都将是一个未知的目标。

**阶段 2：自动化评估 (Automate evaluation)**
这一阶段应专注于那些“不需要主观解释”的内容。当 Agent 或其依赖项发生变化时，工具选择、必填字段、状态流转、策略版本使用情况以及回归指标都应保持一致运行。这为引入更主观的评估技术打下了稳定的基础。

**阶段 3：引入裁判模型 (Introduce judges)**
这是“大模型作为裁判”和专业评估器发挥价值的阶段。适用的前提是：存在充足的追踪证据可供审查，并且契约已经明确定义了什么是良好的推理、充分的依据以及得体的沟通。如果过早引入裁判，实际上是要求裁判去“猜测”你的治理意图，这绝不是一种可靠的控制手段。

**阶段 4：集成链路追踪 (Integrate traces)**
在这个阶段，评估不再是一个“边缘的附属脚本”。来自开发环境的相同证据，将直接输送给 CI/CD 门禁、发布决策环节以及后续的生产环境分析。一个常见的错误是：仅仅针对最终回答设置门禁，却让工具和工作流的行为完全处于黑盒状态。

**阶段 5：在线评估 (Online evaluation)**
通过将实时的生产发现反馈到数据集和校准机制中，彻底填补生产环境带来的认知差距。

**阶段 6：标准化 (Standardized)**
将上述流程转化为一项共享的平台能力。让所有 Agent 共享公共资产、一致的控制标准和可复用的评估服务，而不是让每个团队各自“发明”一套自己的质量控制系统。

---

## 5. 建立“控制系统”思维 (The Control System View)

我们必须牢牢树立的是**“控制系统”思维**。

一个生产级 AI Agent 之所以准备好发布，绝不是因为它能在一次顺利的演示中生成一个看起来不错的回答。

它的就绪标志是：**组织能够测量它做了什么，追踪它为什么这么做，能够可重复地测试其行为，能够治理所有关键决策，能在受到质疑时重现证据，并能在现实暴露系统缺陷时对其进行改进。**

对于退款 Agent 来说，这意味着企业能够明确证明：它使用了哪项政策、调用了哪些工具、更改了哪些记录、通过了哪些检查、是哪道门禁允许了它的发布，以及哪些生产信号正在被反馈到未来的评估中。

这就是简单的“对话能力”和真正的“业务运营系统”之间的根本区别。

---

## 6. 最重要的架构原则

整个架构中最核心的原则是：**必须将“执行链路追踪（Execution trace）”作为证据主轴（Evidence spine）保留下来。**

它串联起了业务契约、数据集、评估器、评分决策、发布门禁、监控平台以及反馈循环。如果这条主轴是脆弱的，那么其他的所有东西都会沦为单纯的观点、无意义的数据看板或是孤立的测试。

必须要避免的误区是：围绕单一指标、单一裁判模型或是仅仅对最终回答的审查来构建评估体系。

**企业级的 Agentic AI 需要的是一个围绕“行为”建立的连续控制系统。**

这就是完整的蓝图：**在发布前证明执行的正确性，在生产中监控执行的过程，并利用生产环境教会我们的东西，让下一次发布变得更安全、更优秀。**

----

# original 
## **19 enterprise evaluation and architecture** 

  

**Transcript**

The hard shift at the end of this course is from judging an answer to controlling an execution.

**1. Evaluating the Whole Execution**

Take the customer support agent handling a refund request.

It may tell the customer, politely and confidently, that the refund has been approved.

If we only inspect that final message, the run can look successful, but the agent may have retrieved an outdated policy, skipped an eligibility constraint, called the order tool with the wrong customer identifier, changed the wrong ticket state, or exposed reasoning that should not be shown to the customer.

In production, those are not edge details, they are the behavior of the system.

That is why the evaluation surface expands around the whole run.

The business goal matters because the agent must understand what outcome is being pursued.

The plan matters because an agent can reach a correct answer through an unsafe route.

Knowledge matters because stale grounding can create policy drift.

Tool and workflow behavior matter because state changes are real operational actions.

Policy and production behavior matter because the agent is operating inside an enterprise control environment, not a sandbox.

The practical limitation of simple testing is that it freezes quality at one moment.

Agents, prompts, tools, policies, and knowledge sources continue to change.

So the operating question becomes not, did this response sound right, but can we continuously prove that this kind of execution remains correct as the system evolves.

**2. The Evaluation Life Cycle**

Once we accept that the run is the unit of concern, evaluation has to become a life cycle.

**Define**

Define is where the enterprise makes correctness explicit before measurement begins.

For the refund agent, that means agreeing on eligibility rules, required evidence, permitted tool actions, customer communication boundaries, and acceptable outcomes.

Without that contract, teams end up debating scores after the fact because the target was never made operational.

**Design**

Design turns that contract into cases the system must survive.

A refund just inside the policy window, a request outside the window, a partial shipment, a prior escalation, or a missing order record, each exercises a different risk.

It then applies the right form of inspection to those runs.

Some checks can be deterministic, such as whether the correct tool was called or whether the required case field changed.

Other checks need LLM as a judge or specialized evaluators, especially when the evidence and customer answer have to be compared semantically.

**Release**

Release makes those checks consequential.

A prompt, model, tool, or workflow change should not ship simply because the final response sounds plausible in a demo.

**LLM**

LLM extends the same discipline into live operation through traces and online evaluation.

**Learn and improve**

Learn and improve is the loop that prevents monitoring from becoming a passive dashboard.

Production findings become new test cases, refined data sets, and better calibrated judges.

So the evaluation system improves as the agent encounters real refund behavior.

**3. Following One Refund Request Through the Blueprint**

Now follow one refund request through the blueprint.

A real customer asks for a refund, and the business goal is not merely to produce a sympathetic message.

The goal is to determine eligibility, use current policy, update the right operational records, and communicate the decision appropriately.

The agent runtime may involve more than one cooperating capability.

One part interprets the request, another retrieves policy knowledge, another calls order and ticketing tools, and another prepares the customer-facing response.

**The execution trace**

The key control boundary is the execution trace.

That trace is the durable evidence of what actually happened.

Inputs, retrieved knowledge, decisions, tool calls, state changes, intermediate outputs, final answer, timestamps, and relevant context.

Without it, evaluator orchestration is forced to judge from the final response, which is the weak pattern we are trying to leave behind.

With it, the orchestration layer can select the right checks for this kind of run.

**Evaluators**

Deterministic evaluators can verify tool usage, state transition, required fields, and approved data source usage.

Probabilistic or LLM-based evaluators can assess whether the explanation is grounded in retrieved policy and consistent with the evidence.

**Scoring and policy decisions**

The scoring and policy decision is where measurement becomes control.

A high groundedness score does not compensate for updating the wrong order.

A polished answer does not override a failed workflow check.

The engine combines results according to the evaluation contract, so some failures become release blockers or operational alerts.

**Evaluation store**

Results persist in the evaluation store because teams need comparison over time.

When a new model version changes refund behavior, prior baselines and regression cases matter.

**Production monitoring**

In production, monitoring watches live traces for drift, recurring failures, and patterns not covered offline.

Offline and online evaluation therefore need the same evidence model.

The feedback loop promotes production findings back into improved test cases, updated thresholds, or recalibrated judges.

If a check fails, the stored trace shows where execution diverged, and the gate or alert points to the violated control.

**4. Practical Implementation**

The practical work is how to implement this in the real world without creating false confidence.

**Stage 1: Define and data set work**

Make the refund contract explicit and collect the critical scenarios that represent business risk.

This is not glamorous, but it gives every later evaluator something concrete to measure against.

If a team skips it, later scores are measuring an undefined target.

**Stage 2: Automate evaluation**

Stage 2, automate evaluation, should focus on what does not require interpretation.

Tool selection, required fields, status transitions, policy version usage, and regression metrics should run consistently whenever the agent or its dependencies change.

That creates a stable base before more subjective techniques are added.

**Stage 3: Introduce judges**

Stage 3 is where introduced judges becomes useful.

LLM as a judge and specialized evaluators are valuable when there is enough trace evidence to inspect and when the contract defines what good reasoning, groundedness, or communication looks like.

Adding judges before that point asks the judge to infer governance intent, which is not a reliable control.

**Stage 4: Integrate traces**

Stage 4, integrate traces, is where evaluation stops being a side script.

The same evidence from development runs should feed CI-CD gates, release decisions, and later production analysis.

A common mistake is to gate only the final answer while tool and workflow behavior remain invisible.

**Stage 5: Online evaluation**

Stage 5, online evaluation, closes the production gap by feeding live findings back into data sets and calibration.

**Stage 6: Standardized**

Stage 6, standardized, turns this into a shared platform capability.

Common assets, consistent controls, and reusable evaluation services across agents rather than every team inventing its own quality system.

**5. The Control System View**

What should stick is the control system view.

A production AI agent is not ready because it can produce a good-looking answer in a favorable demonstration.

It is ready when the organization can measure what it did, trace why it did it, test the behavior repeatedly, govern the decisions that matter, reproduce evidence when challenged, and improve the system when reality exposes gaps.

For the refund agent, that means the enterprise can prove which policy was used, which tools were called, which records changed, which checks passed, which gate allowed release, and which production signals are being fed back into future evaluations.

That is the difference between a conversational capability and an operational system.

**6. The Most Important Architectural Principle**

The most important architectural principle is to preserve the execution trace as the evidence spine.

It connects contracts, data sets, evaluators, scoring decisions, release gates, monitoring, and feedback loops.

If that spine is weak, everything else becomes opinion, dashboards, or isolated tests.

The mistake to avoid is building evaluation around a single metric, a single judge, or a final answer review.

Enterprise agentic AI needs a continuous control system around behavior.

That is the blueprint.

Prove execution before release, monitor execution in production, and use what production teaches to make the next release safer and better.