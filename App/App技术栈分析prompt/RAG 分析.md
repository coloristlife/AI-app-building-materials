这份 RAG Implementation Checklist 非常专业且详尽！它覆盖了从数据清洗到企业级安全、运维的全生命周期。

为了让 Claude Code 能够在这个长长的 Checklist 指导下，**不迷失在庞大的代码库中、且坚决不瞎编乱造**，我们需要将这个宏大的理论框架，转化为 Claude Code 能够执行的**具体搜索指令（找什么关键词、查哪些目录）**，并规范它的输出格式。

我将你的 Checklist 浓缩提炼，为你编写了下面这个极为硬核的、给 Claude Code 使用的架构审查提示词。

***

### 复制以下提示词给 Claude Code

```markdown
You are an Expert AI Architect and RAG (Retrieval-Augmented Generation) Specialist. I am studying the RAG implementation in this open-source codebase. My goal is to completely reverse-engineer its technical choices, identify its architectural flaws, edge cases, and learn how to build an enterprise-grade RAG system myself.

**CRITICAL RULE: DO NOT HALLUCINATE OR INVENT FEATURES.** Base your entire analysis STRICTLY on the actual code found in this repository. If a feature from my checklist below does not exist in the code, explicitly state "Not implemented" or "Hardcoded/Basic".

**Step 1: Deep Codebase Exploration based on RAG Checklist**
Use your tools to thoroughly search the codebase for the following mechanisms:

1. **Ingestion & Preprocessing:** How does it parse files (PDF, Word, HTML)? Look for OCR, table extraction, and metadata extraction. How does it clean noise?
2. **Chunking Strategy:** Look for splitters. Is it fixed-size, recursive, semantic, or document-structure based? Are there parent-child chunks? How is context preserved?
3. **Vector Storage & Embedding:** Which Vector DB is used? How are namespaces/tenants isolated? Look for async embedding pipelines, retry mechanisms, and batching.
4. **Retrieval Pipeline (Crucial):** Search for Hybrid Search (Dense + BM25), metadata filtering, Query Expansion, Multi-query, HyDE, and Rerankers (e.g., Cohere, BGE).
5. **Context Construction & Generation:** How are chunks formatted into the prompt? Look for token limit management, context compression, and exactly how citations/references are generated and injected.
6. **Query Understanding:** Are user questions rewritten before retrieval? How is conversation history handled for follow-up questions? Are there query routers?
7. **Enterprise & Observability:** Look for Document Access Control (RBAC/tenant isolation), telemetry/logs showing the full RAG trace, evaluation pipelines (Ragas/TruLens), and handling of malicious documents.

**Step 2: Synthesize and Critical Report (in Chinese)**
After thoroughly reading the source code, provide a highly critical technical breakdown in Chinese, structured exactly as follows:

### 1. 核心数据摄入与切分 (Ingestion & Chunking)
- **支持格式与解析器**：实际支持哪些格式？底层用了什么库（如 PyMuPDF, Unstructured）？是否处理了表格和图片？
- **切分策略 (Chunking)**：使用了什么切分算法？Chunk Size 和 Overlap 是多少？**缺陷指出**：它在处理跨 Chunk 语义断裂、或特殊结构（如代码块/表格）时是否有特殊逻辑，还是简单粗暴截断？

### 2. 检索链路与向量数据库 (Retrieval & Storage)
- **存储与隔离**：使用了哪种 Vector DB？**多租户/权限隔离**在代码层面是如何实现的（基于 metadata 还是独立 collection）？
- **检索进阶技术**：代码中实际实现了哪些高级检索？（明确指出是否有 Hybrid Search、Query Rewrite、HyDE、Reranker）。如果没有，请明确标出“缺失”。
- **边缘场景 (Edge Cases)**：如果 Vector DB 连接超时，或者检索回来的相关度全都很低（低于 threshold），代码里是否有 Fallback 机制？

### 3. 上下文组装与 LLM 生成 (Context & Generation)
- **Context 窗口管理**：它是如何防止 Retrieve 回来的文本撑爆 Token 限制的？
- **引用机制 (Citations)**：这是重点！提取它生成 Citation 的确切逻辑。LLM 是如何被 Prompt 约束必须引用 source 的？前端又是如何将引用与原文对应起来的？
- **多轮对话处理**：在多轮对话中，历史记录是直接拼进去，还是先做了一层 Standalone Question 转换？

### 4. 架构评估与重构建议 (Critique & Actionable Advice)
- **系统脆弱点 (Real Pitfalls)**：基于代码，指出其在伸缩性（如百万级 Chunk 时的性能）、安全性（如 Prompt Injection 防御）、或工程实现上的明显缺陷。
- **给我的改进建议**：如果我要从头实现一个企业级 RAG，针对它缺失的部分（例如：缺乏监控链路、缺乏 Eval 评估集、缺乏增量更新机制），你应该给我什么架构层面的现代化替代方案建议？

### 5. 真实核心源码地图 (Key Files Map)
- 列出 5-8 个最核心的源文件路径（比如负责 Router, Retriever, Chunking, Prompt Template 的文件），并简述其真实作用。

Take your time to thoroughly `grep` and read the actual code. Act as a Staff Engineer reviewing a PR. No conceptual fluff.
```

***

### 为什么这个提示词适合作为 RAG 架构研究？

1. **抓大放小，聚焦核心瓶颈**：你的 14 点 Checklist 非常棒，但如果直接丢给 AI，它会写出一篇空洞的“教科书”。我把 Checklist 融合成了 **7 个搜索动作 (Step 1)**，让 Claude Code 带着明确的目标去查代码（比如去查有没有 `HyDE`，有没有 `BM25`，有没有 `Unstructured` 库）。
2. **强制排查 RAG 的“重灾区” (Edge Cases)**：在 RAG 开发中，最容易出 Bug 的地方就是**“表格被切碎”、“Token 爆窗”、“无答案时乱编”、“没有多租户隔离导致数据泄露”**。我在第 2 和第 3 部分特意要求 Claude 针对这些具体问题去审查代码逻辑。
3. **溯源核心 Prompt 和 Citation**：RAG 的灵魂之一是最后那段 System Prompt。提示词要求把**引用机制 (Citations)** 单独拎出来剖析，这对你自己重写 UI 交互和后端的 Prompt 组装极具参考价值。
4. **架构师视角的批判 (Staff Engineer Persona)**：通过设定极度挑剔的评审要求（`Act as a Staff Engineer reviewing a PR`），它会帮你把开源项目里那些“偷懒”的代码（比如没有做 Query Rewrite，没有做 Fallback）全揪出来，告诉你真实的工业界应该怎么做。




-----
你如果是为了**研究一个开源 RAG 项目，建议不要只盯着 “chunk → embedding → vector DB → retrieve → LLM” 这条主线，而是按下面这个 checklist 去拆。

### RAG Implementation Checklist

**1. Input / Ingestion**

-  支持哪些输入：PDF / Word / Markdown / TXT / HTML / URL / YouTube / 数据库 / API？
    
-  文件解析器是什么？PDF 是否处理表格、图片、OCR？
    
-  URL 如何抓取？网页正文如何去除导航、广告等噪声？
    
-  是否支持批量上传？
    
-  是否支持增量更新 / 删除 / re-index？
    
-  Document metadata 保存什么？`source / title / author / timestamp / page / section / tags` 等
    

**2. Preprocessing**

-  清洗规则是什么？
    
-  HTML / Markdown 如何转换？
    
-  是否保留标题、章节层级？
    
-  是否做 metadata enrichment？
    
-  是否处理重复内容？
    
-  是否做语言检测 / OCR / table extraction？
    

**3. Chunking**

-  Chunk strategy：fixed-size / recursive / semantic / document-structure？
    
-  Chunk size？
    
-  Chunk overlap？
    
-  是否按照 heading / paragraph / sentence 切？
    
-  Table / code / list 怎么切？
    
-  Parent-child chunk 有没有？
    
-  Chunk 是否保留上下文信息？
    
-  Chunk ID 与原始 document 如何建立关系？
    

**4. Embedding**

-  用什么 embedding model？
    
-  OpenAI / local / HuggingFace？
    
-  embedding dimension？
    
-  document embedding 和 query embedding 是否一致？
    
-  batch embedding / async / retry 怎么做？
    
-  embedding model 换了以后怎么重新索引？
    

**5. Vector Storage / Index**

-  Vector DB：FAISS / Qdrant / Weaviate / Milvus / pgvector 等？
    
-  Similarity：cosine / dot product / Euclidean？
    
-  Index 类型？
    
-  metadata filtering 是否支持？
    
-  namespace / collection / tenant 如何隔离？
    
-  update / delete / rebuild 怎么做？
    
-  persistence 怎么做？
    

**6. Retrieval —— 最值得重点研究**

-  Pure vector search 还是 Hybrid Search？
    
-  BM25 / keyword search 有没有？
    
-  Top-K 怎么设置？
    
-  similarity threshold 有没有？
    
-  metadata filtering？
    
-  query expansion？
    
-  multi-query？
    
-  HyDE？
    
-  reranker 有没有？
    
-  retrieval 后是否做 deduplication？
    
-  parent document retrieval？
    
-  如果第一轮 retrieval 不够，是否 iterative retrieval？
    

**7. Context Construction**

-  Retrieval 出来的 chunks 怎么排序？
    
-  是否 rerank？
    
-  最终放多少 token？
    
-  context 是否去重？
    
-  是否保留 source / page / URL？
    
-  如何避免 context window 爆掉？
    
-  是否做 context compression？
    
-  citation 是怎么生成的？
    

**8. Generation**

-  System prompt 怎么要求 LLM 使用 RAG context？
    
-  没找到答案时怎么办？
    
-  是否允许模型使用自身 knowledge？
    
-  是否要求必须引用 source？
    
-  streaming 怎么做？
    
-  conversation history 如何和 RAG context 拼在一起？
    

**9. Chat / Query Understanding**

-  用户问题是否先 rewrite？
    
-  follow-up question 如何处理：
    
    > "What about the second one?"
    
-  conversation history 是否参与 retrieval？
    
-  是否区分：
    
    - standalone question
        
    - conversational question
        
    - RAG question
        
    - non-RAG question
        
-  是否有 query router？
    

**10. Evaluation —— 很容易被忽略，但非常重要**  
至少研究：

-  Retrieval Recall / Precision
    
-  Context relevance
    
-  Faithfulness / groundedness
    
-  Answer relevance
    
-  Citation accuracy
    
-  End-to-end accuracy
    
-  latency
    
-  token / API cost
    

最好看项目有没有 **evaluation dataset + automated evaluation pipeline**。

**11. Observability / Debugging**  
这是你研究第三方项目时我特别建议看的：

能不能看到：

```text
User Query
    ↓
Query Rewrite
    ↓
Embedding
    ↓
Retriever
    ↓
Retrieved Chunks
    ↓
Reranker
    ↓
Final Context
    ↓
LLM Prompt
    ↓
Answer
    ↓
Citations
```

如果 UI / logs 能把这一整条链路展示出来，对你以后自己实现非常有价值。

**12. Security**  
尤其是企业 RAG：

-  document access control
    
-  user/tenant isolation
    
-  metadata-based permission filtering
    
-  prompt injection
    
-  malicious documents
    
-  indirect prompt injection
    
-  sensitive data leakage
    
-  citation/source leakage
    
-  data retention / deletion
    

**13. Performance / Scale**

-  ingestion latency
    
-  embedding batch size
    
-  indexing speed
    
-  retrieval latency
    
-  reranker latency
    
-  LLM latency
    
-  caching
    
-  async processing
    
-  queue / worker architecture
    
-  millions of chunks 时怎么扩展？
    

**14. Lifecycle / Operations**

-  Document versioning
    
-  re-indexing
    
-  embedding model migration
    
-  chunk strategy migration
    
-  stale documents
    
-  document deletion
    
-  failed ingestion retry
    
-  index backup / restore
    

---

### 如果你要研究一个开源 RAG 项目，我建议重点 reverse-engineer 这 8 个东西

不要一上来读全部代码，直接找：

```text
1. Ingestion
      ↓
2. Document Parser
      ↓
3. Chunker
      ↓
4. Embedding
      ↓
5. Vector Store
      ↓
6. Retriever / Reranker
      ↓
7. Prompt / Context Builder
      ↓
8. LLM / Citation
```

然后再研究横向能力：

```text
          ┌── Evaluation
          ├── Observability
          ├── Security
RAG ──────┼── Caching
          ├── Access Control
          ├── Versioning
          └── Cost / Performance
```

**如果你的目的是真正“以后自己能复用”，我会特别关注 5 个 challenge：**

1. **Chunking：** 怎么切，决定 retrieval 上限。
    
2. **Retrieval：** vector search 本身通常远远不够，重点看 hybrid / rerank / filtering。
    
3. **Context construction：** 找到的信息怎么组织给 LLM。
    
4. **Evaluation：** 怎么证明 RAG 真比没有 RAG 好。
    
5. **Data lifecycle：** 更新、删除、重新 embedding、权限变化以后，整个 index 怎么保持正确。
    

这五个部分，比单纯研究“用了什么 Vector DB”更值得你以后复用。