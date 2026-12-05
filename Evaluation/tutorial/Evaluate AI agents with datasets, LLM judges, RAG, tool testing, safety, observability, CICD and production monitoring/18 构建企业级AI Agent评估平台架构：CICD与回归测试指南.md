

在AI Agent（智能体）的开发周期中，单次代码变更的发布卡点（Release Gate）只是第一步。当业务规模扩大时，我们将面临更严峻的挑战。

企业通常不再仅仅运营单一的“客服Agent”，还可能同时拥有“销售Agent”、“员工助手Agent”以及“运营Agent”。每一个Agent都有其专属的提示词（Prompts）、工具、知识库、策略以及发布节奏。

在这种情况下，如果每个团队都各自为战，编写自己的评估脚本，技术债务将迅速累积。这正是我们今天要探讨的核心：**如何构建一个可扩展的企业级评估平台架构？**

---

## 1. 核心痛点：各自为战的独立脚本无法实现规模化

当各个团队独立管理评估时，会产生以下典型问题：
* **客服团队**可能会用一种特定的方式来定义“退款操作的准确性”。
* **销售团队**可能会针对“对客户的承诺”使用一套完全不同的评分模式。
* **员工助手团队**可能会用一套截然不同的评分标准（Rubric）来校准他们的裁判模型（Judge）。

从局部来看，这些选择并没有错；但综合起来，它们制造了一个**无法统一比较、也无法进行一致性治理的质量评估环境**。

### 1.1 为什么简单的脚本不再适用？
更深层次的问题在于：**评估证据被死死困在了各自团队的流水线中。**
* 一个失败的客服Agent退款案例，可能永远无法沉淀为可复用的回归测试资产。
* 一个极其好用的“信息基础性（Groundedness）”检查逻辑，可能会被不同团队重复开发三次。
* 历史对比变得毫无意义，因为旧的运行记录、旧的评分以及旧的裁判模型配置，并没有被当作共享资产进行统一管理。

简单的脚本只能证明一个团队“关心”质量，但它们无法建立起一种持久的能力。**在企业级规模下，评估必须被视为一种基础设施。**

---

## 2. 核心架构设计：将“执行”与“评估”解耦

解决上述问题的核心举措是：**将执行工作的系统，与评估工作的系统分离开来。**

### 2.1 Agent 执行层 (Agent Execution Plane)
这是客服Agent真正运行的地方。它负责调用大模型、使用检索功能、触发退款工具，并与企业内部系统进行交互。
**这一层必须为了服务用户和完成业务工作流而进行极致的优化。**

### 2.2 评估控制层 (Evaluation Control Plane)
评估控制层则承担着完全不同的职责。它负责管理资产和控制机制，用于跨Agent的测试、评分、对比和行为治理。

这种分离至关重要，因为**“评估标准”与“运行时行为”的变更频率是不同的**：
* 引入一个新的“黄金测试用例（Golden Case）”、更新裁判评分标准，或修改评分策略，不应该要求每个Agent团队都去重新构建他们的运行环境。
* 当我们需要在一个通用数据集和评估器上测试新版客服Agent时，不应该把平台的评估逻辑硬编码复制到Agent应用本身的代码中。

此外，**裁判模型管理（Judge Management）**也理应属于这个控制层。因为“LLM作为裁判（LLM-as-a-judge）”不仅仅是代码库里隐藏的一段提示词，它需要评分标准、校准机制、版本控制和证据留存，这样团队才能理解某个分数为什么会发生变化。

同样的原则也适用于**评分与发布策略**。原始的评估器输出是有用的，但最终的发布决策需要一致的解读标准。

一旦明确了这种职责分离，整个架构就变得易于梳理了：
* **Agent团队**负责“被测试的业务行为”。
* **共享平台**负责“可复用的机制”，让评估变得可重复、可比较、可治理。

---

## 3. 端到端的评估工作流

假设客服Agent提出了一个新版本发布申请，该版本修改了“退款策略处理”的逻辑。让我们看看平台是如何运作的：

### 第 1 步：选择评估数据集与黄金用例
平台不会让某个开发者在本地跑一个私有Notebook。相反，它会提取相关的评估数据集和黄金用例（Golden Cases），其中包括以下几种退款场景：
* 允许退款裁判模型的评分则需要校准和解释。

**步骤 5：应用评分与发布策略**
评分与策略层是控制的边界。它负责对指标进行归一化处理、应用阈值，并决定该候选版本应该：
* 继续推进（Proceed）
* 触发警告（Warn the team）
* 被拦截（Be blocked）

**步骤 6：持久化存储结果**
完整的运行记录、证据和分数都会持久化存储在“评估存储库（Evaluation store）”中。这样一来，开发者、代码审查者以及 CI/CD 门禁消费的都是同一个“事实依据（Source of truth）”。
如果缺失了链路追踪记录、裁判模型调用失败，或者策略检查未通过，平台应当明确地判定该次运行失败，而不是留下一个模棱两可的发布决定。

**步骤 7：将生产环境的发现反馈至评估体系**
在生产环境中，监控系统会告诉我们是否有漏网的问题出现。
当发现一个真实的客服失败案例时，该发现会被反馈至数据集进行扩充（Dataset enrichment），**将生产事故转化为未来的回归测试用例**。
这种反馈循环使得该平台能够像一个“评估操作系统”一样运转，而不仅仅是一个报告展示层。

---

## 4. 评估控制面的核心组件

以下是构建整个评估控制面的核心架构层级：

* **Agent 团队与运行时系统**
  * 客户支持 · 销售 · 员工助手 · 运营
* **共享的评估控制面 (Shared Evaluation Control Plane)**
  * **数据集注册中心 (Dataset Registry):** 管理评估用例与黄金示例。
  * **编排器 / 运行器 (Orchestrator / Runner):** 确保一致的执行、证据收集与重试机制。
  * **评估器注册中心 (Evaluator Registry):** 包含确定性检查和基于裁判的评估器。
  * **评分与策略 (Scoring and Policy):** 指标归一化、阈值判定、发布决策。
  * **评估存储库 (Evaluation Store):** 记录运行过程、链路追踪、分数以及历史对比。
  * **治理与监控 (Governance and Monitoring):** 版本控制、可审计性、生产环境反馈。
* **CI/CD 集成与发布门禁**
  * 输出机器可读取的“通过 / 警告 / 失败”结果。
* **生产环境监控的场景
* 拒绝退款的场景
* 必须升级处理（Escalated）的场景

这些资产将作为托管运行环境的“输入状态”，确保未来的发布版本也能基于同一套标准重新执行并进行公平比较。

### 第 2 步：编排 Agent 评估
编排器（Orchestrator）将驱动“被评估的Agent”逐一运行这些测试用例。在这个过程中，Agent依然表现得像一个真实的多智能体系统：它会检索策略上下文、对请求进行推理，并可能调用退款工具。

### 第 3 步：捕获执行证据
在执行发生的同时，平台会捕获相关证据，尤其是**执行链路追踪（Execution Traces）**和**工具调用记录**。因为仅仅看最终给出的回答，不足以解释该行为是否安全或正确。

### 第 4 步：运行多类型的评估器 (Evaluators)
捕获到的证据将被送入不同类型的评估器中：
* **确定性检查 (Deterministic checks)** 可能验证：
  * 是否提供了必须的工具参数？
  * 是否违反了策略边界？
* **裁判模型检查 (LLM-as-a-judge)** 可能评估：
  * Agent的回复是否严格基于检索到的策略文本（Groundedness）？

保持这两种评估的独立性非常重要，因为“确定性失败”通常意味着流程直接熔断（Hard stops），而“裁判模型评分”则需要校准和解读。

### 第 5 步：应用评分与发布策略
评分与策略层是核心的控制边界。它负责标准化指标、应用阈值，并决定该候选版本应该：
* **通过 (Proceed)**
* **警告团队 (Warn)**
* **拦截发布 (Block)**

### 第 6 步：持久化存储结果
完整的运行记录、证据和分数都会持久化保存到“评估存储库（Evaluation Store）”中。这样一来，开发者、代码审查员和 CI/CD 发布关卡都能使用同一套“单一事实来源（Source of Truth）”。
如果缺失了追踪链路、裁判模型调用失败，或者策略检查未通过，平台应该与数据集扩充**
  * 检测漏网的故障，并添加新的回归测试用例。

---

## 5. 所有权与治理

只有在所有权明确的情况下，平台架构才能真正发挥作用。否则，组织只会画出一张漂亮的架构图，然后很快又退化回各自为战的本地脚本。

### 5.1 中央平台团队
中央平台团队不应该去负责掌握每一个客服、销售、员工或运营场景的“业务含义”。他们应该提供的是**共享机制**，使这些场景能够被复用。
其职责包括：
* 共享的执行与评估机制
* 数据集与评估器的版本控制
* 统一的证据收集机制
* 裁判模型管理与评分控制
* 发布策略的强制执行
* 可观测性与系统集成

### 5.2 业务领域团队（Domain Teams）
业务领域团队负责提供测试用例以及预期的行为标准。
例如，由客户支持团队来定义什么情况下应该允许退款、拒绝退款或升级处理。而平台负责让这些业务资产具备版本控制、可被发现且可被执行。

### 5.3 共享执行（Shared Execution）
执行层面同样适用这个模式。如果每个 Agent 团队都自己决定如何运行评估、收集链路追踪以及重试失败的任务，那么评估结果将会因为与“Agent 质量无关的原因”而产生差异。
一个共享的运行器（Runner）能为整个组织提供统一执行测试和管理证据的方式。

### 5.4 共享评估智能（Shared Evaluation Intelligence）
评估的“智能层面”同样需要明确的管理。
评估器的定义、裁判评分标准、评分规则以及发布策略，必须成为**共享的控制手段**，而不是隐藏的实现细节。
治理和可观测性是许多不成熟方案折戟沉沙的地方。它们或许能得出一个分数，却无法解释：
* 是谁修改了评分标准？
* 使用了哪套策略？
* 为什么某个发布版本通过了门禁？
* 生产环境的行为是否正在发生漂移？

---

## 6. 与开发者工作流及 CI/CD 的集成

系统的集成必须非常实用。开发者需要在他们日常的工作流中获得反馈，而 CI/CD 门禁需要机器可读的运行结果。

这里的权衡点在于：平台团队必须**明确宣告运行失败**，而不是给出一个模棱两可的发布决定。

### 第 7 步：将生产环境的发现反哺至评估
在生产环境中，监控系统会告诉我们是否有漏网之鱼（Escaped issues）。当发现真实的客服故障时，该故障记录将反哺并丰富数据集，把这个线上事故转化为未来的回归测试用例。
这种反馈循环使得该平台不再仅仅是一个报告工具，而是一个真正的**“评估操作系统”**。

---

## 4. 评估控制层的核心组件架构

以下是该架构的全貌梳理：

* **Agent 团队与运行时系统 (Agent Teams and Runtime Systems)**
  * 涵盖：客户服务、销售、员工助手、运营等Agent。
* **共享的评估控制层 (Shared Evaluation Control Plane)**
  * **数据集注册表 (Dataset Registry):** 管理评估用例和黄金示例。
  * **编排器/运行器 (Orchestrator / Runner):** 确保一致的执行、证据收集与重试机制。
  * **评估器注册表 (Evaluator Registry):** 包含确定性检查与基于裁判模型的评估器。
  * **评分与策略 (Scoring and Policy):** 指标标准化、阈值设定、发布决策。
  * **评估存储库 (Evaluation Store):** 记录运行历史、链路追踪、分数以及历史对比。
  * **治理与监控 (Governance and Monitoring):** 版本控制、审计能力、生产环境反馈。
* **CI/CD 集成与发布关卡 (CI/CD Integration and Release Gate)**
  * 提供机器可读取的 通过/警告/失败 (pass/warn/fail) 结果。
* **生产监控与数据集丰富 (Production Monitoring and Dataset Enrichment)**
  * 发现遗漏故障，并将其添加为新的回归测试用例。

---

## 5. 所有权与治理机制

如果不明确所有权（Ownership），哪怕画出了再漂亮的架构图，组织最终还是会退化到使用本地脚本的老路上。

### 5.1 中心化平台团队
中心化平台团队**不应该**去掌控每一个客服、销售、员工或运营场景的具体业务含义。他们的职责是提供**共享机制**，使这些场景可复用。具体职责包括：
* 共享的执行与评估机制
* 数据集与评估器的版本控制
* 通用的证据收集
* 裁判模型管理与评分控制
* 发布策略的避免成为每一个新业务场景的开发瓶颈。
正确的模式是**“共享能力 + 联邦式贡献（Shared capability with federated contribution）”**：
* **集中化管理底层机制。**
* **标准化控制手段。**
* **允许 Agent 团队在治理框架下扩展其评估资产。**

这种模式既保留了业务团队的灵活性，又没有牺牲整个企业的一致性。

---

## 7. 关键架构原则汇总

| 原则 (Principle) | 含义 (What it means) |
| :--- | :--- |
| **控制面与执行面分离 (Separation of planes)** | 保持运行时专注于服务业务工作流；将评估基础设施保留在共享的控制面中。 |
| **可复用、版本化的资产 (Reusable, versioned assets)** | 在不同团队之间共享数据集、黄金用例、评估器、裁判评分标准以及评分策略。 |
| **一致性执行 (Consistent execution)** | 使用共享的运行器来进行评估执行、链路追踪收集和故障处理。 |
| **基于证据的决策 (Evidence-based decisions)** | 持久化存储追踪记录、评估结果、分数和发布决策，以便用于对比和审计。 |
| **显式治理 (Explicit governance)** | 追踪对评分标准、策略、评估器和配置的所有变更。 |
| **CI/CD 集成 (CI/CD integration)** | 确保自动化发布门禁能够直接消费和处理评估结果。 |
| **生产环境反馈循环 (Production feedback loop)** | 通过扩充数据集，将生产环境中的事故转化为未来的回归测试用例。 |
| **联邦式贡献 (Federated contribution)** | 允许业务领域团队贡献特定于业务的评估资产，而无需各自独立重构平台。 |

---

## 8. 最终总结

企业级 Agent 评估绝对不是 AI 生命周期的边缘活动；它是**生命周期基础设施的核心组成部分**。

可复用且具有版本控制的资产，为客户支持、销售、员工助手和运营团队奠定了共同的质量基础，避免了四支团队对“什么是优秀表现”产生四种独立的解释。

可观测性与治理机制使得评估证据足够持久可靠，从而能够支撑发布决策、审计检查以及基于生产环境的学习迭代。而交付集成则让评估变得具备实操性：支持离线运行的同一个平台，同样能够为 CI/CD 门禁提供信息，并能够将生产环境的发现吸收回评估数据集中。

这里的关键架构原则就是：**严格分离 Agent 执行控制面与评估控制面。**

让运行环境专注于服务业务工作流。将数据集、任务编排、评估器注册中心、裁判模型管理、评分策略、存储、监控和治理统一保留在共享的控制面中。

需要避免的误区是，仅仅将其视为一种工具上的便利。**如果每个团队依然各自维护着自己的脚本、评分标准、指标和追踪链路，那么整个组织只是在“忙碌”，而并没有真正建立起“平台能力”。**

一个真正的平台，既能赋予各个团队构建不同 Agent 的自由，又能确保在整个企业范围内，将它们约束在一致且有证据支撑的标准之下。


-----
# Original 

## **18 CI/CD & regression evaluation** 

  

  

**Enterprise AI Agent Evaluation Platform Architecture**

**1. The Problem: Evaluation Does Not Scale Through Independent Scripts**

The previous lesson gave us the release gate for one change. Now the problem gets larger.

The organization is no longer operating only the customer support agent. It also has a sales agent, an employee assistant, and an operations agent. Each has its own prompts, tools, knowledge sources, policies, and release cadence.

If every team builds its own evaluation scripts, technical debt appears quickly:

- The support team may define refund correctness one way.  
      
    
- The sales team may use a different scoring pattern for customer commitments.  
      
    
- The employee assistant team may calibrate its judge with a completely different rubric.  
      
    

None of those choices is necessarily wrong locally, but together they produce an environment where quality cannot be compared or governed consistently.

**1.1 Why Simple Scripts Stop Scaling**

The deeper issue is that evaluation evidence becomes trapped inside team pipelines.

- A failed support-agent refund case may never become a reusable regression asset.  
      
    
- A useful groundedness check may be reimplemented three times.  
      
    
- Historical comparison becomes weak because old runs, old scores, and old judge configurations are not managed as shared assets.  
      
    

Simple scripts prove that a team cares about quality, but they do not create a durable capability.

At enterprise scale, evaluation has to be treated as infrastructure.

**2. The Core Architecture: Separate Execution from Evaluation**

The organizing move is to separate the system that performs work from the system that evaluates work.

**2.1 Agent Execution Plane**

The agent execution plane is where the customer support agent actually operates. It calls models, uses retrieval, invokes refund tools, and interacts with enterprise systems.

This plane must be optimized for serving users and completing business workflows.

**2.2 Evaluation Control Plane**

The evaluation control plane has a different responsibility. It manages the assets and controls used to test, score, compare, and govern agent behavior across agents.

This separation matters because evaluation changes at a different pace from runtime behavior.

- A new golden case, calibrated judge rubric, or updated scoring policy should not require every agent team to rebuild its runtime.  
      
    
- A new version of the support agent should be assessed against common datasets and evaluators without copying platform logic into the agent application.  
      
    

Judge management also belongs in this control plane because LLM-as-a-judge is not just another prompt hidden in a repository. It needs rubrics, calibration, versioning, and evidence so teams can understand why a score changed.

The same applies to scoring and policy. Raw evaluator outputs are useful, but release decisions need consistent interpretation.

Once this split is clear, the rest of the architecture becomes easier to reason about:

- Agent teams own the behavior under test.  
      
    
- The shared platform owns the reusable machinery that makes evaluation repeatable, comparable, and governable.  
      
    

**3. End-to-End Evaluation Workflow**

Consider a proposed release of the customer support agent that changes its refund-policy handling.

**Step 1: Select Evaluation Datasets and Golden Cases**

The platform does not begin by asking one developer to run a private notebook.

It selects the relevant evaluation dataset and golden cases, including examples where refunds are:

- Allowed  
      
    
- Denied  
      
    
- Required to be escalated  
      
    

Those assets are the input state for a managed run, so the same release can be re-executed later and compared fairly.

**Step 2: Orchestrate the Agent Evaluation**

The orchestrator drives the agent under evaluation through those cases.

The agent still behaves like the real multi-agent system. It retrieves policy context, reasons over the request, and may call the refund tool.

**Step 3: Capture Execution Evidence**

While execution happens, the platform captures evidence, especially execution traces and tool calls, because the final answer alone is not enough to explain whether the behavior was safe or correct.

**Step 4: Run Different Types of Evaluators**

The captured evidence feeds different kinds of evaluators.

Deterministic checks might verify:

- Whether a required tool argument was present  
      
    
- Whether a policy boundary was violated  
      
    

LLM-as-a-judge checks might assess whether the response was grounded in the retrieved policy language.

Keeping these distinct is important because deterministic failures are usually hard stops, while judge-based scores need calibration and interpretation.

**Step 5: Apply Scoring and Release Policy**

The scoring and policy layer is the control boundary. It normalizes metrics, applies thresholds, and decides whether the candidate can:

- Proceed  
      
    
- Warn the team  
      
    
- Be blocked  
      
    

**Step 6: Persist Results**

The full run, evidence, and scores persist in the evaluation store, so developers, reviewers, and CI/CD gates consume the same source of truth.

If a trace is missing, a judge call fails, or a policy check does not pass, the platform should fail the run clearly rather than leave an ambiguous release decision.

**Step 7: Feed Production Findings Back into Evaluation**

In production, monitoring tells us whether escaped issues are appearing.

When a real customer-support failure is found, that finding feeds back into dataset enrichment, turning the incident into a future regression case.

This feedback loop makes the platform operate like an evaluation operating system, not merely a reporting layer.

**4. Core Components of the Evaluation Control Plane**

Agent Teams and Runtime Systems

Customer Support · Sales · Employee Assistant · Operations

  

**Shared Evaluation Control Plane**

Dataset Registry

Evaluation cases and golden examples

Orchestrator / Runner

Consistent execution, evidence collection, retries

Evaluator Registry

Deterministic checks and judge-based evaluators

Scoring and Policy

Metric normalization, thresholds, release decisions

Evaluation Store

Runs, traces, scores, historical comparisons

Governance and Monitoring

Versioning, auditability, production feedback

  

CI/CD Integration and Release Gate

Machine-consumable pass / warn / fail outcomes

  

Production Monitoring and Dataset Enrichment

Detect escaped failures and add new regression cases

**5. Ownership and Governance**

A platform architecture only works if ownership is explicit. Otherwise, the organization draws a clean diagram and then drifts back into local scripts.

**5.1 Central Platform Team**

The central platform team should not own the business meaning of every support, sales, employee, or operations scenario. It should provide the shared mechanisms that keep those scenarios reusable.

Its responsibilities include:

- Shared execution and evaluation mechanisms  
      
    
- Dataset and evaluator versioning  
      
    
- Common evidence collection  
      
    
- Judge management and scoring controls  
      
    
- Release policy enforcement  
      
    
- Observability and integration  
      
    

**5.2 Domain Teams**

Domain teams contribute the cases and expected behavior.

For example, the customer-support team defines when refunds should be allowed, denied, or escalated. The platform makes those assets versioned, discoverable, and executable.

**5.3 Shared Execution**

The same pattern applies to execution. If each agent team decides how to run evaluations, collect traces, and retry failures, results will vary for reasons unrelated to agent quality.

A shared runner gives the organization a consistent way to execute tests and manage evidence.

**5.4 Shared Evaluation Intelligence**

Evaluation intelligence also needs clear stewardship.

Evaluator definitions, judge rubrics, scoring rules, and release policies become shared controls, not hidden implementation details.

Governance and observability are where many immature implementations fail. They can produce a score, but they cannot explain:

- Who changed the rubric  
      
    
- Which policy was used  
      
    
- Why a release passed  
      
    
- Whether production behavior is drifting  
      
    

**6. Integration with Developer Workflows and CI/CD**

Integration is equally practical. Developers need feedback in their normal workflow, and CI/CD gates need machine-consumable outcomes.

The trade-off is that the platform team must avoid becoming a bottleneck for every new domain case.

The right model is shared capability with federated contribution:

- Centralize the machinery.  
      
    
- Standardize the controls.  
      
    
- Let agent teams extend the evaluation assets under governance.  
      
    

This preserves domain-team flexibility without sacrificing enterprise-wide consistency.

**7. Key Architectural Principles**

|   |   |
|---|---|
|**Principle**|**What it means**|
|Separation of planes|Keep the runtime focused on serving business workflows; keep evaluation infrastructure in a shared control plane.|
|Reusable, versioned assets|Share datasets, golden cases, evaluators, judge rubrics, and scoring policies across teams.|
|Consistent execution|Use a shared runner for evaluation execution, trace collection, and failure handling.|
|Evidence-based decisions|Persist traces, evaluator results, scores, and release decisions for comparison and auditability.|
|Explicit governance|Track changes to rubrics, policies, evaluators, and configurations.|
|CI/CD integration|Make evaluation outcomes consumable by automated release gates.|
|Production feedback loop|Turn production incidents into regression cases through dataset enrichment.|
|Federated contribution|Let domain teams contribute business-specific evaluation assets without independently rebuilding the platform.|

**8. Final Takeaway**

Enterprise agent evaluation is not a side activity around the AI lifecycle; it is part of the lifecycle infrastructure.

Reusable and versioned assets give customer-support, sales, employee, and operations teams a common quality foundation instead of four independent interpretations of what good looks like.

Observability and governance make the evidence durable enough to support release decisions, audits, and production learning. Delivery integration makes evaluation operational because the same platform that supports offline runs can inform CI/CD gates and absorb production findings back into the evaluation dataset.

The key architectural principle is the separation between the agent execution plane and the evaluation control plane.

Keep the runtime focused on serving business workflows. Keep datasets, orchestration, evaluator registries, judge management, scoring policy, stores, monitoring, and governance in a shared control plane.

The mistake to avoid is treating this as a tooling convenience. If each team still owns its own scripts, rubrics, metrics, and traces, the organization has activity but not capability.

A real platform gives teams the freedom to build different agents while holding them to consistent, evidence-backed standards across the enterprise.