# Prompt1

为了解决“**既要深度剖析，又不能闭门造车、先入为主**”的矛盾，我们需要对 Prompt 做**去假设化（De-biasing）**处理：保留分析骨架，但允许并鼓励 AI “实事求是”地汇报代码里真实存在的东西，哪怕它不符合常规的记忆设计范式。

---

### 🛡️ 进化版：兼顾“开放性”与“深度审计”的终极 Prompt

你可以使用下面这个版本。它去掉了所有预设的技术栈偏见（不再假设一定有向量库、图库、复杂的生命周期管理），而是采用**“观察-总结-映射”**的方式引导 AI：

```markdown
# Role & Task
You are an expert AI Systems Architect and Code Auditor. 
Your task is to thoroughly analyze the provided open-source project's source code and objectively explain how its **Memory feature** (or any feature responsible for retaining state across turns) is actually implemented.

---
### ⚠️ STRICT RULES (To Prevent Hallucination & Bias):
1. **Do not modify the code.** Base all findings strictly and exclusively on the source code.
2. **Do not assume standard patterns.** If the project uses unconventional, unique, or ultra-simple methods (e.g., raw text concatenation, state machines, file dumps instead of vector DBs), report *exactly* what is there. Do not force standard RAG/Memory terminology onto it.
3. For **every** important finding, you MUST provide:
   - The relevant **File Path**
   - The specific **Class / Function / Method name**
   - A **short technical explanation** of how it works.
4. For each section, clearly state its status: `[Implemented]`, `[Partially Implemented]`, `[Not Implemented]`, or `[Custom/Alternative Approach Found]`.
---

## 1. Memory Input, Trigger & Extraction
Trace how information from interactions enters the memory pipeline:
- What data is captured as "memory" or state?
- How does the system decide what to keep or discard? (Is it automatic, rule-based, LLM-driven, user-explicit, or something else?)
- Where in the code is this triggered?
- How is raw input transformed (if at all) before being saved? (Show schema/format if any).
*Provide file paths and functions.*

## 2. Storage & Indexing Mechanism
Analyze how and where data is persisted:
- Where is the memory physically stored? (e.g., local files, SQL, Vector DB, Graph DB, in-memory, or custom structures?)
- What data models, schemas, or data structures are used?
- How (or if) it is indexed for future use.

## 3. Retrieval & Context Integration
Analyze how stored memory is brought back into the execution loop:
- How does the system query or fetch past memories when a new input arrives?
- What mechanisms are used to match or select relevant information? (e.g., semantic search, keyword matching, chronological recency, full-context load, or custom logic?)
- How is the retrieved memory injected into the LLM prompt or execution context? 
- How are token limits or context window constraints handled?

## 4. Memory Lifecycle & Maintenance
Examine how existing memories are managed over time:
- How are memories updated, modified, merged, or deleted?
- How does the project handle conflicts, duplicates, or outdated information? (If it doesn't handle them, explicitly state that).

## 5. Architecture & Extensibility
Examine the design pattern of the memory module:
- Is the memory implementation tightly coupled to the application, or is it modular (e.g., using interfaces, adapters, or independent components)?
- Can the memory backend be easily swapped or extended based on the code structure?

---

## 6. Final Architecture Summary

### A. Core Architecture Flow
Describe or draw the actual data flow of memory as implemented in this specific codebase (Input → ... → LLM → ...).

### B. Key Components Table
| Component Role | File Path | Class/Function | Actual Implementation Details | Status |

### C. Memory Data Model / Schema
Show the actual data structures (classes, dicts, Pydantic models, tables) found in the code.

### D. Unique Patterns & Innovative Features
List any unique, clever, or unconventional patterns found in this project's memory handling that differ from standard frameworks.

### E. Limitations, Trade-offs & Critical Analysis
- What are the technical limitations or edge cases of the current implementation?
- What conclusions can be drawn about its scalability, performance, and design trade-offs?
```

---

### 🔍 为什么这个版本更好？
1. **包容非主流实现**：如果这个项目只用了最简陋的 `history.append()` 和一个本地 `.json` 文件，旧 Prompt 可能会让 AI 强行去找“向量检索”，而这个新 Prompt 会让 AI 坦诚地汇报：“*该项目未使用向量数据库，而是通过 `File Path: ...` 的 `append` 方法直接将全量历史写入 JSON*”。
2. **捕捉独特亮点（Section 6.D）**：专门留了一个口子让 AI 汇报“非标准、有创新性”的设计，防止 AI 因为跳出主流框架而漏掉项目的核心精髓。
3. **严格的实证要求**：依然保留了文件路径和函数名的强约束，确保输出有根有据。

----
# Prompt 2

为了帮你深度剖析目标开源项目的 Memory（记忆）实现方式，并将其与目前主流的 Agentic AI Memory 框架（如 **MemGPT / Letta**、**CognMemory / Cogni 相关的知识库或记忆项目**、**Zep**、**LangChain/LlamaIndex Memory** 等）进行对齐、对比与优评，我为你设计了一个结构严谨、具备深度引导能力的 **Prompt**。

你可以直接将这个 Prompt 发给具备代码分析能力的高级 AI（如 Claude 3.5 Sonnet、GPT-4o 等），或者配合类似 Cursor、Aider 等工具使用。

---

# 🚀 用于代码库分析的 Prompt 模板

```markdown
# Role & Context
你是一个精通 Agentic AI 架构、大语言模型（LLM）应用开发以及高效向量/图数据库设计的顶级系统架构师。
现在，我需要你帮我深度剖析当前开源项目（代码库）中的 **Memory（记忆）处理机制**。

为了对齐行业先进标准，请你在分析时参考当前主流的 Agentic AI Memory 框架（例如：MemGPT 的分层记忆与自主操作系统隐喻、Zep 的图记忆与会话摘要、以及现代长期记忆系统中的 Episodic/Semantic Memory 划分方式）。

请你通读当前代码库，并严格按照以下四个板块输出一份详尽的技术分析报告。

---

## 一、 现状映射：该项目的 Memory 架构是如何实现的？
请深入源码，回答以下技术细节：
1. **记忆分层（Memory Tiering）**：
   - 项目是否区分了 Short-term Memory（短期/对话上下文）与 Long-term Memory（长期/持久化记忆）？
   - 是否存在类似于 Working Memory（工作记忆）、Episodic Memory（情景记忆）、Semantic Memory（语义记忆）或 Procedural Memory（程序性记忆）的划分？
2. **存储与检索机制（Storage & Retrieval）**：
   - 底层使用了哪些存储介质（如：向量数据库如 Milvus/Qdrant、关系型数据库 PostgreSQL、图数据库 Neo4j、还是简单的 JSON/Markdown 文件）？
   - 检索方式是什么？（纯 Semantic Search 向量检索？BM25 关键字检索？Hybrid Search 混合检索？还是引入了 GraphRAG 的图谱检索？）
3. **记忆的写入与更新策略（Write & Update Lifecycle）**：
   - 记忆是如何被触发写入的？（是每轮对话自动摘要、定期异步整理、还是由 Agent 通过 Tool Call 自主决定何时写入？）
   - 是否有记忆压缩、遗忘机制（Forgetting Curve）、去重、冲突解决或信息蒸馏（Consolidation）的逻辑？
4. **API 与上层抽象**：
   - 它向 Agent 或开发者暴露了怎样的接口（如 `add_memory`、`search_memory`、`update_memory`）？它是如何被集成进 Agent 的执行循环（Agent Loop）中的？

---

## 二、 亮点剖析：它有哪些做得比较好的地方？
请结合 Agentic AI 的工程实践，评价该项目在 Memory 设计上的高明之处：
1. **架构优雅性**：代码设计是否模块化？是否做到了 Memory 模块与 LLM 厂商、特定向量库的解耦（如使用了良好的抽象接口/Repository模式）？
2. **性能与成本优化**：它在控制 Token 消耗、降低检索延迟、减少上下文污染（Context Window Pollution）方面做了哪些优化？
3. **Agent 自主性**：它是否赋予了 Agent “主动管理自己记忆”的能力（即 Reflection / Memory Editing），而不是被动地依赖硬编码的 RAG？
4. **工程落地性**：是否有良好的并发控制、异常处理、持久化安全或易用性设计？

---

## 三、 缺陷与不足：它有哪些痛点和局限性？
基于先进的 Agentic Memory 理论（如解决灾难性遗忘、上下文碎片化、检索幻觉等），指出该项目的短板：
1. **架构瓶颈**：例如，是否随着对话轮次增加会出现明显的性能下降或 Token 溢出？
2. **检索准确率**：其检索策略是否存在盲区？（例如：是否容易检索到无关的历史记忆导致 Agent 迷失？）
3. **状态一致性与更新缺陷**：当用户的偏好发生改变（例如从“喜欢吃甜食”变成“开始控糖”），旧记忆是否会被错误覆盖或导致矛盾？
4. **扩展性限制**：如果换用分布式场景或处理大规模多 Agent 共享记忆，当前的架构会遇到什么瓶颈？

---

## 四、 进阶演进：如何借鉴主流框架进行改进？
针对上述发现的局限性，请给出具体的、可落地的重构或优化建议：
1. **架构升级建议**：可以引入哪些现代 Memory 概念（如引入分层缓存、添加知识图谱辅助关联、或者引入像 MemGPT 那样的 Memory Control Prompt 让 Agent 自主管理主存）？
2. **代码级改进方案**：给出具体的重构思路或伪代码（例如：如何优化当前的检索算法、如何设计更好的异步记忆压缩 Pipeline）。
3. **选型建议**：如果需要进一步增强，推荐引入哪些开源组件或三方库（如 LangChain Memory、Letta、Zep 等）来补齐短板。

---
请开始审查代码库，并给出结构清晰、有理有据的技术分析报告。
```

---

### 💡 为什么这个 Prompt 能够奏效？

1. **对齐行业标杆**：通过点名 MemGPT、Zep 等项目，AI 在分析时会自动将该开源项目的实现与行业“最佳实践”进行横向对比，而不是泛泛而谈。
2. **结构化引导**：将问题拆解为 **“是什么 (What)” -> “好在哪 (Pros)” -> “差在哪 (Cons)” -> “怎么改 (How)”** 四个逻辑清晰的步骤，逼迫 AI 进行深度代码走查（Code Walkthrough），防止它只给空洞的概括。
3. **聚焦核心痛点**：直击 Agent 记忆领域最核心的挑战（如 Token 成本、记忆冲突、生命周期管理、自主编辑能力），能帮你精准挖出代码库的底层设计缺陷。