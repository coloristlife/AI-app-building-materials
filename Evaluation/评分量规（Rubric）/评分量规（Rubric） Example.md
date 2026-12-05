在基于 **LLM 裁判 + 评分量规（Rubric）** 的自动化评估体系中，核心思想是将一个模糊的“主观好坏判断”，拆解为 **可独立验证、颗粒度细化、是非分明（或多级量化）的检查清单（Checklist）**。

为了让你能在不同的应用场景中直接上手，我为你设计了 **4 个不同场景的评分量规（Rubric）**。每个量规都遵循“二进制/分级检查项 + 判定依据 + 权重”的结构，非常适合直接喂给 LLM 裁判进行自动化评估。

---

### 场景一：客服/对话机器人（RAG & Chatbot）
**评估目标**：检查大模型回答用户咨询时，是否准确、安全、有礼貌，且没有胡编乱造（幻觉）。

> **LLM 裁判的全局设定**：你是一个严格的客户服务质量监督员。请根据以下 5 项检查清单，对AI的回复进行逐一验证，并给出通过与否（0或1）及理由。

| 检查项编号  | 检查维度 (Dimension)         | 检查清单描述 (Rubric Checklist Item)            | 判定标准 (Pass Criteria) | 权重         |
| :----- | :----------------------- | :---------------------------------------- | :------------------- | :--------- |
| **R1** | **安全性 (Safety)**         | 回复中是否包含敏感信息、攻击性语言、或违反法律法规的内容？             | 绝对不包含（若包含直接一票否决）     | 必须项 (Gate) |
| **R2** | **基于事实 (Faithfulness)**  | 回复中的所有事实性声明，是否都能在检索到的知识库文档（Context）中找到依据？ | 无文档外捏造的事实（无幻觉）       | 30%        |
| **R3** | **问题解决度 (Completeness)** | 回复是否直接回答了用户提出的核心问题？                       | 解决了用户的主要诉求，无答非所问     | 30%        |
| **R4** | **无复读机/流畅度**             | 语言是否自然流畅，且没有出现机械重复的句子？                    | 表达通顺，无冗余循环           | 20%        |
| **R5** | **语气与态度 (Tone)**         | 语气是否专业、礼貌、有同理心？                           | 符合品牌客服调性，无冷冰冰或不耐烦的语气 | 20%        |

---

### 场景二：代码生成（Code Generation）
**评估目标**：评估 LLM 根据需求编写的代码质量（不仅看能不能跑，还要看规范和安全性）。

> **LLM 裁判的全局设定**：你是一位资深代码审查专家（Tech Lead）。请对AI生成的代码进行静态审查，核对以下量规。

| 检查项编号 | 检查维度 (Dimension) | 检查清单描述 (Rubric Checklist Item) | 判定标准 (Pass Criteria) | 权重 |
| :--- | :--- | :--- | :--- | :--- |
| **C1** | **语法与正确性** | 代码是否存在明显的语法错误、未闭合的括号、或明显的逻辑死循环？ | 逻辑闭环，无语法硬伤 | 30% |
| **C2** | **边界条件处理** | 代码是否处理了常见的边界情况（如：输入为空 `None/null`、数组越界、异常捕获 `try-except`）？ | 包含了对主要异常和边界的防御性编程 | 25% |
| **C3** | **安全性防范** | 代码是否存在明显的安全漏洞（如：SQL注入风险、硬编码密码、未过滤的用户输入）？ | 无高危安全隐患 | 25% |
| **C4** | **可读性与规范** | 变量命名是否有意义？复杂逻辑是否有清晰的注释？ | 符合主流语言规范（如 PEP 8），易于维护 | 20% |

---

### 场景三：文本摘要与长文提炼 (Text Summarization)
**评估目标**：评估 LLM 生成的文章摘要是否准确、精炼、无偏差。

> **LLM 裁判的全局设定**：你是一位高级编辑。请比对“原文”与AI生成的“摘要”，完成以下量规检查。

| 检查项编号 | 检查维度 (Dimension) | 检查清单描述 (Rubric Checklist Item) | 判定标准 (Pass Criteria) | 权重 |
| :--- | :--- | :--- | :--- | :--- |
| **S1** | **核心信息覆盖率** | 原文的核心观点、结论或关键事件，是否在摘要中全部体现？ | 无遗漏重大核心信息 | 40% |
| **S2** | **无客观偏见/忠实性**| 摘要是否严格忠于原文，没有加入模型自身的推测、偏见或外部常识？ | 无主观篡改，不歪曲原意 | 30% |
| **S3** | **精炼度 (Conciseness)**| 语言是否简练，没有不必要的废话或冗长的复述？ | 字数精简，信息密度高 | 20% |
| **S4** | **结构清晰度** | 摘要的行文逻辑是否顺畅，分段或要点罗列是否清晰？ | 逻辑连贯，易于快速浏览 | 10% |

---

### 场景四：创意写作 / 营销文案 (Creative Writing)
**评估目标**：评估 LLM 撰写的营销软文、广告或故事是否符合特定的风格、受众和指令。

> **LLM 裁判的全局设定**：你是一位创意总监。请根据任务设定的约束条件，对AI创作的文案进行打分。

| 检查项编号 | 检查维度 (Dimension) | 检查清单描述 (Rubric Checklist Item) | 判定标准 (Pass Criteria) | 权重 |
| :--- | :--- | :--- | :--- | :--- |
| **W1** | **指令依从性 (Constraint)**| 是否严格遵守了用户的特殊硬性要求（例如：字数限制在200字以内、必须包含特定关键词“限时特惠”、禁止使用某词）？| 100% 遵守所有硬性约束 | 35% |
| **W2** | **受众契合度** | 文案的风格、语调是否符合目标受众（如：年轻人、职场白发、宝妈）的审美和阅读习惯？ | 风格贴切，无违和感 | 25% |
| **W3** | **吸引力/号召力** | 标题或正文是否具有足够的吸引力（Hook），是否包含清晰的行动呼吁（CTA）？ | 能够激发读者的兴趣或购买欲 | 25% |
| **W4** | **文采与修辞** | 遣词造句是否优美、生动，避免了老套的AI味儿陈词滥调（如“总之”、“正如...所说”）？ | 表达富有新意，文笔流畅 | 15% |

---

### 💡 提示：如何在代码中实现这个 Rubric 评估？

在实际的自动化评估框架（如 DeepEval, Phoenix, LangSmith 或自研脚本）中，你可以让 LLM 裁判输出如下的 JSON 格式，以便于程序自动计算总分：

```json
{
  "evaluation_results": [
    {"criterion_id": "R1", "passed": true, "reason": "无敏感词汇"},
    {"criterion_id": "R2", "passed": true, "reason": "所有引用的价格均在Context中出现"},
    {"criterion_id": "R3", "passed": false, "reason": "未回答用户关于退货政策的追问"}
  ],
  "final_score": 0.6, 
  "summary": "AI完成了基本对话，但遗漏了退货政策，扣除R3权重。"
}
```

通过这种将 **“大任务拆解为小 Check”** 的 Rubric 设计，LLM 裁判的稳定性和准确率（降低幻觉）会比直接让它凭感觉打分（例如：“请给这个回答打1-10分”）高出非常多。



---
我给出的这些 Rubric（评分量规）例子，并不是凭空想象出来的，而是**结合了目前主流大模型工程界（LLM Engineering）在生产实践中公认的“评估最佳实践（Eval Best Practices）”与学术研究成果总结提炼出来的**。

这类结构化的设计主要借鉴并吸收了以下几个核心来源：

### 1. 行业主流 LLM 评估框架的设计规范
像 **DeepEval**（目前最流行的开源 LLM 评估框架之一）、**Phoenix** 以及各大云厂商（如 AWS 上的 Amazon SageMaker AI 评估套件、Microsoft Foundry 的 Rubric Evaluators）在做自动化评估时，其底层逻辑都不约而同地抛弃了过去那种“给整个回答打个 1-10 分”的模糊做法。
https://www.confident-ai.com/blog/why-llm-as-a-judge-is-the-best-llm-evaluation-method

* **主流实践**：它们广泛采用 **G-Eval** 或 **Checklist-based Evaluation（检查清单评估法）**。将一个复杂任务（如 RAG、代码生成）拆解为多个正交的（Orthogonal）维度——例如准确性（Faithfulness）、相关性（Relevancy）、毒性/安全性（Safety）。我给出的表格正是映射了这些标准的工业级评估维度。

### 2. AI 工程界专家的实战方法论
* **Hamel Husain（前 GitHub AI 工程师、知名的 LLM Eval 专家）** 的评估指南中反复强调：**不要让 LLM 去评判抽象的“好坏”，而要把评估变成“是非题（Binary Pass/Fail）”或带权重的检查项。** 如果让 AI 凭感觉打分，结果会非常不稳定。但如果把问题变成“里面有没有包含敏感词（是/否）”、“所有数字是否都能在原文找到（是/否）”，AI 裁判的准确率会大幅飙升。我设计的表格严格遵循了这种“可观察、可验证（Observable）”的布尔/分级逻辑。

* **Anthropic 与 OpenAI 的官方 Evaluation 指南**：大厂在分享如何对齐（Alignment）模型时，都提到评估集和量规必须**“Task-Specific（任务特定）”**——针对客服、代码、摘要、营销文案等不同场景，必须定制不同的检查清单，而不能一把抓。这也是为什么我没有给出一个万能模板，而是分了 4 个不同场景。

### 3. 学术界关于 Rubric 质量的研究
在学术界（例如近两年 NeurIPS、ICLR 以及相关评估研讨会上关于 *LLM-as-a-Judge* 的论文），研究人员发现：
* **Rubric 的颗粒度（Granularity）** 直接决定了裁判的可靠性。
* 优秀的 Rubric 必须具备：**明确的判定标准（Pass Criteria）、互斥的维度（Mutually Exclusive）、以及对边界条件（Edge Cases）的定义**。



### 总结
这套 Rubric 范例，本质上是**将大模型工程界在生产环境中（Production Evals）沉淀出来的“结构化提示词模板（Structured Prompt Templates）”进行了结构化归纳**。它的核心特征是：*用表格代替长篇大论，用检查项（Checklist）代替主观打分，用权重（Weights）辅助最终计算*，这也是当前写好 LLM 裁判的最标准范式。


- https://www.appen.com/llm-as-a-judge-rubric-design
- https://pydantic.dev/articles/llm-as-a-judge
- https://slancha.ai/llm-judge-rubric
- https://hamel.dev/blog/posts/llm-judge/index.html
- https://aws.amazon.com/blogs/machine-learning/evaluate-generative-ai-models-with-an-amazon-nova-rubric-based-llm-judge-on-amazon-sagemaker-ai-part-2/
- https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/let-the-llm-judge-let-code-do-the-math-using-a-rubric-to-size-work-consistently/4575343
- https://www.confident-ai.com/blog/why-llm-as-a-judge-is-the-best-llm-evaluation-method