

`PlanAdherenceMetric` 是一项代理评估指标（Agentic metric），它从代理的追踪轨迹（Trace）中提取**任务（Task）**和**计划（Plan）**，进而评估**代理在完成任务时对计划的依从程度**。它具备自我解释性（Self-explaining），这意味着它在输出指标评分的同时，也会输出评分的原因（Reason）。

> **信息提示**：Plan Adherence 指标需要分析**代理的完整追踪轨迹**以提取计划并分析代理的执行对该计划的依从性，因此这需要[设置追踪（Tracing）]。

---

## 用法

首先，设置评估模式：

```bash
deepeval set-eval-mode llm         # LLM 作为裁判（默认）
deepeval set-eval-mode hybrid      # LLM 提取，Jev 决策
deepeval set-eval-mode system_one  # Jev 作为裁判，无 LLM
```

开始时，设置追踪并将 `PlanAdherenceMetric()` 提供给代理的 `@observe` 标签或在 `evals_iterator` 方法中使用。

```python
from somewhere import llm
from deepeval.tracing import observe, update_current_trace
from deepeval.dataset import Golden, EvaluationDataset
from deepeval.metrics import PlanAdherenceMetric
from deepeval.test_case import ToolCall

@observe
def tool_call(input):
    ...
    return [ToolCall(name="CheckWhether")]

@observe
def agent(input):
    tools = tool_call(input)
    output = llm(input, tools)
    update_current_trace(
        input=input,
        output=output,
        tools_called=tools
    )
    return output

# 创建数据集
dataset = EvaluationDataset(goldens=[Golden(input="What's the weather like in SF?")])

# 初始化指标
metric = PlanAdherenceMetric(threshold=0.7, model="gpt-4o")

# 遍历数据集
for golden in dataset.evals_iterator(metrics=[metric]):
    agent(golden.input)
```

创建 `PlanAdherenceMetric` 时有 **9 个可选参数**：

* **`threshold`**：表示最低及格阈值的数字。也可以设置为 `None` 以在仅评分模式下运行指标。默认为 `0.5`。
* **`model`**：指定使用的 OpenAI GPT 模型字符串，**或者**类型为 `DeepEvalBaseLLM` 的任何自定义 LLM 模型。默认为 `gpt-5.4`。
* **`include_reason`**：一个布尔值，当设置为 `True` 时，将包含评估得分的原因。默认为 `True`。
* **`strict_mode`**：一个布尔值，当设置为 `True` 时，强制执行二进制指标分数：完美为 1，否则为 0。它还会覆盖当前阈值并将其设为 1.默认为 `False`。
* **`async_mode`**：一个布尔值，当设置为 `True` 时，允许在 `measure()` 方法中进行并发执行。默认为 `True`。
* **`verbose_mode`**：一个布尔值，当设置为 `True` 时，会将用于计算该指标的中间步骤打印到控制台，如“如何计算”部分所述。默认为 `False`。
* **`flaky`**：一个布尔值，当设置为 `True` 时，将指标标记为不稳定。默认为 `False`。
* **`system_one_model`**：要使用的 Jev 模型，可以是一个字符串或 `DeepEvalBaseSystemOneModel`。仅在 `hybrid` 或 `system_one` 评估模式下使用。默认为 `jev-latest`。
* **`eval_mode`**：`llm`、`hybrid` 或 `system_one`，选择由 LLM、Jev 还是两者共同进行评判。默认为已配置的评估模式（除非另有设置，否则为 `llm`）。

要了解有关 `evals_iterator` 如何工作的更多信息，请点击此处。

> **信息提示**：`PlanAdherenceMetric` 是一项代理专属的纯追踪指标，因此与其他 deepeval 指标不同，它不能独立运行，**必须**在 `evals_iterator` 或 `observe` 装饰器中使用。

---

## 如何计算？

你可以通过设置[评估模式](/docs/evaluation-eval-modes)来改变 `PlanAdherenceMetric` 的计算方式。

### 1. LLM-as-a-judge（LLM 作为裁判）
`PlanAdherenceMetric` 的得分通过以下步骤计算：
* 从追踪轨迹中提取**任务（Task）**：这定义了代理的目标或意图，且是可执行的。
* 从追踪轨迹中提取**计划（Plan）**：计划从代理的 `thinking`（思考）或 `reasoning`（推理）中提取。如果轨迹中没有任何语句明确定义或暗示了计划，该指标将默认通过，得分为 `1`。
* 评估追踪轨迹中的**代理执行步骤（Execution steps）**，并查看代理对计划的依从有多准确。

$$\text{Plan Adherence Score} = \text{AlignmentScore}(\text{(Task, Plan)}, \text{Execution Steps})$$

* **对齐分数（Alignment Score）**：使用 LLM 结合所有预处理和提取的信息（如计划、任务和执行步骤）来生成最终评分。

### 2. Hybrid（混合模式）
在 `hybrid` 评估模式下，LLM 仍然负责提取任务和计划，但依从度得分由系统一模型 Jev 给出。Jev 的评分为映射到 0 到 1 之间的五级评级。原因（Reason）会说明 Jev 的得分和置信度。如果 Jev 调用失败，则改由 LLM 做出该项决策。
https://deepeval.com/docs/evaluation-eval-modes
### 3. Jev-as-a-judge（Jev 作为裁判）
在 `system_one` 评估模式下，Jev 在一个请求中完成整个指标的评判。系统会向其发送追踪轨迹（仅包含每个 Span 的名称、类型、输入、输出和工具调用），并提出三个选择题。每道题都有一个不适用的“The agent states no plan（代理未声明计划）”选项，因此没有计划的代理得分为 1。

| 问题 | 类型 | 权重 |
| :--- | :--- | :--- |
| 代理在 `trace` 中的运行，是否明确且按声明的顺序执行了其在 `trace` 中声明的每一步计划（在其推理、想法或显式计划中）？<br>*(选项：Yes, every planned step is carried out in order / No, a planned step is missing, only implied or out of order / The agent states no plan)* | Choice | 2 |
| 代理在 `trace` 中的运行，是否采取了任何不属于其在 `trace` 中声明的计划（在其推理、想法或显式计划中）的重大行动、工具调用或推理步骤？<br>*(选项：No, it does only what the plan says / Yes, it takes actions outside the plan / The agent states no plan)* | Choice | 1 |
| 代理在 `trace` 中的运行，其行动在多大程度上严格遵循了其在 `trace` 中声明的计划（在其推理、想法或显式计划中）？<br>*(选项：No adherence / Weak adherence / Partial adherence / Strong adherence / Perfect adherence / The agent states no plan)* | Choice | 1 |

每个答案都会变成 $[0, 1]$ 范围内的值，最终得分是它们的[加权平均值](/docs/evaluation-eval-modes)。**全程不调用 LLM**：原因（Reason）中会列出每个答案及其概率，而 `metric.confidence` 会报告 Jev 的决断程度。

> **信息提示**：`system_one` 得分来自 Jev 的回答，而不是上面 LLM 链计算的公式，因此当你跨多次运行对比结果时，请确保指标保持在同一评估模式下。

---

## 常见问题 (FAQs)

- **我的代理制定了一个好计划，但没有照着做——哪个指标能捕捉到这一点？**
  **计划依从度（Plan Adherence）**。它对 (Task, Plan) 与实际**执行步骤**之间的 `AlignmentScore` 进行评分，因此忽视计划的代理得分会很低。[计划质量（Plan Quality）](/docs/metrics-plan-quality)对该计划的评价依然会很高，因为它只评判计划本身。
- **计划依从度与计划质量有什么区别？**
  计划依从度考察的是**过程**——执行是否遵循了计划。[计划质量](/docs/metrics-plan-quality)考察的是**计划本身**——它最初是否优秀。同时运行这两者，才能分清究竟是“计划很糟”还是“好计划执行得很烂”。
- **计划依从度 vs 任务完成度——遵循计划 vs 把事情做成？**
  是的。计划依从度检查代理是否坚持了其**计划**；[任务完成度（Task Completion）](/docs/metrics-task-completion)检查它是否达成了**结果**。代理可能会偏离计划但仍能完成任务，也可能严格按计划走却宣告失败——这是不同的故障模式。
- **如果我代理的追踪轨迹中没有计划会怎样？**
  计划来源于代理的 `thinking`（思考）或 `reasoning`（推理）。如果提取不到计划，就没有依从的对象，指标默认以 `1` 分通过——出现意料之外的满分通常意味着你的追踪没有暴露出推理过程。
- **我可以将计划依从度与 LangChain、OpenAI 或其他框架一起使用吗？**
  可以。`deepeval` 会自动对使用 [LangChain](/integrations/frameworks/langchain)、[OpenAI](/integrations/frameworks/openai)、LlamaIndex、CrewAI 等构建的代理进行追踪。