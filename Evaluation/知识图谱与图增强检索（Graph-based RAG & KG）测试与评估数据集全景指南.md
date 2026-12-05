
## 一、 GraphRAG 测试与评估数据集

GraphRAG 的核心优势在于解决传统向量检索（Vector RAG）无法有效处理的“多层级复杂关联”与“全局宏观摘要”问题。

### 1. 微软官方 GraphRAG 基准数据集
*   **GitHub 仓库**：[`microsoft/graphrag-benchmarking-datasets`](https://github.com/microsoft/graphrag-benchmarking-datasets)
*   **包含内容与特点**：
    *   **科技领袖播客数据集 (Kevin Scott Podcasts)**：包含多篇科技高管的访谈文本（约 100 万 Token），并配备了 125 个开放式、主题性的复杂测试问题（如“科技领袖们主要强调哪些主题？”）。
    *   **HotPotQA 衍生数据**：大规模的、需要多跳推理的问答数据集。
*   **测试目的**：
    *   **播客数据集**：专门用于测试 GraphRAG 在**全量数据宏观理解和多文档全局摘要**方面的能力。
    *   **HotPotQA 衍生数据**：用于测试系统**跨文档关联节点**的能力。
*   *(注：微软在 GraphRAG 的新手教程中，也常默认使用查尔斯·狄更斯的《圣诞颂歌》文本作为入门级别的测试集。)*

### 2. 专门的综合评估体系：GraphRAG-Bench
*   **GitHub 仓库**：[`GraphRAG-Bench/GraphRAG-Benchmark`](https://github.com/GraphRAG-Bench/GraphRAG-Benchmark)（同步托管于 Hugging Face 与 Kaggle）
*   **包含内容与特点**：包含小说/文学（Novel）和医疗（Medical）领域的垂直数据，并将测试题目系统地划分为了四个难度层级：
    1.  **事实检索 (Fact Retrieval)**：简单的实体查询（如某地在哪）。
    2.  **复杂推理 (Complex Reasoning)**：需要跨越多个实体连接线索。
    3.  **上下文摘要 (Contextual Summarization)**：对图谱内的社区（Community）或全局信息进行归纳总结。
    4.  **创造性生成 (Creative Generation)**：基于知识图谱中的事实结构进行发散创作。
*   **测试目的**：专为各种 GraphRAG 模型提供**系统性对比的定量评估**基准，测试模型从简单事实检索到宏观创作的全链路能力。

### 3. 常用的经典多跳问答（Multi-hop QA）数据集
*   **包含内容**：`MuSiQue`、`2WikiMultihopQA`、`HotpotQA`。
*   **特点**：基于维基百科或复杂推理路径构建。
*   **测试目的**：由于 GraphRAG 的核心优势在于“连接孤立信息（Connect the dots）”，这些数据集被用来测试和对比传统 Vector RAG 与 GraphRAG 在**防范捷径、跨文档、多步推理获取线索**时的准确率。

### 4. 自动化测试工具集与资源汇总
*   **BenchmarkQED（微软研究院出品）**：一个自动化 RAG 基准测试工具套件。
    *   **测试目的**：帮助自动生成查询、预处理数据集，并对 GraphRAG 类型的“局部查询 (Local queries)”和“全局查询 (Global queries)”进行标准化评估打分。
*   **Awesome-GraphRAG 项目** (`DEEP-PolyU/Awesome-GraphRAG`)：
    *   **特点**：社区维护的最新图检索增强生成技术列表。
    *   **测试目的**：汇总最新的测评数据资源、应用案例和前沿论文，便于开发者查阅。

---

## 二、 通用知识图谱（General KG）测试数据集

若需测试知识图谱相关的算法（如知识表示学习、图嵌入、链接预测、知识问答等），或者想构建通用的图谱应用，可使用以下经典数据集：

### 1. 经典算法基准测试集（最常用于 GitHub 上的图谱项目）
通常集成在图计算框架（如清华大学的 **OpenKE**、**PyKEEN**、亚马逊的 **DGL-KE**）中：
*   **FB15k / FB15k-237**：
    *   *特点*：由大规模通用知识图谱 Freebase 提取。FB15k-237 移除了原版中的冗余反向关系。
    *   *测试目的*：目前评估“链接预测（Link Prediction）”和“三元组补全”最权威的数据集。
*   **WN18 / WN18RR**：
    *   *特点*：基于英文词汇数据库 WordNet（包含同义词、下位词等常识关系）。
    *   *测试目的*：主要用于测试模型对词汇、常识层级关系的理解能力。
*   **YAGO3-10**：
    *   *特点*：YAGO 是一个整合了维基百科、WordNet 和 GeoNames 的巨型图谱子集，包含至少与 10 个不同实体有关系的实体。
    *   *测试目的*：用于测试更大规模、更丰富属性网络下的图表示学习能力。

### 2. 图机器学习官方基准：OGB (Open Graph Benchmark)
*   **网站/GitHub**：[ogb.stanford.edu](https://ogb.stanford.edu/) / `snap-stanford/ogb`
*   **核心数据集**：`ogbl-wikikg2`（基于 Wikidata 提取的大规模通用知识图谱，包含数百万实体与千万级边）。
*   **测试目的**：作为图机器学习的“黄金标准”，专门用于测试算法模型在**极大规模通用图谱上的计算性能和准确率**。

### 3. 基于通用知识图谱的问答数据集（KGQA）
*   **包含内容**：`WebQuestions (WebQSP)`、`ComplexWebQuestions (CWQ)`、`GrailQA`。
*   **特点**：问题来源于真实的 Google 搜索查询或复杂的逻辑约束。
*   **测试目的**：测试类似 ChatGPT 结合知识图谱进行问答的系统，考察其**将自然语言转化为图谱查询（如 SPARQL/Cypher）并进行复杂图谱推理**的能力（GrailQA 还测试在未见领域的 Zero-shot 泛化能力）。

### 4. 完整的、原始的大型通用知识图谱（The Raw KGs）
*   **包含内容**：`Wikidata`（最活跃、质量最高的大型通用图谱）、`ConceptNet`（专注于常识知识如“鸟-能-飞”）、`DBpedia`。
*   **测试目的**：用于下载完整的通用知识图谱数据导入到数据库（如 Neo4j）中**做底层支撑和知识增强**，而非单纯跑 Benchmark。

### 5. 中文领域的特殊资源库：OpenKG
*   **网站**：[openkg.cn](http://openkg.cn/) (开放知识图谱)
*   **特点**：中文知识图谱最集中的资源平台，包含 **CN-DBpedia**（复旦大学构建）、`zhishi.me` 以及海量垂直领域（医疗、金融、法律、农业等）的小规模图谱。
*   **测试目的**：用于**构建和测试中文环境下的知识图谱应用**。

---

## 三、 Cognee（AI 智能体长效记忆框架）测试数据集

Cognee 的核心使命是**跨时间、跨会话（Session）构建和更新记忆**，其测试数据集重点考察动态演进的对话、知识冲突以及长文本记忆。

### 1. 专门的智能体长效记忆基准（Agent Memory Benchmarks）
*   **BEAM (Benchmark for Evaluating Long-Context Conversational Memory Systems)**：
    *   *特点*：大规模的、合成的“多会话用户-助手历史对话”记录，上下文长度达 100K Token 到 10M Token 级别。 Cognee 官方在此项测试中取得了 SOTA 成绩。
    *   *测试目的*：专门考察 **10 种记忆能力**。比如**知识更新**（“我上个月搬到了马德里，之前的地址作废”）、**矛盾解决**（前后信息不一致时以最新的事实为准）、**事件时间排序**以及**多跳会话推理**，证明基于知识图谱的结构化记忆在长对话中的可靠性。
*   **LOCOMO 和 LongMemEval**：
    *   *测试目的*：同样用于测试跨会话中个人信息的追踪、知识更新和多步查找的经典智能体记忆数据集。

### 2. 传统的多跳知识问答数据集（Multi-hop QA Datasets）
*   **包含内容**：`HotpotQA`、`2WikiMultiHopQA`、`MuSiQue`。
*   **测试目的**：为了验证 Cognee 内部的“知识图谱检索（Graph Retrieval）”机制本身的硬实力（即能不能准确地把散落的线索连起来）。

### 3. 内置自动化评估管道（Built-in Evaluation Framework）
*   **特点**：集成在 Cognee 的 `cognee/eval_framework/` 模块中。
*   **测试目的**：允许开发者导入自己的业务历史对话文本或自定义语料，通过让 Cognee 运行（`cognify`）建图并结合 **DeepEval（使用 GPT-4o 作为裁判）** 进行自动化打分，直接评估指标包括：
    *   **精确度 (Exact Match) 和 F1 Score**（针对确定性事实）。
    *   **上下文相关性 (Contextual Relevancy)**（图谱提取的记忆是否和问题相关）。
    *   **知识正确性 (Correctness)**（是否基于记忆忠实作答）。