---
内容生成: AI
---


**在架构角色上它们属于两个不同的存储系统（一个是 `KV_STORAGE` 键值存储，一个是 `VECTOR_STORAGE` 向量存储）；但在具体部署时，它们既可以是“两个完全独立的数据库”，也可以是“同一个数据库里的两张不同表”。**

下面从**物理部署形态**、**内部存储字段细节**，以及**为什么要拆成两个**这三个方面给你彻底拆开讲透：




---

### 一、 是两个数据库吗？分 3 种部署情况

1. **默认本地模式（2 个完全不同的本地文件/引擎）：**
   如果你不额外配置外部数据库，LightRAG 默认会用两套不同的嵌入式存储引擎分别落地成两个独立文件：
   * `text_chunks` $\rightarrow$ 使用 `JsonKVStorage`，保存为 **`kv_store_text_chunks.json`**
   * `chunks_vdb` $\rightarrow$ 使用 `NanoVectorDBStorage`，保存为 **`vdb_chunks.json`**
2. **生产混搭模式（2 个完全独立的数据库系统）：**
   比如在生产环境里，你配置 `kv_storage="RedisKVStorage"`（或 MongoDB）来存 `text_chunks`，同时配置 `vector_storage="MilvusVectorDBStorage"`（或 Qdrant）来存 `chunks_vdb`。这时它们在物理上是**两个毫无关系的独立数据库**。
3. **PostgreSQL 全家桶模式（1 个数据库实例，2 张不同职责的表）：**
   如果你把 KV 和 Vector 都配置成 PostgreSQL（`PGKVStorage` + `PGVectorStorage`），它们物理上在同一个 Postgres 实例里，但依然会建**两张完全独立的表**来分别管理。

---

### 二、 具体的存储细节：里面到底存了什么？

在文档切分阶段，LightRAG 会先把文本切成块，并对正文内容计算 MD5 哈希，生成一个全局统一的唯一主键（例如 **`chunk-f1fceb067992b752b669d253fe25b431`**）。**这个相同的 `chunk_id` 就是串联这两个库以及知识图谱的“桥梁”。**

随后，代码会同时向这两个库写入（`upsert`），但它们保存的数据结构侧重点完全不同：

#### 1. `text_chunks`（KV 存储）存什么？—— 权威档案库
它在 `kv_store_text_chunks.json` 里以 **Key-Value（键值对）** 的形式存储，保留了最完整的文本块信息：

```json
{
  "chunk-f1fceb067992b752b669d253fe25b431": {
    "tokens": 1200,
    "content": "这里是切分出来的原始文本块正文内容...",
    "chunk_order_index": 0,
    "full_doc_id": "doc-3fd46708660c9105788e17916ba3800d",
    "file_path": "library/文档.txt"
  }
}
```
* **字段说明：**
  * **`tokens`：** 当前文本块的 Token 长度（方便后续组装 Prompt 时精确控制上下文预算）。
  * **`content`：** 切分后的完整文本正文。
  * **`chunk_order_index`：** 该文本块在原文档中的顺序编号（第 0 块、第 1 块……）。
  * **`full_doc_id` / `file_path`：** 溯源信息，记录它来自哪篇原始文档及文件路径（若是无固定 Schema 的存储后端，多模态页码等额外元数据也会保留在这里）。

#### 2. `chunks_vdb`（向量库）存什么？—— 语义索引库
根据 `lightrag/lightrag.py` 源码，初始化 `chunks_vdb` 时明确指定了只提取部分元数据字段（`meta_fields`）：

```python
self.chunks_vdb = self.vector_db_storage_cls(
    namespace="chunks",
    embedding_func=self.embedding_func,
    meta_fields={"full_doc_id", "content", "file_path"},
)
```
因此，写入 `chunks_vdb` 的每条记录包含三样东西：
1. **ID（主键）：** 同样是 `chunk-f1fceb067992b752b669d253fe25b431`。
2. **向量值（Vector）：** 调用 `embedding_func` 对 `content` 算出来的浮点数向量（例如 1536 维或 1024 维）。在默认的 `vdb_chunks.json` 中，所有向量还会被打包存放进一个 NumPy 友好的 `matrix` 数组中以便快速做余弦相似度计算。
3. **精简元数据（Metadata）：** 受 `meta_fields` 限制，一般只存 **`full_doc_id`、`content`、`file_path`**（像 `tokens`、`chunk_order_index` 等不参与向量过滤的字段通常不会塞进向量库）。

---

### 三、 为什么要费劲存两份，不能只存进 `chunks_vdb` 吗？

既然 `chunks_vdb` 里也有 `content`，为什么 LightRAG 还要专门维护一个 `text_chunks` KV 存储？主要有 3 个核心工程原因：

1. **查询路径完全不同（图查询走 `text_chunks`，传统检索才走 `chunks_vdb`）：**
   * 当你用 **`local` / `global` / `hybrid`**（图谱模式）查询时，系统先去图里找实体和边，而节点和边上早就记录了 `source_id`（即 `chunk_id`）。拿到精确的 `chunk_id` 后，LightRAG **直接拿着 ID 去 `text_chunks`（KV 存储）做 $O(1)$ 级别的精确读取**，**全程根本不碰 `chunks_vdb`**。
   * 只有当你开启 **`mode="naive"`**（纯传统向量检索）或 **`mode="mix"`**（图检索 + 向量块检索兜底）时，系统才会去 `chunks_vdb` 里做向量相似度搜索。
2. **`text_chunks` 是权威数据源（Authoritative Source），向量库只是衍生索引：**
   LightRAG 的设计理念中，**知识图谱 + `text_chunks`（KV）才是不可替代的“真数据”**，而三个 `*_vdb`（包括 `chunks_vdb`、`entities_vdb`、`relationships_vdb`）都是**随时可以删掉重建的索引**。
   比如将来你要把 Embedding 模型从 `text-embedding-3-small` 换成 `bge-m3`，直接运行 `lightrag-rebuild-vdb` 删掉旧的向量库，系统就会直接从 `text_chunks` 读出正文重新算向量写入 `chunks_vdb`，不需要重新切分文档，也不需要重跑昂贵的 LLM 实体抽取。
3. **避免给专业向量库塞入冗余负担：**
   在生产环境用 Milvus/Qdrant 时，内存和索引字段非常宝贵，只把检索必需的向量和极简 `meta_fields` 放进向量库，而把 `tokens`、`chunk_order_index` 等完整结构化信息留在 Redis/Postgres/JSON 的 KV 存储里，读写性能更好、架构解耦也更干净。