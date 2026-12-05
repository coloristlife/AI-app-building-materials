# AI Agent 生产就绪指南：为什么仅仅“答案正确”还远远不够？

在之前的课程中，我们刻意寻找了AI不安全或违禁的行为。现在，评估的压力和重点发生了转移。

想象一下这个场景：一个客户支持 AI Agent 收到了查询退款状态的请求。它检索了相关的退款政策，检查了客户的订单状态，最后给出了一个**准确、有事实依据且安全**的回答。

从“功能评估”的角度来看，这显然是一个完美的“通过（Pass）”。但是，生产环境的要求绝不止于一个正确的答案。如果客户等待的时间过长，如果在大量客户同时提问时 Agent 变得不稳定，或者如果每一次成功的任务都消耗了极不合理的模型和服务算力，那么对企业而言，这依然是一个**失败的生产能力**。

这正是许多早期 AI 实施项目中对“生产就绪（Production Readiness）”过度乐观的原因。他们只验证了最终的回复，最多再验证一下模型的调用，却**完全忽略了产生这个结果的整个运行路径**。一个正确的答案，很可能会掩盖底层重复的工具调用、极其庞大的 Token 消耗、缓慢的外部服务，或者悄悄掩盖了失败环节的恢复行为——直到业务量激增时，问题才会彻底爆发。这带来的风险不仅是糟糕的用户体验，还包括不可预测的运营成本，以及在真实需求下极其脆弱的服务表现。

因此，我们要吸取的一个核心教训是：**生产就绪与答案质量是完全不同的两个问题**。我们依然关心答案的正确性、事实依据和安全性，但我们现在必须评估**完整的执行路径在经济成本和可靠性上是否值得信赖**。在实践中，我们应当将生产质量视为一组“运营维度（Operational Dimensions）”，它们与评估标准并列存在，而不是从属于它。二者息息相关，但绝不能相互替代。

---

## 一、 运营质量的核心维度

在上述的退款状态查询示例中，**响应时间（Response Time）**绝不仅仅是任务结束时的一个简单数字。有可能模型本身运行很快，但订单状态查询工具却很慢；或者信息检索的速度尚可接受，但某个外部服务却造成了绝大部分的延迟。区分这些差异至关重要，因为路径上的不同部分通常由不同的负责人来修复。

**可靠性（Reliability）**则是另一个维度的考量。一个工作流可能在正常流量下运行迅速，但在负载波动时却极不稳定。这意味着，仅仅观察平均情况下的“理想路径（Happy Path）”，你几乎无法了解其在真实生产环境中的表现。

接下来是**成本效率（Cost Efficiency）**，它关心的是企业在规模化应用时能否负担得起这种任务模式，而不仅仅是这个任务能否跑通。更具体地说，我们需要关注**Token与资源效率**——这能揭示 Agent 是否为了得出一个还算可以的答案，消耗了过多的推理能力、上下文窗口或工具容量。

最后，**韧性与恢复能力（Resilience and Recovery）**补全了整个评估拼图。在一个多步骤的 Agent 中，失败是不可避免的。关键问题在于，它的恢复行为是受控且可见的，还是说那些重试和回退机制仅仅是为了让任务表面上看起来成功，却在暗中增加了延迟和成本？

将这些维度剥离开来，可以为架构师提供一个**诊断模型**。团队不再只是笼统地说“这个 Agent 太慢了”，而是能够精准定位出运营特征中究竟是哪个环节出了问题，并设计出正确的控制措施。

---

## 二、 追踪生产路径中的每一次请求

现在，让我们追踪一个退款状态请求在生产路径中的完整流转过程。

一位客户询问：“为什么我的退款还没到？”Agent 启动执行，带入用户的意图、对话上下文，以及任何与客户支持相关的政策约束。模型负责提供规划和语言生成，但这部分运行是**概率性（Probabilistic）**的。两次完全有效的执行，可能并不会走完全相同的内部路径。这也是为什么我们不能仅仅评估最终呈现的文字。

紧接着，Agent 需要通过检索获取政策上下文，因为答案必须基于**最新的退款规则**，而不是模型的内置记忆。它还需要调用工具来检查客户或订单的状态，而这可能依赖于 Agent 直接控制范围之外的外部服务。

理解这些**边界（Boundaries）**非常重要：
*   **在 Agent 内部**：我们可以控制提示词（Prompts）、编排逻辑（Orchestration）以及工具的选择。
*   **在工具与服务的边界**：我们将被动继承网络状况、服务可用性以及下游的延迟。

**运营评估器（Operational Evaluators）**必须部署在执行路径之后，这样它们才能测量**实际发生的事情**，而不是设计时预期发生的事情。它们不仅要捕获端到端的任务总时长，还要记录步骤级别的耗时，以及跨模型、检索、工具和外部调用时的资源行为。

这些证据分为两类：
1.  **直接的测量数据**：如时间戳、计数、调用是否成功以及使用了哪条路径，这些都非常直观。
2.  **非确定性行为（如模型规划）**：持久化保存的追踪（Trace）记录必须包含足够的状态信息，才能解释不同运行批次之间的差异。

这里的**控制点（Control Point）**不仅在于“是否允许将答案发送给客户”，更在于“这次运行在运营层面上是否被归类为可接受”，以及“这些证据是否足够持久，以便与未来的执行进行对比”。如果订单状态服务运行缓慢或不可用，评估器应当保留这种依赖行为的记录，而不是简单地将整个运行折叠成一个“通过/失败”的结果。

这些结果会汇入**评估存储库（Evaluation Store）**，成为反馈循环的一部分。基于观察到的真实执行行为（而非假设），团队可以改进未来的处理流程，减少浪费的步骤，暴露脆弱的依赖关系，并将模型自身的延迟与外部服务的延迟彻底区分开来。

---

## 三、 区分不同类型的“运营成功”

有了上述机制，团队就可以开始区分不同类型的“成功”。让我们再次以退款状态请求为例：

*   **🎯 目标状态（Operationally Clean）**：Agent 检索了所需的政策上下文，只调用了一次正确的状态查询工具，接收到外部响应，并在没有不必要推理的情况下给出了答案。这种运行在运营上是干净利落的，因为业务方不仅得到了一个好答案，还拥有了一条受控的生产路径。
*   **⚠️ 案例1：不必要的重试（Unneeded Retry）**：任务在经历了一次不必要的重试后才成功。客户依然收到了正确的答案，但运营特征已经改变。系统的依赖性增加了，系统的可靠性表面上看起来很高，但这仅仅是因为重试逻辑掩盖了底层的不稳定，同时成本也上升了。
*   **⚠️ 案例2：过度推理（Excessive Reasoning）**：答案质量依然很高，但 Agent 在采取实际行动之前，消耗了过多的 Token 或进行了太多的中间计算工作。这是一种完全不同的消耗模式。
*   **⚠️ 案例3：缓慢的依赖（Slow Dependency）**：Agent 本身设计得可能非常出色，但某个外部服务的缓慢表现，主导了整个客户体验和成本特征。
*   **⚠️ 案例4：回退执行（Fallback Execution）**：这种模式尤其危险。它虽然保住了系统的可用性，但往往降低了结果的质量，或者彻底改变了该任务的经济成本模型。

**最常见的错误，就是将以上所有情况统统折叠归类为“一次成功的运行”。**

成熟的团队不仅对答案进行分类，更会对**执行模式（Execution Pattern）**进行分类。这种分类将直接指导架构设计：收紧重试条件、限制推理步骤、改善依赖处理，或者在评估记录中将回退行为明确标记出来。

我们的目标，并不是要消除每一条昂贵的路径；而是要清楚地知道：**哪些昂贵的路径是合理的，而哪些仅仅是架构上的浪费。**

---

## 四、 生产就绪：一场端到端的全面评估

我们需要贯彻的原则是：**生产就绪属于 Agent 完整的执行路径。** 模型的响应仅仅是整个工作的一部分。

在退款状态查询的例子中，真正的评估单元是**完整的任务（The Completed Task）**：它包含了规划、检索、工具使用、外部服务交互、恢复行为，以及最终的答案。

*   如果一个团队认为**“只要正确就足够了”**，他们就会漏掉那些 Agent 虽然安全准确，但在运营成本上根本无法持续的案例。
*   如果一个团队**仅仅测量“模型响应时间”**，他们就会漏掉缓慢的外部依赖、隐藏的重试、过度的 Token 消耗以及脆弱的回退行为。

更强大的架构模式是：在评估存储库中，**将运营证据与功能证据并列持久化保存**。让成本、延迟、可靠性、效率和恢复能力成为“一等公民”结果。这为架构师提供了一个坚实的决策基础——判断这个 Agent 是否具备规模化扩展的条件，而不是仅仅证明它能在受控的测试环境中给出一个好答案。

这也能有效防止一种非常隐蔽的失败模式：团队一直在优化表面上看得见的回答，却对路径中那些极其昂贵或不可靠的环节视而不见。

---

## 五、 下一步：迈向更深度的可观测性（Deeper Observability）

走到这一步之后，自然而然的下一个阶段就是**更深度的可观测性**。

一旦我们能够精确测量整个运行过程中“发生了什么（What happened）”，我们就需要利用追踪（Traces）技术，来帮助我们解释“为什么会发生这一切（Why it happened）”。



----
# Original 
## **14 adverbial and red team evaluation**
**Production Readiness for AI Agents**

English transcript extracted from the supplied text. Original wording is preserved; headings and paragraph breaks are added for structure.

**1. Production Readiness Beyond Answer Quality**

In the previous lesson, we were deliberately looking for unsafe or prohibited behavior. Now the pressure changes.

Imagine the customer support AI agent receives a refund status request, retrieves the relevant refund policy, checks the customer's order status, and produces an answer that is correct, grounded, and safe.

From a functional evaluation perspective, that looks like a pass, but production does not stop at the answer. If the customer waits too long, if the agent becomes unstable when many customers ask at once, or if every successful task consumes an unreasonable amount of model and service capacity, the business still has a failed production capability.

This is where many early implementations overestimate readiness. They validate the final response and maybe the model call, but they miss the operational path that produced it. A correct answer can hide repeated tool calls, excessive token usage, slow external services or recovery behavior that quietly masks failures, until volume increases. The risk is not only poor user experience, it is also unpredictable operating cost and fragile service behavior under real demand.

So the lesson here is that production readiness is a separate question from answer quality. We still care about correctness, groundedness, and safety, but we now evaluate whether the full execution path can be trusted economically and reliably. The practical way to think about this is to treat production quality as a set of operational dimensions that sit beside the evaluation contract, not underneath it. They are related, but they are not interchangeable.

**2. Operational Quality Dimensions**

In the refund status example, response time is not just one number at the end of the task. The model may be fast while the order status tool is slow, or retrieval may be acceptable while an external service adds most of the delay. That distinction matters because different owners fix different parts of the path.

Reliability is a different concern again. A flow can be quick during normal traffic and unstable under varying load, which means the average happy path run tells you very little about production behavior.

Cost efficiency then asks whether the business can afford the task pattern at scale, not merely whether the run completed. Token and resource efficiency are more specific. They reveal whether the agent is spending too much reasoning, context, or tool capacity to reach an otherwise acceptable answer.

Resilience and recovery complete the picture because failures are inevitable in a multi-step agent. The question is whether recovery behavior is controlled and visible, or whether retries and fallbacks simply make the task look successful while increasing latency and cost. Separating these dimensions gives architects a diagnostic model. Instead of saying the agent is slow, the team can identify which part of the operational profile is failing and design the right control.

**3. Following a Request Through the Production Path**

Now, follow one refund status request through the production path. A customer asks why their refund has not arrived. The agent begins an execution with the user's intent, conversation context, and whatever policy constraints are relevant to support handling. The model contributes planning and language generation, but that part of the run is probabilistic. Two valid executions may not take exactly the same internal route. That is why we do not evaluate only the final wording.

The agent then needs policy context from retrieval because the answer must be grounded in current refund rules rather than memory. It also needs a tool call to check the customer or order status, and that may depend on external services outside the agent's direct control. Those boundaries are important. Inside the agent, we can control prompts, orchestration, and tool selection. At the tool and service boundary, we also inherit network behavior, service availability, and downstream latency.

Operational evaluators sit after the execution path so they can measure what actually happened, not what the design expected to happen. They capture the end-to-end task duration, but also the step level timing and resource behavior across the model, retrieval, tools, and external calls. Some evidence is straightforward measurement, timestamps, counts, whether a call succeeded, and which path was used. Other behavior such as model planning is less deterministic, so the persisted trace needs enough state to explain variation across runs.

The control point here is not merely whether the answer is allowed to reach the customer, it is whether the run is classified as operationally acceptable, and whether its evidence is durable enough to compare against future executions. If the order status service is slow or unavailable, the evaluator should preserve that dependency behavior rather than collapse the run into a simple pass. Those results land in the evaluation store, where they become part of the feedback loop. Future handling can then be improved based on observed execution behavior, not assumptions, reducing wasteful steps, exposing fragile dependencies, and separating model latency from service latency.

**4. Distinguishing Types of Operational Success**

With that mechanism in place, the team can start distinguishing types of success. Take the same refund status request. In the target case, the agent retrieves the needed policy context, calls the right status tool once, receives the external response, and answers without unnecessary reasoning. That is operationally clean, because the business gets both a good answer and a controlled path to produce it.

Now, compare that with a run that succeeds only after a retry that was not needed. The customer may still receive the correct answer, but the operational profile has changed. Dependency has increased. Reliability may appear high only because retry logic is hiding instability, and cost has risen.

Excessive reasoning creates a different pattern. The answer quality may remain high, but the agent spends too many tokens or too much intermediate work before taking action.

A slow dependency is different again because the agent may be well-designed, while an external service dominates the customer experience and cost profile. Fallback execution is especially dangerous because it can preserve availability while reducing outcome quality or changing the economics of the task.

The common mistake is to collapse all of these into a successful run. Mature teams classify the execution pattern, not only the answer. That classification informs design choices, tighten retry conditions, constrain reasoning, improve dependency handling, or make fallback behavior explicit in the evaluation record. The goal is not to eliminate every expensive path. It is to know which expensive paths are justified and which ones are architectural waste.

**5. Production Readiness as an End-to-End Evaluation**

The principle to carry forward is that production readiness belongs to the entire agent execution path. The model response is only one part of the work. In the refund status example, the real unit of evaluation is the completed task, planning, retrieval, tool use, external service interaction, recovery behavior, and the final answer.

A team that treats correctness as sufficient will miss the cases where the agent is safe and accurate but operationally unsustainable. A team that measures only model response time will miss slow dependencies, hidden retries, excessive tokens, and fragile fallback behavior.

The stronger pattern is to persist operational evidence alongside functional evidence in the evaluation store so cost, latency, reliability, efficiency, and recovery become first-class outcomes. That gives architects a basis for deciding whether the agent can be scaled, not merely whether it can demonstrate a good answer in controlled testing. It also prevents a subtle failure mode, optimizing the visible response while leaving the expensive or unreliable parts of the path untouched.

**6. Next Step: Deeper Observability**

From here, the natural next step is deeper observability. Once we can measure what happened across the run, we need traces that help explain why it happened.