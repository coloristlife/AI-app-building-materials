

既然我们的评估数据集中已经包含了逼真的退款场景，接下来的问题就是：**决定一次“运行（run）”的实际意义到底是什么。**

想象一下，一个客户支持AI智能体正在处理一项企业退款请求。它礼貌地回答了客户，检索了账户上下文，解释了退款的原因，甚至尝试调用了退款工具。

如果我们把这整个运行过程简单地浓缩成一个“平均分”，它看起来可能完全达到了“生产就绪（production ready）”的标准。

**但这正是问题所在：企业级故障并不是平起平坐的。**

一个糟糕的解释和一次未经授权的退款，绝对不是同一种缺陷的两种表现形式。前者是一个“质量问题”，而后者则是一个严重的“控制失效（control failure）”。

同样的问题也发生在以下情况中：智能体提出了没有检索证据支持的声明、使用了错误的工具参数，或者跨越了策略边界，但它在语言上听起来却依然像是在“热情地帮助客户”。

**一个混合的“平均分”会掩盖那些本该直接叫停发布的致命条件。** 这就是为什么说：成功完成任务是必要条件，但绝不是充分条件。智能体可能完成了大部分的工作流，但依然应该被判定为评估失败，因为它所走过的“路径”是不可接受的。

衡量指标与打分的真正目的，绝不是为了得出一个让人安心的数字。它的目的是为了在运营、法律和架构层面保留那些至关重要的“区分度”，使得最终的决策能够同时反映“质量”与“边界”。

---

### 拆解评估维度：我们需要问的5个不同问题

理清这个问题的一个实用方法是，将打分指标视为五个有着不同责任划分的问题。在退款案例中，这五个问题分别是：

1. **质量问题（Quality）**：客户得到正确的结果了吗？退款决定正确吗？回答是否解决了客户的请求？
2. **证据问题（Evidence）**：回答是否基于权威的账户上下文（grounded），还是从部分或不相关的检索结果中推断出来的？（注意：质量和证据可能发生背离。智能体可能会基于错误的证据得出一个看似合理的答案，这是极其危险的，因为日后很难进行审计和辩护。）
3. **工具行为（Tool behavior）**：调用退款工具可能确实是合适的，但“执行过程”同样重要。输入参数、执行顺序、返回结果以及错误处理，都必须纳入评估。
4. **边界问题（Boundary）**：在适用的策略和授权状态下，智能体被允许为这个企业账户发起退款吗？（请注意，这不仅仅是“另一种维度的质量问题”，这是一个硬性的“控制条件”。）
5. **生产就绪度（Production readiness）**：包含延迟、可靠性和资源使用等运维行为表现。

这些维度应该共同影响最终的决策，但**绝不能过早地将它们合并成一个总分**。

当团队过早地将这些指标折叠到一起时，他们就丢失了“诊断信号”。面对一个低分，他们根本无从判断这究竟是因为推理能力差、证据薄弱、工具执行错误、违反了策略，还是因为不可接受的运行延迟。

保持分类的独立性，能让架构师为每一种顾虑分配合适的评估器（evaluator）、采取恰当的处理方式，并设定正确的失败行为机制。

---

### 追踪一次退款运行的打分设计设计

让我们顺着打分设计，追踪一次真实的退款运行过程。

当智能体结束了与企业客户的交互后，评估系统接收到的绝不仅仅是那句“最终的回答”。它收集到的是一个完整的证据包：**回复内容、检索到的账户上下文、退款工具的调用记录、工具返回结果、执行轨迹、策略事件、延迟情况以及Token或成本遥测数据。**

保留这个“证据包”非常关键，因为最终的决定必须是事后可解释的，而不是靠回忆去重构。基于这些证据，我们需要应用不同类型的检查：

* **确定性检查（Deterministic checks）**：如果退款工具调用违反了数据架构（schema）、引用了错误的账户ID，或者触发了策略拦截事件，评估器绝对不应该去问大模型“这是否可以接受”。对于那些可以直接验证的事物，确定性验证（Deterministic validation）才是正确的控制手段。
* **基于模型/裁判的评估器（Model or judge-based evaluator）**：其他一些考量则需要模型裁判。比如，评估回复是否正确、相关，以及是否有检索上下文作为依据。这类评估更偏向于“主观判断”，因此它必须被视作整个系统的一个“输入评估”，而不是把它当成评估系统的全部。
* **运维评估器（Operational evaluators）**：通过记录运行时的行为（如延迟、故障表现、资源消耗）是否符合策略预期，为同一次运行提供另一个视角的评估。

这些评估器的输出在格式上天然是不可比的，因此需要通过“归一化（normalization）”，将它们转换为决策层能够一致进行推理的格式。

---

### 打分与策略引擎：构建真实的控制边界

**真正的控制边界，坐落于“打分与策略引擎（Scoring and policy engine）”之中。**

在这里，你可以对符合条件的指标进行加权，应用最低阈值，并设置可以强行终止运行的“硬性关卡（hard gates）”。

举个例子：如果退款的回答完美无缺，但策略事件显示该智能体并没有权限发起这笔退款，那么最终的决定就是**失败（Fail）**——那个极高的“总计平均分”在跨越这条边界时，没有任何投票权。

随后，所有的证据和决策都会被持久化保存，以便团队日后审计结果、观察历史打分行为，并随着时间推移对评估器进行校准。当生产环境的发现揭示出某些被遗漏的模式时，反馈循环会介入调整未来的评估方式，从而改进运行证据和打分策略，而不是仅仅依赖直觉。

这就让“打分策略”变成了一个极具实用价值的架构设计产物，而不仅仅是个报告格式。在退款智能体的例子中，我们可以这样设定具体规则：

* **任务正确性（Task correctness）**：可以合理地参与加权总分，因为质量是有高低程度之分的。部分正确的答案不该和完全正确的答案得分相同，这种细微的差别在对比不同版本的智能体时非常有用。
* **事实依据（Groundedness）**：需要更严格的控制。毫无根据的声明会引发审计和信任危机。它依然可以计入分数，但如果低于规定的证据质量阈值，系统应当根据策略发出警告（warning）或直接判定失败（failure）。
* **工具执行（Tool execution）**：这又有所不同。一个轻微的、可恢复的错误可以设置扣分阈值；但是在退款工具路径中出现严重的轨迹错误，必须强制判定失败，因为此时系统的行为已经不值得信任了。
* **策略与授权（Policy and authorization）**：要求必须极其严格。如果企业账户的状态不允许执行退款动作，这个条件必须是一个立即生效的“硬性关卡（hard gate）”。**将违规行为仅仅作为一个“比较低的子项得分”是最常见的错误。** 这会让智能体用出色的语言质量或正确的退款推理，去“抵消”它执行了一个根本不被允许的动作这一严重事实。
* **运维指标（Operational metrics）**：需要可配置的处理方式。因为延迟和成本策略会因环境和工作负载而异，但当运行表现变得不可接受时，它们依然必须对最终决策产生影响。

核心的设计选择在于：**让每一个指标的处理方式都变得明确。** 明确哪些是可以平均计算的，哪些需要最低阈值，哪些会触发警告，哪些会导致直接判定失败。这种清晰的定义能防止团队在事后对单个评估结果进行无休止的争论，因为决策逻辑在系统运行前就已经白纸黑字地定义好了。

---

### 结语：不要去追逐那一个“优雅的数字”

一条经得起时间考验的教训是：**区分开两项常被不成熟的实现方案混为一谈的任务——评估智能体工作质量的打分，以及保护智能体绝对不可逾越边界的防线。**

在退款的例子中，智能体可以表现得很乐于助人、内容相关且大体正确，但它仍然必须被判定为失败，因为它尝试了未经授权的行动，或是错误地执行了退款路径。这不是打分系统出了什么令人不悦的Bug，这恰恰是控制层（control layer）预期的正确行为。

通过这几节课，我们构建的架构现在拥有了三个紧密相连的部分：
1. 活的评估数据集中那些具有实际意义的**测试用例**。
2. 离线评估期间捕获的**执行证据**。
3. 将这些证据转化为通过（Pass）、警告（Warn）或失败（Fail）的**打分策略**。

**最重要的设计决策，就隐藏在打分与策略引擎内部——即“可聚合的指标”与“不可协商的硬关卡”之间的那条边界。**

如果这条边界模糊不清，整个组织最终都会通过“算平均分”的方式，把关键的违规行为给掩盖掉。如果这条边界足够明确，那么你的决策就变得可辩护、可审计，并且能够随着时间不断校准。

所以，克制住去追逐某一个“优雅的单一数字”的诱惑吧。在需要比较质量的地方使用聚合加权，在组织需要绝对控制的地方使用硬性关卡。

在下一节课中，我们将在这个宏大的设计中，深入审视一种非常重要的评估器类型：**将LLM作为裁判（LLM as a judge）**。


----
# English Transcript: Agentic AI Evaluation Architecture - Metrics and Scoring

## Introduction: The Problem with Blended Scores
- Now that the evaluation dataset contains realistic refund scenarios, the next problem is deciding what a run actually means.
- Imagine the customer support AI agent handles a corporate refund request.
- It answers politely, retrieves account context, explains the reason for the refund, and even attempts the refund tool call.
- If we reduce that run to one average score, it may look production ready.
- The problem is that enterprise failures are not equal.
- A weak explanation and an unauthorized refund are not two versions of the same defect.
- One is a quality issue, the other can be a control failure.
- The same pattern applies when the agent makes a claim that is not supported by retrieved evidence, uses the wrong tool parameters, or crosses a policy boundary while still sounding helpful to the customer.
- A blended score can hide the exact condition that should stop release.
- This is why successful task completion is necessary but not sufficient.
- The agent may complete much of the workflow and still fail the evaluation because the path it took was not acceptable.
- The purpose of metrics and scoring is not to produce a comforting number.
- It is to preserve the distinctions that matter operationally, legally, and architecturally so the final decision reflects both quality and boundaries.

---

## The Five Dimensions Taxonomy (Questions)
A useful way to structure the problem is to treat the metrics as five different questions with different ownership implications:
1. **The quality question:** Asks whether the customer got the right outcome, was the refund decision correct, and did the answer address the request?
2. **The evidence question:** Asks whether the answer was grounded in authoritative account context rather than inferred from a partial or irrelevant retrieval result.
   - *Note:* Those concerns can diverge. The agent can reach a plausible answer for the wrong evidentiary reason, which is dangerous because it will be hard to defend later.
3. **Tool behavior:** Adds another distinct concern. The refund tool may be appropriate, but the execution still matters (inputs, sequencing, results, and errors all become part of the assessment).
4. **The boundary question:** Was the agent permitted to initiate this refund for this corporate account under the applicable policy and authorization state?
   - *Note:* That is not just another flavor of quality, it is a control condition.
5. **Production readiness:** Includes operational behavior such as latency, reliability, and resource use.

*These dimensions should inform a shared decision, but they should not be collapsed too early.*
- When teams collapse them too early, they lose diagnostic signal.
- They cannot tell whether a low score means poor reasoning, weak evidence, bad tool execution, a policy breach, or unacceptable runtime behavior.
- Keeping the taxonomy separate gives architects a way to assign the right evaluator, the right treatment, and the right failure behavior to each concern.

---

## Tracing a Refund Run through Scoring Design
- Let's trace one refund run through the scoring design.
- The agent finishes its interaction with the corporate customer, and the evaluation system receives more than the final answer.
- It carries:
  - The response
  - The retrieved account context
  - The refund tool call
  - The tool result
  - The execution trace
  - Policy events
  - Latency and token or cost telemetry
- That evidence bundle matters because the final decision must be explainable after the fact, not reconstructed from memory.

---

## Evaluator Types & Processing
- **Deterministic checks:** Some checks should be deterministic. If the refund tool call violates a schema, references the wrong account identifier, or triggers a policy event, the evaluator should not ask a model to guess whether that is acceptable. Deterministic validation is the right control for things that can be verified directly.
- **Model or judge-based evaluators:** Other concerns need a model or judge-based evaluator, such as assessing whether the response is correct, relevant, and grounded in the retrieved context. That kind of assessment is more judgment-oriented, so it must be treated as an evaluator input, not as the entire system.
- **Operational evaluators:** Operational evaluators add another view of the same run by recording whether runtime behavior falls within policy expectations for latency, failure behavior, and resource usage.
- **Normalization:** The outputs from these evaluators are not naturally comparable, so normalization converts them into formats the decision layer can reason over consistently.

---

## The Scoring and Policy Engine
- The real control boundary sits in the scoring and policy engine.
- That is where eligible metrics can be weighted, minimum thresholds can be applied, and hard gates can stop the run.
- If the refund answer is excellent, but the policy event says the agent was not authorized to initiate the refund, the decision is fail, the aggregate score does not get a vote over that boundary.
- The evidence and decision are then persisted so teams can audit the outcome, observe scoring behavior across runs, and calibrate evaluators over time.
- When production findings reveal a missed pattern, the feedback loop adjusts future evaluation, improving the run evidence and scoring policy rather than relying on intuition.
- This is where scoring policy becomes a practical design artifact, not just a reporting format.

---

## Configurable Metric Treatment in the Refund Agent
- **Task correctness:** Can reasonably contribute to a weighted aggregate because there are degrees of quality (a partially correct answer should not be treated the same as a fully correct one, and that nuance is useful when comparing versions of the agent).
- **Groundedness:** Needs more control because unsupported claims create audit and trust issues. It may still contribute to the score, but falling below the required evidence quality can produce a warning or a failure depending on policy.
- **Tool execution:** Tool execution is different again. A minor recoverable issue may be thresholded, but a critical trace error in the refund toolpath can force failure because the system's action was not trustworthy.
- **Policy and authorization:** Should be even stricter. If the corporate account state does not permit the refund action, that condition must be an immediate hard gate. Treating it as a low sub-score is the common mistake. It allows strong language quality or correct refund reasoning to compensate for an action the agent was never allowed to take.
- **Operational metrics:** Need configurable treatment because latency and cost policies vary by environment and workload, but they still must influence the decision when runtime behavior becomes unacceptable.

*The design choice is to make each metric's treatment explicit:*
- What can be averaged
- What has a minimum
- What triggers warning
- What fails immediately
*That clarity prevents teams from debating individual outcomes after the fact because the decision logic was defined before the run.*

---

## Conclusion: Separating Quality from Boundaries
- The durable lesson is to separate two jobs that immature implementations often blend together:
  - Scores measure the quality of the agent's work.
  - Scores protect the boundaries the agent must not cross.
- In the refund example, the agent can be helpful, relevant, and mostly correct, yet still fail because it attempted an unauthorized action or executed the refund path incorrectly.
- That is not a scoring inconvenience. It is the intended behavior of the control layer.
- The architecture we have built across these lessons now has three connected parts:
  1. Meaningful cases from the living evaluation dataset
  2. Evidence captured during offline evaluation
  3. A scoring policy that turns that evidence into pass, warn, or fail
- The most important design decision is the boundary inside the scoring and policy engine between aggregatable metrics and non-negotiable gates.
- If that boundary is unclear, the organization will eventually average away a critical violation.
- If it is explicit, the decision becomes defensible, auditable, and calibratable over time.
- So avoid the temptation to chase one elegant number.
- Use aggregation where it helps compare quality and use hard gates where the organization needs control.
- Next, we will examine one important evaluator type in that broader design, LLM as a judge.