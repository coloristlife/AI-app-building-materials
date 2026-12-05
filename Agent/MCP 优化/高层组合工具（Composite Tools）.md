在之前的讨论中提到的 **“将高频工作流封装为高层组合工具（Composite Tools）”**，其核心逻辑是：**把原本需要大模型分 4、5 步连续调用的底层原子接口（如 CRUD 操作），在 MCP Server 端用确定性的代码打包成一个高阶接口。**

### 一、 什么是“组合工具”（Composite Tools）？

用一个具体的软件开发或电商场景来类比：

- **原子 API 模式（让大模型自己连招）**： 暴露给 LLM 4 个独立工具：`get_user_id`、`check_inventory`、`create_order_record`、`deduct_balance`。
    
    - _痛点_：大模型必须在 Context 中理清先后顺序，稍有不慎就会漏掉某一步，或者把上一步返回的 ID 传错，导致调用链断裂（Drift）。
        
- **组合工具模式（把流程固化在代码里）**： 在 MCP Server 端写一个高阶函数 `submit_complete_order(user_name, item_id, quantity)`。这个函数内部用标准的编程逻辑（`try...except`、事务控制、顺序调用）把上面 4 个底层操作串起来。暴露给大模型的只有一个工具。
    
    - _优势_：大模型只需要提取用户的意图、填对这几个顶层参数即可，**中间复杂的步骤由确定性的代码保证 100% 成功，彻底消除了 LLM 在多步推理中的漂移。**
        

### 二、 如果业务流非常复杂、需要来回交互（Back-and-forth），这个方法还适用吗？

你指出的非常敏锐：**如果一个业务流不是“一锤子买卖”，而是需要来回迭代、根据中间结果做动态分支选择的复杂流程，单纯的“一刀切”组合工具就会失效。**

如果把所有东西都写死成一个庞大的黑盒函数，大模型在中间就失去了观察和决策的能力。面对这种**复杂且需要多轮回合（Multi-turn）交互**的业务流，有以下几种更高级的演进解法：

#### 解法 1：有状态的“向导式”工具链（Stateful Wizard / Session-based Tools）

如果流程必须分阶段进行（例如：第一步检索 -> 大模型看结果 -> 第二步根据结果让用户确认 -> 第三步写入），不要让 LLM 自由发挥，而是引入 **Session Token（会话令牌）** 和**状态机**：

1. **Tool A (`initiate_process`)**：执行第一步，返回数据和加密的 `session_token`。
    
2. **Tool B (`execute_next_step`)**：要求大模型必须带上上一步的 `session_token` 才能调用。
    

- **效果**：MCP Server 在后端校验 `session_token` 的状态，如果大模型跳过步骤直接调用 B，Server 直接报错拒绝。这就像网页端的“分步表单（Wizard）”，用代码锁死了合法的操作路径。

MCP 并不要求你必须通过 Session Token 来实现多阶段业务流程。

例如，你的场景可以设计成：

**一个需要用户确认的 Security Review 流程**

1. **initiate****_****review**
    
    检索项目资料、识别相关系统和安全风险，生成 Review Session。
    
    Server 执行
    
2. **LLM 分析结果**
    
    LLM 阅读风险分析结果，判断是否需要进一步获取证据。
    
    LLM 决策
    
3. **request****_****additional****_****evidence**
    
    请求用户提供缺失的信息，或者通过 Elicitation 获取确认。
    
    需要用户交互
    
4. **validate****_****review**
    
    Server 检查提交的信息，验证当前 Session 状态和业务规则。
    
    Server 校验
    
5. **submit****_****review**
    
    提交 Review 结果，记录审计信息。
    
    Server 执行
    

#### **Session Token 应该如何实现？**

我更推荐：

1. Server 创建一个唯一的 `session_id`。
    
2. Server 在数据库或安全的状态存储中维护当前工作流状态。
    
3. 返回给 LLM 一个 opaque session handle。
    
4. 每次调用时，Server 根据当前认证用户、Session ID 和工作流状态验证请求。
    
5. 校验通过后才允许执行下一步。
    

例如：

```
{
  "session_id": "review-12345",
  "status": "awaiting_evidence",
  "allowed_actions": [
    "submit_evidence",
    "cancel_review"
  ]
}
```

这里有几个重要的安全要求：

- Session 必须绑定经过认证的用户身份，不能只依赖 LLM 提供的 Token。
    
- 必须有过期时间。
    
- 必须防止重复提交和 Replay。
    
- 必须检查并发修改和状态转换是否合法。
    
- 不应把敏感的访问凭证直接暴露给模型。
    

**尤其注意：不要把 Session Token 当成 Authorization Token。**

它只应该标识某个业务流程，不应该直接赋予用户访问其他资源的权限。

#### **还有一个更值得关注的 MCP 原生机制：Elicitation**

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

[MCP TypeScript SDK – Elicitation Examples](https://ts.sdk.modelcontextprotocol.io/v2/servers/elicitation?utm_source=chatgpt.com)

这里需要注意，Elicitation 依赖 Client 声明和支持相应能力，并不是所有 MCP Client 都支持。

因此，实际架构中可以同时使用：

- State Machine：控制业务流程状态。
    
- Session：关联多轮执行。
    
- Elicitation：处理需要用户参与的交互。
    
- MCP Tools：提供每个阶段的操作入口。
    

这比单纯要求 LLM 记住上一步返回的 Session Token 更可靠。

#### 解法 2：Server 内部嵌 Agent（Agent-in-Server / 内部工作流引擎）

如果这个复杂的业务流逻辑非常确定（例如：必须先查 A，根据 A 的结果决定查 B 还是 C，最后做聚合），**完全不需要让外层的客户端 LLM 去做决策**。

- **做法**：在 MCP Server 内部实现一个迷你的规则引擎、状态机、甚至嵌入一个轻量级本地 Agent。
    
- **对外表现**：对外只暴露一个极其简单的顶层 MCP 工具。Server 内部自己去循环、去和底层数据库或 API 来回交互，等所有脏活累活干完后，把最终干净的结果返回给 Client 端的 LLM。


不过需要进一步区分两类复杂度。

|流程类型|推荐实现|
|---|---|
|固定步骤、固定条件分支|普通程序代码|
|复杂但规则明确的状态流转|State Machine / Workflow Engine|
|需要根据非结构化内容进行判断|内部 Agent|
|需要结合不完整信息进行推理|Agent + Deterministic Tools|
|长时间执行、异步等待|Workflow Engine + Job / Task|

例如：

```
async def analyze_security_review(project_id):

    project = await get_project(project_id)

    if project.has_aws:
        aws_result = await analyze_aws(project)

    if project.has_ai:
        ai_result = await analyze_ai(project)

    if project.has_external_api:
        api_result = await analyze_external_api(project)

    return aggregate_results(
        project,
        aws_result,
        ai_result,
        api_result
    )
```

如果这些条件和执行规则都是明确的，就没有必要再引入一个 Agent。

但如果任务是：

> 阅读项目架构文档，判断使用了哪些云服务，分析哪些安全控制缺失，并根据分析结果动态决定需要进一步调查哪些组件。

那么 Agent 就可能更合适。

可以让内部 Agent 负责非结构化分析，而由确定性的程序代码控制：

- 可以调用哪些工具。
    
- 工具的权限范围。
    
- 最大执行次数。
    
- 最大执行时间。
    
- 是否允许修改生产数据。
    
- 哪些操作必须经过人工确认。
    

AWS 的指南也明确讨论了这种模式：对于不能轻易封装为确定性工具的复杂动态工作流，可以考虑 Agent-as-a-Tool，但应选择性使用，因为它会增加系统复杂度。
参考：https://docs.aws.amazon.com/prescriptive-guidance/latest/mcp-strategies/mcp-tool-strategy-scope.html
#### 解法 3：结构化中间状态反射（Intermediate Reflection & Structured Output）

如果必须让 LLM 参与中间决策，不要让它直接输出下一次的工具调用参数，而是强制它输出**结构化的决策意图（Structured Plan）**。

- 让 MCP Server 返回带类型约束的 JSON（使用严格的 JSON Schema 限制）。
    
- 中间件在收到 LLM 的输出后，先用代码进行静态检查（Schema Validation），合法才放行，不合法则将具体的错误原因（如：“你选择的 SKU 不在当前会话的库存列表中”）直接丢回给 LLM 做自我修正。
    
这一步并不能单独解决多步工作流漂移。

它主要解决的是：

**如何限制 LLM 的输出范围，并确保它提出的下一步操作符合系统约束。**

例如，Security Review Agent 返回：

```
{
  "decision": "request_more_evidence",
  "target_component": "AWS Lambda",
  "evidence_type": "IAM Policy",
  "reason": "Insufficient evidence"
}
```

Server 可以进行两层验证：

**第一层：Schema Validation**

- JSON 格式是否正确？
    
- `decision` 是否属于允许的枚举值？
    
- 必须字段是否存在？
    
- 字段类型是否正确？
    

**第二层：Business Validation**

- 当前 Review 是否允许请求更多证据？
    
- `AWS Lambda` 是否属于当前项目？
    
- 是否允许当前用户访问这个组件？
    
- 当前状态是否允许执行这个操作？
    

只有通过两层检查，才执行对应操作。


### 三、 总结与选型建议

- **如果是“确定性高、步骤固定”的流程**：果断采用 **Composite Tools（组合工具）** 或 **Server 内部程序化封装**，把复杂度留在后端代码里，解放大模型。
    
- **如果是“高度动态、必须依赖中间结果进行分支推理”的复杂流程**：采用 **Stateful Wizard（有状态会话流）** 或 **Server 内嵌工作流引擎**，用状态机（State Machine）来约束大模型的“幻觉”和偏航。

把几种模式放在一起比较：

|模式|主要解决的问题|适用场景|
|---|---|---|
|Composite Tools|减少 LLM 多步调用|固定业务流程|
|Stateful Wizard|管理多阶段执行状态|分阶段、需要确认的业务|
|Agent-in-Server|处理复杂动态推理|非结构化分析、动态分支|
|Structured Output|约束模型决策输出|Agent 决策与工具调用之间|
|Workflow Engine|管理完整业务生命周期|企业级、长时间、多阶段工作流|

我的实际建议是，不要把这五种模式看成互相排斥的架构。

它们可以组合使用。