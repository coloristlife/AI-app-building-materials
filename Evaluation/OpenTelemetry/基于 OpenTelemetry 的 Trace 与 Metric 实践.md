这是一篇基于您提供的 [Maxim AI 文章](https://www.getmaxim.ai/articles/opentelemetry-for-llm-observability-traces-and-metrics/)整理而成的结构化中文博客文章。文章深入探讨了如何利用 OpenTelemetry 实现大语言模型（LLM）的可观测性。
https://www.getmaxim.ai/articles/opentelemetry-for-llm-observability-traces-and-metrics/

***

# 深入浅出大模型可观测性：基于 OpenTelemetry 的 Trace 与 Metric 实践

当一个 AI 应用程序在生产环境中调用多个不同的 LLM 提供商时，传统的应用程序性能监控（APM）往往会显得捉襟见肘。传统的 APM 无法告诉你请求消耗了多少 Token、单次调用的成本是多少，或者是否因为触发限流而进行了重试。 

为了填补这一空白，**LLM 可观测性（LLM Observability）**应运而生。本文将带你了解如何利用中立的开源标准 **OpenTelemetry (OTEL)**，通过 Traces（追踪）和 Metrics（指标）来全面掌控你的大模型应用。

## 核心速览 (TL;DR)

*   **LLM 可观测性**能够捕获模型调用中的追踪、指标和日志，帮助团队在生产环境中调试延迟、成本、Token 用量以及各类错误。
*   **OpenTelemetry (OTLP)** 是用于传输这些遥测数据的厂商中立标准。
*   **GenAI 语义约定 (Semantic Conventions)** 定义了一组通用的 Span 属性（如模型名称、Token 数量、提供商），确保所有后端系统都能听懂“同一种语言”。
*   **网关层插桩**：通过在 AI 网关（如 Maxim AI 开源的 Bifrost）处拦截流量，可以在不修改任何应用代码的情况下，为每次请求生成 OTel 追踪和 Prometheus 指标。

---

## 什么是 LLM 可观测性？

LLM 可观测性是指从大语言模型调用中收集追踪（Traces）、指标（Metrics）和日志（Logs）的实践。

正如 OpenTelemetry 官方所指出的，生成式 AI 工作负载引入了传统监控系统从未设计去捕获的遥测数据。传统的 APM 工具只关心 HTTP 状态码和请求耗时；但 LLM 可观测性需要记录一个请求究竟花费了 0.02 美元、消耗了 4100 个 Token，或者某个流式传输的精准延迟。这些结构化的遥测数据让排查成本飙升或缓存命中率下降等问题变成了一次简单的“数据库查询”，而不是盲目的“猜测”。

## 为什么选择 OpenTelemetry？

OpenTelemetry 成为 LLM 可观测性基石的最大原因在于：**它将数据采集与特定的监控平台解耦了**。

在 LLM 流量监控中，OTEL 带来了三个决定性的优势：
1.  **统一的传输格式 (OTLP)**：用 Go 编写的网关生成的 Trace，可以被任何语言编写的后端无缝读取。
2.  **共享的语义约定**：Span 属性（如 `gen_ai.request.model`）在所有地方的含义都高度一致。
3.  **零厂商锁定**：只需修改配置，你就可以将数据自由切换导出到 Grafana、Datadog、New Relic 或你自建的收集器中，无需重写任何代码。

---

## 解码 LLM 调用的 Trace、Span 与 Metric

OpenTelemetry 将一次 LLM 调用表示为一个 Trace 中的 **Span（跨度）**，并将宏观的聚合行为表示为 **Metric（指标）**。 
*   **追踪 (Tracing)** 回答的是：“在这个特定的请求中到底发生了什么？”
*   **监控 (Monitoring)** 回答的是：“系统整体的运行状况如何？”

以下是这几种信号在 LLM 场景中的具体分工：

| OTel 信号 | 承载的 LLM 数据 | 核心用途 |
| :--- | :--- | :--- |
| **Trace (追踪)** | 一次端到端的请求或 Agent 运行（包含父子 Span 树） | 调试特定的缓慢或失败的请求 |
| **Span (跨度)** | 单次模型或工具调用（包含模型、提供商、Token、延迟、状态） | 详细检查单一的 LLM 操作细节 |
| **Metric (指标)** | 请求计数、延迟直方图、Token 总量、成本、缓存命中率 | 构建仪表盘、告警、容量规划 |
| **Log (日志)** | 包含完整上下文的结构化请求和响应记录 | 审计输入输出及错误排查 |

当一个 AI Agent 为了响应用户的一次交互而进行多次模型和工具调用时，每一个调用都会成为共享父节点下的子 Span，从而形成一棵连贯的追踪树。

## GenAI 语义约定：消除数据孤岛

想象一下，如果没有统一的标准，工具 A 将模型名称记录为 `model`，工具 B 记录为 `llm.model_name`，每当数据源改变时，你的监控大盘就会崩溃。

这就是 **OpenTelemetry GenAI 语义约定**的价值所在。它为生成式 AI 操作规定了标准化的属性名称，如提供商系统、请求的模型、操作类型以及输入输出的 Token 计数。只要大家都遵循这一约定，后端平台就能自动构建出适用于所有服务的 Token 成本监控面板。

---

## 最佳实践：在“网关层”进行无侵入式监控

监控大模型流量，目前最高效的方法是在**网关层 (Gateway Layer)** 进行插桩。

传统的做法是在每一个微服务里植入不同的 SDK（Per-service SDK），每次引入新服务或新模型提供商时都需要重新插桩，极其繁琐。
相比之下，使用像 **Bifrost**（Maxim AI 开发的开源 AI 网关）这样的工具，你只需要在应用代码中修改一次 Base URL，将流量路由通过网关即可。 

**网关层监控的巨大优势**：
*   **零代码侵入**：网关会在后台异步生成 OTel Trace 和 Prometheus 指标，甚至不会增加任何请求延迟（Bifrost 每秒 5000 次请求下仅增加 11 微秒开销）。
*   **多轮对话关联**：通过携带 `x-bf-session-id` 请求头，网关可以按照 `session.id` 将多轮 Agent 会话（如 Claude Code 执行过程）折叠并关联成一个单一的追踪树，让整个对话脉络一目了然。
*   **集中式治理**：网关方法不仅解决了可观测性问题，还能通过虚拟密钥（Virtual Keys）同步实现预算控制和访问路由。

## 结语

借助 OpenTelemetry，LLM 的可观测性拥有了坚实的开源基础。只需针对 OTLP 标准实施一次采集，关于模型成本、延迟和 Token 用量的深度数据，就可以随心所欲地流向你首选的任何监控后端（Datadog、Grafana 等）。摆脱手工埋点，从网关层接管大模型流量，是构建可靠 AI 生产应用的必由之路。