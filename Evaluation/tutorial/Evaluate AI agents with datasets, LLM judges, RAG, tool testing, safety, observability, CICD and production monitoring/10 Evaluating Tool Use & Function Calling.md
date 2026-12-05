# 深入理解 RAG 评估：为什么“答案看起来正确”还远远不够？

继工作流评估（workflow evaluation）之后，我们已经知道，仅仅得到一个“看起来正确”的结果是远远不够的。这种模式同样出现在 RAG（检索增强生成）中，只是其关注的证据基础有所不同。

现在，我们不再仅仅追问客服智能体（Agent）是否遵循了正确的工具调用顺序，而是要问：**它关于退款资格的回答，是否真正得到了其检索到的企业政策内容的支撑？**

### 为什么区分“检索”与“生成”至关重要？

这种区分至关重要，因为一个面向客户的回答可能听起来完全合理，但却建立在错误的资料基础之上。以退款政策为例：

*   Agent 可能会检索到一份旧的退款政策。
*   它可能会遗漏当前的资格豁免条款。
*   它可能会引用一个与“退货（returns）”相关、但与“退款（refunds）”无关的政策页面。
*   它甚至可能检索到了正确的政策，但却基于先前的假设进行回答，随意添加了政策中从未做出的承诺。

一个简单的“最终答案评分”往往会将所有这些情况折叠成一个模糊的失败标签——即“答案错了”。对于一个运营生产系统的企业团队来说，这种反馈缺乏足够的实用性。

解决之道在于**将“证据问题”与“生成问题”分离开来**：
*   如果证据不相关、不完整或已过时，那么需要关注的是**检索层（retrieval layer）**。
*   如果证据充分，但回答超出了证据范围，那么需要关注的是 AI Agent 的**溯源基础行为（grounding behavior）**。

这就是我们正在控制的核心风险。**自信（Confidence）只是一种表现特质，而有理有据（Groundedness）则是一种证据关系。** 评估 RAG 的有效思维模型，是将其视为一系列的关系，而不是对最终生成段落的单一评判。

### 拆解 RAG 评估流程：以退款政策为例

在退款政策的案例中，评估需要分步进行：

1.  **查询与检索内容的匹配：** 用户的查询必须与检索到的政策段落进行匹配。这能告诉我们，系统带回来的资料是否真正与客户的问题相关，以及它是否遗漏了知识库中本应提供的重要信息。
2.  **上下文质量评估：** 必须单独评估检索到的段落，看它们在企业环境中是否是值得信赖的正确上下文。一个段落可能在主题上相关，但如果它不是最新或最权威的，它依然是一个糟糕的回答基础。
3.  **证据的使用评判：** 只有在这之后，我们才能去评判模型的回复是如何使用这些证据的。

这正是我们之前课程中提到的**“经过校准的 LLM 作为裁判（calibrated LLM as a judge）”**发挥作用的地方，因为许多溯源检查都是语义层面的。回答可能没有照搬政策文本，但它绝不能声称超出政策支持范围的内容。

这里还有一个最终的实际区别：**“有理有据（Grounded）”不等于“有用（Useful）”**。一个回答可以忠实地总结政策摘录，但仍然没有解决客户实际的资格问题。

保持这些关注点的独立性，可以防止团队“开错药方”：
*   修改提示词（Prompt changes）无法修复缺失的证据。
*   微调检索器（Retriever tuning）也无法阻止模型在正确政策已存在的情况下，凭空捏造出一个额外的退款条件。

### 追踪生产环境的运行机制

现在，让我们追踪一个生产环境风格的事件在机制中的运行过程。

假设一位客户询问他们的订单根据当前政策是否符合退款条件。查询进入检索环节，系统从企业知识库中筛选出候选的政策段落。此时向前推进的不仅仅是文本。评估工作需要**查询内容**、**检索到的段落**，以及足够的**证据状态**来理解系统使用了什么（例如选定了哪些政策内容，以及它是否代表了组织期望 Agent 依赖的当前来源）。

关键的控制边界在生成环节之前就已达到。**检索过程应当作为其自身的责任进行独立评估，然后才能将候选答案视为主要产物。** 如果检索到的证据是一个不相关的退货页面或过时的退款政策，那么生成环节就已经在薄弱的基础上运行了。基于糟糕证据写出的优美答案依然是不安全的。

一旦证据移交给 Agent，就会应用另一个控制问题：**回复是否保持在这些段落支持的范围内？**

*   **确定性检查（Deterministic checks）：** 当元数据可用时，验证预期的文档版本或引用的来源是否存在。
*   **概率性或基于裁判的检查（Probabilistic or judge-based checks）：** 语义对齐通常需要比较含义而不是精确的字符串。这就是“经过校准的 LLM 作为裁判”模式发挥作用的地方，它能提供帮助，但不会取代可以直接强制执行的硬性检查。

### 运营落地与评估存储

生成指标后，政策评分会将这些信号转化为运营决策：根据评估契约，决定是**通过、失败、转人工复审，还是记录为回归（regression）**。

**评估存储（Evaluation store）**至关重要，因为系统必须持久化保存查询、证据、回复、分数和决策。如果没有这些追踪记录，团队就无法观察到失败究竟是集中在过时内容、检索能力弱，还是无根据的生成上。

具体的失败路径让边界变得清晰：
*   如果检索到的政策过时了，那么在任何人花时间重写答案提示词之前，**上下文质量**这一环就应该被判定为失败。
*   如果检索到了最新的政策，而答案仍然添加了没有根据的退款承诺，这就意味着**检索通过了，但溯源（grounding）失败了**。

### 如何设计企业级的检查机制？

在企业团队中应用这一点，主要是关于设计能够诊断“出错层级”的检查机制。

对于退款政策 Agent，首先要让评估数据集包含**真实的客户问题**以及系统**预期应找到的政策证据**。然后，使用暴露主题不匹配、缺少相关政策和过时版本的测试用例来评估检索。

⚠️ **团队经常犯的一个隐性错误（quiet mistake）：** 他们只使用简单的查询，在这些查询中正确的文档显而易见，因此检索系统看起来很健康。直到生产环境中的客户询问了一个例外情况或边缘条件，系统才会崩溃。

生成环节的检查则需要不同的形态。它们应该将候选回复与检索到的证据进行比较，并询问：
*   答案是否保持在政策文本的范围内？
*   引用的来源是否真的支持该声明？
*   回复是否直接回答了资格问题，而不是仅仅给出一个通用的退款概述？

权衡之处在于，并非每个维度都应使用相同的机制来实现。当元数据可用时，版本和来源检查通常最好作为**显性控制（explicit controls）**来处理。语义的忠实度通常需要判断，而这种判断应该针对组织认为“可接受”和“不可接受”的示例进行**校准**。

### 总结：建立清晰的控制边界

在运营上，务必保持失败标签的独立性。一个“错误文档”的失败，不应该隐藏在一个单一的“答案低分”中；一个“微妙不一致的答案”，也不应该被报告为检索缺失。

这个框架的价值在于，它将一个模棱两可的“糟糕回复”转化为了一条明确的修复路径：
*   提高检索覆盖率？
*   更新知识新鲜度？
*   强化溯源行为？
*   还是细化预期的答案行为？

需要牢记的重点是，**有理有据（Groundedness）并不是孤立的句子属性。它是通过检查 RAG 边界的两侧来确立的：检索了什么证据，以及 AI Agent 在回答时如何使用该证据。**

在退款政策的例子中，同样自信的回复可能代表着完全不同的工程问题。如果系统检索到了不相关或过时的政策，失败就属于生成之前；如果它检索到了正确的政策，然后添加了不受支持的资格承诺，失败就属于证据选择之后。将这两种情况都视为通用的“答案质量问题”会浪费精力并削弱生产控制。

一个成熟的方法会提出一系列更精确的问题：
*   检索到了正确的证据吗？
*   它是否是最新的且充分的？
*   回复在回答客户问题的同时是否保持了忠实？

这为架构师提供了一个清晰的控制边界，并为平台团队在评估存储中提供了可操作的遥测数据。

本课通过将评估应用于“证据到答案”的关系，扩展了之前关于 LLM 作为裁判、校准和工作流追踪的知识。接下来，我们的范围将再次扩大：我们将不再只评估一个使用证据的 Agent，而是要探讨如何共同评估多个协同工作的 Agent。



# Original

Coming out of workflow evaluation, we already know that a correct-looking result is not enough. The same pattern appears in RAG (Retrieval-Augmented Generation), but the evidence is different. 

Instead of asking only whether the support agent followed the right sequence of tools, we now ask whether its answer about refund eligibility is actually supported by the enterprise policy content it retrieved. That distinction matters because a customer-facing answer can sound completely reasonable while being grounded in the wrong material. 

The agent may retrieve an old refund policy, miss the current eligibility exception, or cite a policy page that is related to returns but not refunds. It may also retrieve the right policy and still answer from a prior assumption, adding a promise the policy never makes. A simple final answer score tends to collapse all of those cases into one vague failure—the answer was "wrong." That is not useful enough for an enterprise team operating a production system.

### Separating the Evidence Problem from the Generation Problem

The remedy is to separate the evidence problem from the generation problem. 

* If the evidence was irrelevant, incomplete, or stale, **the retrieval layer needs attention**. 
* If the evidence was good but the response exceeded it, **the grounding behavior of the AI agent needs attention**. 

This is the central risk we are controlling. **Confidence is a presentation quality. Groundedness is an evidence relationship.** 

The useful mental model is to treat RAG evaluation as a set of relationships, not as a single judgment about a finished paragraph. In the refund policy case, the query has to be matched against the retrieved policy passages. That tells us whether the system brought back material that is actually about the customer's question and whether it missed something important that should have been available in the knowledge base. 

Separately, the retrieved passages have to be assessed for whether they are the right kind of context to rely on in an enterprise setting. A passage can be topically related and still be a poor basis for an answer if it is not current or authoritative. 

Only after that do we judge how the response used the evidence. This is where calibrated LLM-as-a-judge work from earlier lessons becomes relevant because many grounding checks are semantic. The answer may not copy the policy text, but it must not claim more than the policy supports. 

There is also a final practical distinction between being grounded and being useful. An answer can faithfully summarize a policy excerpt and still fail to address the customer's actual eligibility question. Keeping these concerns distinct prevents the team from applying the wrong fix. Prompt changes do not repair missing evidence. Retriever tuning does not stop a model from inventing an extra refund condition when the correct policy was already present.

### Tracing a Production-Style RAG Event

Now trace one production-style event through the mechanism. A customer asks whether their order qualifies for a refund under the current policy. The query enters retrieval where the system selects candidate policy passages from the enterprise knowledge base. 

What moves forward is not just text. The evaluation needs the query, the retrieved passages, and enough evidence state to understand what was used, such as which policy content was selected and whether it represents the current source the organization expects the agent to rely on. 

**The critical control boundary is reached before generation.** Retrieval should be evaluated as its own responsibility before the candidate answer is treated as the main artifact. If the retrieved evidence is an unrelated returns page or an outdated refund policy, generation is already operating on a weak foundation. A well-written answer from bad evidence is still unsafe. 

Once the evidence is handed to the agent, a different control question applies: *Did the response stay within what those passages support?* 
* Some checks can be **deterministic**, such as verifying that the expected document version or cited source is present where that information is available. 
* Other checks are **probabilistic or judge-based** because semantic alignment often requires comparing meaning rather than exact strings. That is where calibrated LLM-as-a-judge patterns help without replacing hard checks that can be enforced directly.

### Operationalizing the Evaluation

After metrics are produced, policy scoring turns those signals into an operational decision: Pass, fail, route for review, or record as a regression depending on the evaluation contract. 

The evaluation store matters because the system must persist the query, evidence, response, scores, and decision. Without that trail, teams cannot observe whether failures cluster around stale content, weak retrieval, or unsupported generation. 

A concrete failure path makes the boundary clear:
* If the retrieved policy is outdated, context quality should fail before anyone spends time rewriting the answer prompt. 
* If the latest policy was retrieved and the answer still adds an unsupported refund promise, retrieval passed and grounding failed. 

Applying this in an enterprise team is mostly about designing checks that diagnose the layer at fault. For the refund policy agent, start by making the evaluation dataset contain realistic customer questions and the policy evidence the system is expected to find. Then evaluate retrieval with cases that expose topic mismatch, missing related policies, and stale versions. 

**This is where teams often make a quiet mistake:** They use only easy queries where the right document is obvious, so the retrieval looks healthy until a production customer asks about an exception or edge condition.

The generation checks need a different shape. They should compare the candidate response to the retrieved evidence and ask:
1. Whether the answer stays inside the policy text,
2. Whether the cited source actually supports the claim, and 
3. Whether the response directly answers eligibility rather than giving a generic refund overview.

The trade-off is that not every dimension should be implemented with the same mechanism. Version and source checks are often better handled as explicit controls when the metadata is available. Semantic faithfulness usually needs judgment, and that judgment should be calibrated against examples the organization considers acceptable and unacceptable.

### Turning Bad Responses into Repair Paths

Operationally, keep the failure label separate. A wrong document failure should not be hidden inside a single low answer score. A subtly inconsistent answer should not be reported as a retrieval miss. The value of the framework is that it turns an ambiguous bad response into a specific repair path: improve retrieval coverage, update knowledge freshness, strengthen grounding behavior, or refine the expected answer behavior. 

**The point to carry forward is that groundedness is not a property of a sentence in isolation.** It is established by inspecting both sides of the RAG boundary: what evidence was retrieved, and how the AI agent used that evidence when answering. 

In the refund policy example, the same confident response can represent very different engineering problems. If the system retrieved an unrelated or outdated policy, the failure belongs before generation. If it retrieved the correct policy and then added an unsupported eligibility promise, the failure belongs after evidence selection. Treating both cases as generic answer quality wastes effort and weakens production controls. 

A mature approach asks a more precise set of questions:
* *Was the right evidence retrieved?*
* *Was it current and sufficient?*
* *And did the response remain faithful while still answering the customer's question?*

That gives architects a clean control boundary and gives platform teams actionable telemetry in the evaluation store. 

This lesson extends the earlier work on LLM as a judge, calibration, and workflow traces by applying evaluation to the evidence-to-answer relationship. Next, the scope widens again. Instead of one agent using evidence, we will evaluate how multiple collaborating agents should be assessed together.