https://docs.cognee.ai/guides/truth-subspace-reranking

让已完成的会话所学到的知识，演变成一种重塑未来检索排序的信号——无需重新摄取或重新嵌入。

---

## 什么是 Truth-Subspace Reranking（真理子空间重排）？

在 Cognee 的记忆架构中，**真理子空间重排（Truth-Subspace Reranking）** 是一项高级功能。它允许系统将通过会话蒸馏（Session Distillation）沉淀下来的“经验教训（`session_learnings`）”编译成**质心（Centroids）**与**槽位（Slots）**（即所谓的真理子空间锚点）。

当后续系统再次执行检索时，这些锚点可以用来对检索结果进行**对齐（Align）**和**重排（Rerank）**，从而让真正符合历史习得“真理（Truth）”或修正后规则的记忆排在最前面。

---

## 核心工作原理

1.  **会话蒸馏生成教训**：
    当用户或智能体通过多轮对话产生有效指导、纠错或规则时，`improve(session_ids=[...])` 会将其蒸馏并标记为 `session_learnings`。
2.  **构建真理子空间锚点**：
    当你开启 `build_truth_subspace=True` 运行 `improve()` 时，Cognee 会从这些 `session_learnings` 中编译出对应的真理子空间锚点（Centroids & Slots）。
3.  **检索时的重排（Hybrid Reranking）**：
    在后续的召回过程中，系统不仅依赖常规的图谱和向量相似度，还会利用这些真理子空间锚点对候选结果进行混合重排（Hybrid Reranking），确保纠错后的“新真理”能够覆盖过时的旧记忆。

---

## 如何在代码中启用它？

真理子空间重排默认是关闭的（opt-in），你需要通过以下两个步骤来启用它：

### 1. 在改进（Improve）阶段构建真理子空间
当你在会话结束后桥接记忆时，显式将 `build_truth_subspace` 设置为 `True`：

```python
await cognee.improve(
    dataset="product_docs",
    session_ids=["chat_session_01", "chat_session_02"],
    build_truth_subspace=True, # 开启真理子空间构建
)
```
*注：该阶段是可选的（opt-in），且仅在提供了 `session_ids` 时才会生效。*

### 2. 在检索（Recall/Search）时应用真理加权
在后续检索配置中，激活真理子空间重排以及反馈加权（Feedback weighting）：

*(注：根据 Cognee 官方版本更新，默认的真理/反馈影响力保持为 0.0，你需要通过配置参数或环境变量如 `DEFAULT_FEEDBACK_INFLUENCE` 给予其非零的影响权重以激活该特性。)*

---

## 它的核心优势是什么？

*   **无需全量重新摄取（No Re-ingestion）**：它纯粹利用会话中学到的知识动态调整排序，不需要把源文档全部重新解析和重新嵌入。
*   **解决知识冲突（Conflict Resolution）**：当图谱中存在过时事实（例如旧文档说“A产品不支持X功能”，但在会话中已经被纠正为“最新版本已支持X功能”），真理子空间重排能够通过学习到的“真理方向”把纠错后的知识权重拔高，压制过时的错误记忆。

# 构建真理子空间锚点（Centroids & Slots）

在 Cognee 中，**“构建真理子空间锚点（Centroids & Slots）”** 听起来很学术，但它的核心目的非常务实：**把对话中零散的、修正过的“新认知（经验教训）”打包成一套数学坐标，用来在未来纠正搜索结果，防止 AI 被过时的旧知识误导。**

我们可以用通俗的语言、分步骤来彻底拆解这句定义里的每一个概念：

---

### 1. 什么是 `session_learnings`（会话教训）？
回顾一下前面的内容：当用户和 AI 进行多轮对话，或者纠正了 AI 的某个错误时（例如：用户说：“*注意，我们现在不推 A 产品了，全面改推 B 产品*”），Cognee 会通过会话蒸馏（Session Distillation），把这种“订正”或“新规则”提炼成一段段精炼的课程文档，并打上 `session_learnings` 的标签。
* 这些 `session_learnings` 就是**原材料**。

---

### 2. 什么是“真理子空间锚点（Centroids & Slots）”？
光有文字形式的教训还不够高效。为了让检索系统在海量图谱中快速判断一条搜索结果是否符合这些“新真理”，Cognee 会在后台把这些文本**“编译”**成空间数学模型：

* **Centroids（质心）**：
  把多条同类型的“教训”在向量空间里聚类，计算出一个“中心点”。这个中心点就代表了这一类“新认知”在多维语义空间里的**核心方向**（例如：“全面改推 B 产品”这个新方向的语义中心坐标）。
* **Slots（槽位）**：
  将这些认知细化拆解成不同的属性槽位（比如产品线=B产品、状态=推广中），用来精准对齐。

当你开启 `build_truth_subspace=True` 运行 `improve()` 时，Cognee 就会自动在后台完成这个“编译”动作，生成这套锚点。

---

### 3. 它是如何工作的？（一个具体的生活化例子）

假设你的知识图谱里有一本旧产品手册，里面写着：“*公司主要产品是 A*”。
但在最近的几次客服聊天（会话）中，客户和员工反复确认：“*A 已经停产了，现在全线主推 B*”。这些对话被蒸馏成了 `session_learnings`。

1. **当你没有开启真理子空间重排时**：
   当新用户问：“你们现在主推什么产品？”时，系统去图谱里搜，发现旧手册（A）和新对话（B）的分数差不多，大模型可能会糊涂，甚至把过时的 A 产品推荐给用户。
2. **当你开启了 `build_truth_subspace=True` 之后**：
   * 系统通过 `improve()` 把“改推 B 产品”编译成了**真理子空间锚点（Centroids & Slots）**。
   * 当用户再提问时，混合检索器（Hybrid Retriever）会启动**重排（Reranking）**：它会拿候选结果去和这个“真理锚点”做数学上的对齐。
   * **结果**：系统发现关于“B 产品”的记忆方向与真理锚点高度吻合，于是强行把它的排名往上提（加权），把过时的 A 产品压下去。

---

### 总结
这句话的意思就是：**通过 `improve(build_truth_subspace=True)`，Cognee 把会话里学到的正确规则和纠错经验，提炼并数学化成了高维空间的“方向标（质心与槽位）”。在未来的每一次搜索中，系统都会用这个方向标去校准、对齐和重新排序搜索结果，确保最新的“真理”压倒过时的旧知识。**

----
# 深入解析 Truth-Subspace Reranking（真相子空间重排序）：让过往经验重塑检索顺序

> **💡 官方文档索引提示**：在深入探索之前，建议您通过此链接获取完整的文档索引以发现所有可用页面：https://docs.cognee.ai/llms.txt

**Truth-Subspace Reranking（真相子空间重排序）** 是一项旨在让已完成的会话通过与学习到的“真相”方向进行重排序，从而重塑检索顺序的创新机制。

> **⚠️ 核心提示**
> **这是一个实验性、需主动开启且默认关闭的功能。** 只有在您构建了子空间并传入 `use_truth_weight=True` 时，真相子空间重排序才会运行。如果保持关闭，系统的检索行为将与之前完全一致。

真相子空间重排序能够将已完成会话中*学习到的经验*转化为一种信号，用于重塑未来的检索顺序——您无需为此重新摄取数据或重新进行数据嵌入（re-embedding）。

当一个会话的内容被提炼到 `session_learnings`（会话学习）节点集后，Cognee 会从这些经验教训中构建一小部分**锚点向量（anchor vectors）**（即所谓的“真相子空间”），将每个数据块（chunk）投影到这些向量上，并将生成的**对齐坐标（alignment coordinates）**存储在图节点上。在进行查询时，**混合检索器（hybrid retriever）**会读取这些坐标，并促使数据块的排名向该会话所教导的、更具价值的方向靠拢。

---

## 1. 真相子空间（Truth Subspace） vs 重排序（Reranking）

这两个术语代表的是**同一个功能的两个组成部分**，而不是两个非此即彼的替代方案：

*   **真相子空间（Truth subspace）**是*学习到的结构*——由会话提炼出的 `session_learnings` 构建出的一小部分锚点向量（系统最多提供 `k = 8` 个确定性的质心槽位）。它是离线的，通过调用 [`improve(..., build_truth_subspace=True)`](/core-concepts/main-operations/improve) 一次性构建完成。
*   **真相子空间重排序（Truth-subspace reranking）**是*查询时的过程*。它读取上述结构，并对检索候选对象进行重新排序。在 `HYBRID_COMPLETION` 搜索中，可以通过开启 `use_truth_weight=True` 为每次查询激活此功能。

总而言之，您只需构建一次子空间（并在新会话添加新知识时进行重建）；然后在您选择开启该功能的查询中，系统就会根据该子空间进行重排序。因为在子空间存在之前，重排序没有任何参考依据，所以“构建步骤”永远是第一步。

**在开始操作之前，请确保：**

*   已完成 [快速入门（Quickstart）](/getting-started/quickstart) 以及 [自我改进快速入门（Self-Improvement Quickstart）](/guides/self-improvement-quickstart)。
*   拥有一个现有的数据集，并且至少有一个已提炼出经验教训的会话（通过传入 `session_ids` 调用 [`improve()`](/core-concepts/main-operations/improve) 实现）。
*   确保 [大模型提供商（LLM Providers）](/setup-configuration/llm-providers) 已正确配置（因为构建过程需要对锚点和数据块进行嵌入）。

---

## 2. 它是如何工作的？

该功能使用了**两个存储库，它们分别承担两种截然不同的角色**：

| 存储库 | 它保存了什么 | 何时构建 | 何时读取 |
| :--- | :--- | :--- | :--- |
| `TruthAnchor` 向量集合 | 每一条被系统接受的经验对应一行；它的向量嵌入就是一个*真相方向*。 | 会话结束后的构建期 | 查询时 → 提供该查询的坐标 |
| 数据块节点上的 `truth_alignment` 属性 | 每个数据块与每个活跃锚点之间的余弦相似度（cosine）。 | 会话结束后的构建期 | 查询时 → 提供每个候选数据块的坐标 |

重排序的最终得分基于这两者的**一致性（agreement）**，并根据查询本身与每个锚点对齐的强烈程度进行加权。如果一个数据块与“当前查询关心的锚点”高度一致，那么它的排名就会提升；如果一个数据块没有存储坐标，它将保持原样（处于中立状态）。这意味着，**该功能永远不会对未评分的内容进行惩罚。**

> **💡 存储机制提示**
> 这些坐标存在于**图节点（graph node）**上（这是一种成本极低的逐属性写入操作，无需重新进行嵌入），这与 `feedback_weight` 的存储方式如出一辙。重排序器只需为候选数据块执行一次小规模的批量查找即可获取它们。

---

## 3. 实战代码演示

### 第一步：构建真相子空间

运行 `improve()` 并设置 `build_truth_subspace=True`。在提炼出该会话的学习经验后，此操作将构建 `TruthAnchor` 集合，并将 `truth_alignment` 坐标写入数据集中的每一个数据块。

```python theme={null}
import cognee
from cognee import SearchType

DATASET = "my_project"

await cognee.improve(
    dataset=DATASET,
    session_ids=["my_session"],
    build_truth_subspace=True,   # 主动开启；默认为 False
)
```

### 第二步：开启真相权重进行检索

在执行 `HYBRID_COMPLETION` 搜索时，通过 `retriever_specific_config` 参数传入 `use_truth_weight=True`。如果省略该参数（或设为 `False`），系统将返回精确的基线排序结果。

```python theme={null}
results = await cognee.search(
    query_text="How should I prepare my morning drink at home?",
    query_type=SearchType.HYBRID_COMPLETION,
    datasets=[DATASET],
    retriever_specific_config={"use_truth_weight": True},
)
print(results)
```

对于同一个查询，开启与关闭 `use_truth_weight` 会返回相同的候选对象，但它们的**排序将截然不同**——与会话学习经验一致的数据块排名将会上升。

---

## 4. 与反馈循环（Feedback Loop）的关系

真相子空间重排序是 [反馈系统（Feedback System）](/guides/feedback-system) 的*第二种*互补信号：

*   **`feedback_weight`**：这是从会话评分中学习到的“逐元素（per-element）标量”。它通过 `feedback_influence` 影响图检索器/三元组检索器（graph/triplet retrievers）。您可以通过设置 `DEFAULT_FEEDBACK_INFLUENCE`（例如 `0.1`）来激活它；将其设为 `0.0` 即可恢复为先前的基线。
*   **`truth_alignment`**：这是从提炼的经验中学习到的“逐数据块（per-chunk）几何信号”。它通过 `use_truth_weight` 影响**混合（hybrid）**检索器的数据块通道。

在默认情况下，这两种机制均处于关闭（或中立）状态，且都以相同的方式存储在图节点上。

---

## 5. 何时应该使用它？

当以下**所有**条件都满足时，您可以大胆尝试真相子空间重排序：

*   您拥有已完成的会话，且其提炼出的 `session_learnings` 编码了您希望未来检索能够遵循的持久偏好或优先级（例如特定的领域风格、首选的信息来源或反复出现的知识修正）。
*   您使用 [`SearchType.HYBRID_COMPLETION`](/guides/search-basics) 进行检索——因为子空间目前仅对混合检索的数据块通道进行重排序。
*   当新会话增加新的经验后，您可以重新构建子空间，以保持锚点始终是最新的。

相反，当目前还没有提炼出任何学习经验时，当您使用的是非混合检索器时，或者当您需要绝对确定性的基线排序时，请跳过此功能。由于该功能处于实验阶段，且尚未经过自动化质量测量的验证，请保持其“按需开启”的状态，并在业务依赖它之前，先在您自己的数据上评估其效果。

---

## 6. 参数详解与常见问题排查

### ⚙️ 核心参数
*   **`improve(..., build_truth_subspace=True)`** — 需主动开启的构建阶段。在经验提炼后运行；读取 `session_learnings`，更新/插入（upserts）`TruthAnchor` 行，并写入各个数据块的 `truth_alignment` 坐标。默认值为 `False`。
*   **`search(..., retriever_specific_config={"use_truth_weight": True})`** — 为 `HYBRID_COMPLETION` 启用数据块通道的重排序。默认值为 `False`。
*   **`DEFAULT_FEEDBACK_INFLUENCE`** （环境变量，默认值为 `0.0` 即关闭） — 当设置为大于 `0` 的值（如 `0.1`）时，将激活独立的 `feedback_weight` 循环；设为 `0.0` 则保持原有基线。

### 🔧 常见问题排查
*   **排序没有任何变化** — 请确认 `build_truth_subspace=True` 已经运行，并报告了非零的锚点或评分节点数量，同时确认该会话确实生成了 `session_learnings`。如果完全没有锚点，重排序操作等同于无操作（no-op）。
*   **所有候选对象的排名都一样** — 请注意，在当前的 MVP（最小可行性产品）版本中，子空间仅对**混合（hybrid）**数据块通道进行重排序；实体的顺序不受任何影响。
*   **构建期间出现大语言模型（LLM）/向量嵌入（embedding）错误** — 构建过程需要对锚点和数据块文本进行向量嵌入；请验证您的模型提供商配置是否正确。详情参考 [LLM Providers](/setup-configuration/llm-providers)。

---

## 7. 补充信息与高级探索

*   本功能附带了一个可运行的端到端指南，位于 `examples/guides/truth_subspace_reranking.py`。该脚本完全基于公开的 API 构建，它摄取了一个小型的双主题语料库（咖啡 vs. 茶），将两个会话的学习内容记忆到 `session_learnings` 节点集中，构建子空间，然后运行同一个极具歧义的查询两次（先传入 `use_truth_weight=False`，然后传入 `True`）——同时打印两次的检索上下文，让您直观地看到重新排序的效果。
*   如果您想探索排序底层的工作机制，可以在我们的 [GitHub](https://github.com/topoteretes/cognee/blob/dev/examples/advanced_guides/truth_centroid_slots_demo.py) 上找到一个高级脚本。基础指南仅展示顺序的变化，而这个高级脚本会打印出那些确定性的质心槽位（centroid slots）的真实面貌——包括每个槽位的计数和轮次（epoch）、最近被接受的学习经验，以及存储在每一个 `DocumentChunk` 节点上的 `truth_alignment` 坐标。随后，脚本会添加第二批经验并重新构建，这样您就能观察到随着新经验的到来，锚点和轮次发生的变化。该脚本通过一些非公开的内部 API（如 `load_centroids`、`get_node_truth_state`、`align.cosine`）来读取这些数据，因此请将其视为探索内部运作机制的窗口，而不是用于构建您应用的标准模式。

> **⚠️ 关于 MVP 版本的提醒**
> 当前的 MVP 版本仅对混合数据块通道进行重排序，且尚未经过自动质量测量的验证。在您评估了其对自身数据的影响之前，请保持该功能为按需手动开启。

---

## 📚 扩展阅读
*   **[Self-Improvement Quickstart（自我改进快速入门）](/guides/self-improvement-quickstart)**：通过 improve() 连接并丰富系统记忆。
*   **[Feedback System（反馈系统）](/guides/feedback-system)**：了解互补的、针对每个元素的反馈信号机制。
*   **[Improve（改进操作）](/core-concepts/main-operations/improve)**：深入了解构建真相子空间的核心操作。



# 用户的反馈（Feedback） 与真理子空间重排
----
在 Cognee 的架构中，**用户的反馈（Feedback）** 与**真理子空间重排（Truth-Subspace Reranking）** 并不是孤立的两个功能，它们之间是 **“信号源”与“执行引擎”**的关系。

简单来说：**用户的反馈决定了“什么是真理”，而真理子空间负责“把这个真理变成数学公式去影响未来的排序”。**

我们可以通过这套机制在底层的 **3 个核心协同步骤**，来理解用户反馈是如何一步步影响最终的重排结果的：

---

### 第一步：反馈作为“真理的守门员”（Distillation Gating）

当运行 `improve(session_ids=[...])` 把会话转化为长期记忆时，并非所有的聊天记录都能变成“真理”。用户反馈在这一步起到了**一票否决**或**保驾护航**的作用：

*   **负面反馈（有害拦截）**：
    如果在某次会话中，AI 总结出了一条规则，但用户对这个回答点了“踩（负评）”，或者标记其为有害（Harmful）。那么在“会话蒸馏（Session Distillation）”阶段，**这条内容会被直接拦截剔除**。它绝对不可能变成 `session_learnings`，也就永远无法进入真理子空间。
*   **正面反馈（信任通行证）**：
    如果用户对某个纠错或新规则给予了高分好评，系统会赋予它极高的置信度（Confidence）。这使得该条经验能够顺利通过审核门槛，被提取为高质量的 `session_learnings`。

### 第二步：将受好评的经验“编译”进真理子空间

那些凭借**用户的正面反馈**成功闯关、变成 `session_learnings` 的内容，在开启 `build_truth_subspace=True` 后，才会被送进编译器。

*   Cognee 会提取这些受好评的正确经验，将它们聚类并转化为真理子空间中的**质心（Centroids）和槽位（Slots）**。
*   可以说，**真理子空间锚点的坐标，就是由用户一次次的好评反馈在数学空间中“雕刻”出来的。**

### 第三步：检索时的“双轨加权效应”（Dual-Scoring Reranking）

当未来发生新的搜索时，用户的历史反馈会通过**两条轨道（双管齐下）**共同对搜索结果进行重排，形成叠加威力：

*   **轨道 A：直接的 `feedback_weight`（基础惩罚/奖励）**
    正如我们之前讨论的，如果某篇旧文档（如 A 产品）曾经因为给出错误答案被用户打了差评，它自身附带的 `feedback_weight` 已经被扣得极低。
*   **轨道 B：真理子空间对齐（宏观纠偏）**
    候选结果还会被拿去和真理子空间锚点（由好评经验编译而成）计算距离。此时，那些代表最新正确方向的节点，会获得极高的**对齐分数（Alignment Score）**。

**最终结果的诞生**：
系统在重排时，会将【基础向量相似度】+【节点自身的 `feedback_weight`】+【真理子空间的对齐得分】综合起来。
这样一来，**那些被用户“踩”过的过时旧文档，既在轨道 A 被扣了分，又在轨道 B 偏离了真理方向，最终被狠狠压制到了最底层**；而代表最新正确认知的记忆则会脱颖而出。

---

### 💡 总结成一句话
**用户反馈是“评委”，真理子空间是“执法者”。** 用户通过点赞/点踩选出了哪些会话值得学习；系统则把这些被选中的会话编译成真理锚点，用这套锚点去规范、重排以后所有的搜索结果。



# 用户反馈是必须的吗
**直接回答：不是必须的。** 

在 Cognee 中，显式的用户操作反馈（比如点击“赞/踩”或给出 1-5 星的评分）**并非**真理子空间重排的绝对前提条件。

虽然我们上文用“点赞/点踩”作为最直观的例子，但即使完全没有这些显式的反馈点击，真理子空间重排依然可以通过**“自然语言对话内容”**来独立运作。

以下是它在没有显式反馈时，依然能提取真理并进行重排的底层逻辑：

### 1. 自然语言本身就是一种“隐性反馈”
在日常对话中，用户往往会直接用语言进行纠错或下达新规则，例如：
* *用户：“你刚才给的代码不对，从今天起，我们团队全面改用 Python 3.10，不再使用 3.8。”*
* *AI：“好的，我已经了解。”*

在这个多轮会话中，用户**没有点击任何反馈按钮**，但 Cognee 的会话蒸馏（Session Distillation）引擎在后台扫描这组聊天记录时，强大的大语言模型（LLM）能够读懂这段对话的语义，并将其提取为一条明确的“指导意见（Guidance）”。

### 2. 置信度门槛（Confidence Gate）的自我裁定
系统在蒸馏会话时，判断一条内容能否成为 `session_learnings`（真理原料）的规则是：
> *“只有当它没有被评价为有害（Not rated harmful），并且其置信度（Confidence）通过蒸馏门槛时，指导意见才符合条件。”*

这意味着：
* 只要这条对话**没有明确的差评**（没被标记为有害）。
* 并且大模型在扮演“策展人（Curator）”审查这段对话时，认为用户的指令**非常清晰、毫无歧义**（即赋予极高的置信度）。
* 它就可以顺利通过审核，转化为一节持久化的课程文档（`session_learnings`）。

### 3. 继续编译与重排
一旦这条从自然语言中提炼出来的规则变成了 `session_learnings`，后续开启 `build_truth_subspace=True` 时，系统照样会把它编译成“真理子空间锚点（Centroids & Slots）”。
在未来的搜索中，系统依然会用这个“Python 3.10”的新坐标去压制关于“Python 3.8”的过时记忆。

---

### 总结
* **显式反馈（点赞/点踩）** 是真理子空间的**“加速器和安全阀”**。好评能保送知识，差评能一票否决，还能直接修改底层图谱元素的 `feedback_weight`。
* **自然语言纠错** 是真理子空间的**“内容发掘机”**。只要你在聊天中明确地定下规矩、说出了新的事实，即便你不点赞，Cognee 也能通过智能蒸馏，把它变成塑造未来排序的“新真理”。