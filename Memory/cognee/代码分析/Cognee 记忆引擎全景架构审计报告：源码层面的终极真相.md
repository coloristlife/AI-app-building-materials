[[Cognee Memory Implementation(raw)]]

# Cognee 记忆引擎全景架构审计报告：源码层面的终极真相

---

## 1. 记忆输入、触发机制与提取 (Memory Input, Trigger & Extraction)
**—— 没有大模型“自作主张”，只有程序员的“绝对专制”**

### 👑 通俗比喻：仓库收货只认“标签”，绝不当“质检员”
市面上很多 AI 框架，就像一个**管闲事的质检员**——你随便扔给它一句话，它都要让大模型先琢磨半天：“这句话有价值吗？值得存进大脑吗？要怎么精简？”
而 Cognee 像一个**极其冷酷、严格按单收货的自动化码头**。它内部**没有任何一个步骤会让大模型去判断‘这东西值不值得记住’**。你喂给它什么，它就全盘照收、死记硬背。存什么、留什么，在 API 调用的那一秒钟由**调用方（你）百分之百决定**。

### 🛠️ 专业解析：两条并行的硬核捕获路径

1.  **路径一：强类型的会话条目（Path 1 - `_dispatch_session_entry`）**
    *   **代码坐标：** `[cognee/api/v1/remember/remember.py:647 & 243]`
    *   **实现细节：** 传入的 `MemoryEntry` 并非什么复杂的类继承体系，而是一个在 `[cognee/memory/entries.py]` 中定义的**联合类型（Discriminated Union）**，包含 `QAEntry`、`TraceEntry`、`FeedbackEntry` 和 `SkillRunEntry`。
    *   Cognee 拿到手直接按类型分发，不作任何语义分类。唯一的例外是 `SkillRunEntry`，它根据自身注释，生来就是直接挂载到图谱上的（Graph-backed），不走缓存。
2.  **路径二：原生数据直接摄入（Path 2 - Raw Data Ingestion）**
    *   **代码坐标：** `[remember.py:1391]`
    *   **实现细节：** 当调用 `remember(data)` 且没有传 `session_id` 时，数据直接掉进 `_remember_inner()` $\rightarrow$ `add()` $\rightarrow$ `cognify()` $\rightarrow$ `improve()` 的永久记忆流水线。不评估重要性，来者不拒，直接切块（Chunking）并通过 `extract_graph_from_data` 丢给 LLM 抽实体和关系。
3.  **极速会话路径与“桥接” (`session_id`)**
    *   **代码坐标：** `[remember.py:148 & 1358-1379]`
    *   **实现细节：** 传了 `session_id` 的走快车道，写入 `SessionManager.add_qa()` 并**秒级返回**（`status="session_stored"`）。如果 `self_improvement=True`（默认值），它会悄悄在后台扔出一个“发射后不管（Fire-and-forget）”的 `asyncio.Task` 去跑 `improve()`，把短期对话搬进长期图谱。**注意：这只是调度时间上的自动化，绝对不是内容选择上的自动化（该会话的所有内容一个不落全会进图谱）。**
4.  **存储侧 Schema 的蜕变**
    *   调用方传进来的 `QAEntry` 和底层存进数据库的 `SessionQAEntry` `[cognee/infrastructure/databases/cache/models.py]` 格式并不一样。底层会自动补全 `time`、`qa_id`、`used_graph_element_ids`（记录这个回答借用了图谱的哪些节点/边，供后续反馈权重传播使用），以及一个极其关键的 `memify_metadata` 布尔标志（防止 `improve()` 重复应用反馈权重）。

---

## 2. 存储与索引机制 (Storage & Indexing Mechanism)
**—— “平行宇宙”：会话缓存 vs 图谱向量库**

### 👑 通俗比喻：备忘便签纸 vs 错综复杂的“人际关系网”
Cognee 很清醒地把存储分成了两套**完全不相干的平行系统**：
*   **会话缓存**就像你贴在显示器边上的**临时便签纸**（用完可以撕，格式简单，查起来快）。
*   **永久图谱+向量库**就像是一张**涵盖了成千上万个档案袋的大型企业组织架构图**（带双向时间戳、带重要度权重）。
千万不要把这两者混为一谈，它们底层连数据库类型都不是一码事。

### 🛠️ 专业解析：双轨制架构的硬核技术细节

1.  **（a）会话缓存（Session Cache）：可插拔的键值/行存储**
    *   **代码坐标：** `[cognee/infrastructure/databases/cache/get_cache_engine.py:63]`
    *   **实现细节：**
        *   **SQL 后端（Sqlite/Postgres）：** 建有 `cache_qa_entries`、`cache_trace_entries` 等表 `[cognee/infrastructure/databases/cache/sql/tables.py]`。存的是标准的 JSON 文本块，**根本不是文档型或向量型数据库 Schema**。
        *   **FS 后端：** 基于 `diskcache`，每个会话存一个巨大的 JSON 列表（每次都是整进整出，不支持行级修改）。
        *   **Redis 后端：** 结构与 FS 类似，自带 TTL（默认 7 天过期）。
        *   **Tapes 后端：** 文件系统适配器的瘦子类。它不仅存在本地，还会通过 HTTP POST 把每一轮对话强行发给一个外部的 `tapes_ingest_url` 服务。文档明说：这是个**只追加（Append-only）**的通道，不镜像后续的修改或删除。
2.  **（b）永久图谱与向量存储（Permanent Graph + Vector）**
    *   **代码坐标：** `[cognee/infrastructure/engine/models/DataPoint.py]`
    *   **实现细节：** 所有图谱节点都继承自 `DataPoint`。它们自带**双颞代（Bi-temporal）字段**：`created_at`、`updated_at`、`version`、`valid_to`（生物钟般的生命周期闭环标记），以及 `feedback_weight=0.5` 和 `importance_weight`。
    *   **具象节点类型：** `DocumentChunk`、`Entity`（通过 `identity_fields=["name"]` 生成确定性的全局唯一 ID，如 `Entity:Alice`，天然防止同名实体分裂）、`TextSummary`、`GlobalContextSummary`、`Triplet`、`UserPreference`（作为 `InternalDataPoint`，**永远不参与向量化嵌入，也永远不直接暴露给检索层**，充当隐式的类型级别隐私边界），以及代码图谱家族（`CodeRepository`、`CodeSymbol` 等）。
3.  **索引策略（Indexing Opt-in）**
    *   系统绝不搞“无脑全局 Embedding”。只有在每个 `DataPoint` 子类的 `metadata.index_fields` 显式声明的字段，才会被拿去转成向量（比如 `Entity` 索引 `name`，`DocumentChunk` 索引 `text`，`UserPreference` 什么都不索引）。

---

## 3. 检索与上下文整合 (Retrieval & Context Integration)
**—— 混合双打，但藏着一个“死胡同参数”**

### 👑 通俗比喻：五个不同科室的医生，各查各的，但没人管你口袋里带了多少钱（Token）
当你喊 `recall()` 时，它像个调度台，同时派 5 组人去不同地方找答案：
*   查缓存和轨迹的人，拿着放大镜在文本里**数关键词重叠度**（不花大模型钱）。
*   查图谱的人，用**正则匹配**挑出查询意图，然后去图谱里抓取“三元组”或“实体邻域”。
*   最后，把这些杂七杂八的东西塞进 Prompt 模板里。**最搞笑的是：** 系统设计了一张“查验钱包（Token 预算限制）”的桌子，但这条桌子根本没腿——参数传进去了，却没有任何代码去读它！

### 🛠️ 专业解析：检索链路与重大发现

1.  **多源异步跑马圈地（Runners）：**
    *   `_run_session` / `_run_trace` `[recall.py]`：纯正则分词、**关键词重叠度打分**。零 LLM 调用。
    *   `_run_graph`：通过 `route_query()` `[cognee/api/v1/recall/query_router.py:171]` 用**确定性正则加权规则**把问题路由到 16 种 `SearchType` 之一（不用 LLM 做分类），然后调用 `authorized_search()`。
2.  **会话历史选择（Hybrid Union）：**
    *   `select_session_history()` `[cognee/infrastructure/session/session_turn.py:93-140]` 采用混合策略：把“最近 N 轮对话”（默认 10 轮）和“向量语义相似度 Top-3”通过 `merge_hybrid_qa_entries` 去重并按时间戳重新排序。失败时优雅降级为纯时间倒序。
3.  **图谱上下文获取：**
    *   `GraphCompletionRetriever`（暴力三元组搜索，默认 `top_k=5`，`wide_search=100`）和 `HybridRetriever`（文本块 + 实体邻居，限制每个实体最多延伸 10 条边）联合工作。
4.  **Prompt 组装：**
    *   `build_completion_prompts()` `[cognee/modules/retrieval/utils/completion.py]` 使用 Jinja2 模板。注意它的**双通道注入隔离**：检索出来的硬核事实（Context）塞进 User Turn，而会话历史与系统引导（System Prompt）塞进 System Turn。两股水流绝不混杂。
5.  **⚠️ 重大代码审计发现：死代码 plumbing（Dead Plumbing / Token 预算失效）**
    *   代码库中确实存在一个代币/字符分词计算子系统 (`cognee/infrastructure/llm/tokenizer/`)，但经全局 grep 确认：**它在检索和生成路径中从未被调用过！**
    *   所有 4 个检索器的 `get_completion_from_context` 方法以及 `generate_session_answer` 的签名里，都长年累月地挂着一个 `max_context_chars` 参数。但 Cognee 的代码库中**没有任何地方给它赋过值，接收函数也从不读取它**。
    *   **结论：** 这是一个流产的截断钩子。Cognee **没有任何原生 Token 超限保护机制**。如果检索出来的上下文由于图谱太大而撑爆了 LLM 的上下文窗口，Cognee 的代码库会两手一摊，全靠底层的 `litellm` 或各大模型厂商自己去抛错或截断。

---

## 4. 记忆生命周期与维护 (Memory Lifecycle & Maintenance)
**—— 增量更新很惊艳，矛盾检测只加不减**

### 👑 通俗比喻：会自我修补的文档，但“意见不合时”它只会贴标签，绝不拉架
*   当你修改文档时，Cognee 有一套极其高明的“内容哈希”算法，能做到只改动变了的那几行，绝不破坏下游的引用关系。
*   但当它发现两条记忆互相矛盾时（比如 A 说张三单身，B 说张三已婚），它**绝对不会**去裁决谁对谁错，也**不会**删掉旧的。它只会慢条斯理地在中间连一条红线，写上“这俩货矛盾”，然后把烂摊子留给人类或大模型自己去猜。

### 🛠️ 专业解析：生命周期四大支柱

1.  **增量更新（Incremental Update）：**
    *   **代码坐标：** `[cognee/api/v1/update/incremental.py]`
    *   **实现亮点：** 使用了极其优雅的**内容派生确定性哈希**（Content-derived Chunk ID）：`chunk_id = uuid5(NAMESPACE_OID, f"{document_id}:{sha256(text)}:{occurrence}")` `[cognee/modules/chunking/chunk_id.py]`。这使得增量重新分块时，未变动区块的 ID 保持绝对稳定，不会导致下游图谱关系断裂。
    *   同时，代码显式枚举了 6 种会触发“降级为全量删除重来（Full Delete+Re-add）”的熔断原因（如不支持的后端、分块器变更等）。
2.  **数据遗忘（Forget）：**
    *   **代码坐标：** `[cognee/api/v1/forget/forget.py:22]`
    *   提供了 6 种精细删除分支。其中 `memory_only` 模式非常实用：它会砸掉图谱和向量索引，但**原封不动地保留原始文件**，并仅仅重置 `cognify_pipeline` 状态键，允许日后随时重新解析。
3.  **矛盾检测（Contradiction Detection，增量且不破坏性）：**
    *   **代码坐标：** `[cognee/tasks/graph/detect_contradictions.py]`
    *   **实现细节：** 默认需要 `CONTRADICTION_DETECTION=true` 触发。它只检查本次操作涉及实体的“1-跳邻域（1-hop neighborhood）”，最多对比 500 个事实。如果大模型判定冲突（置信度 $\ge 0.5$），它**绝对不重写、不删除**，而是**硬加一条带有双方陈述和原因的 `contradicts` 边**。
    *   整个函数包裹在吞掉所有异常的 `try/except` 里，确保这项炫酷的功能哪怕崩了也绝不影响正常的业务写入（Fail-open）。
4.  **去重与过期的真实边界：**
    *   **没有通用的全局图谱去重！** 除了 `Entity` 靠名字天然去重外，两个不同名字但指代同一事物的实体会无条件分裂成两个孤岛。
    *   图谱事实没有 TTL/衰减机制（只有会话缓存有 TTL）。过时的信息在图谱里会永远存活，除非被 `forget` 或被 `UserPreference`（单节点覆盖模式）覆盖。

---

## 5. 架构与可扩展性 (Architecture & Extensibility)
**—— 接口隔离极其优雅，真正做到“即插即用”**

### 👑 通俗比喻：标准的“USB 接口插槽”
Cognee 的底层数据库设计得像个标准的主机箱。图谱接口（`GraphDBInterface`）和向量接口（`VectorDBInterface`）就像是标准 USB 接口。不管你是 Neo4j、Kùzu 还是 LanceDB，只要你按标准写个驱动，用一行字典注册代码（`use_vector_adapter`）就能无缝插进去，上层业务代码根本不用大改。

### 🛠️ 专业解析：解耦的模块化设计

1.  **正式接口定义（Interfaces）：**
    *   `GraphDBInterface(ABC)` 和 `VectorDBInterface(Protocol)` 规定了庞大而规范的抽象方法（CRUD、权重读写、邻域查询等）。注册新后端只需一行字典插入：`supported_databases[name] = adapter`。
2.  **多租户隔离（Multi-tenancy）作为独立插件：**
    *   `DatasetDatabaseHandlerInterface` 是独立于存储驱动之外的另一层。这意味着：**一个存储后端可以只实现基础存储接口，而暂时不实现按数据集隔离的多租户特性**，完美印证了 CLAUDE.md 中声明的矩阵兼容性。
3.  **缓存层与图谱层的物理隔离：**
    *   `SessionManager` 从不直接调用 `GraphDBInterface`/`VectorDBInterface`。会话缓存（Cache）与永久图谱（Graph/Vector）是完全物理隔离的两个子系统，它们之间唯一的桥梁就是由 `improve()` 负责的定时/异步解耦迁移。

---

## 6. 终极架构总结与技术审计裁决 (Final Architecture Summary)

### 📊 关键组件落实状态表 (Key Components Table)

| 组件角色 | 文件路径 | 类/函数 | 实际实现细节 | 审计状态 |
| :--- | :--- | :--- | :--- | :--- |
| **记忆总入口** | `cognee/api/v1/remember/remember.py` | `remember()` | 按类型分发；会话分支为完全解耦的后台任务 | 已实现 |
| **会话存储** | `cognee/infrastructure/session/session_manager.py` | `SessionManager.add_qa` | 写入结构化数据，委派给可插拔缓存适配器 | 已实现 |
| **查询路由** | `cognee/api/v1/recall/query_router.py` | `route_query()` | 确定性正则打分，零 LLM 参与 | 自定义/替代方案 |
| **Token 预算控制** | — | `max_context_chars` (死参数) | 签名里到处都是，但从不赋值、从不下发、从不读取 | **未实现 (死代码)** |
| **矛盾检测** | `cognee/tasks/graph/detect_contradictions.py` | `detect_contradictions()` | 1-hop 邻域，1 次 LLM 判定，**只加边不删数据** | 已实现 (仅增量) |
| **增量更新** | `cognee/api/v1/update/incremental.py` | `incremental_update()` | 内容哈希维持区块 ID 稳定，具备 6 种熔断回退 | 已实现 |
| **多租户隔离** | 基础设施层 | `DatasetDatabaseHandlerInterface` | 作为独立层挂载，与底层存储驱动解耦 | 已实现 |

---

### ⚠️ 核心痛点与架构权衡总评 (Critical Analysis)

1.  **没有真实的 Token 预算护栏（无原生截断）：**
    由于 `max_context_chars` 是死代码，当你的知识图谱非常庞大、检索出来的实体和三元组堆积如山时，Cognee 拼出来的 Prompt 会无限变长，直到直接撑爆大模型厂商的上下文窗口（由 `litellm` 报出不可控的底层 API 错误）。这是生产环境中部署 Cognee 需要额外自己做中间件防护的最大风险点。
2.  **去中心化去重能力弱（数据容易污染）：**
    图谱缺乏全局实体消歧与合并机制。两个不同叫法的实体（如 “OpenAI” 与 “OpenAI Inc.”）在没有大模型强行对齐的情况下会分裂为两个孤岛。矛盾检测也只会加边，不会自动归档陈旧事实，导致图谱会随着时间推移不断膨胀并累积历史矛盾。
3.  **会话桥接的“数据丢失盲区”：**
    `remember()` 的会话异步桥接是通过一个未被监控的 `asyncio.Task` 触发的。如果服务器在后台桥接过程中突然断电或重启，该会话内积累的临时对话记忆将**永远无法进入永久图谱**，且调用方和日志都不会收到强阻塞信号（因为它是刻意解耦的）。