这个 Feature 是现代 AI 应用从“单纯的聊天工具”走向“智能体平台（Agentic Platform）”的核心基石。

所谓“包装基础模型（Wrap base model）”，在工程实现上，其实就是一套**高度复杂的 Prompt 动态组装引擎 + 权限控制系统 + 插件绑定映射表**。

为了让你在未来重构时，能设计出既灵活又不会导致性能崩溃（例如每次聊天都去疯狂查数据库校验权限）的 Agent 平台，我为你编写了以下提示词：

***

### 复制以下提示词给 Claude Code

```markdown
You are an expert AI Platform Architect and Database Designer. I am studying the "Models & Agents" feature in the Open WebUI codebase (the ability to wrap base models with custom system instructions, attach specific tools/knowledge bases, parse dynamic variables, enforce per-user/group RBAC access control, and import from the Community Hub). 

My ultimate goal is to **build a highly scalable, secure, and customizable Agent creation engine in my own LLM platform**.

I need you to thoroughly explore the codebase (primarily backend Python/FastAPI code, database schemas, and prompt builders) and provide a critical architectural report.

**Step 1: Search and Deep Code Exploration**
Use your tools to search the codebase (look in `backend/open_webui/`, focusing on `models.py`, database schemas, routing logic for chat completions, and utils for prompt injection) for the following:
- **Data Modeling:** How is a "Custom Agent/Model" defined in the database? Does it inherit from a base model? How are tools, knowledge (RAG), and parameters (temperature, etc.) linked to it?
- **Prompt Assembly & Dynamic Variables:** How are custom instructions merged with user inputs? Look for the template engine or regex used to parse dynamic variables (e.g., `{{USER_NAME}}`, `{{CURRENT_TIME}}`). 
- **Access Control (RBAC):** How does the system enforce `per-user/group access control` when listing models or initiating a chat? Are these checks evaluated at the database query level or in memory?
- **Community Import:** How does it fetch and validate JSON presets from the Open WebUI Community?

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly analyzing the implementation, provide a detailed technical breakdown and critical review in Chinese, structured as follows:

1. **Agent 数据模型与实例化 (Data Model & Instantiation)**:
   - 详细剖析后端数据库是如何存储“自定义 Agent”的？
   - 当用户向一个“被包装的 Agent”发消息时，系统是如何拦截这个虚拟的 Model ID，找到它对应的 Base Model，并加载其绑定的工具和知识库的？

2. **Prompt 组装流水线与变量注入 (Prompt Assembly Pipeline)**:
   - 描述 System Prompt、用户知识库（RAG context）、Tools 描述、以及用户输入是如何被拼接在一起的？
   - 动态变量（Dynamic Variables）是如何被解析和替换的？（使用了什么模板引擎或解析逻辑？）

3. **权限控制与可见性 (Access Control & RBAC)**:
   - 基于用户/用户组的权限控制是如何实现的？在查询可用模型列表时，权限过滤是如何进行的？

4. **架构优点与最佳实践 (Strengths & Best Practices)**:
   - 评估其 Agent 架构的亮点。例如：配置的 JSON 序列化设计、社区配置的导入机制、灵活的参数覆写（Override）机制等。

5. **脆弱点、性能瓶颈与不足 (Weaknesses & Limitations)**:
   - **Be highly critical here, especially regarding performance and security.**
   - 找出代码中的痛点：
     - **Prompt 膨胀**：如果 Agent 绑定了大量工具和巨大知识库，系统是否有智能的截断机制，还是直接撑爆 Token 限制？
     - **性能与数据库查询（N+1 问题）**：每次发消息或拉取模型列表时，是否会引发大量的数据库关联查询（查模型、查权限、查绑定的工具）？是否缺乏缓存？
     - **变量注入安全**：动态变量解析是否存在 Prompt Injection（提示词注入）漏洞？

6. **给我的企业级重构建议 (Actionable Advice for Enterprise Rebuilding)**:
   - 如果我要构建一个支持数十万 Agent、精细化权限控制、且支持复杂 Jinja 模板渲染的智能体平台，你应该给我什么数据库设计和架构层面的建议？（例如：引入 Redis 缓存 Agent 配置、使用专门的策略引擎处理 RBAC、引入 Jinja2 替代简单正则等）。

7. **核心源码地图 (Key Files Map)**:
   - 列出 5-8 个最关键的源文件路径，简述其作用，方便我后续精读。

Please take your time to thoroughly read the actual code. Do not hallucinate generic architectures; base your critical analysis STRICTLY on the actual implementation found in this repository.
```

***

### 为什么这个提示词能挖出“造物主层（Agent Creation）”的核心价值？

1. **聚焦 Prompt 流水线（Prompt Assembly Pipeline）**：
   包装一个 Agent，最难的不是存数据库，而是**拼 Prompt**。要把“基础 System 提示”、“RAG 检索出来的上下文”、“五花八门的 Tools 的 JSON Schema 描述”和“动态变量（如当前系统时间）”完美、无冲突地塞进 LLM 的 Context Window。这个提示词强制 Claude 去把这条流水线的先后顺序和拼装逻辑扒出来，这绝对是你重构时的核心参考。
2. **深度关注 N+1 数据库性能陷阱**：
   引入 per-user/group 权限控制后，很多开源系统会在每次加载“模型列表”时，对每一个模型去查一次权限表，导致严重的 N+1 性能问题。提示词引导 Claude 带着“挑刺”的眼光去审视它的数据库查询和缓存机制。
3. **安全考量（Prompt Injection 风险）**：
   引入“动态变量”机制后，如果处理不当，黑客可以通过构造特殊的用户名，利用 `{{USER_NAME}}` 触发提示词注入攻击，夺取 Agent 的控制权。让 Claude 去审查变量解析的底层逻辑（是简单的 Regex Replace 还是安全的模板沙箱），能让你在未来设计系统时提前避雷。
4. **抽象关系解密**：
   弄清楚一个 Virtual Agent 是如何“映射（Map）”到一个物理 Base Model（如 Ollama 的 llama3）上的，能帮你设计出更优雅的数据库表结构（Schema）。