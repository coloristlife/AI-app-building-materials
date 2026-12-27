用一句话把这两个词翻译成大白话：

* **`VectorCypherRetriever` ＝ “靠感觉猜大意”找起点 ＋ “顺着图谱固定路线”拿背景**
* **`HybridCypherRetriever` ＝ “靠感觉猜大意 ＋ 死抠字眼关键字”双保险找起点 ＋ “顺着图谱固定路线”拿背景**

它们都是 Neo4j 官方 Python 包 `neo4j-graphrag` 里的核心检索器。你可以把 **`HybridCypherRetriever` 看作是 `VectorCypherRetriever` 的“防漏检增强版”**——两者的后半段（顺着图关系往外扩上下文的 Cypher 逻辑）几乎一模一样，唯一的核心区别在于**前半段“怎么找到起始节点”**。

> **Source of Truth：**
> * 官方用户指南：`User Guide: RAG — neo4j-graphrag-python documentation`（*List of retrievers* 与 *Hybrid Cypher Retrievers* 章节，明确定义 `HybridCypherRetriever` 为 “Same as HybridRetriever with a retrieval query similar to VectorCypherRetriever”）
> * 官方源码模块：`neo4j_graphrag/retrievers/vector.py` 与 `neo4j_graphrag/retrievers/hybrid.py`

---

### 一、 打个比方：去一座超大型图书馆找线索

假设你的 Neo4j 数据库是一座藏书百万的图书馆：每本书是一个**节点**（比如“电影”节点，上面只有剧情简介），书与书之间牵着**关系线**（比如哪位“演员”演了这部电影）。

现在有人来问：**“1375 年大明帝国相关的电影里，主演叫什么名字？”**
注意，这个答案是**拆散**在两个地方的：电影简介里写了时代背景，但主演姓名并不在电影节点的文本里，而是挂在旁边相连的 `Actor` 节点上。

#### 1. `VectorCypherRetriever` 是怎么干活的？
你派了一位**“特别懂意会”的图书管理员**，他分两步走：
* **第 1 步（Vector 找书）：** 他把你的问题转成向量，去图书馆的**向量索引**里找意思最接近的电影节点。就算用户问的是口语化描述、或者中英文混用，他也能靠“语义相似度”摸到最相关的那几本书（即所谓的“种子节点”，注入 Cypher 变量 `node`）。
* **第 2 步（Cypher 顺藤摸瓜）：** 摸到电影节点后，他不再乱猜，而是严格按你提前写死的 Cypher 路线图（`retrieval_query`），顺着 `[:ACTED_IN]` 这条线去隔壁书架把演员名字一并抄回来。

**它的痛点在哪？**
这位“懂意会”的管理员有时候太“感性”了！一旦遇到**精准年份（如 `"1375"`）、产品型号（如 `"CYP2C9"`）、冷门人名或专有名词缩写**，纯靠向量算语义相似度很容易把“1378 年”、“古装武侠片”之类意思相近但字面完全不对的书排到前面，导致真正包含 `"1375"` 的目标漏掉。

> **Source of Truth：**
> * 官方教程博客（Neo4j 开发者团队）：*Enhancing Hybrid Retrieval With Graph Traversal Using the Neo4j GraphRAG Package for Python*（以 1375 年电影 *Musa the Warrior* 为例，直接对比了纯向量检索的漏检问题与图扩展机制）
> * 官方 API 文档：`API Documentation — neo4j-graphrag-python documentation`（`VectorCypherRetriever` 类说明）

---

#### 2. `HybridCypherRetriever` 又是怎么解决这个痛点的？
为了不漏掉关键数字和专有名词，你在图书馆里多建了一套**“全文关键字索引（Full-text Index）”**，然后换上 **`HybridCypherRetriever`**（派出两位管理员协同找书）：
* **第 1 步（Hybrid 双保险找书）：**
  1. **向量管理员**继续负责“猜大意”（比如把“止痛抗炎药”匹配到 `"Aspirin"`）；
  2. **全文管理员**（底层基于 Lucene 搜索引擎）负责“死抠字眼”，精准锁定文本里真真切切出现过 `"1375"` 或 `"Fremen"` 的节点；
  3. **打分合并（Ranker）：** 把两路找出来的候选节点汇总排序。你可以用默认的 **`naive`** 合并策略，也可以选 **`linear`**（线性加权）并设置权重系数 **`alpha`**（范围 `0` 到 `1`）——比如设 `alpha=0.7`，就是 **70% 看语义相似度 ＋ 30% 看字面关键词命中分**。
* **第 2 步（Cypher 顺藤摸瓜）：**
  把双路汇总选出的 Top-K 个最稳的入口节点（同样注入为变量 **`node`**），再跑一遍完全相同的 `retrieval_query` Cypher 语句，把相连的演员、靶点或关联实体全部捞出来交给大模型。

> **Source of Truth：**
> * 官方源码模块：`neo4j_graphrag/retrievers/hybrid.py`（`HybridCypherRetriever` 类与 `get_search_results` 逻辑）
> * 官方类型校验模块：`neo4j_graphrag/types.py`（`HybridSearchRanker` 枚举定义了 `NAIVE = "naive"` 与 `LINEAR = "linear"`，以及 `alpha` 在 `0.0 <= alpha <= 1.0` 的权重校验规则）
> * 官方 API 文档：`API Documentation — neo4j-graphrag-python documentation`（`alpha` 解释：“Weight for the vector score when using the linear ranker. The fulltext index score is multiplied by (1 - alpha).”）

---

### 二、 核心差异与工程细节对比表

| 对比维度 | `VectorCypherRetriever` | `HybridCypherRetriever` |
| :--- | :--- | :--- |
| **需要提前建几个索引？** | **1 个**（只需要向量索引 `index_name`） | **2 个**（向量索引 `vector_index_name` ＋ 全文索引 `fulltext_index_name`） |
| **查询入参要求** | `query_text` 和 `query_vector` **二选一**即可（只传自己算好的向量时甚至不用配 `embedder`） | **`query_text` 必填**（因为全文检索需要拿原文去匹配字面关键字）；`query_vector` 可选，若同时传入则向量那一路优先用它 |
| **排序调节能力** | 仅按向量相似度排序（配合 `effective_search_ratio` 放大候选池） | 支持 `ranker="naive"` 或 `ranker="linear"` + `alpha` 调节“语义 vs 字面”权重 |
| **特殊报错风险** | 无 Lucene 语法解析问题 | 全文检索底层走 Lucene，若 `query_text` 含未转义的特殊符号导致 Lucene 解析失败，会抛出 `SearchQueryParseError` |

> **Source of Truth：**
> * 官方类型校验源码：`neo4j_graphrag/types.py`（`VectorSearchModel` 的 `check_query` 校验“text 与 vector 二选一”，而 `HybridSearchModel` 定义 `query_text: str` 为必填字段、`query_vector: Optional[list[float]] = None`）
> * 官方源码异常捕获：`neo4j_graphrag/retrievers/hybrid.py`（捕获 `org.apache.lucene.queryparser.classic.ParseException` 并转化为 `SearchQueryParseError`）

---

### 三、 代码实现上到底差多少？

从代码上看，两者在写完 `retrieval_query` 之后几乎可以**无缝切换**——`HybridCypherRetriever` 仅仅是多传了一个 `fulltext_index_name` 参数：

```python
from neo4j_graphrag.retrievers import VectorCypherRetriever, HybridCypherRetriever

# 两者共用的“顺藤摸瓜”Cypher模板（node 由底座检索自动注入）
RETRIEVAL_QUERY = """
RETURN node.title AS movieTitle,
       node.plot AS moviePlot,
       collect { MATCH (actor:Actor)-[:ACTED_IN]->(node) RETURN actor.name } AS actors
"""

# 1. 纯向量 + 图扩展（只需要 1 个向量索引）
vec_retriever = VectorCypherRetriever(
    driver=driver,
    index_name="moviePlotsEmbedding",
    retrieval_query=RETRIEVAL_QUERY,
    embedder=embedder,
)

# 2. 混合(向量+全文) + 图扩展（只多加 1 个全文索引名参数）
hybrid_retriever = HybridCypherRetriever(
    driver=driver,
    vector_index_name="moviePlotsEmbedding",
    fulltext_index_name="movieFulltext",
    retrieval_query=RETRIEVAL_QUERY,
    embedder=embedder,
)
```

> **Source of Truth：**
> * 官方 GitHub 仓库完整示例：`neo4j-graphrag-python/examples/retrieve/hybrid_cypher_retriever.py`（`main` 分支，展示了 `INDEX_NAME = "moviePlotsEmbedding"`、`FULLTEXT_INDEX_NAME = "movieFulltext"` 与 `collect {}` 配合 `HybridCypherRetriever` 的标准写法）

---

### 四、 一句话选型建议

* 如果用户的提问大多是**口语化描述、概念性提问**（库里没有太多关键编码、型号或精确字面条件），用 **`VectorCypherRetriever`** 足够了，只维护一个向量索引更省事。
* 如果你的业务涉及**人名、药物/化学编码、产品型号、法律条款号、特定年份**等“一旦错一个字意思就全变”的场景，**直接用 `HybridCypherRetriever`**——多建一个全文索引的成本极低，但能把精确关键词的召回率直接拉满。

> **Source of Truth：**
> * 官方教程博客系列：*Hybrid Retrieval for GraphRAG Applications Using the Neo4j GraphRAG Package for Python* 与 *Enhancing Hybrid Retrieval With Graph Traversal Using the Neo4j GraphRAG Package for Python*（阐明了在包含专有名词、年份等精确事实查询中，加入全文字面检索对弥补纯向量检索盲区的作用）