这是一个非常高级且极具工程价值的探索方向！

“Code Artifacts”（代码制品/可交互代码块）是目前 AI UI 领域最复杂的功能之一。它不仅涉及**流式文本解析**，还涉及**前端沙盒（Sandbox）安全隔离、动态依赖加载、甚至浏览器端编译（如 WebContainers）**。

为了确保 Claude Code 能精准挖出所有的底层逻辑，**并且绝不脑补/虚构**，这个提示词必须极其严谨地要求它去寻找特定的技术触点（如 Iframe, Shadow DOM, 提取正则，沙盒通信等）。

请直接复制以下中英双语结合的提示词给 Claude Code。

***

### 给 Claude Code 的提示词

```markdown
You are a highly critical Staff Front-End/Full-Stack Architect. I am studying the "Code Artifacts" (interactive code preview/execution) feature in this open-source codebase. My ultimate goal is to understand its exact implementation, identify its flaws, and design a significantly better, production-ready version for my own project.

**CRITICAL RULE: DO NOT HALLUCINATE OR INVENT EXAMPLES.** Base your entire analysis STRICTLY on the actual code found in this repository. If a feature or fallback does not exist in the code, explicitly state "Not implemented".

**Step 1: Deep Codebase Exploration**
Use your tools to `grep` and read the codebase for the following mechanisms:
1.  **Prompt Engineering & Detection:** How is the LLM instructed to generate an artifact? (Look for system prompts containing specific XML tags like `<artifact>`, ```html, etc.). How does the frontend detect and extract this from the streaming text?
2.  **Sandboxing & Execution Strategy:** How is the generated code actually rendered and executed safely? Look for `iframe` usage, `srcdoc`, `Shadow DOM`, or integrations with virtual environments like `WebContainers`, `Pyodide`, or `Sandpack`.
3.  **Dependency Injection:** If the LLM generates React code or uses external libraries (e.g., Tailwind, Recharts), how does the frontend resolve and inject these dependencies into the sandbox?
4.  **Streaming & State Management:** How does the UI handle the artifact *while* the code is still streaming? Does it wait for the block to close, or does it try to render partial code?
5.  **Security Measures:** How is XSS prevented? Are there `sandbox` attributes on iframes?

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly reading the actual source code, provide a detailed technical breakdown and critical review in Chinese, structured as follows:

1. **核心渲染链路 (Core Execution Pipeline)**:
   - 详细描述一段 Artifact 代码从 LLM 流式返回，到被前端提取，再到被装载进沙盒运行的完整真实链路。

2. **沙盒与依赖管理 (Sandboxing & Dependency Management)**:
   - 它使用了哪种沙盒隔离技术？（比如是原生的 iframe `srcdoc` 还是第三方运行时？）。
   - 外部依赖（如 npm 包或 CSS 框架）是如何被动态加载和注入到这个运行环境中的？

3. **系统真实存在的脆弱点与边缘场景 (Real Pitfalls & Edge Cases)**:
   - **(Be highly critical!)** 仔细审查代码，指出它在以下边缘场景中的真实处理逻辑（或缺失的逻辑）：
     - **未闭合的代码块**：当流式输出还没结束时，它是如何防止沙盒渲染崩溃的？
     - **无限循环/内存泄漏**：如果 LLM 生成了 `while(true)`，沙盒有超时或终止机制吗？还是会导致浏览器直接卡死？
     - **依赖缺失**：如果 LLM `import` 了一个前端沙盒里没有的包，代码是如何报错及降级的？
     - **安全性**：是否存在潜在的逃逸风险（XSS）？

4. **架构优点与最佳实践 (Strengths & Best Practices)**:
   - 纯粹基于源码，指出它在状态共享、UI/UX 切换（代码视图与预览视图）、或正则提取等方面做得非常巧妙的地方。

5. **给我的重构与改进建议 (Actionable Advice for Future Design)**:
   - 如果我要自己从头实现一个企业级的 Artifacts 功能，基于它现有的缺陷，你应该给我什么架构建议？（例如：推荐更可靠的 AST 解析库、更安全的沙盒通信策略、或引入现代的浏览器端运行时环境）。

6. **真实核心源码地图 (Key Files Map)**:
   - 列出 4-6 个最关键的源文件路径，简述其真实作用，证明你的分析。

Once again: Base every conclusion strictly on the actual codebase. No conceptual examples.
```

***

### 为什么这个提示词能帮你避坑？

1. **防止 AI “过度发挥”**：在最开头和结尾，我使用了非常严厉的指令 (`CRITICAL RULE: DO NOT HALLUCINATE`)。对于 Artifacts 这种行业标配功能，AI 很容易凭借其对 Claude/Vercel v0 的记忆来“猜”代码。这个规则逼迫它只说代码库里有的东西。
2. **直击 Artifacts 开发的“四大天坑” (Step 2.3)**：
    *   **死循环卡死浏览器**：这是运行 LLM 生成代码最常见的灾难。让 Claude 去查它有没有保护机制（比如注入超时拦截）。
    *   **半截代码渲染**：流式输出没结束时，代码是残缺的（比如少了 `</div>` 或 `}` ）。提示词要求查明它是怎么处理这种闪烁或报错的。
    *   **依赖缺失**（Import 报错）：LLM 很喜欢用各种冷门库。查明它是预置了固定依赖，还是有类似 ESM.sh 的动态拉取机制。
    *   **安全隔离**：如果 iframe 配置不当，生成的代码可能会读取到你主站的 Cookie。
3. **摸清底层 Prompt 机制**：Artifacts 从来不仅是前端的活儿，它必须配合 System Prompt。要求找出特定的 Tag（比如 `<boltArtifact>`）能让你明白后端是如何规训大模型的。
4. **面向未来的重构设计**：通过第 5 点，它不仅会指出开源库的不足，还会基于当前业界最先进的方案（如 Sandpack 或 WebContainers）给你指引方向。

运行这个提示词，你将得到一份完全基于源码的“解剖报告”，这对于你后续设计自己的 Artifact 系统将是极其宝贵的避坑指南。