![[Pasted image 20261130221151.png]]

**“six-dimension risk scorecard”（六维度风险记分卡）**，专门针对 **AI Agent（人工智能代理）** 在生产环境中的部署与治理。它并不是某一个单一官方标准（如 NIST 或 ISO）的直接全盘照搬，而是行业内安全专家、AI 架构师以及大模型应用安全（LLMOps / AgentOps）领域，将现有的**传统云原生安全框架**与**新兴的 LLM/Agent 安全指南**高度融合后，提炼出来的一套实操性评估框架。

具体而言，图中的各项概念和标准源自以下几个主流的安全框架与行业共识：

### 1. 传统云原生与身份安全 (Access / Cost / Data)
* **Access（访问控制）：** 强调 *“Per-agent identity, JIT credentials（每个代理独立身份、准实时/按需凭证）”*。这源自：
  * **Zero Trust Architecture (零信任架构，如 NIST SP 800-207)**：强调“永不信任，始终验证”，微隔离和最小权限原则。
  * **SPIFFE/SPIRE & Cloud-Native Identity**：主张为服务/Agent 赋予加密可验证的身份（Per-agent identity），并使用短生命周期凭证（JIT/Short-lived tokens）。
* **Cost（成本控制与限流）：** 强调 *“Hard session ceilings, real-time cost alerts, circuit breakers（硬性会话上限、实时成本警报、执行路径断路器）”*。这源自：
  * **Cloud FinOps / API Management 实践**：在微服务和 API 经济中，防止无限循环或“拒绝服务（DoS）”消耗云资源的防护手段（如熔断器 Circuit Breakers、速率限制）。
* **Data（数据隐私与隔离）：** 强调 *“Row-level tenant isolation, output filtering（行级租户隔离、输出过滤）”*。这源自：
  * **OWASP Top 10 for Large Language Models (LLM06: Sensitive Data Disclosure)**：防范敏感信息泄露。
  * **多租户架构设计准则**：数据库层的行级安全（Row-level security, RLS）与数据丢失防护（DLP）理念。

### 2. AI 代理独有的核心安全风险 (Actions / Security / Trust)
这三个维度是近年来随着 LLM Agent 具备“工具调用能力（Tool Use / Function Calling）”后，由各大安全组织和前沿研究重点补充的：
* **Actions（操作与权限逃逸）：** 强调 *“Allowlisted tools, approval gates for high-impact actions, idempotency（工具白名单、高影响操作审批、幂等性）”*。这源自：
  * **OWASP Top 10 for LLM (LLM08: Excessive Agency / 代理过度权限)**：这是目前针对 AI Agent 最核心的风险指引，指防范 Agent 拥有过大权限去执行写、删、发邮件等不可逆操作。
  * **Agent 架构安全设计**：引入人类在环（Human-in-the-loop / Approval gates）和操作幂等性（Idempotency）来防止重复破坏。
* **Security（提示词注入与内容隔离）：** 强调 *“Architectural content separation, provenance tracking, injection regression suite（架构级内容隔离、溯源追踪、注入回归测试集）”*。这源自：
  * **OWASP Top 10 for LLM (LLM01: Prompt Injection / 提示词注入)**。
  * **Microsoft AI Security Risk Assessment / Google SAIF (Secure AI Framework)**：强调将“不可信的外部输入（Untrusted content）”与“系统指令（Trusted instructions）”在架构上进行隔离（例如通过分隔符、双通道处理）。
* **Trust（信任、可评估性与可归因）：** 强调 *“Continuous evaluation, golden dataset, immutable audit with source attribution（持续评估、黄金测试集、带源属性的不可篡改审计）”*。这源自：
  * **NIST AI Risk Management Framework (NIST AI RMF)**：其中的 `VALIDATE` 和 `MEASURE` 支柱，强调 AI 系统的可靠性、透明度与可解释性。
  * **LLMOps 评估标准（如 Ragas, TruLens）**：使用黄金数据集（Golden dataset）进行基准测试和持续评估（Continuous evaluation）。

### 总结
如果你在寻找可以参考的官方文档或权威标准来对应这套体系，建议重点阅读：
1. **OWASP Top 10 for Large Language Models**（对标 Actions、Security、Data 风险）
2. **NIST AI Risk Management Framework (NIST AI RMF 1.0)**（对标 Trust、Governance 维度）
3. **CSA (Cloud Security Alliance) - Top Threats to Large Language Models**
4. **Zero Trust (NIST SP 800-207)**（对标 Access 维度）