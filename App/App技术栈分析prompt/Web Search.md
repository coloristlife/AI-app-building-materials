


```markdown
You are an expert AI software architect and code reviewer. I am studying the "Web Search" feature in the codebase because my ultimate goal is to **build a similar, but improved, feature in my own project**. 

I need you to thoroughly explore the codebase (both frontend and backend), extract the technical details, and critically evaluate its architectural strengths and weaknesses so I can "play to its strengths and avoid its weaknesses" when I build my own.

**Step 1: Search and Deep Code Exploration**
Use your tools to search and read the codebase for the following:
- **Integration Layer:** Search providers (SearXNG, Google, Tavily, DuckDuckGo, etc.) and how they are abstracted.
- **Scraping & Ingestion:** How HTML is fetched and parsed. Specifically, look for error handling, timeout settings, anti-bot bypass attempts, and how it handles JS-heavy sites.
- **Data Processing:** How large webpage content is chunked, vectorized (if RAG is used for search results), and filtered for relevance to fit into the LLM's context window.
- **Prompt Engineering:** The exact system prompts or templates used to inject search results into the LLM's context.
- **UI/UX:** How citations, loading states, and search toggles are implemented in the frontend (`src/lib/components/`).

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly analyzing the implementation, provide a detailed technical breakdown and critical review in Chinese, structured as follows:

1. **核心技术工作流 (Core Technical Workflow)**:
   - 描述一次完整 Web Search 请求的生命周期（前端触发 -> 后端路由 -> 搜索 API 调度 -> 网页抓取 -> 上下文组装 -> LLM 生成）。

2. **技术栈与实现细节 (Implementation Details)**:
   - 支持的搜索引擎及抽象模式（是否使用了策略模式或工厂模式？）。
   - 网页抓取方案（用了什么库？同步还是异步？）。
   - Context Window 管理方案（如何防止抓取的内容撑爆 Token 限制？是否有相关度排序或截断逻辑？）。
   - **请提取出最核心的 Prompt 注入模板源码。**

3. **架构优点与最佳实践 (Strengths & Best Practices)**:
   - 在这个 codebase 中，关于 Web Search 模块有哪些设计得非常优雅、值得我直接借鉴的地方？（例如：模块化、配置驱动、UI 引用展示等）。

4. **脆弱点与不足之处 (Weaknesses & Limitations)**:
   - **Be highly critical here based on the code.** 
   - 找出代码中的脆弱点。例如：
     - 抓取失败、超时或遇到反爬虫时的 fallback 机制是否完善？
     - 并发处理是否高效？（多个搜索结果是串行抓取还是并行抓取？）
     - 提取的网页正文是否包含大量无用信息（导航栏/广告）？清理逻辑是否足够 robust？
     - 是否缺乏对多轮对话中“何时触发搜索”的智能路由（Intent Detection）？

5. **给我的重构建议 (Actionable Advice for Rebuilding)**:
   - 如果我要从头构建一个类似功能，为了克服上述缺点，你应该给我什么架构层面的建议？（例如引入什么样的库、采用什么样的异步架构或 RAG 策略）。

6. **核心源码地图 (Key Files Map)**:
   - 列出 5-8 个最关键的源文件路径，简述其作用，方便我后续精读。

Please take your time to thoroughly read the actual code. Do not hallucinate standard AI practices; base your critical analysis STRICTLY on the actual implementation found in this repository.
```

***

### 相比上一个版本，这个提示词做了哪些关键升级？

1. **设定目标 (Goal-Oriented)**：明确告诉了 Claude Code 你的目的是“自己重构 (build a similar, but improved, feature)”，这会让它的分析视角从“解释代码”切换到“评审代码”。
2. **强制寻找脆弱点 (Weaknesses)**：我列举了爬虫开发和 RAG 中最常见的几个痛点：**并发效率（并行 vs 串行）、超时回退机制、Token截断、网页脏数据清洗**。Claude Code 带着这些具体问题去看代码，更容易发现  现存的缺陷。
3. **架构建议模块 (Actionable Advice)**：要求它基于发现的缺点，为你提供现代化的替代方案。比如，如果它发现 Open WebUI 用的是简单的同步请求抓取网页，它可能会建议你在重构时使用 `asyncio` 配合 `Playwright` 或 `Jina Reader API` 来提高稳定性和速度。
4. **设计模式关注 (Design Patterns)**：在第2点中提示它去寻找“抽象模式”。因为你要重构，了解如何将不同的搜索引擎（Google, Bing, 内部自建）抽象成统一的接口（Interface）是对你帮助最大的。

运行这个提示词后，你会得到一份不仅包含原理，还包含“避坑指南”的深度技术报告。