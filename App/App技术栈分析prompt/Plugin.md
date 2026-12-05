这是一个极其庞大且极具价值的特性！现代 AI 平台（如 ChatGPT, Claude, Dify, Open WebUI）的核心竞争力，往往不只在模型本身，而在于它的**插件扩展生态（Plugin/Tooling Ecosystem）**。

在 Open WebUI 中，引入用户自定义的脚本（Filters, Pipes, Tools）和外部协议（MCP, OpenAPI）意味着系统需要处理**动态代码执行、生命周期拦截（Hook）以及严苛的安全沙箱问题**。

为了让你在未来重构时能彻底掌握这套“微内核+插件化”的架构，并避开“任意代码执行”的安全大坑，我为你编写了以下针对 Claude Code 的高级提示词：

***

### 复制以下提示词给 Claude Code

```markdown
You are an expert AI System Architect and Security Reviewer. I am studying the "Plugin Support & Extensibility" feature in the Open WebUI codebase (which includes Filters, Actions, Pipes, Tools, Skills, and integrations like MCP / OpenAPI). 

My ultimate goal is to **build a similar, but improved, highly secure, and scalable plugin/tooling ecosystem in my own LLM application**.

I need you to thoroughly explore the codebase (primarily backend Python/FastAPI code), extract the technical details, and critically evaluate its architectural strengths and weaknesses.

**Step 1: Search and Deep Code Exploration**
Use your tools to search the codebase (look in `backend/open_webui/`, focusing on `functions`, `tools`, `pipelines`, `routers/chat.py`, etc.) for the following:
- **Plugin Concepts:** How does the system technically differentiate and implement `Filters` (middleware), `Pipes` (model proxies), and `Tools/Skills` (function calling)?
- **Dynamic Code Execution:** How is user-defined Python code (for tools/filters) loaded and executed? (Look for `importlib`, `exec`, `eval`, or dynamic module loading). **Crucial: Is there any sandboxing or security isolation applied?**
- **Interception/Hooks:** Where exactly do `Filters` and `Pipes` hook into the standard LLM chat completion request/response lifecycle? 
- **Protocol Translation:** How are external OpenAPI schemas and MCP (Model Context Protocol) servers parsed and converted into standard LLM tool-calling definitions?
- **State & Concurrency:** How are rate limits, approval flows, and plugin states maintained? Do synchronous plugin functions block the FastAPI async event loop?

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly analyzing the implementation, provide a detailed technical breakdown and critical review in Chinese, structured as follows:

1. **扩展生态全景图 (Ecosystem Architecture)**:
   - 清晰界定 Filters, Actions, Pipes, Tools/Skills 的概念与区别。它们分别在 LLM 请求生命周期的哪个阶段（Pre-request, LLM Execution, Post-response, UI Trigger）起作用？

2. **动态加载与执行机制 (Dynamic Execution Mechanism)**:
   - 详细剖析后端是如何动态加载并运行用户上传的 Python 脚本或函数的？
   - 外部协议（MCP / OpenAPI）是如何被解析并无缝桥接到大模型的 Function Calling 接口上的？

3. **架构优点与最佳实践 (Strengths & Best Practices)**:
   - 评估其插件架构的亮点。例如：接口抽象是否统一？依赖注入（Dependency Injection）做得如何？扩展性的设计有哪些值得我直接借鉴？

4. **脆弱点、安全风险与不足 (Weaknesses & Security Risks)**:
   - **Be highly critical here, especially regarding security and performance.**
   - 找出代码中的痛点：
     - **安全漏洞**：动态执行 Python 代码是否存在逃逸风险或系统文件读取风险？缺乏沙箱（Sandboxing）机制吗？
     - **性能瓶颈**：如果一个 Pipe 或 Tool 的网络请求卡住了，或者包含阻塞的同步 I/O，会拖垮整个后端服务吗？
     - **错误隔离**：插件代码崩溃会导致主应用 Crash 吗？错误栈追踪对最终用户友好吗？

5. **给我的企业级重构建议 (Actionable Advice for Enterprise Rebuilding)**:
   - 如果我要构建一个安全的、企业级的插件系统，为了克服上述安全和性能缺点，你应该给我什么架构层面的建议？
   - 推荐业界最佳实践（例如：引入 WebAssembly (Wasm) 沙箱执行插件、使用 gRPC/IPC 独立进程运行插件、AST 静态代码检查等）。

6. **核心源码地图 (Key Files Map)**:
   - 列出 5-8 个最关键的源文件路径，简述其作用，方便我后续精读。

Please take your time to thoroughly read the actual code. Do not hallucinate generic microservices architectures; base your critical analysis STRICTLY on the actual implementation found in this repository.
```

***

### 为什么这个提示词能挖掘出最深度的架构价值？

1. **精准的分类定位（Taxonomy）**：Open WebUI 的插件概念非常多（Filters, Pipes, Tools 等）。初学者看源码很容易把它们混为一谈。第一部分的提示词强制 Claude Code 先把这些概念梳理清楚，明确它们在“请求流”中的位置（比如 Filter 是拦截器，Pipe 是代理人，Tool 是大模型主动调用的函数）。
2. **直击最大的架构痛点：安全与沙箱（Security & Sandboxing）**：允许用户在 Web 界面写 Python 代码然后运行，是**极其危险**的。如果不做隔离，一行 `os.system("rm -rf /")` 就能毁掉服务器。提示词中特别要求 Claude 审视它的动态执行逻辑（Dynamic Code Execution）和安全防护。这能让你学到开源项目在“灵活性”与“安全性”之间是如何妥协的。
3. **前沿协议（MCP）的探索**：MCP（Model Context Protocol）是 Anthropic（Claude 背后公司）最近刚推出的颠覆性工具集成协议。让 AI 助手去扒 Open WebUI 是怎么光速集成 MCP 的，对你自己跟上业界最前沿的标准极有帮助。
4. **性能与并发考量**：FastAPI 是异步框架，如果插件里写了同步阻塞的死循环，整个服务器就瘫痪了。这个提示词引导 Claude 帮你检查 Open WebUI 是否有完善的异步封装或线程池隔离机制。

这份报告不仅会是一份代码解析，更会是一份**“如何设计一个现代 AI Agent 插件系统”的避坑指南与最佳实践手册**！