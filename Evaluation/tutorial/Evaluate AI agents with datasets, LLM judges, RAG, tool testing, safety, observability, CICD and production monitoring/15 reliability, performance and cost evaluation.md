# 深入 AI Agent 幕后：如何全面评估系统的可靠性、性能与成本？

## 一、 为什么仅仅“最终回复正确”还远远不够？

假设我们有一个负责处理退款请求的客户支持 AI Agent。

从客户的视角来看，整个交互过程最终会收束为一个可见的结果：退款被批准或被拒绝，并附带一些解释说明。

但对于系统架构师来说，这个可见的表面实在太单薄了。**最终的回复可能看起来非常合理，但其背后却可能隐藏着执行路径上的严重故障。**
比如，Agent 可能会检索到错误的退款政策、漏掉了相关的客户状态、带着过期的状态参数调用了退款工具，或者直接绕过了本该拦截此次操作的策略检查。

相反的情况同样存在：最终的回复可能会让客户感到沮丧甚至愤怒，但 Agent 的执行过程却完全正确，仅仅是因为客户确实不符合退款条件。

这就是为什么**仅仅评估最终的回复是远远不够的**。
一段聊天记录可以告诉我们“说了什么”，一行日志可以告诉我们“发生了一次请求”，但它们都不一定能解释 **AI Agent 为什么会选择这条路径**。

在之前的课程中我们讨论过“生产就绪”的各个维度，在这里，它们都变成了“证据收集”的问题。如果一项退款决策极其缓慢、成本高昂、状态不稳定或结果不正确，我们必须能够重建当时的上下文、决策过程、工具交互以及它所经历的各种检查。如果没有这种重建能力，团队就只能靠猜测来寻找根本原因，而不是在真正地评估系统运行。

---

## 二、 日志、指标、追踪与“评估证据”的区别

在实际操作中，不同的可观测性产物用于回答不同的问题：

*   **日志（Logs）**：当你需要记录某个特定事件确实发生过时（比如一个请求进入了系统，或者尝试了一次工具调用），日志是非常有用的。
*   **指标（Metrics）**：当你需要量化多次运行中的行为表现时（比如平均响应时间或错误频率），指标是不可或缺的。
*   **追踪（Traces）**：追踪的能力更强，因为它将跨组件的相关事件连接了起来。这样一来，退款请求就不再是散布在各个服务中的孤立记录，而是变成了一条可以被完整追溯的执行路径。

然而，**评估（Evaluation）还需要更深一层的结构**。
它需要保存 AI Agent 做出或影响决策的那些关键节点：那一刻有哪些证据可用？随之产生了什么结果？以及这个结果是如何被评判的？

这就是普通的“运营可见性”转化为“评估就绪状态”的关键所在。以退款案例为例，仅仅知道“退款服务被调用了”是不够的。我们需要知道这次调用是否符合 Agent 的决策，检索到的政策是否支持该决策，以及业务规则或策略检查是否允许该决策通过。

区分这些概念非常重要，因为团队常常高估了日志和指标所能证明的东西。它们也许能展示“某件事发生了”以及“花了多长时间”，但它们无法证明“这个操作是否合规/可接受”。当企业的核心诉求包含合规性、策略遵循度以及对客户的影响时，**证据的形态必须从一开始就为了评估而专门设计**。

---

## 三、 追踪一次退款请求的完整执行路径

现在，让我们沿着执行路径，完整追踪一次退款请求的流转过程：

### 3.1 Agent 编排器（Agent Orchestrator）
客户提出退款要求，Agent 编排器随即成为此次运行的控制节点。它负责协调模型的交互，引入检索到的上下文，并选择一条执行路径，而不是让每个独立服务各自为战。

### 3.2 模型交互（Model Interaction）
模型的调用是概率性的（Probabilistic），因此它的输出必须与当时的提示词（Prompt）、上下文以及运行标识符（Run Identifier）紧密绑定在一起。

### 3.3 知识检索（Retrieval）
检索环节会引入退款政策或账户证据，这些证据必须被持久化保存。因为在未来，我们可能需要证明 Agent 的决策是否基于正确的材料。

### 3.4 工具执行（Tool Execution）
当 Agent 决定调用退款工具时，系统跨越了一个重要的边界：**一个生成的“建议”正在变成一个实质性的“运营动作”**。与模型的推理相比，工具调用和状态变更通常更具确定性，因此可以将它们与精确的参数、服务响应和最终状态进行严格核对。

### 3.5 策略检查（Policy Checks）
策略检查设立了另一道关卡。它们的作用是决定某项操作“是否被允许（Permitted）”，而不仅仅是 Agent “能否表达出来”。

### 3.6 追踪与遥测收集（Trace and Telemetry Collection）
关键的架构交接发生在这一步：追踪和遥测收集系统将这条运行时路径转化为结构化的证据。随后，这些证据会通过“评估证据总线（Evaluation Evidence Bus）”进行流转。这样一来，评估人员就不需要在事后去抓取聊天记录了。他们会收到一条连贯的记录，其中包含决策点、检索到的上下文、工具活动、策略结果以及运营遥测数据。

### 3.7 评估环节（Evaluation）
评估器可以是基于规则的（Rule-based），也可以使用 LLM 作为裁判（LLM as a judge）。区分这一点很重要，因为确定性的检查和基于判断的打分，在置信度上有着不同的考量。

### 3.8 指标与评估结果存储（Metrics and Evaluation Storage）
随后，系统会生成并存储指标和分数，以便对此次运行进行调试、审计、对比和复现。在生产环境中，**只有当一个失败的退款决策能够进行端到端的关联分析时，你才知道这套机制真的奏效了**（而不仅仅是看着一个“成功”或“错误”的统计数字）。
*   如果检索失败，证据应显示缺失或不相关的上下文。
*   如果策略检查未通过，运行记录应显示工具操作被拦截或被相应扣分。

反馈循环正是依赖这些存储的结果来改进编排执行的，因为系统的改进依赖于完整的证据链，而不是仅仅盯着最终的答案。

---

## 四、 究竟应该捕获哪些证据？

在落地实施时，问题不在于“是否要不分青红皂白地记录所有东西”，而在于：**到底需要哪些证据才能完美重建并评估这次运行？**

在退款示例中，初始输入和周围的上下文确立了初始条件。如果客户账户状态或退款有效期的信息丢失了，后期的评分就会变得模棱两可。接着，决策元数据解释了 Agent 是如何从该上下文走向具体行动的。这并不意味着要毫无限制地暴露其内部推理过程，而是要以评估者能够审查的形式，保存与决策相关的信号和依据。

以下是必须捕获的 **8 个核心证据类别**：

1.  **初始输入与上下文**：确立系统运行的起始条件。
2.  **决策元数据**：解释 Agent 是如何从上下文推导并采取行动的。
3.  **检索证据**：展示系统检索了哪些信息，以及这些信息是否支持了最终决策。
4.  **工具与状态证据**：展示退款服务是否被正确调用，以及随之发生了什么状态变更。
5.  **策略与安全事件**：展示执行过程是否尊重了组织所要求的安全与合规边界。
6.  **运营遥测数据**：捕获系统的性能和可靠性信息。
7.  **输出与客户可见的最终结果**：补全业务场景的最终画面。
8.  **评估结果**：将各种评判、分数、通过/失败结论以及需要关注的维度附加到上述证据上。

每一项都有其不可替代的作用。例如，**检索证据**极其重要，因为“基于错误的上下文给出错误答案”与“基于正确的上下文做出了糟糕决策”，两者的修复路径截然不同。**工具与状态证据**告诉我们服务是否被正确调用及其影响。**策略与安全事件**证明了边界的坚固性。**运营遥测数据**依然重要，正如上节课所言，一个永远在超时边缘徘徊的“正确退款决策”，依然是生产环境的一大隐患。**输出结果**则是业务画面的终点。最后，**评估结果**为所有证据打上了结论的标签。

---

## 五、 常见的实施失败模式

最常见的一种失败模式是：团队只保留了聊天记录、少量的服务日志以及延迟指标。

这种做法会导致团队根本**无法区分**故障的根源——这究竟是检索缺陷、工具误用、策略执行漏洞、决策错误，还是系统可靠性问题？

一个成熟的实施方案，应该在生产事故倒逼需求之前，就已经设计好了这套证据模型。

---

## 六、 可追溯性、可观测性与评估的闭环

总结需要贯彻的核心原则，其实非常简单：

**可追溯性（Traceability）绝不是 Agentic AI 架构中可有可无的诊断便利，它是执行设计本身的一部分。**

可观测性为我们提供了原始材料，而**评估赋予了这些材料真正的意义**。
如果没有解释，一条追踪记录也许能帮工程师顺着看懂退款请求的流转路径，但它本身无法判断最终结果是否具备事实依据、是否合规、是否可靠或可接受。只有“评估”环节，才会将业务契约、各项检查和评分逻辑应用到这些证据上。

随后，“评估存储库（Evaluation Store）”赋予了整个组织记忆能力。它不仅保存了“发生了什么”，还保存了“当时对这次运行的评判结果”。当团队需要调试系统退化问题、审计影响客户的决策、或复现一个存在争议的结果时，这种记忆是不可或缺的。

千万要避免的误区是：把评估勉强拼接在最终的回复上，或者把聊天记录当成充分的证据。因为当你这么做时，最核心的证据可能早就丢失了。

**如果退款的执行过程无法被追踪，它就无法被自信地评估，更无法得到系统性的改进。**

---

## 七、 下一步：在线评估与生产监控

到这里，下一步的行动就显得顺理成章了：一旦我们拥有了清晰的追踪和评估证据，我们就可以利用它们，开展持续的在线评估（Online Evaluation）与生产环境监控（Production Monitoring）。


# original 

## **15 reliability, performance and cost evaluation** 

**Extracted English Content**

**1. Why Final Responses Are Not Enough**

Consider the customer support AI agent handling a refund request.

From the customer's perspective, the interaction collapses into one visible outcome. The refund was approved or denied, with some explanation attached.

That is a very thin surface area for an architect. The final answer may look reasonable and still hide a serious failure in the execution path.

The agent may have retrieved the wrong refund policy, skipped a relevant customer status, called the refund tool with stale state, or passed a policy check that should have blocked the action.

The opposite can also happen. The answer may frustrate the customer, but the execution may have been correct because the customer did not meet the refund conditions.

This is why evaluating only the final response is not enough.

A chat transcript can tell us what was said, and a logline can tell us that a request occurred, but neither necessarily explains why the agent chose that path.

The production readiness dimensions from the previous lesson become evidence problems here.

If a refund decision is slow, costly, unstable, or incorrect, we need to reconstruct the context, decisions, tool interactions, and checks that produced it.

Without that reconstruction, the team is guessing at root cause rather than evaluating the run.

**2. Logs, Metrics, Traces, and Evaluation Evidence**

The practical distinction is that different observability artifacts answer different questions.

- Logs: A log is useful when we need a record that a specific event occurred, such as a request entering the system or a tool call being attempted.  
      
    
- Metrics: A metric is useful when we need to quantify behavior across many runs, such as response time or error frequency.  
      
    
- Traces: A trace is stronger because it connects related events across components, so the refund request is not just a set of isolated records scattered across services; it becomes one execution path that can be followed.  
      
    

Evaluation needs one more layer of structure.

It needs to preserve the points where the AI agent made or influenced a decision, what evidence was available at that moment, what outcome followed, and how that outcome was judged.

That is where ordinary operational visibility becomes evaluation ready.

For the refund case, knowing that the refund service was called is not enough. We need to know whether the call matched the agent's decision, whether the retrieved policy supported that decision, and whether business rules or policy checks allowed it.

This separation matters because teams often overestimate what logs and metrics can prove. They may show that something happened and how long it took, but they may not show whether the action was acceptable.

When the enterprise question includes compliance, policy adherence, and customer impacting outcomes, the evidence has to be shaped for evaluation from the start.

**3. Tracing a Refund Request Through the Execution Path**

Now trace one refund request through the execution path.

**3.1 Agent Orchestrator**

The customer asks for a refund and the agent orchestrator becomes the control point for that run.

It coordinates the model interaction, brings in retrieved context, and chooses a path rather than allowing each service to act in isolation.

**3.2 Model Interaction**

The model call is probabilistic, so its output has to remain tied to the prompt, context, and run identifier.

**3.3 Retrieval**

Retrieval brings in refund policy or account evidence, and that evidence must persist because later we may need to prove whether the decision was grounded in the right material.

**3.4 Tool Execution**

When the agent decides to call a refund tool, the run crosses an important boundary. A generated recommendation is becoming an operational action.

Tool calls and state changes are usually more deterministic than model reasoning, so they can be checked against exact parameters, service responses, and resulting state.

**3.5 Policy Checks**

Policy checks create another gate. They determine whether the action is permitted, not merely whether the agent can express it.

**3.6 Trace and Telemetry Collection**

The key architectural handoff happens when trace and telemetry collection converts this runtime path into structured evidence.

That evidence then moves through the evaluation evidence bus, so evaluators are not scraping transcripts after the fact.

They receive decision points, retrieved context, tool activity, policy outcomes, and operational telemetry as one coherent record.

**3.7 Evaluation**

Some evaluators may be rule-based while others may use an LLM as a judge, and that distinction matters because deterministic checks and judgment-based scoring carry different confidence concerns.

**3.8 Metrics and Evaluation Storage**

Metrics and scores are then produced and stored, so the run can be debugged, audited, compared, and reproduced.

In production, you know this is working when a failed refund decision can be correlated end-to-end, not when you merely have a success or error count.

If retrieval fails, the evidence should show missing or irrelevant context.

If a policy check fails, the run should show the tool action being blocked or scored accordingly.

The feedback loop uses stored results to improve the orchestrated execution because improvement depends on the evidence trail, not the final answer alone.

**4. What Evidence Should Be Captured?**

For implementation, the question is not whether to capture everything indiscriminately. The question is what evidence is required to reconstruct and evaluate the run.

In the refund example, the starting input and the surrounding context establish the initial conditions.

If the customer account status or refund window is missing, later scoring will be ambiguous.

The decision metadata then explains how the agent moved from that context toward an action.

This does not mean exposing unrestricted internal reasoning. It means preserving decision-relevant signals and rationale in a form evaluators can inspect.

The key evidence categories are:

1. Initial input and context: Establish the starting conditions for the run.  
      
    
2. Decision metadata: Explain how the agent moved from context toward an action.  
      
    
3. Retrieval evidence: Show which information was retrieved and whether it supported the decision.  
      
    
4. Tool and state evidence: Show whether the refund service was called correctly and what changed as a result.  
      
    
5. Policy and safety events: Show whether the execution respected the boundaries the organization requires.  
      
    
6. Operational telemetry: Capture performance and reliability information.  
      
    
7. Output and customer-visible outcome: Complete the business picture.  
      
    
8. Evaluation results: Attach judgments, scores, pass or fail outcomes, and the dimensions that need attention.  
      
    

Retrieval evidence is especially important because a wrong answer based on wrong context has a different remediation path than a wrong answer based on a bad decision over correct context.

Tool and state evidence tells us whether the refund service was called correctly and what changed as a result.

Policy and safety events show whether the execution respected the boundaries the organization requires.

Operational telemetry still matters because a correct refund decision that repeatedly times out remains a production concern as the previous lesson established.

The output and customer visible outcome complete the business picture but they are only the end of the trail.

The evaluation result then attaches judgment to the evidence, scores, pass or fail outcomes, and the dimensions that need attention.

**5. Common Implementation Failure Modes**

A common failure mode is keeping only the transcript, a few service logs, and latency metrics.

That leaves the team unable to separate retrieval defects from tool misuse, policy enforcement gaps, decision errors, or reliability failures.

A mature implementation designs the evidence model before production incidents force the need for it.

**6. Traceability, Observability, and Evaluation**

The principle to carry forward is simple.

Traceability is not an optional diagnostic convenience for agentic AI. It is part of the execution design.

Observability gives us the raw material but evaluation gives that material meaning.

A trace without interpretation may help an engineer follow the path of the refund request but it does not by itself decide whether the outcome was grounded, compliant, reliable, or acceptable.

Evaluation applies the contract, the checks, and the scoring logic to that evidence.

The evaluation store then gives the organization memory.

It preserves not just what happened but how the run was judged at the time, which is essential when teams need to debug regressions, audit customer impacting decisions, or reproduce a disputed outcome.

The mistake to avoid is bolting evaluation onto the final response or treating a chat transcript as sufficient proof.

By then, the most important evidence may already be gone.

If the refund execution cannot be traced, it cannot be evaluated with confidence, and it cannot be improved systematically.

**7. Next Step: Online Evaluation and Production Monitoring**

That sets up the next step naturally.

Once traces and evaluation evidence exist, we can use them continuously through online evaluation and production monitoring.