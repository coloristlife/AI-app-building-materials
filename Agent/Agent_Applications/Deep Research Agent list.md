 大家平时经常听说的是 OpenAI、Gemini 或 Hebbia Matrix 这类高价商业产品，容易让人误以为没有开源方案。

实际上，“Deep Research Agent”在开源界已经非常成熟，而且**针对你这种“企业内部长文档精读 + 严格数据合规 + 自定义策略核对”的场景，开源自建反而比商业工具更合适**（商业工具通常把文档上传到第三方 SaaS，你们的“数据合规要求”这一关就过不去）。

开源方案主要分为**直接面向本地长文档的现成项目**，以及**适合拿来快速搭“矩阵核查”的通用 Agent 框架**两大类：

---

### 一、 最贴合你场景的开源项目：专为“长文档精读 / 本地私密文档”设计

这一类开源工具不是去搜公网网页，而是专门解决“**怎么像人类专家一样带着工具去翻阅厚重的内部 PDF/Word**”：

1. **`PageIndex`（GitHub: `VectifyAI/PageIndex`，MIT 协议）**
   * **特点**：这是目前开源界非常火的“无向量（Vectorless）、基于推理的文档检索框架”（Star 数接近 4 万）。
   * **核心原理**：正好就是我前面提到的“结构树导航”——它不切碎文档，也不依赖向量数据库，而是先把长文档解析成类似书籍目录的**层级树索引（Tree Index）**，然后让具备工具调用能力的大模型像人一样，沿着目录树一步步推理“该翻到哪一节哪一页去查”。
   * **部署方式**：支持纯本地模式（Local Mode），只需要配你们内部合规的大模型 API Key 就能跑，不需要买它的云服务，也没有向量库运维负担。
   https://github.com/VectifyAI/PageIndex

2. **`Local Deep Research`（GitHub: `LearningCircuit/local-deep-research`，MIT 协议）**
   * **特点**：主打**完全私有化与本地运行**的开源 Deep Research 工具，支持接入本地私有文档（Private Documents）以及私有部署的开源大模型（如 Ollama、llama.cpp）或合规云端 API。
   * **适用点**：如果你的安全架构文档绝不能出内网，它是现成能直接参考或部署的纯本地多步研究助手。
   https://github.com/xerj-org/xerj

3. **`RAGFlow`（GitHub: `infiniflow/ragflow`，开源）**
   * **特点**：它不仅有强悍的文档版面/表格解析能力，最新的 Agentic Harness（智能体底座）还支持把文档编译成“导航树 + 事实证据节点 + 本体图谱”，并由搜索智能体执行多轮查找、判断证据是否充足、决定何时停止，从而把无关段落过滤掉。

4. **`GPT Researcher`（GitHub: `assafelovic/gpt-researcher`，Apache-2.0 协议）**
   * **特点**：虽然以联网研究出名，但它原生支持 **`local` 模式**（通过 `DOC_PATH` 指定本地的 PDF、Word、Excel 文件夹）。底层内置了规划器（Planner）拆解任务、并行研究员（Researcher）交叉检索、审稿人校验并输出带精确引用的报告。
		https://github.com/assafelovic/gpt-researcher
---

### 二、 通用开源 Deep Research 编排框架（适合定制你们的“二维矩阵审计”）

商业工具（如 Hebbia Matrix）之所以贵，是因为它做了漂亮的表格 UI 和金融/法律工作流包装；但底层的“Agent 循环调用工具查文档”在开源界已经高度标准化，你可以直接用以下成熟框架来拼装：

1. **`DeerFlow`（GitHub: `bytedance/deer-flow`，字节跳动开源）**
   * 基于 LangGraph 打造的开源 SuperAgent 框架，原生自带主从 Agent 调度（并行跑多个子 Agent 分别查不同的控制族）、沙箱文件系统、记忆管理、以及 `SKILL.md` 技能扩展机制和 MCP 工具协议。你可以把“安全控制目录核对”做成一个专属 Skill 挂上去。
   https://github.com/bytedance/deer-flow

1. **`Open Deep Research`（GitHub: `langchain-ai/open_deep_research`）**
   * LangChain 官方开源的深度研究编排图（基于 LangGraph），代码结构非常清晰，支持自由替换底层的搜索工具和模型提供商（甚至可以直接把它的“网页搜索工具”替换成你们自己的“本地文档检索/翻页工具”）。
3. **`Tongyi DeepResearch`（GitHub: `Alibaba-NLP/DeepResearch`）**
   * 阿里通义团队开源的 Deep Research 模型与 Agent 框架，甚至直接开源了专门针对多轮工具调用、信息检索与推理微调过的 30B 参数级别模型（`Tongyi-DeepResearch-30B-A3B`），适合内网私有化部署。
   https://github.com/Alibaba-NLP/DeepResearch

---

### 三、 一个工程上的好消息：其实“手搓一个专用的文档 Deep Research Agent”成本极低

千万不要被“Deep Research Agent”这个听起来很高大上的名词吓到。

就像 `Claude Code` 启发了很多极简 Agentic RAG 项目那样——在你们这个**单文档（5–80 页）核查**的明确场景下，其实你**甚至不需要引入太重的外部大框架**。只要你手头有支持 Function Calling / Tool Calling 的大模型（现在几乎所有主流闭源和开源模型都原生支持），给 Agent 写 **4 个总共不到 150 行的 Python 工具函数**，它就已经是一个高精度的“文档 Deep Research Agent”了：

1. `get_document_outline()`：返回带页码的目录树和各节一句话摘要。
2. `read_section(section_id)`：读取某小节的完整原文（含 `[block_id]`）。
3. `search_document(keyword_or_regex)`：在文档里做全文搜索，返回命中片段前后的段落和所在章节。
4. `inspect_diagram(image_id)`：调多模态模型查看某张架构图的细节描述。

然后给 Agent 下达目标（比如：*“核查 OrderDB 是否满足《机密数据存储加密要求》，请使用上述工具主动翻阅相关章节和跨章节引用，找齐所有支持或冲突的证据后再给出结论”*）。

**开源自建的综合优势在于**：
* **零商业授权费**（只有大模型 Token 成本）；
* **数据完全可控**（文档保存在你们自己的 SQLite / 本地文件系统，只发往合规的模型端点）；
* **和你们的 YAML 控制目录无缝咬合**（商业 Deep Research 工具很难严格按你们自定义的 7 种状态枚举和引文坐标格式稳定输出）。