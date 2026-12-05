如果你要自己搭建一个 **Zero Trust Agent 评估平台**，最理想的组合不是单选某一个，而是“同步护栏 + 异步审计”双引擎：

- **第一道防线（同步实时评估）**：用 **NeMo Guardrails** 或 **Guardrails AI**（加上小参数分类模型如 PromptGuard）嵌入在通信网关中，负责毫秒级的“拦截/放行”判定。
    
- **第二道防线（异步深度评估）**：用 **Arize Phoenix** 或 **Opik**（替代 Langfuse）接收全量 OpenTelemetry 数据，利用大模型（LLM-as-a-Judge）对复杂的“多 Agent 串谋意图”**或**“隐蔽越权行为”进行深度复盘打分，并将结果反哺给第一道防线的策略库。



### 同类开源 LLMOps / 可观测性平台（与 Langfuse 直接竞争）
之所以在上一条中重点提到它，是因为它是目前开源界在 **Self-hosted（自托管）** 和 **OpenTelemetry 兼容性** 上平衡得最好的工具之一。但在实际的零信任（Zero Trust）监控与评估架构中，你完全有其他多种成熟选择，甚至更侧重**安全合规与实时拦截**的替代方案。


这些平台同样支持在生产环境收集 Agent 轨迹（Traces），并触发异步评估（Online Evaluation）：

1. **Arize Phoenix（开源，极其推荐）**
    
    - **特点**：基于 **OpenTelemetry** 原生构建（使用 OpenInference 标准），非常适合你想要抓取全链路（Agent-Model、Agent-Tool、Agent-Agent）的需求。
        
    - **评估能力**：内置了非常成熟的评估库（`phoenix.evals`），可以直接挂载各种安全与质量评估器（如幻觉检测、毒性检测、工具调用准确性评估），且完全开源可自托管。
        
2. **Opik（由 Comet 开源）**
    
    - **特点**：主打高性能 Tracing 和自动化评估流水线，底层同样基于 ClickHouse，吞吐量极高。
        
    - **评估能力**：支持配置 **Online Evaluation Rules（在线评估规则）**。当生产环境的 Agent 产生新轨迹时，自动触发 LLM-as-a-Judge 或自定义 Python 规则进行打分和告警。
        
3. **Lunary（开源）**
    
    - **特点**：轻量级，除了基础的 Tracing 和 Eval 之外，原生自带 **PII（个人隐私数据）脱敏** 和简单的 **Prompt 注入检测**，更贴近安全审计视角。