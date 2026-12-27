https://neo4j.com/blog/genai/what-is-graphrag/

## GraphRAG 检索器的类型

实际采用的图谱检索方式取决于具体的业务用例与领域。不同类型的检索器可以组合使用，其检索结果也可以进行排序、合并或串联执行。在智能体架构中，检索器还可以化身为工具，由大语言模型迭代地进行选择与调用，不断传递参数与中间结果，直到收集齐回答问题所需的全部信息为止。

常见的 GraphRAG 检索器类型包括：

- **向量（嵌入）、全文、空间或其他搜索索引**：利用索引搜索结合用户问题中的信息，在图谱中确定起点以便进一步探索。
    
- **邻域遍历**：访问节点的直接或间接邻居，将孤立的信息置于上下文语境之中。
    
- **路径遍历**：寻找起始实体之间的路径，将关系扩展至其邻域，并检索更多相关的文档、论断及其他实体。
    
- **全局查询**：利用预先计算好的跨主题摘要以及其他全局洞察表示来回答概括性问题（可参见微软提出的带有“基于查询的聚焦摘要”的 GraphRAG 方案）。
    
- **查询模板**：由领域专家针对特定类别的问题预先编写的专用查询模板；它们可以拥有相同的起点，但探索不同的子图，并在运行时通过对问题进行分类来选用。
    
- **动态 Cypher 生成（Text2Cypher）**：由大语言模型（或经过微调的模型）根据用户问题和图谱模式描述直接生成 Cypher 查询，用于回答具体且结构化的问题。
    
- **智能体遍历**：借助多种不同的检索器，由大语言模型按照规划好的顺序自主选择并执行它们，从而收集回答问题所需的完整信息。
    
- **图嵌入检索器**：利用向量嵌入来表征节点邻域的“本质特征”，从而能够通过匹配候选嵌入向量实现模糊拓扑搜索。
    

你可以在 graphrag.com 网站上的 GraphRAG 模式目录（GraphRAG Pattern Catalog）中找到更多示例

## 知识图谱构建

为了让 GraphRAG 发挥出最佳效果，我们需要确保数据具备合理的形态，能够准确表达出高度相关且相互关联的信息片段。构建这一知识图谱需要遵循以下两个步骤（且这两个步骤可以反复迭代以持续优化）：

1. 对相关节点与关系进行建模，以表征我们的领域数据。
    
2. 导入、创建或计算图结构，使其契合该图谱模型。
    

![[Pasted image 20261225193822.png|644]]

在构建过程中，我们可以整合多种不同的数据源：

- 从数据库、文件或 API 中导入现有的结构化数据。
    
- 将非结构化数据（如文本、音频、视频）转化为文档结构/层级的图谱表示，并为文本块添加向量嵌入和全文索引。
    
- 从文本信息中构建或连接结构化实体（可选配向量嵌入）及其相互关系。
    
- 利用额外的计算或图算法增强现有图谱，例如生成主题聚类摘要（如微软的“基于查询的聚焦摘要”）、构建相似度关系，以及计算个性化 PageRank（PPR）得分等。
    

这些图谱模型与数据来源在 GraphRAG 模式目录中也有更为详尽的介绍。

## 基于 Neo4j 的 GraphRAG 实战示例

GraphRAG 的一个常见应用场景是深入分析研究资料，而不仅仅是停留在“与你的 PDF 对话”这种浅层交互上。在纯向量语义搜索方案中，检索器返回的数据仅仅是一堆带有评分的文本块，几乎不包含它们与领域概念之间或彼此之间如何关联的信息。

相比之下，GraphRAG 方法能够从文档中抽取出诸如 Person（人物）、Organization（组织）、Article（文章）、Paper（论文）、BiologicalProcess（生物过程）、Condition（病症）、Disease（疾病）、Drug（药物）、Gene（基因）、Expression（表达）、Exposure（暴露因素）和 Pathway（通路）等实体，并由此构建出一个信息丰富的知识网络。

为了演示这一过程，下面我们将通过开源的 neo4j-graphrag Python 包，完整走一遍构建知识图谱的实战流程（你也可以选择使用 LangChain、LlamaIndex 或其他集成框架）。

在本示例中，我们使用内置了多种默认配置的 SimpleKGPipeline，它会按如下图所示的步骤执行构建：

![[Pasted image 20261225194219.png]]

为了运行这次抽取任务，我们需要为流水线配置以下四个核心组件：

- 大语言模型（例如 OpenAI 的 gpt-4o-mini）
    
- 嵌入模型
    
- 文档分割器
    
- 图谱模式
    

配置完成后，即可在我们的生物医学研究论文数据集上执行该流水线：



```
driver = neo4j.GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD))

ex_llm=OpenAILLM(
    model_name="gpt-4o-mini",
    model_params={
        "response_format": {"type": "json_object"},
        "temperature": 0
    }
)
embedder = OpenAIEmbeddings()

node_labels = ["Anatomy", "BiologicalProcess", ...]
rel_types = ["ACTIVATES", "AFFECTS", "ASSESSES",..."TREATS", "USED_FOR"]

kg_builder_pdf = SimpleKGPipeline(
    llm=ex_llm,
    driver=driver,
    text_splitter=FixedSizeSplitter(chunk_size=500, chunk_overlap=100),
    embedder=embedder,
    entities=node_labels,
    relations=rel_types,
    prompt_template=prompt_template,
    from_pdf=True
)

pdf_file_paths = ['biomolecules-11-00928-v2.pdf', 'GAP-between-patients-and-clinicians_2023_Best-Practice.pdf','pgpm-13-39.pdf']

for path in pdf_file_paths:
    graph_data = await kg_builder_pdf.run_async(file_path=path)
```

将切分后的文档数据与图谱数据存入 Neo4j 后，我们就可以使用 Query 工具对其进行可视化查看：

[图片：图谱数据可视化]

接下来，我们可以运行 GraphRAG 检索器，并将其结果与向量 RAG 检索器进行对比。

这个检索器会首先对已建好索引的文本块执行向量搜索，随后沿着非文本块关系向外遍历最多 2 跳，不仅检索出直接抽取出的实体，还一并获取它们的一度和二度邻居节点。最终，它会将文本块内容以及“实体—关系—实体”三元组作为上下文返回，用于后续的提示词增强与答案生成阶段：

Python

```
from neo4j_graphrag.retrievers import VectorCypherRetriever

graph_retriever = VectorCypherRetriever(
    driver,
    index_name="text_embeddings",
    embedder=embedder,
    retrieval_query="""
//1) 在实体图谱中向外遍历 2-3 跳并获取关系
WITH node AS chunk
MATCH (chunk)<-[:FROM_CHUNK]-(entity)-[relList:!FROM_CHUNK]-{1,2}(nb)
UNWIND relList AS rel

//2) 收集关系与文本块
WITH collect(DISTINCT chunk) AS chunks, collect(DISTINCT rel) AS rels

//3) 格式化并返回上下文
RETURN apoc.text.join([c in chunks | c.text], '\n') + 
  apoc.text.join([r in rels | 
  startNode(r).name+' - '+type(r)+' '+r.details+' -> '+endNode(r).name],  
  '\n') AS info
"""
)
```

随后，我们分别为两种检索器搭配合适的大语言模型（此处采用能力更强的 OpenAI gpt-4o）以及问答提示词模板，构建出向量 RAG 和 GraphRAG 两条流水线：

Python

```
llm = LLM(model_name="gpt-4o",  model_params={"temperature": 0.0})

rag_template = RagTemplate(template='''Answer the Question using the following Context. Only respond with information mentioned in the Context. Do not inject any speculative information not mentioned. 

# Question:
{query_text}
 
# Context:
{context}

# Answer:
''', expected_inputs=['query_text', 'context'])

vector_rag  = GraphRAG(llm=llm, retriever=vector_retriever, prompt_template=rag_template)

graph_rag = GraphRAG(llm=llm, retriever=graph_retriever, prompt_template=rag_template)

q = "Can you summarize systemic lupus erythematosus (SLE)? including common effects, biomarkers, and treatments? Provide in detailed list format."

vector_rag.search(q, retriever_config={'top_k':5}).answer
graph_rag.search(q, retriever_config={'top_k':5}).answer
```

对比两者的回答结果可以看出，GraphRAG 生成的回复要全面得多，覆盖了更多相关的上下文信息。
![[Pasted image 20261225194348.png]]
[图片：向量 RAG 与 GraphRAG 回答对比]

如需了解更多细节，请参阅《GraphRAG Python 包：借助知识图谱加速生成式 AI》（GraphRAG Python Package: Accelerating GenAI With Knowledge Graphs），并浏览文末的资源列表。

---

## 常见的 GraphRAG 应用场景

GraphRAG 广泛应用于那些对可信度要求更高的应用与行业领域，因为在这些场景中，系统的输出结果往往直接服务于关键的业务决策。典型用例包括：

- **法律与合规**：审查并分析合同、判例、法律法规及监管条款。
    
- **投资研究**：调研企业组织、关键人物、竞争对手、市场动态及行业趋势。
    
- **生物科技**：利用知识图谱开展药物研发、老药新用、临床试验以及科研分析。
    
- **业务流程支持**：将各类分散的业务数据源整合为统一、连贯的企业全景视图。
    
- **供应链管理**：围绕产品与生产流程开展风险评估、合规审查以及可持续性调查。
    
- **欺诈检测**：识别并防范洗钱（AML）、保险欺诈及其他欺诈行为。
    
- **调查性新闻**：从海量数据集中挖掘隐藏关联与行为模式，助力新闻报道与深度调查。
    
- **自然语言搜索与聊天机器人**：通过友好直观的自然语言交互界面，降低门槛，让更多人能够便捷地访问既有知识库。
    

---

## GraphRAG：赋能企业级 AI 应用

目前，利用来自受信任数据源的数据为生成式 AI 业务应用提供可靠内容，RAG 架构依然是最行之有效的方式。而 GraphRAG 则在此基础上更进一步，在回答质量与可解释性两个维度上全面超越了基础的向量 RAG。

通过纳入更多相关上下文，并运用多种检索器遍历文档结构、领域结构以及计算生成的图结构，GraphRAG 能够交付更加准确、可信且可追溯的结果。知识图谱对现实世界信息的丰富表达能力，与大语言模型先进的语言处理能力强强联合，共同为企业级应用打造出了一套稳健而可靠的解决方案。

随着越来越多的企业加速拥抱生成式 AI，GraphRAG 将成为保障这些系统准确性、可靠性与透明度的关键基石，从而助力企业做出更明智的决策并获得更出色的业务成果。

> **相关资源推荐**：《设计能够处理复杂问题的 RAG 解决方案》——AI 工程师为您讲解如何结合结构化与非结构化数据打造生产级 RAG，支持下载实践指南及《Essential GraphRAG》电子书。