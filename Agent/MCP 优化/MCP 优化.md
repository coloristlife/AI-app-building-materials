在将 Model Context Protocol (MCP) server 直接接入 client（如 LLM 应用、Agent 宿主）时，确实经常会遇到由于 API 设计不够直观、参数空间过于复杂或大模型对工具理解偏差而导致的 **drift（偏航/漂移）、参数 hallucination（幻觉）或调用失败**。

  

要解决或缓解这些问题，并显著提高客户端大模型在使用特定 MCP server 时的准确率和 fidelity（保真度），可以从 **Server 端重构、Client/Host 端增强、以及运行时拦截校验** 三个维度来应用一些行之有效的技术和设计模式。

  

### 一、 Server 端的优化与“模型友好型”设计 (Design for LLMs)

很多时候，问题根源在于 MCP server 的 API 设计是面向传统后端程序员的（例如：参数深嵌套、命名缩写晦涩、缺乏上下文约束），大模型很难一次猜对。

  

1. **精简的 Schema 与强语义命名 (Semantic Tool & Parameter Naming)**
    
      
    - **自解释命名**：避免使用类似 `q1`, `op`, `data_v2` 这种模糊参数。改用带有强约束和意图说明的名字，例如 `filter_by_date_range` 而不是 `flag`。
        
          
        
    - **严格的 JSON Schema 与描述（Descriptions）**：
        
          
        - 充分利用 MCP 的 `inputSchema`。每一个字段的 `description` 不仅要写类型，还要写**业务格式、示例值（Example）和取值范围**。
            
              
            
        - 例如：`"format": "YYYY-MM-DD", "description": "起始日期，例如 2026-11-01，必须大于当前日期"`。大模型对文本描述和示例极其敏感。
            
              
            
2. **提供高内聚的“组合工具”（Composite Tools）而非过多的原子 API**
    [[Server-side Deterministic Workflow]]
      
    - 如果一个业务流需要 LLM 连续调用 4、5 个底层 CRUD 工具（先查用户、再查权限、再校验、再写入），中间任何一步出错都会导致 drift。       
          
        
    - **解法**：在 MCP server 层将高频工作流封装成高层原子接口（例如 `provision_user_with_default_role`），减少大模型在多步推理中的出错概率。
        
    
        
3. **利用 MCP 的 Prompts/Resources 能力预设最佳实践**
    
      
    - MCP 不仅有 Tools，还有 **Prompts** 和 **Resources**。       
          
        
    - 你可以在 MCP server 端内置一套标准的 Prompt 模板，当 Client 连接时，通过 Prompts 能力主动向 LLM 注入“**如何正确调用本 Server 服务**”的系统提示词和使用范例（Few-shot Examples），引导大模型避开设计陷阱。        
          
        

### 二、 Client 端的增强与检索优化 (Client-Side Enhancements)

如果无法轻易修改第三方或现有的 MCP server 代码，可以在 MCP client/host 这一侧通过外挂中间件或检索增强来解决。

  

1. **动态工具过滤与按需注入 (Dynamic Tool Selection / RAG for Tools)**
    
      
    - **痛点**：当一个 MCP server 暴露了几十个甚至上百个工具时，LLM 的 Context 窗口会被填满，且注意力会分散（Tool Overload），导致选错工具。       
          
        
    - **解法**：在 Client 侧实现一个 **Tool Gateway / Router**。不把所有工具一股脑塞给 LLM，而是结合用户的当前意图（Intent），通过向量检索（Vector DB）或语义匹配，只动态挑选最相关的 3~5 个工具注册给当前的 LLM 上下文。       
          
        
2. **结构化 Few-Shot Prompting（少样本引导）**    
      
    - 在 Client 接入该 MCP server 时，在系统提示词（System Prompt）中硬编码 2~3 个该 Server 最典型、最容易出错的 **Input/Output 交互范例**。大模型通过模仿（In-context Learning）能大幅减少参数错位。
        
          
        
3. **多代理校验或反思机制 (Reflection / Self-Correction)**
    
      
    - 引入两阶段调用：
        
          
        1. LLM 生成工具调用参数。            
              
            
        2. 触发一个轻量级的校验代理（或在 Client 本地拦截），检查参数是否符合规范。如果不符合，不直接报错，而是将具体的错误原因（Error Feedback）作为状态回传给 LLM，让其进行 **Self-Correction（自我修正）**，而不是直接中断任务。
            
              
            

### 三、 运行时架构层的拦截与硬卡控 (Runtime Guardrails & Hooks)

对于准确率和安全性要求极高的场景，单纯依赖大模型的自觉性是不够的，必须在协议中间件层加上安全网。

  

1. **双层拦截机制 (Hard Hooks vs. Soft Steer)**
    
      
    - **Soft Steer（软引导）**：当 MCP server 返回参数校验失败（例如“日期格式不对”或“缺少某个关联字段”）时，Client 捕获该错误，并以结构化提示（"The server rejected due to X, please fix Y and retry"）引导 LLM 重新调整参数再次发起调用。
        
          
        
    - **Hard Block（硬拦截）**：对于涉及破坏性、高风险或明显违背 API 设计契约的调用（如非法的 ID 格式、越权操作），在客户端（Client Transport 层）直接拦截并拒绝发出，避免污染后端。
        
          
        
2. **规范化状态机与结果审阅 (Stateful Execution Wrapper)**
    
      
    - 编写一个轻量级的中间代理层，将无状态的 MCP 交互包裹成有状态的有限状态机（FSM）。确保大模型在多轮对话中不会“忘记”前面步骤已经获取到的关键 ID 或上下文（如上一步返回的 `session_id`），从而有效防止由于上下文遗忘导致的 drift。

### **还有一个更值得关注的 MCP 原生机制：Elicitation**

你原来的描述没有提到 MCP 的 Elicitation，但它恰好适合需要中途向用户提问、收集信息或确认操作的流程。

官方定义：

[MCP Official Specification – Elicitation](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/client/elicitation.mdx?utm_source=chatgpt.com)

Elicitation 支持两种主要交互：

|模式|作用|示例|
|---|---|---|
|Form Mode|结构化收集用户输入|补充项目名称、选择环境、确认配置|
|URL Mode|跳转到外部安全页面|OAuth 授权、输入 API Key、支付授权|

它的特点是：

**MCP Server 可以在执行 Tool 的过程中请求 Client 向用户收集额外信息，然后根据用户响应继续处理。**

官方 TypeScript SDK 也有可运行的实现示例：
https://ts.sdk.modelcontextprotocol.io/v2/servers/elicitation


# References
https://aws.amazon.com/blogs/machine-learning/mcp-tool-design-practical-approaches-and-tradeoffs
https://github.com/aws-samples/sample-mcp-tool-design-patterns/blob/main/v4_lazy_loading.py

https://docs.aws.amazon.com/prescriptive-guidance/latest/mcp-strategies/mcp-tool-strategy.html