# unstructured
https://github.com/Unstructured-IO/unstructured
Convert documents to structured data effortlessly. Unstructured is open-source ETL solution for transforming complex documents into clean, structured formats for language models. Visit our website to learn more about our enterprise grade Platform product for production grade workflows, partitioning, enrichments, chunking and embedding.

https://colab.research.google.com/github/Unstructured-IO/notebooks/blob/main/notebooks/MemoryLayer_for_RAG.ipynb#scrollTo=-e2PRlh7zTYv
https://docs.unstructured.io/examplecode/notebooks


### 偏长文档深度解析、切分与知识库工程（决定“底子好不好”）

长篇论文和技术指南如果一开始解析、切块就丢了结构或公式/表格，后面图和向量再怎么调也难救。这类工具重点解决**入库质量**：

1. **`infiniflow/ragflow`** 
	https://github.com/infiniflow/ragflow
    
    - **定位**：强调“深度文档理解”，在复杂版面解析、模板化切块、可视化检查和引用溯源方面做得比较完整。
        
    - **适合谁**：手头有大量 PDF、报告、技术手册等复杂排版文档，希望先把解析与切块准确率拉起来的人。

	MinerU
https://github.com/opendatalab/mineru

1. **专为“学术与科学文献”而生的双引擎（VLM + OCR）**：
    
    - 许多通用的 PDF 解析工具（包括早期的一些轻量库）在遇到学术论文里密密麻麻的**双栏排版、行间数学公式（LaTeX Equations）、化学分子式、跨页复杂表格**时，往往会把公式变成乱码、把双栏文字错位拼接。
        
    - MinerU 的核心优势就在于它集成了专门的 PDF-Extract-Kit 视觉语言模型（VLM）和高精度 OCR 组合，能够极其精准地识别出哪里是标题、哪里是公式、哪里的表格应该转成干净的 HTML/Markdown。
        
2. **完美支持长篇论文的公式与代码提取**：
    
    - 对于你要做的“技术难点 → 论文 → 算法实现”场景，论文里往往充斥着大量的算法伪代码（Pseudocode）、数学推导公式。MinerU 能把这些内容最大程度地以标准格式（如 LaTeX）保留下来，这对于后续让大模型去理解论文背后的算法实现至关重要。
        
3. **结构化的 JSON 输出**：
    
    - 除了输出干净的 Markdown，它还能输出带详细版面坐标和层级结构的 JSON。这让下游的知识图谱抽取流水线,能够非常轻松地按区块抓取有效信息。
        

---