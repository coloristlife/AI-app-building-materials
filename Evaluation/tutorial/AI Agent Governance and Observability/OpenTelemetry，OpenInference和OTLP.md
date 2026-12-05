在现代 AI 和大模型（LLM）应用开发中，**OpenTelemetry** 和 **OpenInference** 是构建可观测性（Observability）体系时最核心的两大标准。简单来说，它们的关系可以概括为：**OpenTelemetry 提供了通用的传输管道和骨架，而 OpenInference 赋予了这个骨架专门针对 AI/Agent 的灵魂与意义。**

下面为您详细、具体地解释这两者的定义、分工以及它们如何协同工作。

---

### 一、 OpenTelemetry (简称 OTel)：通用可观测性的“基础设施与交通网”

#### 1. 什么是 OpenTelemetry？
OpenTelemetry 是由 CNCF（云原生计算基金会）托管的开源项目，目前已经是全球软件行业收集遥测数据（Traces 追踪、Metrics 指标、Logs 日志）的**事实上的标准和通用框架**。

#### 2. 它的核心职责是什么？
*   **统一的传输和管道**：OTel 定义了数据怎么收集、怎么打包、怎么通过网络发送（使用 OTLP 协议）。
*   **分布式追踪模型**：它引入了几个最基础的概念：
    *   **Span（跨度）**：代表一段耗时的操作（比如一次网络请求、一个函数执行）。
    *   **Trace（追踪）**：由多个有父子关系的 Span 组成的一棵树，记录了一个请求从头到尾的完整路径。
    *   **Context Propagation（上下文传播）**：确保 Trace ID 能够在不同的微服务、异步任务、甚至跨网络边界时正确传递。

#### 3. OTel 在 AI 时代的局限性是什么？
OpenTelemetry 诞生之初是为了传统的软件系统（如微服务、数据库、HTTP 请求）设计的。它只原生支持通用的 Span 类型（如 `Client`、`Server`、`Internal`）。
如果你只用纯 OTel 去追踪大模型应用，你只能看到类似这样的数据：“*某个 API 在 `openai.com` 花了 1.4 秒，返回了状态码 200*”。你完全无法在标准 OTel 中看到：**用户问了什么、模型输出了什么、消耗了多少 Token、用到了哪个向量数据库、或者智能体调用了哪个工具。**

---

### 二、 OpenInference：AI 应用专属的“语义词汇表”

#### 1. 什么是 OpenInference？
OpenInference 是由 Arize AI 等开源团队在 OpenTelemetry 基础之上建立的一套**专门针对 AI、LLM 和 Agent 应用的语义约定（Semantic Conventions）规范和插件集**。

#### 2. 它的核心职责是什么？
既然纯 OTel 不懂什么是“大模型调用”或“智能体工具”，OpenInference 就充当了**翻译官和词汇表**的角色。它在 OTel 的通用追踪模型之上，规定了专属的规范：
*   **专属的 Span 类别（Span Kinds）**：它定义了 AI 应用特有的组件类型，例如：
    *   `LLM`（大模型调用）
    *   `AGENT`（智能体推理）
    *   `TOOL`（工具调用）
    *   `RETRIEVER`（检索器/向量数据库查询）
    *   `EMBEDDING`（向量嵌入）
*   **专有的属性规范（Attributes）**：它统一了 AI 字段的命名规范。例如：
    *   用 `llm.model_name` 记录模型名称。
    *   用 `llm.token_count.prompt` 和 `llm.token_count.completion` 记录 Token 消耗。
    *   规范化输入/输出的 Prompt、检索出来的文档内容、以及评估分数（Evaluation Scores）。

如果没有 OpenInference 这样的语义约定，A 团队可能把模型名称记为 `model`，B 团队记为 `model_name`，C 团队把它塞进一段混乱的 JSON 里，下游的分析工具和可视化平台根本无法统一解析。

---

### 三、 OpenTelemetry 与 OpenInference 是如何配合工作的？

它们是一个**“两层模型（Two-Layer Model）”**：

1.  **Transport（传输层 —— OpenTelemetry）**：
    负责底层机械运作。它生成 Trace ID、管理父子 Span 嵌套、通过异步方式批量打包数据，并利用标准 OTLP 协议把数据发送出去。
2.  **Meaning（意义层/语义层 —— OpenInference）**：
    负责上层业务定义。它告诉底层：“这是一个 `LLM` 类型的 Span，它的属性里应该包含这些标准的提示词和 Token 计数。”

#### 一个具体的例子：
当你的 Python 代码调用 OpenAI 或 LangChain 时：
1.  **OpenInference** 的自动插桩（Auto-instrumentation）插件捕获到这次调用，并按照 OpenInference 的规范，把这次操作打上 `openinference.span.kind = "LLM"` 的标签，同时填好 Prompt 和 Token 消耗。
2.  **OpenTelemetry** 的底层 SDK 接管这些带标签的 Span，将它们组装成标准的 Trace 树，并高效地通过网络传输给后端（如开源的 Arize Phoenix、Langfuse 或商业可观测平台）。
3.  **后端平台**（由于大家都遵循了这一套开放标准）无需针对你自定义的代码写专属适配器，就能完美地在 UI 界面上画出美观的 **Trace DAG（有向无环图）**，让你一眼看出哪个工具调用失败了、哪个 Prompt 触发了幻觉。

### 总结
*   **OpenTelemetry** 解决了**“数据怎么传、怎么把分布式服务串联起来”**的问题（通用基础设施）。
*   **OpenInference** 解决了**“数据代表什么 AI 业务含义、属性怎么命名”**的问题（AI 领域的通用行业黑话与标准）。
两者结合，让 AI 应用的调试、评估和安全审计彻底摆脱了绑定特定厂商的闭源 SDK，实现了真正的开源、可移植和标准化。


# OTLP
**OTLP** 是整个生态中至关重要的一环。

如果说 **OpenTelemetry (OTel)** 是“规范和框架”，**OpenInference** 是“AI 领域的语义字典”，那么 **OTLP** 就是它们之间用来**搬运数据的“高速公路和运输标准”**。

下面为您详细拆解 OTLP 是什么，以及这三者之间相辅相成的关系。

---

### 一、 OTLP 是什么？

**OTLP** 的全称是 **OpenTelemetry Protocol（OpenTelemetry 协议）**。

1. **它的本质**：它是一套由 OpenTelemetry 官方定义并维护的**网络传输协议标准**。
2. **它的作用**：它规定了应用程序收集到的遥测数据（Traces 追踪、Metrics 指标、Logs 日志），应该被打包成什么数据格式（基于 Protobuf / gRPC 或 HTTP/JSON），以及通过什么网络方式发送给后端收集器（Collector）。
3. **为什么重要**：在过去，Datadog 有 Datadog 的协议，New Relic 有 New Relic 的协议，Prometheus 有 Prometheus 的格式。大家互相不兼容。而 OTLP 的出现，让所有遵循该标准的客户端和后端实现了解耦。你可以用任何语言的 OTel 客户端收集数据，通过 OTLP 协议无缝发给任何支持它的后端（如 Jaeger、Prometheus、Langfuse、Phoenix 等）。

---

### 二、 OTLP、OpenTelemetry、OpenInference 的关系是什么样的？

为了让你秒懂它们的关系，我们可以用一个**“快递物流”**的类比来形容：

| 角色 / 概念 | 类比角色 | 它的具体职责 |
| :--- | :--- | :--- |
| **OpenTelemetry (OTel)** | **物流集团与标准制定者** | 负责整体架构、提供 SDK 客户端。它规定了“我们要运送包裹（Traces/Metrics/Logs）”，并提供了一套标准的包裹箱和运单格式。 |
| **OpenInference** | **特定行业的“货物说明标签”** | OTel 本身是个通用标准，不知道里面运的是什么。OpenInference 专门针对 AI 行业贴上了标签——告诉你这个包裹里装的是 **“LLM 提示词”、“Token 消耗量”** 还是 **“Agent 工具调用”**。 |
| **OTLP** | **标准运输货车与高速公路** | 它是具体用来**在网络上传输这些包裹的通信协议（gRPC/HTTP）**。不管你里面装的是普通微服务的日志，还是 OpenInference 打标的 AI 追踪数据，统统装进 OTLP 这辆大卡车上，沿着标准的高速公路运走。 |

#### 数据流向的完整闭环：
1. **发生**：你的 AI Agent 正在运行，调用了 OpenAI 的大模型。
2. **采集与打标（OpenTelemetry + OpenInference）**：
   * **OpenTelemetry SDK** 启动了追踪，生成了一个 Trace 和 Span。
   * **OpenInference** 插件介入，给这个 Span 贴上了 AI 专属的标签（例如：`llm.model_name = "gpt-4"`, `llm.token_count.prompt = 150`）。
3. **打包与发送（OTLP）**：
   * 应用程序把这个贴好标签的 Span，通过 **OTLP 协议**（通常通过 gRPC 或 HTTP，端口通常默认是 4317 或 4318），发送给后端。
4. **接收与展示**：
   * 后端（如 Langfuse 或 Phoenix）通过 OTLP 接收到数据，因为认得 OpenInference 的标签，于是完美地在网页上渲染出了大模型的调用图谱（Trace DAG）。

### 总结
* **OpenTelemetry** 是底层框架（管架构和埋点）。
* **OpenInference** 是 AI 业务词汇规范（管 AI 属性怎么命名）。
* **OTLP** 是网络传输协议（管数据怎么通过网线发给服务器）。
它们三者结合，构成了当前 AI 时代标准、开源且不被任何单一厂商绑定的可观测性技术栈。

# OpenTelemetry 和 OpenInference 不是“二选一”


这是一个非常深刻且切中要害的技术架构问题。

你提到的现象完全属实：在当前的 AI 工程界，**几乎所有的 LLM 追踪（Tracking）工具（如 Langfuse、Arize Phoenix、Braintrust 等）和开源监控库（如 OpenLIT、OpenLLMetry）都在大面积使用 OpenTelemetry (OTel)，而不是孤立地使用 OpenInference 协议。**

既然 OpenTelemetry 原本不擅长处理 AI 的 Use Case（比如处理 Token 消耗、复杂 Prompt、多轮对话数组、向量检索等），为什么大家还要用它？**其实，这里产生了一个概念上的“小误区”：大家并不是不用 OpenInference，而是将 OpenTelemetry 和 OpenInference “结合”在了一起，或者使用了 OpenTelemetry 官方后来推出的 GenAI 语义规范。**

传统 OpenTelemetry 是如何被“改造”以完美支持 AI 场景的？可以从以下几个关键维度来理解：

---

### 一、 核心误区：OpenTelemetry 和 OpenInference 不是“二选一”

在技术栈中，它们俩**从来不是竞争对手，而是分工明确的“两层模型” (The Two-Layer Model)**：
1. **OpenTelemetry 负责底层传输（Transport & Plumbing）**：它提供标准化的数据结构（Trace、Span）、上下文传播（Context Propagation）以及通过 OTLP 协议将数据安全发送到后端的“水管和马达”。
2. **OpenInference（或 OTel 官方的 GenAI 规范）负责上层语义（Meaning）**：它规定了当我们在 OTel 的 Span 里面记录大模型调用时，**属性（Attributes）该叫什么名字**。

所以，市面上的工具并不是“抛弃了 OpenInference 采用了 OTel”，而是：**“用 OTel 的标准骨架 + OpenInference（或 OTel 官方 GenAI）的 AI 专属标签”**。每一个由 OpenInference 格式化后的 Trace，**本质上就是一个完全合法的 OTLP Trace**。

---

### 二、 传统 OpenTelemetry 是如何被“修改”和扩展来支持 AI 的？

OpenTelemetry 的伟大之处在于它具有极强的**扩展性（Extensibility）**。它压根不需要推倒重来，只需通过以下几种机制，就被平滑改造成了最强大的 AI 监控协议：

#### 1. 强大的 Attributes（属性）扩展机制
OpenTelemetry 的底层数据单元叫 Span。一个 Span 除了有耗时、状态外，最核心的就是 `Attributes`（键值对字典）。
传统的 OTel 可能只记录 `http.status_code = 200`。而面对 AI 时，工具开发者们往 Span 里塞入了海量的 AI 专属属性：
* 记录 Token 消耗：`llm.token_count.prompt = 120`
* 记录模型名称：`llm.model_name = "gpt-4o"`
* 记录完整消息体：`llm.prompts = [...]`

对 OTel 的底层传输引擎来说，它根本不在乎你字典的 Key 叫 `http.url` 还是叫 `llm.token_count.prompt`。它只负责把这堆字典原封不动地通过 OTLP 协议运走。**这种“不看内容，只管搬运”的特性，让 OTel 天然可以用来装载任何 AI 数据。**

#### 2. 引入了专门的 Span Kinds（跨度类型）
为了支持 Agent 的复杂逻辑（如检索、工具调用），OpenInference 和 OTel 官方在 OTel 的标准之上扩展出了专门的 Span 类型。例如：
* 传统 OTel 只有：`SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER`。
* AI 时代的 OTel 扩展出了：`LLM`, `AGENT`, `TOOL`, `RETRIEVER`, `EMBEDDING`。
当后端看到一个 Span 的类型是 `RETRIEVER` 并且带有向量数据库的查询语句时，UI 界面就会把它渲染成 RAG 检索节点，而不是普通的 HTTP 请求。

#### 3. 官方下场：OpenTelemetry GenAI Semantic Conventions
正因为 AI 监控太火了，OpenTelemetry 官方社区自己成立了专门的 SIG（特别兴趣小组），在 OTel 项目内部直接制定了 **GenAI Semantic Conventions（生成式 AI 语义规范）**。
也就是说，现在连 OTel 官方都把 AI 视为一等公民了。诸如 `gen_ai.system`、`gen_ai.request.model`、`gen_ai.usage.prompt_tokens` 已经成为了 OTel 官方标准的一部分。因此，工具厂商更没有理由去发明一套完全脱离 OTel 的新协议了。

---

### 三、 为什么大家不直接广泛采用纯粹的“OpenInference 协议”，而要依附 OpenTelemetry？

如果有一个叫 OpenInference 的协议，为什么不直接用它，反而要费劲去改造 OTel？主要原因有以下几点：

1. **基建复用（避免重复造轮子）**：
   如果自研一个纯粹的“OpenInference 协议”，你还得自己去写客户端 SDK、自己搞重试机制、自己做内存队列、自己搞 TLS 加密传输、自己写多语言 SDK（Python、Go、TS、Java...）。而 OpenTelemetry 已经把这些基础设施打磨得完美无缺，直接站在 OTel 的肩膀上，开发成本几乎为零。
2. **企业级生态的兼容性（APM 与 LLM 融合）**：
   企业里不可能只有 AI。一个现代应用里，既有微服务（Go/Java），又有数据库（Postgres），还有大模型（Python）。
   如果用了 OpenTelemetry，**你可以用同一套基础设施、同一个 OTel Collector 收集器、甚至同一个后端（如 Grafana / Honeycomb / Datadog），既监控传统的 HTTP 延迟，又监控大模型的 Token 消耗和 Agent 轨迹**。如果换成孤立的 OpenInference 协议，运维团队就得为 AI 专门开辟一套完全不兼容的监控孤岛。
3. **OTLP 传输层的垄断优势**：
   OTLP（OpenTelemetry Protocol）在云原生时代已经成了网络传输的通用标准。所有的企业防火墙、云厂商网关（如 AWS、Dynatrace、Splunk）原生都支持 OTLP 流量接入。AI 追踪工具如果使用 OTLP，就能直接无缝接入企业现有的安全和监控合规体系。

### 总结

现在许多 Tracking 工具的做法是：
* **底层通信**：全面拥抱 **OpenTelemetry** 和 **OTLP 协议**，享受大厂和云原生生态带来的稳定传输红利。
* **上层语义**：采用 **OpenInference** 或 **OTel GenAI** 的标准规范来给 AI 的行为（Token、Prompt、Tool、Retrieval）贴标签。

这就是为什么 OpenTelemetry 能够一统 AI 监控江湖的原因——它没有拒绝 AI，而是通过灵活的“属性扩展”和“语义规范”，把 AI 成功纳人了整个云原生可观测性的版图之中。






# **Semantic Conventions for GenAI**（底层技术标准）和 **Agentic Observability**（上层落地工具与平台）：

### 一、 底层国际标准：Semantic Conventions for GenAI (OpenTelemetry)

这是 CNCF（云原生计算基金会）旗下的 OpenTelemetry 正在制定和维护的生成式 AI 语义约定。它定义了如何用统一的 Span、属性（Attributes）和指标（Metrics）来记录大模型和智能体的行为。
https://github.com/open-telemetry/semantic-conventions-genai
https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md


1. **官方 GitHub 仓库 (核心标准出处)**
    
    - **链接**: https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md
        
    - **说明**: 这是 OpenTelemetry 专门为 GenAI 设立的独立代码库 ( https://www.dash0.com/knowledge/opentelemetry-genai-semantic-conventions-explained )。你在这里可以看到他们是如何定义 gen_ai.agent.name、gen_ai.system.prompt、gen_ai.usage.input_tokens 等标准化标签的. https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/ 
        
2. **OpenTelemetry 官方文档：GenAI 规范**
    
    - **链接**: https://www.youtube.com/watch?v=RNaa_48LWBY
        
    - **说明**: 官方的阅读文档库，指导开发者如何利用现有的 OTel SDK 对 LLM 客户端、向量数据库 (Vector DB) 以及多智能体工作流进行插桩（Instrumentation）
        

---

### 二、 落地实践与工具链：Agentic Observability Platforms

这些工具负责将底层干瘪的 Trace 数据，渲染成我们在前文讨论的 **“思维家族树 (Causal Trace Tree)”**，是开发复杂 AI Agent 必备的排错利器https://www.langchain.com/resources/llm-observability-tools
https://www.vellum.ai/blog/best-ai-agent-observability-tools


1. **LangSmith (由 LangChain 团队打造)**
    
    - **官网链接**: [https://www.langchain.com/langsmith](https://www.google.com/url?sa=E&q=https%3A%2F%2Fwww.langchain.com%2Flangsmith)
        
    - **文档链接**: [LangSmith Tracing Docs](https://www.google.com/url?sa=E&q=https%3A%2F%2Fdocs.smith.langchain.com%2Fobservability)
        
    - **定位**: 目前生态最庞大、与 LangChain/LangGraph 结合最紧密的 Agent 观测平台。
		https://www.langchain.com/resources/langsmith-vs-arize
		
    - 它极其擅长展示多步 Agent 的嵌套调用栈（比如 Tool 报错、Router 路由逻辑等），界面就是一棵极佳的因果树。
        
2. **Phoenix (由 Arize AI 开源)**
    
    - **官网链接**: [https://phoenix.arize.com/](https://www.google.com/url?sa=E&q=https%3A%2F%2Fphoenix.arize.com%2F)
        
    - **GitHub 链接**: [Arize-ai/phoenix](https://www.google.com/url?sa=E&q=https%3A%2F%2Fgithub.com%2FArize-ai%2Fphoenix)
        
    - **定位**: 强烈推荐的**开源** LLM/Agent 可观测性工具。https://arize.com/
    - 它完全基于 OpenTelemetry 标准构建，提供强大的可视化 Trace 界面。你可以在本地极速启动，直接查看 Agent 的执行路径、Token 消耗和检索质量（RAG 链路评估）https://www.langchain.com/resources/langsmith-vs-arize。
        
3. **Langfuse (备受推崇的开源替代方案)**
    
    - **官网链接**: [https://langfuse.com/](https://www.google.com/url?sa=E&q=https%3A%2F%2Flangfuse.com%2F)
        
    - **GitHub 链接**: [langfuse/langfuse](https://www.google.com/url?sa=E&q=https%3A%2F%2Fgithub.com%2Flangfuse%2Flangfuse)
        
    - **定位**: 同样是开源领域的明星项目。Langfuse 非常轻量且 UI 极佳，它不仅支持 Trace 跟踪，还可以把用户的反馈（比如用户给某个大模型回答点了踩 👎）直接与具体的 Trace ID 绑定，实现从“应用报错”到“因果重构”的闭环。
	    https://atlan.com/know/ai-agent/ai-agent-observability/what-is-arize/
        
4. **Braintrust (聚焦于 Eval 评估与 Trace 的结合)**
    
    - **官网链接**: [https://www.braintrust.dev/](https://www.google.com/url?sa=E&q=https%3A%2F%2Fwww.braintrust.dev%2F)
        
    - **定位**: 当企业级 Agent 从 Demo 走向生产时，Braintrust 是很多顶尖 AI 团队（如 Stripe、Zapier）的选择。它强调在观测 Agent Trace 的同时，自动运行“大模型裁判 (LLM-as-a-judge)”来为每一条 Span 打分。
        

**💡 建议的探索路径：**  
如果你想动手体验，最快的途径是**在本地运行一个 Phoenix (Arize) 的 Docker 镜像**，或者**注册一个 LangSmith 的免费账号**，然后用几行代码包装你现有的 Python OpenAI 调用。你立刻就能在 UI 上看到那个清晰的“Agent Trace 因果树”。

Sourceshelp

1. [github.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQG14iQZElyi1iMDENSAR31CDtbpNIyw2YyqbFXQ6Zxpa_pPUURp2GK3W1nJIhk88OSRCpyNjghaQF1fsruK8aqKP6avCLnv2yI0bzbjqWY70GbOyZ9mcj7kJyofqjI6hHkngtI_9oHpAbFY1SKeqFPj-jU%3D)
2. [github.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQEm0fQtAY13SRS5Qneus2TJ96hPjGBc6qA1CVL51XtpyIMNoAI0EEve0yj0Ze6-wqhhBTwxKz2idAUuDGE6rpv9_VMQOTozPEztMgRprPR_5qmKqze_0cNnQFtdY-UuuhWBdJd2Vk9U0kX64uFfJmi61QH_lfmJvca5UO9IWhc-zfO3PmRaVQk6dka_)
3. [dash0.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQE6c35D1_U0I4NiUUGCTxKQ-B8vjrCbJN1VYOmvDI4oCQr_IZBnA792pMscHA1poFTGjsz9NpgpCN-APNpfe7fpKguNpajY2m0iSfXcu6nOXsGxWDg9A_c8mxBOM36nBdIdIOurDzBikb7fHDY3UAgNzO0Z3wt15tWMAWeiGuW3Ar27nBipx_cx)
4. [opentelemetry.io](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQGqnssbM2tq9PyIrcr7X_QXAO7B-o_YC-BMYILjflddszQnW7YfPXrCPWofHNXUx_HiUFls7hY9v07TdLmcJvBrZl6zKAbXfWZZB8kQj6cg-E-ivPl5536EWmufQu9b121B8qtF1jGfCnSV8yTK265orlQWpEJgWVmeSc1ymA%3D%3D)
5. [youtube.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQHS28naFjV4M83nPUOpMEntAZKzao-H7rz-IwwuIp7LoG26oi5I1lByBc3Wsons1TaGj5-9ZSqkX0pAVvCmix8G9uuCBPJ4gnbt1brge_sBY4rNu1YEKgsKH8WjDSLmRjr4)
6. [langchain.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQH7WJ4IiJnCou5pBJfvI9yxlQ--oc-s0XM47PNszT7BCSQJailpqNuXidy7T_yaYDzgNpecnuL6zGj3sSzwhwdLWyL-pDXmIdXbToe8NhEiLGtpKJjH5eAwzNjM587pCxpbLm9eJWogeSrD6iaD0jTQ5w%3D%3D)
7. [vellum.ai](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQHDcXyPlAfRV2FYN0BsWS8TafTXEustPgD_ar7YyrTDNAjbsRhbg3DPhNCuQlzHsegOhAGzjY475psnESnMydkRwIi0qPVmSsqqz18DvVN8dRVTIpIVbYzM1DlmjMskj_yqIu8LaDgdqKY_eBjGz5gPtkU%3D)
8. [langchain.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQGqRwgudoLv-WkMEeO_OuDXbZ9vsGm-o01l0p8955aWTyghzkZmnQA3kYb7GzvUwQ0ieytfrSEtYNtiiMzzmIPid6HmDAQkh2OPekepwgYjO8xuywhmWKfz16ry-ZxmUjD2h1pbNqWUnEH4xXM%3D)
9. [arize.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQHI5djIPMQW5FwuicN3iN63j7U7gauNggS0hzSkIPnk78MWk0RCwQOagh4zi-SfkBDr3aOld31ykiX5NEDr7LSlyWCXZ_AzsNQ%3D)
10. [atlan.com](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQEfjKMNA7Vp_JbU5HYOsVJZ8QFUBWIVpRpPZGkmpfgQ_htzEiHwSuaS09mTfP4PUPyBjhp7rdr7R_2s_PRrOi15QKrcLHFdYQkDAaBElRmnzxlX8M-a4anwE74Cy0sr5qUfnHk4VUu8_HmeYGXWn4adI6j1noo-k7yEQ00%3D)