



### 一、 业界与开源社区公认的几个专业 Benchmark

#### 1. ParseBench（由 LlamaIndex 团队等推动 / 评估 AI Agent 时代的文档解析）
* **侧重点**：专为 RAG 和 AI Agent 设计的基准。它不只看表面文字重合度，而是重点评估五个核心维度：**表格结构还原、图表理解、内容忠实度、语义格式化以及视觉定位。**
* **当前表现**：在它的公开排行榜（Leaderboard）上，会定期对各种商业 API（如 LlamaParse、Upstage）和开源/开放权重模型（如 Marker、Docling 的衍生版、MinerU 等）进行硬核打分。
https://cloudraker.com/benchmarks/
https://github.com/run-llama/ParseBench
#### 2. OmniDocBench（由上海人工智能实验室等开源的综合评测基准）
* **侧重点**：目前学术界极其严苛、全面的综合 PDF 文档解析基准。它包含了 9~10 种极端多样化的文档源（包括复杂的学术论文、教材、财报、手写笔记和密集排版的报纸）。
* **评估指标**：支持多层次、细粒度的评估，涵盖了 **19 个版面分类、15 个属性标签、阅读顺序（Reading Order）正确性、LaTeX 公式识别率以及表格解析准确率**。
	https://openaccess.thecvf.com/content/CVPR2025/papers/Ouyang_OmniDocBench_Benchmarking_Diverse_PDF_Document_Parsing_with_Comprehensive_Annotations_CVPR_2025_paper.pdf
	
	https://github.com/opendatalab/OmniDocBench
#### 3. TEDS (Tree Edit Distance Similarity) —— 表格解析的标准金标准
* **侧重点**：如果长篇论文里最让你头疼的是**“跨页、嵌套、带合并单元格的复杂表格”**，业界评估表格解析准确率唯一公认的硬核数学指标就是 **TEDS**。
* **原理**：它把表格解析出来的 HTML/JSON 结构转成一棵树，通过计算“把树 A 变成树 B 需要多少次编辑操作（Tree Edit Distance）”来给表格还原度打分。
https://openteams.com/engineering-blog/docling-vs-marker-vs-llamaparse/
https://www.tensorlake.ai/blog/benchmarks
https://github.com/tensorlakeai/tensorlake

---

### 二、 在这些 Benchmark 里面，主流工具（Docling、Marker、MinerU）表现如何？

如果你去翻阅这些 Benchmark（如 OmniDocBench 或 ParseBench）的公开评测报告，通常会得出以下几个非常规律的结论：

1. **第一梯队（专门针对复杂长文与学术论文）**：
   * **Marker** 和 **MinerU（浦语·书生旗下开源工具）** 在学术论文、双栏排版、公式和复杂表格的解析上，综合准确率（得分）通常名列前茅。因为它们底层深度融合了视觉大模型（Vision-Language Models）去理解版面。
   * **Docling** 紧随其后，特别是在**企业级稳定度、纯 CPU 运行速度、结构化输出（DoclingDocument 树状对象）**以及商用友好的 MIT 协议上，综合性价比极高。
2. **传统老牌 OCR 引擎（如 AWS Textract、Azure Document Intelligence、Google Document AI）**：
   * 在这些现代 Benchmark 中，如果遇到排版复杂的学术论文、大量双栏、内联数学公式和复杂表格，它们的传统流水线得分往往**显著落后于**像 Marker、Docling 这样新一代的 AI 布局分析工具。

### 三、 如果你想自己测试它们的准确率，应该怎么做？

如果你在搭建应用时，想知道哪款工具对你的“长篇技术论文/代码文档”效果最好，不要只看官方宣传，建议采用**“黄金数据集评估法（Evaluation Dataset）”**：
1. 挑选 5~10 篇你业务中最典型、排版最恶心的长篇论文或技术报告。
2. 分别用 **Docling** 和 **Marker** 把它们跑一遍，导出为 Markdown 或结构化 JSON。
3. 编写几个你未来在 RAG 中最关心的**高难度查询问题**（例如跨页表格里的某个具体指标、双栏夹缝里的公式推导）。
4. 让人工（或用 GPT-4 作为裁判）去对比它们抽出来的文本，看谁的**段落连贯性（Reading Order）**没有乱、公式没有变成乱码。这比看网上的泛泛跑分对你的业务更有参考价值。