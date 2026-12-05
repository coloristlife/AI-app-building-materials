这是一个非常硬核且极具挑战性的探索方向！

在大模型开发中，**“支持 Markdown 和 LaTeX”听起来很简单，但在实际工程中尤其是结合“流式输出（Streaming）”时，简直是前端架构的灾难区**。

*   **痛点 1**：LaTeX 中的 `_`（下划线）和 `*`（星号）极容易跟 Markdown 的斜体/粗体语法打架。
*   **痛点 2**：大模型是“逐字吐出”的。当一个复杂的 LaTeX 公式（比如 `$$ \frac{a}{b} $$`）还没输出完整时，前端该如何不让页面闪烁或崩溃？
*   **痛点 3**：如何防止大模型输出恶意 JS 代码（XSS 攻击）？

为了让你在未来重构时能**完美避开这些大坑**，我为你量身定制了下面这个给 Claude Code 的高级提示词。它将引导 Claude 像一位资深前端架构师一样去“找茬”和总结。

***

### 复制以下提示词给 Claude Code

```markdown
You are an expert Frontend Architect and Code Reviewer. I am studying the "Full Markdown and LaTeX Support" feature in the Open WebUI codebase. My ultimate goal is to **build a similar, but improved and more robust, feature in my own LLM UI project**. 

I need you to thoroughly explore the frontend codebase (SvelteKit), extract the technical details, and critically evaluate its architectural strengths and weaknesses so I can "play to its strengths and avoid its weaknesses" when I build my own.

**Step 1: Search and Deep Code Exploration**
Use your tools to search the frontend codebase (especially `src/lib/components/` and utility files) for the following:
- **Markdown Parsing:** Which library is used? (e.g., `marked`, `markdown-it`, `remark/rehype`).
- **LaTeX/Math Rendering:** Which library is used? (e.g., `KaTeX`, `MathJax`). How is math extracted from the raw text before/during Markdown parsing to prevent syntax conflicts (like `_` causing italics)?
- **Streaming State Handling:** How does the UI render incomplete Markdown or incomplete LaTeX blocks while the LLM is actively streaming tokens? Are there custom regex patches or incremental parsers?
- **Sanitization (Security):** How is XSS prevented? Look for `DOMPurify` or similar sanitization logic. Is it applied before or after Markdown parsing?
- **Code Highlighting:** Look for `highlight.js`, `Prism`, or `Shiki` integration within the code blocks.

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly analyzing the implementation, provide a detailed technical breakdown and critical review in Chinese, structured as follows:

1. **核心渲染流水线 (Core Rendering Pipeline)**:
   - 详细描述从大模型返回的 Raw Text，经过哪些步骤（预处理 -> 解析 -> 消毒 -> 渲染），最终变成带有公式和代码高亮的 HTML 元素的？
   - 列出使用的所有核心第三方库（标明版本号或作用）。

2. **解决冲突与流式渲染的技术细节 (Conflict & Streaming Handling)**:
   - Markdown 语法与 LaTeX 语法冲突（例如下划线、星号转义）是如何解决的？是否有特殊的预处理函数？
   - 当大模型正在流式输出，LaTeX 公式标签（如 `$$`）或 Markdown 代码块标签（如 ```）还不完整时，代码是如何防止渲染错误或页面跳动的？

3. **架构优点与最佳实践 (Strengths & Best Practices)**:
   - 在这个 codebase 中，关于 Markdown/LaTeX 渲染有哪些设计得非常优雅、值得我直接借鉴的地方？（例如：性能优化、防抖机制、组件封装等）。

4. **脆弱点与不足之处 (Weaknesses & Limitations)**:
   - **Be highly critical here based on the actual code.**
   - 找出代码中的脆弱点。例如：
     - 是否使用了大量脆弱的正则表达式（Regex hacks）来修补语法冲突？
     - 当遇到超长文本（数万 Token）时，现有的渲染逻辑是否存在性能瓶颈（比如导致浏览器掉帧/卡顿）？
     - Sanitization（消毒）过程是否破坏了某些合法的数学公式渲染？

5. **给我的重构建议 (Actionable Advice for Rebuilding)**:
   - 如果我要从头构建一个能完美处理“流式输出 + Markdown + LaTeX + 代码高亮”的组件，为了克服上述缺点，你应该给我什么架构层面的建议？
   - 推荐业界目前最优秀的现代化技术栈（例如：基于 AST 抽象语法树的 `remark/rehype` 生态体系 vs 传统的 `marked.js`）。

6. **核心源码地图 (Key Files Map)**:
   - 列出 4-6 个最关键的源文件路径，简述其作用，方便我后续精读。

Please take your time to thoroughly read the actual code. Do not hallucinate standard frontend practices; base your critical analysis STRICTLY on the actual implementation found in this repository.
```

***

### 为什么这个提示词能挖出“干货”？

1. **直指 LLM UI 开发的核心痛点**：提示词中明确要求 Claude 去寻找**“Streaming State Handling（流式状态处理）”**和**“Syntax conflicts（语法冲突）”**。大部分初学者做 LLM UI 时，静态文字渲染都没问题，一开启流式输出，遇到公式或代码块页面就会疯狂闪烁崩溃。重点查这部分代码能让你学到真正的工程经验。
2. **安全视角（Security）**：大模型经常会生成包含 HTML 标签的回答，如果不做严格的 Sanitization（消毒），直接导致 XSS 攻击。要求 Claude 去找 `DOMPurify` 相关的代码，能让你了解企业级项目的安全防线是怎么做的。
3. **AST（抽象语法树）vs 正则的灵魂拷问**：在第 5 点中，我特别提示 Claude 去评估是否应该用 `remark/rehype`。过去很多旧项目用正则表达式处理 Markdown 和 LaTeX，非常容易出 Bug（这就是脆弱点）。让 Claude 评估现有的方案，能为你指明现代化的技术选型方向。
4. **SvelteKit 框架定位**：Open WebUI 是用 SvelteKit 写的。提示词直接点出这个框架特征，能大幅加快 Claude Code 定位相关组件文件的速度。

运行这个指令后，你会得到一份价值极高的前端架构审查报告，这对你自己封装 `ChatBubble` / `MessageMarkdown` 等核心 UI 组件会有决定性的帮助！