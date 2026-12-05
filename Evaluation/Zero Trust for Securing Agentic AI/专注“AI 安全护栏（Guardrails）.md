Langfuse 这类工具的评估钩子大多是**异步的（事后审计/打分）**。而你要做的是 **Zero Trust（零信任）**，很多时候需要在通信发生的毫秒级瞬间（同步）完成评估并决定是否放行。这类框架更适合做你的核心评估引擎：

1. **NVIDIA NeMo Guardrails（开源）**
	    https://github.com/NVIDIA-NeMo/Guardrails
    - **定位**：专门为 LLM 和 Agent 设计的“可编程安全护栏”。
        
    - **机制**：它使用一种叫 **Colang** 的建模语言，在 Agent 与用户、Agent 与 Tool 之间建立“对话流状态机”。每次通信都会经过它的评估钩子，一旦检测到偏离预设安全轨道（如越权调用工具、诱导泄密），直接同步阻断。
        
2. **Guardrails AI（开源）**
	    
	    https://github.com/guardrails-ai/guardrails
    - **定位**：专注于输入/输出的**结构化验证与策略断言**。
        
    - **机制**：你可以为 Agent 的每一步通信挂载多个 **Validators（验证器）**（比如：检查工具传参是否包含 SQL 注入、检查输出是否包含敏感词）。它直接作为中间件嵌在代码或网关里，验证不通过直接抛异常或触发重试。
        
3. **LlamaFirewall / Purple Llama（Meta 开源安全套件）**
    https://github.com/meta-llama/PurpleLlama/tree/main
    - **定位**：专门针对 Agent 安全的评估与防御工具包。
        
    - **机制**：包含 **PromptGuard**（专门检测直接和间接提示词注入）以及 **CodeShield**（检测 Agent 生成或传递的代码是否存在安全漏洞），非常适合用来评估 Agent 之间或 Tool 返回的数据是否“带毒”。