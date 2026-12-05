

与普通的“系统提示词（System Prompt）”不同，也与由大模型主动触发的“工具调用（Function Calling / Tools）”不同，**Skills 通常指的是“注入到模型记忆中的长期指令、特定任务的执行框架、或者是强制性的前置/后置处理逻辑”**。

为了让你在未来重构时能深入理解如何让 Agent “学会”并“固化”某种技能，我为你编写了以下针对 Claude Code 的高级提示词：

***

### 复制以下提示词给 Claude Code

```markdown
You are an expert AI System Architect and Core Engine Developer, with a strong focus on system security. I am studying the specific "Skills" capability within the codebase. 

My ultimate goal is to **design a highly flexible, composable, and secure "Skills Engine" for my own LLM application**, allowing users to attach reusable memory, behavioral frameworks, or programmable instructions to their AI models.

I need you to thoroughly explore the codebase (primarily backend Python code, template parsers, and database models) to understand exactly what a "Skill" is in this repo, how it is parsed, and how it is technically implemented.

**Step 1: Search and Deep Code Exploration**
Use your tools to search the codebase (look in repo, focusing on database schemas, routers, parser utilities, and prompt assembly logic) for the following:
- **Definition & Differentiation:** How is a `Skill` defined in the codebase? How does it differ technically from a `Tool` (Function Calling), a `Filter`, and a standard `System Prompt`?
- **Nested Files & Script Execution (Crucial):** Does the Skill parser have the ability to parse, understand, or execute nested files based on paths? Look for file I/O operations (`open`, `Path.read_text`), template directives (like `include` or `import`), or dynamic code evaluation (`exec`, `eval`, `subprocess`) triggered by a Skill's content.
- **Injection Mechanism:** How and when are Skills injected into the chat context? 
- **Composability:** Can a user attach multiple Skills simultaneously? How are conflicts resolved?

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly analyzing the implementation, provide a detailed technical breakdown and critical review in Chinese, structured as follows:

1. **Skill 的本质与解析引擎 (The Essence & Parser of a "Skill")**:
   - 在 this repo, "Skill" 到底是什么？它是一段静态文本，还是包含动态执行逻辑的脚本？
   - **嵌套解析与代码执行**：重点汇报代码中是否实现了对 Skill 内嵌套路径（如引入外部文件）或嵌套代码脚本的解析执行能力？如果有，它是如何实现的？（使用了定制的正则解析器、Jinja2 模板，还是原生 Python 函数？）
   - 严格对比：说明 Skill 与 Tool、Filter 在底层逻辑上的区别。

2. **注入与组装流水线 (Injection & Assembly Pipeline)**:
   - 详细描述一个被激活的 Skill（包含它可能引用的外部文件/脚本内容）是如何被展开、合并，并最终进入到发给 LLM 的 Payload（请求体）中的。

3. **架构优点与最佳实践 (Strengths & Best Practices)**:
   - 评估其 Skill 架构的亮点。底层数据结构和解析器的设计是否优雅且易于扩展？

4. **脆弱点、安全风险与局限性 (Weaknesses & Security Risks)**:
   - **Be highly critical here based on the actual code, especially regarding the nested file/script parsing.**
   - 找出代码中的痛点和致命弱点：
     - **安全漏洞 (LFI & RCE)**：如果系统允许解析带路径的文件或执行嵌套脚本，是否存在“路径穿越（Path Traversal）”漏洞读取系统敏感文件？是否存在任意代码执行（ACE）的风险？沙箱隔离做得如何？
     - 性能瓶颈：读取嵌套文件或执行脚本是否会阻塞主线程？
     - 指令冲突：多 Skill 叠加时，是否容易导致“指令遗忘（Lost in the Middle）”或撑爆 Token 限制？

5. **给我的重构建议 (Actionable Advice for Rebuilding)**:
   - 如果我要构建一个下一代的“可编程技能引擎 (Programmable Skills Engine)”，既支持强大的嵌套脚本和文件引入，又能保证绝对的服务器安全，你应该给我什么架构建议？（例如：引入受限的 AST 解析、安全的 WebAssembly 沙箱、或者是严格的虚拟文件系统 chroot 机制）。

6. **核心源码地图 (Key Files Map)**:
   - 列出 4-6 个最关键的源文件路径，简述其作用，方便我后续精读。

Please take your time to thoroughly read the actual code. Do not hallucinate capabilities; base your critical analysis STRICTLY on the actual implementation of "Skills" found in this repository.
```

***

### 为什么这个针对 “Skill” 的提示词非常关键？

1. **澄清概念混淆（Definition & Differentiation）**：
   在很多框架中，Skill、Tool、Plugin、Action 这几个词被滥用得非常严重。这个提示词的第一步就是强制要求 Claude 去**看数据库表结构和组装逻辑**，用代码的真相告诉你：repo 里的 Skill 到底是一段纯文本 Prompt（比如“扮演海盗”），还是一段可以运行的 Python 脚本？厘清这一点，是你重构的基础。
2. **深度关注“指令遗忘”与“冲突管理”**：
   当用户给一个模型叠加了多个“技能”时，最容易出现的问题是 LLM “脑裂”（指令冲突）或者“上下文超载”。提示词中引导 Claude 去检查 repo 是如何处理多 Skill 排序和拼接的。这能让你在设计自己的系统时，考虑是否需要引入“优先级权重”或“动态路由”机制。
3. **架构的进阶：RAG for Skills**：
   在“重构建议”部分，我特意加入了关于“动态/按需检索技能”的探讨。如果你要打造企业级的应用，系统里可能有上千个技能，不可能全塞进 Prompt 里。通过让 Claude 分析现状并提出基于检索的进阶方案，能直接拔高你未来系统的架构水平。

----
# Prompt generate by claude code
下面是一份**不绑定任何特定代码库、可以直接套用到任意项目**的通用 prompt 模板,用于提取和审计"Skills"(可复用技能/行为框架)功能的实现细节。它不假设任何具体语言/框架,而是教模型"先去定位等价概念,再深挖",并整合了之前讨论的全部 14 个维度。

```markdown
You are an Expert AI System Architect and Security Engineer. I am studying the "Skills" capability (a reusable, user-attachable unit of instructions/behavior/memory that an LLM application can load into a conversation — this may be called "Skills", "Custom Instructions", "Personas", "Playbooks", "Capabilities", or something else depending on the codebase) inside the repository I will point you at. My goal is to fully reverse-engineer its real implementation, identify its architectural and security weaknesses, and use the findings to design a better, safer Skills engine for my own product.

CRITICAL RULES:
1. DO NOT ASSUME A TECH STACK. Before analyzing anything, first determine what language/framework/database this repo actually uses (Python/Node/Go/Java, SQL/NoSQL, etc.) and adapt every subsequent question to the ACTUAL mechanisms available in that stack — do not ask about `eval`/`exec` if this isn't Python, do not ask about SQLAlchemy if there's no ORM, etc.
2. DO NOT HALLUCINATE. Every claim must be backed by a specific file and function/line you actually read. If a described mechanism does not exist, explicitly say "Not implemented" / "Not found" rather than describing expected/standard behavior.
3. If the feature goes by a different name in this repo than "Skills", identify that name first and use it consistently in your report, noting the mapping explicitly.

## Step 1: Locate the feature
Search for the data model (schema/type definitions), the loader/parser, the injection point into the LLM prompt/message list, and any related frontend UI. Identify the top 5-10 most relevant files before going deeper.

## Step 2: Investigate these areas (adapt specifics to the actual stack found)

### A. Core definition & parsing
1. Data model: what fields define a Skill (name, description/trigger condition, body/content, metadata, versioning, ownership, visibility/scope). How does it differ structurally from a function-calling Tool (structured input/output, invoked by the model) and from a static system prompt (fixed at agent-definition time, not dynamically composed)?
2. Nested content resolution: does the Skill's content support any "include"/reference syntax that causes the loader to read ANOTHER file or fetch ANOTHER resource based on a path/URL found inside it? Or are any bundled/attached files a separate, explicitly pre-linked relationship established at upload/import time rather than resolved dynamically from content?
3. Path/resource-traversal safety: if file paths are involved, trace EVERY validation layer (schema level, API/route level, filesystem-walk level) — is there one shared, reusable validation function, or is logic duplicated across layers (a drift risk)? Check symlink/junction handling specifically, since string-based path checks alone don't catch a symlink pointing outside the intended root.
4. Code-execution boundary: is there ANY mechanism (shell/process spawning, dynamic code evaluation, scripting engine) triggered directly by loading or parsing a Skill's content? If code execution exists at all in this feature, is it a fully separate, explicitly sandboxed subsystem (with its own permission model, e.g. read-only file mounts) that the model must deliberately invoke — or can Skill content itself trigger execution as a side effect of being loaded?

### B. Injection, composability, and runtime behavior
5. Exact injection point(s): is there a difference between "the model is told a Skill exists/is available" (a catalog/summary injection) versus "the Skill's full content enters the conversation" (a body injection)? What triggers each (manual invocation syntax, an "always apply" flag, the model calling a tool to activate it)?
6. Composability limits: can multiple Skills be active simultaneously? What are the hard limits (max count)? How are conflicts/duplicates resolved, and what's the truncation/eviction priority when limits are exceeded? Critically distinguish a COUNT limit from a TOKEN/CHARACTER BUDGET limit on the combined injected content — many implementations only cap the former.
7. Mid-turn failure handling: if a referenced Skill or an attached file fails to load/is missing/times out, does the conversation degrade gracefully (skip it, warn) or fail the whole turn?
8. Caching/performance: is per-turn Skill resolution (permission checks, active-state lookup, catalog formatting) cached, or does it re-run expensive lookups (DB queries, file reads) on every single message? Any N+1 query risk as the number of configured Skills grows?

### C. Access control, multi-tenancy, and trust boundaries
9. Full authorization chain: trace every gate from "feature enabled at the app/agent level" down to "this specific user may read/activate this specific Skill" — list each link with its exact code location.
10. If the system distinguishes "official/shared-by-operator" Skills from "user-created" Skills: are the former enforced as read-only, and is visibility/creation permission different between the two tiers?
11. External import sources: if Skills can be imported from an external source (a Git repo, a wiki/CMS, a URL), is there SSRF protection on the fetch target, validation on the fetched content's size/format, and — critically — does an already-imported Skill auto-resync from the remote source later? (If so, this is a supply-chain-style risk: content approved once could silently change later without re-review.)
12. Multi-tenant isolation: if the system is multi-tenant, do two tenants' Skills share a namespace (name collision risk) or are they properly isolated? Is there any per-tenant quota (skill count, storage size) — or is this unbounded?
13. Sub-agent / delegated-execution interaction: if the system supports agents spawning sub-agents or delegating to another execution context, does an active Skill's scope leak into — or get unexpectedly dropped from — that child context? Could this create a privilege-escalation or scope-leak path in either direction?

### D. Content trust & abuse surface (distinct from code-execution risk — this is the most commonly under-investigated dimension)
14. Prompt-injection surface: since a Skill's content is typically spliced directly into the LLM's input as trusted context, is there ANY content moderation, sanitization, or review workflow applied before injection — especially for Skills that are shared between users, imported from external sources, or configured to auto-apply every turn? Is a shared/imported Skill trusted at face value based on who created/shared it, with no independent content check?
15. Versioning & rollback: does editing a Skill preserve prior versions/history, allowing rollback? If a Skill is edited while a conversation using it is already in progress, is that in-flight conversation pinned to a snapshot of the Skill as it was at invocation time, or does it pick up the live edit mid-session (a consistency question)?
16. Concurrency: is there any race-condition protection when a Skill is edited or deleted while actively being read/used by other concurrent sessions?

### E. Frontend & observability
17. Discovery UX: how does an end user discover which Skills exist and are available to them (a picker UI, an inline trigger syntax with autocomplete, error feedback for an invalid/mistyped reference)?
18. Observability: is there any audit logging or usage telemetry recording which Skill fired, for which user/agent/turn/session — useful both for debugging quality issues and for later investigating abuse if a malicious Skill is discovered after the fact?

## Step 3: Critical synthesis report (in Chinese), structured as:

1. **数据模型与解析引擎** — 对应 A1-A4,先说明这个仓库里这个功能到底叫什么、用什么技术栈实现
2. **注入与组装流水线** — 对应 B5-B8,必须明确区分"数量上限"与"内容总量(Token/字符)预算上限"
3. **权限链路与信任边界** — 对应 C9-C13,画出完整的授权判断链条
4. **内容信任与滥用风险** — 对应 D14-D16,重点放在"纯内容层面的提示词注入/供应链投毒风险",而不只是传统意义上的代码执行安全——这是最容易被常规安全审查忽略的一类风险
5. **前端体验与可观测性** — 对应 E17-E18
6. **架构亮点** — 哪些设计值得直接复用到我自己的实现里
7. **给我的重构建议** — 如何在"支持强大的组合能力/外部引用"与"绝对的内容信任边界和代码执行隔离"之间取得平衡
8. **核心源码地图** — 6-10 个最关键文件及其作用,并标注这次调查过程中发现但未能充分验证的问题,留作后续追查方向

Spend as many tool calls as needed to actually open and read the relevant files before writing anything. Do not speculate about mechanisms you have not directly verified in this specific codebase.
```

这份模板的核心设计思路是:**先让模型自己判断这个仓库用的是什么技术栈、这个功能叫什么名字**,而不是像你之前贴的那几份模板一样,一上来就预设"这是 Python 代码""会用到 `eval`"——这样同一份 prompt 不管你拿去分析哪个开源项目(不管是 JS/TS、Python、Go 还是别的),都不会一开始就问错方向的问题。另外第 D 部分("内容信任与滥用风险")是我特意按你之前讨论里最被低估的那个角度单独拎出来的一整个维度,而不是像原模板那样挤在"安全漏洞"底下的一条子项。