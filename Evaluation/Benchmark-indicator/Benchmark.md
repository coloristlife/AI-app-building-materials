下面按照你之前要求的统一格式，整理 Agent Memory、检索和 RAG 相关 Benchmark 的用途、特点及 GitHub 链接，并将 BEIR 放在基础检索评估的核心位置。

## 1. 基础检索与 Embedding Benchmark

BEIR — Benchmarking Information Retrieval

类别：通用信息检索评估

用途： 评估不同检索模型在多种信息检索任务上的表现。

特点：

- 支持 BM25、稠密向量检索、稀疏检索和重排序等方法。
    
- 包含多个不同领域的数据集，适合测试模型在未见过的检索任务上的泛化能力。
    
- 提供统一的评估框架和常用指标，例如 NDCG、Recall 和 MAP。
    
data structure ： https://huggingface.co/datasets/BeIR/beir-corpus
GitHub： [beir-cellar/beir](https://github.com/beir-cellar/beir?utm_source=chatgpt.com)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub

MTEB — Massive Text Embedding Benchmark

类别：Embedding 模型评估

用途： 比较不同文本及多模态 Embedding 模型的综合表现。

特点：

- 覆盖检索、语义相似度、分类、聚类等任务。
    
- 支持多语言评估，并持续扩展任务和模态。
    
- 适合选择 RAG 或 Agent Memory 底层使用的 Embedding 模型。
    

GitHub： [embeddings-benchmark/mteb](https://github.com/embeddings-benchmark/mteb?utm_source=chatgpt.com)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub

+1

BRIGHT — Reasoning-Intensive Retrieval Benchmark

类别：复杂推理检索

用途： 测试系统能否通过理解问题的深层含义，找到真正有用的文档。

特点：

- 关注需要推理才能完成的检索任务。
    
- 适合评估仅依靠关键词匹配或语义相似度的方案存在的局限。
    
- 对需要专业知识和复杂问题理解的检索系统尤其有参考价值。
    

GitHub： [xlang-ai/BRIGHT](https://github.com/xlang-ai/BRIGHT?utm_source=chatgpt.com)

MIRACL — Multilingual Information Retrieval

类别：多语言检索

用途： 评估多种语言下的文档检索质量。

特点：

- 覆盖 18 种语言。
    
- 适合测试中文、英文等不同语言下的检索效果。
    
- 可用于评估跨语言搜索及多语言知识库。
    

GitHub： [project-miracl/miracl](https://github.com/project-miracl/miracl)

## 2. 长期记忆与 Agent Memory Benchmark

LongMemEval

类别：长期对话记忆

用途： 评估对话助手在较长时间跨度内保存和回忆信息的能力。

特点：

- 涵盖信息提取、跨会话回忆、时间推理和知识更新等能力。
    
- 可以用来检查系统是否记住了用户以前提供的信息。
    
- 适合测试长期记忆系统，而不仅仅是单次查询的文档检索。
    

GitHub： [xiaowu0162/LongMemEval](https://github.com/xiaowu0162/LongMemEval)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub

LoCoMo — Long-Term Conversational Memory

类别：长期对话理解

用途： 评估 Agent 从长期、多轮对话中回忆事实和总结事件的能力。

特点：

- 提供长对话数据及配套问答任务。
    
- 关注人物、事件、时间和跨对话信息。
    
- 适合比较不同对话记忆策略的实际效果。
    

GitHub： [snap-research/locomo](https://github.com/snap-research/locomo?utm_source=chatgpt.com)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

snap-research/locomo · GitHub

MemoryData

类别：统一记忆评估框架

用途： 在统一执行流程中比较多种记忆增强 Agent 方法。

特点：

- 整合多个记忆相关 Benchmark 和方法配置。
    
- 提供统一的运行入口和结果保存格式。
    
- 适合开展多种记忆架构的可复现实验。
    

GitHub： [OpenDataBox/MemoryData](https://github.com/OpenDataBox/MemoryData?utm_source=chatgpt.com)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub

OmniMemEval

类别：记忆后端与完整 Agent 评估

用途： 统一评估 Memory Backend 和接入记忆插件后的 Agent。

特点：

- 一条评估线针对通过 `add()` 和 `search()` 接口使用的记忆后端。
    
- 另一条评估线测试带记忆插件的 Agent 在实际任务中的表现。
    
- 可以将记忆能力与任务完成能力分开衡量。
    

GitHub： [MemTensor/OmniMemEval](https://github.com/MemTensor/OmniMemEval?utm_source=chatgpt.com)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub

+1

MemEval

类别：记忆效果与成本评估

用途： 比较记忆系统的回答效果及其资源成本。

特点：

- 可关注回答质量、记忆处理成本及 Token 消耗。
    
- 适合从准确性和运行成本两个角度比较方案。
    
- 实际指标及支持的方法需要以仓库当前实现为准。
    

GitHub： [ProsusAI/MemEval](https://github.com/ProsusAI/MemEval?utm_source=chatgpt.com)

## 3. RAG 整体评估 Benchmark

CRAG — Comprehensive RAG Benchmark

类别：端到端 RAG 问答

用途： 评估检索增强生成系统能否正确回答事实性问题。

特点：

- 覆盖多个知识领域、问题类型和不同时间跨度。
    
- 提供模拟搜索 API 和知识图谱查询 API。
    
- 可以检查答案正确性，以及是否存在遗漏或幻觉。
    

GitHub： [facebookresearch/CRAG](https://github.com/facebookresearch/CRAG?utm_source=chatgpt.com)

![](https://www.google.com/s2/favicons?domain=https://github.com&sz=32)

GitHub

RAGBench / TRACe

类别：RAG 上下文与答案质量

用途： 分析检索上下文是否有用，以及最终回答是否有依据。

特点：

- 可用于研究 RAG 流程中的检索错误和生成错误。
    
- 适合评估上下文相关性、答案质量及证据支持程度。
    
- RAGBench 是基准数据集，Ragas 则是可用于构建评估流程的工具，两者不应混为同一个项目。
    

GitHub： [explodinggradients/ragas](https://github.com/vibrantlabsai/ragas)

## 4. 如何选择和组合？

|评估目标|推荐组合|
|---|---|
|比较检索算法|BEIR|
|选择最佳 Embedding 模型|MTEB + BEIR|
|评估复杂问题检索|BEIR + BRIGHT|
|测试长期记忆能力|LongMemEval + LoCoMo|
|横向比较多个 Memory 系统|OmniMemEval 或 MemoryData|
|评估完整 RAG 应用|BEIR + CRAG + Ragas|

如果目标是比较 Hindsight、Mem0、Letta 和 Graphiti，我会优先采用 BEIR（底层检索）+ LongMemEval / LoCoMo（长期记忆）+ OmniMemEval（统一系统评估） 的组合。它既能观察检索是否准确，也能检验记忆是否真正有用。