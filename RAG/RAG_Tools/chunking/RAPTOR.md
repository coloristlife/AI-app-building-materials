

https://github.com/parthsarthi03/raptor


**RAPTOR** 最早是斯坦福大学团队在 2024 年发表的一篇论文（*Recursive Abstractive Processing for Tree-Organized Retrieval*），论文发表的同时，**作者就把官方代码开源了**。

不过在实际工程里，现在除了直接跑官方论文代码，**更省事的用法是直接用集成了 RAPTOR 的成熟开源 RAG 引擎**。下面按“最省事 $\rightarrow$ 最灵活”给你梳理一下可以直接用的开源项目：

---

### 1. 官方开源实现：`parthsarthi03/raptor`（论文原版代码）
如果你想看最原汁原味的底层逻辑（嵌入 $\rightarrow$ UMAP 降维 + GMM 高斯混合模型聚类 $\rightarrow$ LLM 递归总结建树），可以直接拉取作者的官方 GitHub 仓库：

* **开源地址**：GitHub 搜索 `parthsarthi03/raptor`
* **怎么用**：目前主要是克隆仓库安装依赖后调用（暂无官方 PyPI 一键 `pip install raptor` 的标准包）：
  ```bash
  git clone https://github.com/parthsarthi03/raptor.git
  cd raptor
  pip install -r requirements.txt
  ```
  ```python
  import os
  from raptor import RetrievalAugmentation

  os.environ["OPENAI_API_KEY"] = "你的Key"
  RA = RetrievalAugmentation()

  # 1. 把长文档喂进去建树
  with open('sample.txt', 'r') as file:
      RA.add_documents(file.read())

  # 2. 提问检索
  answer = RA.answer_question(question="你的问题")
  ```
* **⚠️ 注意**：这是一个偏学术论文的参考仓库，里面的某些依赖版本（比如旧版 `sentence-transformers`）在新版 Python 环境里偶尔会报依赖冲突，需要手动升级对应依赖包。

---

### 2. 生产级开箱即用（不用自己写聚类代码）：`RAGFlow`
如果你不想自己折腾聚类算法和调试 Python 依赖，想直接在业务知识库里体验 RAPTOR，**最推荐的开源工具是 RAGFlow**（国内团队 InfiniFlow 开源的知名 RAG 引擎）。

* **怎么用**：RAGFlow 把 RAPTOR 做成了一个**网页端的可视化开关**。你在后台创建知识库时，只需要勾选 **`Use RAPTOR to enhance retrieval`**，上传 PDF/Word 文档后，系统就会在后台自动帮你跑完递归聚类和分层摘要建树，还支持大文档处理中断后的断点续建。
* 它甚至在后续版本（如 v0.26）中还持续对 RAPTOR 的底层算法做过专门升级，比自己拿论文源码改稳得多。

---

### 3. 开发者魔改模板：`LangChain` 官方 Cookbook（⚠️避坑 LlamaIndex 旧包）
如果你想把 RAPTOR 的逻辑集成到自己的 Python 代码框架里：
* **推荐看 LangChain 官方示例**：LangChain 官方仓库里有一份非常清晰的开源 Notebook（`langchain-ai/langchain` 仓库下的 `cookbook/RAPTOR.ipynb`），完整演示了怎么用 `umap` + `scikit-learn` + `LangChain` 几十行代码手搓一棵 RAPTOR 树，非常方便按自己的模型（比如换成 DeepSeek、本地 Ollama）去魔改。
* **⚠️ 避坑提示**：网上很多早期教程会教你用 `pip install llama-index-packs-raptor`（LlamaIndex 的 RAPTOR 插件包），但目前这个包在 PyPI 上**已经被官方正式标记为 DEPRECATED（废弃且停止维护）**了，新项目不建议再踩这个坑。

---

### 💡 顺便提一句：刚才提到的 `PageIndex` 也是开源的！

上一条里和你提到的另一种“顺着文档天然目录建树”的思路——**PageIndex**，同样是完全开源的，而且在 GitHub 上非常火（目前已超过 4 万 Star）：
* **开源仓库**：`VectifyAI/PageIndex`（Python 版），支持 `pip install pageindex` SDK，甚至还开源了可直接给 Claude / Cursor 等 Agent 调用的 MCP Server（`VectifyAI/pageindex-mcp`）。

### 总结：怎么选？
* **文档零散、没啥规律的标题目录**（比如一堆新闻、网页、杂乱笔记）：选 **RAPTOR** 思路 $\rightarrow$ 不想写代码直接部署开源的 **RAGFlow** 点开开关；想自己写代码直接抄 **LangChain `RAPTOR.ipynb`**。
* **文档结构极其严谨**（比如几百页的 PDF 财报、法律合同、招股书、技术手册）：强烈建议直接去 GitHub 看开源的 **`VectifyAI/PageIndex`**，它不乱切块、不靠聚类瞎猜，直接顺着“章-节-页”目录推理翻书，效果往往更精准。


----
下面是一段整理好的完整总结，逻辑紧凑、客观准确，你可以直接复制粘贴使用：

---

**关于 RAPTOR 方案的主要缺点总结**

RAPTOR（递归抽象树组织检索）虽然擅长回答“整本书/多篇文档讲了什么”这类宏观总结问题，但在实际工程落地（尤其是需要严谨溯源、精确检索和稳定输出的场景）中存在以下明显缺点：

1. **构建成本高、耗时长**：建索引时除了计算向量，还需进行多轮聚类，并在树的每一层反复调用大模型生成摘要，导致 Token 费用成倍增加、处理速度慢。
2. **输出不稳定、可复现性差**：受聚类算法对文本微小变动的敏感性以及大模型生成随机性的影响，相同文档每次建树后的层级结构和摘要内容都可能不一致，无法满足审计或高严谨度系统对“结果可重复”的要求。
3. **摘要节点难以溯源，无法直接作为原话证据**：虽然树的最底层（叶子节点）保留了原文块，但只要检索命中上层摘要，由于它是将全篇不同页码、语义相近的片段混在一起总结出来的，既不是原文（不能直接当证据引用），也无法对应单一页码，必须回溯底层节点重新核对；且原版实现默认不自带 PDF 页码与位置元数据追踪。
4. **破坏文档原有的“章-节-条款”天然结构**：RAPTOR 按“语义相似度”跨页、跨章节强行聚类，打乱了文档原本的线性逻辑和层级隶属关系，容易将某个条款的“前置条件”“适用范围”或“例外声明”剥离出去。
5. **精确细节与参数检索性价比低（容易被摘要干扰）**：尽管底层叶子节点保留了原文细节，但在有限的检索长度（Token Budget）内，上层抽象摘要会与底层原文块竞争排名名额，容易挤占具体数字、版本号、专有名词等细节碎块的召回空间；若采用自顶向下的树遍历模式，一旦上层摘要抹平了关键参数，检索时也很容易漏掉对应分支。
6. **不支持轻量级增量更新**：知识库中只要修改、新增或删除少部分内容，就可能改变原有聚类分布，往往需要大面积重新聚类并重新调大模型生成摘要，维护成本极高，不适合高频更新的动态文档。
7. **存在误差逐层放大（幻觉累积）风险**：底层生成摘要时一旦出现理解偏差或漏掉关键限定词（如否定词、特定条件），在向上一层层递归总结的过程中，这种错误或失真会被不断放大。
8. **官方开源实现工程化程度有限**：原版开源代码偏向论文研究验证，缺少文档版面解析、混合检索（如 BM25 关键词精确匹配）、精细权限控制等生产级 RAG 必备能力，直接落地仍需大量工程二次开发或依赖第三方平台集成。

**一句话结论**：RAPTOR 本质上是为“跨段落宏观语义总结”设计的重型方案，并不适合对**原文证据溯源、精确数字/条款匹配、低成本以及结果确定性**有严格要求的核心业务流程。

