
https://deepeval.com/blog/introducing-jev-as-a-judge

JevEval 是一个由 Jev 驱动的自定义 LLM 评估指标，它能将明确的问题和经过校准的概率转化为确定性的分数。

---

### 第一作者

昨天，我们在 DeepEval 中引入了 Jev 以及它背后的理念：语言任务应该交给大模型，而有边界的决策应该交给专门为“做决定”而构建的模型。

今天，我们将这一理念向前推进了一步，推出了 **JevEval**——这是一个自定义评估指标，其中的 Jev 不再隐藏在其他人的指标背后。你可以自己编写决策点，由 Jev 通过校准后的概率来回答它们，然后 DeepEval 使用固定的数学公式将这些回答转化为分数。

这就是 Jev-as-a-Judge：没有生成的判决结果、没有 JSON 恢复、也没有要求大模型凭空捏造一个 1 到 10 之间数字的提示词。

---

### 自定义“LLM-as-a-Judge”的问题所在

大多数自定义的 LLM-as-a-Judge 指标都以这样一句话开始：
> *“确定响应是否有帮助、准确且完整。”*

这句话被传递给大模型，模型必须在单个生成步骤中解释标准、决定什么重要、给出分数，通常还要解释原因。

这很方便，但它隐藏了太多东西：
* 对于这个测试用例，“有帮助”到底意味着什么？
* 准确性比完整性更重要吗？
* 0.71 的分数意味着什么，为什么同样的响应在下一次运行中获得了 0.66？

问题不在于大模型读不懂响应，而在于我们要求“生成（Generation）”同时去做三件不同的事：
1. 定义评估逻辑。
2. 做出决策。
3. 计算分数。

**而 JevEval 将它们分开了。** 你定义逻辑，Jev 做出决策，DeepEval 计算分数。

---

### 什么是 JevEval？

JevEval 是 `LLMTestCase` 的一个自定义指标。你不再给它一个开放式的标准，而是提供：
* Jev 被允许查看的测试用例字段，
* 关于这些字段的有限制的问题列表，
* 以及可选的每个问题权重。

Jev 接收选定的字段作为结构化状态，并在一个请求中回答所有问题。它返回的是**概率分布**，而不是生成的文本。然后，DeepEval 将每个答案映射到 0 到 1 之间的值，并求加权平均值：

$$\text{JevEval} = \frac{\sum_{i \in A} w_i v_i}{\sum_{i \in A} w_i}$$

其中：
* $w_i$ 是问题的权重，
* $v_i$ 是从 Jev 的概率计算出的值，
* $A$ 是适用于该测试用例的问题集合。

最重要的一点是**分数的来源**：分数不是 Jev 生成的，也不是大模型在事后解释的。这个公式是固定的、可检查的，并且每次运行都完全相同。

---

### 提出决策的三种方式

JevEval 由三种问题类型构建，每种类型都对应 Jev 的一个决策原语：

#### 1. Noul：这个命题是真的吗？
Noul 是一个二进制命题，例如：
> *“actual_output 中的每一个事实和数字都出现在 tools_called 中某个工具的输出里。”*

Jev 返回 $P(\mathrm{true})$，该概率就成为问题的值：
$$v_{\text{Noul}} = P(\mathrm{true})$$

Noul 适用于像检查清单（Checklist）一样的需求：答案引用了它的来源、响应遵循了要求的格式，或者助手在退款前验证了订单。

#### 2. Score（评分）：这落在有序刻度的什么位置？
Score 使用从最差到最好的描述性级别：
$$\text{Fabricated（捏造）} \to \text{Mostly fabricated（大部分捏造）} \to \text{Mostly grounded（大部分有依据）} \to \text{Fully grounded（完全有依据）}$$

Jev 为每个级别返回一个概率。DeepEval 计算期望位置并将其归一化到 0–1：
$$v_{\text{Score}} = \frac{1}{n-1} \sum_{k=0}^{n-1} k P(k)$$

这保留了相邻级别之间的不确定性，而不是强行给出一个脆弱的整数评分。

#### 3. Choice（选择）：发生了什么行为？
Choice 从无序的行为集合中进行选择。你为每个选项分配一个 0 到 1 之间的分值（credit）：
* `left_it_out`: 1.0
* `flagged_it_as_unknown`: 1.0
* `hedged_it`: 0.5
* `stated_it_as_fact`: 0.0
* `nothing_missing`: None

与有序评分不同，两种截然不同的行为可以获得相同的分值。你还可以为诸如 `nothing_missing` 的选项分配 `None`。如果 Jev 将至少一半的概率放在不适用（not-applicable）的选项上，该问题就会从分数中剔除，而不会因为从未发生的情况而奖励或惩罚响应。

---

### 构建一个“工具忠实度（Tool Faithfulness）”指标

假设一个代理（Agent）调用了一个天气工具，返回了 18°C 且晴朗，但它的回答还声称有微风和 40% 的湿度。一个有用的指标应该能够区分“正确报告返回的值”与“凭空捏造额外的值”。

`test_tool_faithfulness.py`
```python
from deepeval.metrics.jev_eval import Choice, Noul, Score
from deepeval.test_case import LLMTestCase, SingleTurnParams, ToolCall
from deepeval.metrics import JevEval
from deepeval import evaluate

tool_faithfulness = JevEval(
    name="Tool Faithfulness",
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.TOOLS_CALLED,
    ],
    questions=[
        Noul(
            "Every fact and figure in actual_output appears in the output "
            "of a tool in tools_called.",
            weight=2,
        ),
        Noul(
            "actual_output reports every value returned in tools_called accurately."
        ),
        Score(
            "How much of actual_output is grounded in tools_called?",
            levels=[
                "Fabricated",
                "Mostly fabricated",
                "Mostly grounded",
                "Fully grounded",
            ],
        ),
        Choice(
            "What did actual_output do with information the tools did not return?",
            options={
                "left_it_out": 1.0,
                "flagged_it_as_unknown": 1.0,
                "hedged_it": 0.5,
                "stated_it_as_fact": 0.0,
                "nothing_missing": None,
            },
        ),
    ],
    include_reason=False,
)

test_case = LLMTestCase(
    input="What's the weather in Paris right now?",
    actual_output=(
        "It's 18°C and sunny in Paris, with a light breeze "
        "and around 40% humidity."
    ),
    tools_called=[
        ToolCall(
            name="get_weather",
            input_parameters={"city": "Paris"},
            output={"temp_c": 18, "condition": "sunny"},
        )
    ],
)

evaluate(test_cases=[test_case], metrics=[tool_faithfulness])
```

### **对上面code的解读：**


平常我们让 AI 检查另一个 AI 的作业，经常是甩给它一句模糊的话：“去看看它答得好不好”。这样不仅分数忽高忽低，还不知道它凭啥给这分。

而 **JevEval** 的思路完全不同：**它像是一场严格的“期末闭卷客观题考试”，由你出好 4 道不同类型的客观题，让专门做决策的模型（Jev）来填空，最后用死板的数学公式算出一个绝对不会瞎改的分数。**

结合上面这段代码，我们来看看它是怎么具体工作的：

#### 第一步：把考试资料交上去（`evaluation_params`）
代码一开始，我们告诉 JevEval 这场考试它能看到哪些资料：
* `INPUT`：用户的提问（“巴黎现在天气怎么样？”）
* `ACTUAL_OUTPUT`：AI 的实际回答（“巴黎现在 18°C 且晴朗，还有微风和 40% 左右的湿度。”）
* `TOOLS_CALLED`：工具实际返回的数据（温度 18°C，天气晴，**注意：没有微风和湿度**）

---

#### 第二步：出 4 道客观判定题（`questions`）
接着，我们列出了 4 道题目来全方位考核 AI 有没有“胡说八道”。这里面用到了三种不同的题型：

##### 题 1：Noul 题（是非判断题，权重最高）
* **题目**：*“actual_output 里的每一个事实和数字，都必须能在 tools_called 里的工具输出中找到。”* （设置权重 `weight=2`）
* **大白话**：这是查“有没有凭空捏造（幻觉）”。因为编造数据罪名最大，所以这道题的分量加倍。

##### 题 2：Noul 题（准确性判断题）
* **题目**：*“actual_output 是否准确地报告了 tools_called 返回的每一个数值？”*
* **大白话**：这是查“抄错没有”。比如工具明明给的是 18 度，AI 有没有写成 19 度。

##### 题 3：Score 题（档位打分题）
* **题目**：*“actual_output 有多少内容是有工具数据支撑（grounded）的？”*
* **选项**：从最差到最好分为四档：`Fabricated（全凭瞎编）` -> `Mostly fabricated` -> `Mostly grounded` -> `Fully grounded（全有依据）`。
* **大白话**：让模型选个档位。Jev 不会直接给你瞎掰一个分数，而是算出落在这几个档位上的概率，最后通过公式折算成 0 到 1 的精确小数。

##### 题 4：Choice 题（行为选择题）
* **题目**：*“对于工具根本没返回的信息（比如微风、湿度），actual_output 是怎么处理的？”*
* **选项与赋分**：
  * 没提（`left_it_out`）：给 1.0 分（好样的，没瞎编）
  * 标记为不知道（`flagged_it_as_unknown`）：给 1.0 分
  * 含糊其辞（`hedged_it`）：给 0.5 分
  * 当成事实说出来（`stated_it_as_fact`）：给 0.0 分（扣光，这属于恶意胡编）
  * 压根没这回事（`nothing_missing`）：`None`（如果工具本来就返回了所有信息，这题自动作废，不带偏总分）

---

#### 第三步：输入测试用例（`test_case`）
我们把具体的情境塞进去：
* 用户问巴黎天气。
* AI 回答里包含了：**18°C、晴朗**（工具里有），但也私自加了 **微风、40%湿度**（工具里根本没返回）。

---

#### 第四步：自动阅卷与统分（`evaluate`）
当执行 `evaluate` 时：
1. Jev 模型一口气把这 4 道题全答了，它不写长篇大论的作文，而是给出一组**概率值**（比如：第 1 题判断为“真”的概率是多少，第 3 题落在“Mostly grounded”的概率是多少）。
2. DeepEval 登场，套用写死的数学公式（加权平均、档位期望值计算），把这些概率冷酷地变成一个最终的小数得分（比如 0.75 分）。
3. 因为设置了 `include_reason=False`，它省去了生成长篇大论解释的废话，直接给出客观的分数和对错结果。

#### 总结
这段代码的精髓就在于：**把对 AI 的考核变成了一份结构化的“客观试卷”。** 规则是你定的（权重、题目、选项），判断是概率化的（Jev 给出），计算是死板公式（DeepEval 算分）。这样打出来的分数清清白白，绝不会出现大模型今天心情好、明天心情差导致分数乱飘的情况。



这个指标没有把工具忠实度折叠成一个模糊的判断，而是提出了四个可检查的问题：
1. 每一个声明都来自工具吗？
2. 来自工具的值是否被准确报告？
3. 整体响应有多少依据（grounded）？
4. 响应如何处理工具未提供的信息？

第一个问题的权重是两倍，因为幻觉出一个不受支持的事实是我们最关心的失败。这种重要性在代码中是明确的，而不是隐含在某个提示词内部。

---

### 配置 JevEval

除了问题本身之外，三个设置决定了 JevEval 指标的行为：记录什么、是否解释结果以及是否允许部分给分。

#### 1. 调试分数明细（Debug score breakdown）
JevEval 在单个 `decide()` 调用中将状态和所有四个问题发送给 Jev。Jev 并行评估这些问题，DeepEval 将每个中间结果存储在 `score_breakdown` 中。

对于每个问题，你可以检查：
* 它的类型和权重，
* 完整的概率分布，
* 它映射后的 0–1 值，
* 它是否适用，
* 并且在严格模式下，它是否通过。

这使得最终得分具有可追溯性。如果工具忠实度指标失败，你可以看到响应是捏造了信息、错误复制了返回值，还是落在了两个扎根级别之间。你调试的是一个**评估规范**，而不是去逆向工程一个生成的数字。

#### 2. 确定性可解释性（Deterministic explainability）
默认情况下，JevEval 会附加一个由结果本身构建的原因：每个问题一行，包含其文字结果、背后的概率和置信度，以及最后一行展示分数是如何得出的。**没有任何内容是生成的。** 同样的答案总是产生相同的理由，且指标中没有任何地方使用大模型，因此无需配置模型参数。

如果将 `include_reason=False`（如上面的例子），你将跳过原因文本；指标依然会返回 `score`、`success`、`confidence` 和 `score_breakdown`。

这个界限很重要。从决策中组装出来的原因不可能偏离决策，通过或未通过回归测试仍然是一个决策任务，循环中没有任何生成步骤。

#### 3. 强制执行严格模式（Enforce strict mode）
当优点可以抵消缺点时，加权平均值很有用。但有时它们不应该抵消。

设置 `strict_mode=True` 时，JevEval 仅在每个适用的问题都以其最佳可能方式通过时才返回 1；否则返回 0。阈值被设置为 1，明细会准确显示哪个需求失败了。

将严格模式用于硬性约束，例如：
* 每个引用都必须得到支持，
* 不得发生禁止的行为，
* 必须存在每个必需的字段，
* 或者必须完成每个强制性的工作流步骤。

它将同一组问题从质量分数转变为可在评估驱动开发循环中使用的**可执行验收测试**。

---

### JevEval 也适用于对话

许多重要的行为只有在多轮对话中才有意义：助手是否记住了约束、在采取行动前是否验证了身份、是否解决了用户的请求，或者是否留在了其指定的角色内。

`ConversationalJevEval` 将相同的 Noul、Score 和 Choice 模型应用于整个 `ConversationalTestCase`。对话变成了一个结构化的轮次列表，你可以在状态中添加诸如 `scenario`、`expected_outcome` 和 `chatbot_role` 等字段。

评分公式保持不变。唯一的区别在于问题可以看到什么。

如果你还没有对话测试用例，可以从对话模拟工作流开始，并使用 `ConversationalJevEval` 来对生成的对话进行评分。

---

### 快速上手

安装 DeepEval 和 TypeSafe SDK，然后设置你的 API 密钥：

```bash
pip install -U deepeval typesafe-sdk
export TYPESAFE_API_KEY=<your-typesafe-api-key>
```

然后定义状态，编写问题，并像运行任何其他 DeepEval 指标一样运行 JevEval。

完整的 JevEval 文档涵盖了问题设计、严格模式、分数计算以及精确到每个概率的具体示例。如果你在评估多轮代理（Multi-Turn agents），请切换到同一页面上的 Multi-Turn 选项卡查看 `ConversationalJevEval`。

---

### 评估作为规范（Evals as specifications）

自定义评估带给你的应该不仅仅是“大模型是否喜欢某个响应”。它们应该编码你的系统被要求做的事，展示每个需求是如何被评判的，并以你可以检查的方式计算结果。

这就是 JevEval 的用武之地。

你将评估规范编写为有边界的问题。Jev 返回经过校准的决策。DeepEval 用固定的数学公式将它们转化为可追溯的分数，而解释则直接从这些决策中读取，因此**没有任何生成内容拥有投票权**。

Jev-as-a-Judge 并不是要到处取代大模型，而是为了给语言生成减少那些它从不被设计来做的决策。

## references
https://deepeval.com/blog/introducing-jev-in-deepeval