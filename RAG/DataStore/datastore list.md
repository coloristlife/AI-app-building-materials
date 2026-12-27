在 2026 年，开源社区更推荐使用**原生支持“图 + 向量 + 全文”一体化的开源图数据库**：

1. **Memgraph (Community Edition)**
    
    - **特点**：基于 C++ 编写、兼容 Neo4j 的 Cypher 查询语言，性能极高。最重要的是，它的 **Memgraph AI Toolkit** 原生支持将长文（PDF/TXT）通过 Unstructured2Graph 直接转化为内存图谱，并支持向量检索。
        
2. **FalkorDB**
    
    - **特点**：基于 Redis 内存架构打造的图数据库，同样原生内置了向量索引。处理学术论文和代码引用这种需要超高频次、低延迟跳转的场景时，速度极快。
        
3. **Neo4j Community Edition + 向量插件**
    
    - **特点**：也就是我们整门课程用的生态。虽然社区版在集群高可用上有限制，但对于单机搭建长篇论文知识图谱、配合 LangChain 做 GraphRAG 来说，它是生态最成熟、文档最丰富的选择。