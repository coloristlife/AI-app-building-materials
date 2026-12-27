
   RAGFlow 作为一个**整体的开源 RAG 应用系统（Application/Platform）**，它通常不会直接作为“单一解析模型”去参与像 OmniDocBench 这种纯模型解析能力的跑分榜单。
    
- **它的底层解析实力（DeepDoc）**：
    
    - 虽然 RAGFlow 本身是一个产品，但它极其强调“不依赖外部解析库”，而是自己研发了一套名为 **DeepDoc** 的底层文档解析引擎。
        
    - 在真实的技术社区评测中，RAGFlow 的 DeepDoc 引擎在**处理中文文档、复杂表格识别、以及“文本分块逻辑（Text Chunker）”**上表现非常惊艳，综合得分处于开源 RAG 系统的第一梯队。
        
    - **区别于 MinerU/Docling**：MinerU 和 Docling 纯粹是**“把 PDF 转成干净 Markdown/JSON 的解析器”**；而 RAGFlow 是**“把解析、向量检索、知识图谱构建、前端 UI 全部打包在一起的开箱即用平台”**。
        

---