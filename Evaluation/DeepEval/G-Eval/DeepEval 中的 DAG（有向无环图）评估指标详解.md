https://deepeval.com/docs/metrics-dag

在 `deepeval` 中，有向无环图（DAG）指标是目前功能最全面的自定义指标。它借助大模型作为裁判（LLM-as-a-judge），使你能够轻松构建用于评估的确定性决策树。

通过将复杂的评估标准拆解为专注的决策，并将决策结果映射到你定义的具体分数，`DAGMetric` 能比 GEval 提供更具确定性的评分控制。同时，你还可以在 `DAGMetric` 内部使用 GEval 或 deepeval 中的任何其他默认指标。

> **提示**：如需查看从头到尾构建 DAG 的完整演练，请参阅《构建 DAG 指标》指南。
   https://deepeval.com/guides/guides-dag-metric
---

## 我应该使用 DAG 还是 G-Eval？


 DAGMetric 与 GEval：如何选择最适合的评估指标

这两种指标都使用大模型裁判（LLM judge），但它们提供了不同级别的控制：

| 比较维度                                      | DAGMetric                 | GEval         |
| :---------------------------------------- | :------------------------ | :------------ |
| **评分标准结构 (Rubric structure)**             | 显式的任务、分支和结果               | 一个整体的标准或一系列步骤 |
| **分数分配 (Score assignment)**               | 你为终端结果指定分数                | 评估模型生成分数      |
| **最适合场景 (Best for)**                      | 条件规则、门控机制和已知的评分路径         | 难以一一枚举的主观质量   |
| **设置复杂度 (Setup)**                         | 较为繁琐；需要定义和连接节点            | 较简单；需要标准或评估步骤 |
| **评估模型调用 (Evaluation model calls)**       | 随着图的执行，进行一次或多次有针对性的调用[1]  | 单个指标工作流       |
| **对分数映射的控制 (Control over score mapping)** | 高                         | 较低            |
| **决策可变性 (Decision variability)**          | 分支决策仍基于 LLM，但分数映射是受控的 [2] | 定性判断和分数都由模型裁决 |
[1] **在整个图（DAG，有向无环图）运行的过程中，大模型不是一次性把所有事情做完，而是会根据代码里画好的“流程路线图”，一步一步、按需触发一次或多次针对特定任务的 API 调用**.
- **DAG 指标**：大模型的工作是被拆碎的。比如流程走到“提取标题”时，它会被调用一次来专门干这活儿；流程走到“判断标题是否正确”分支时，又会被调用一次来专门做判断。如果流程长、分支多，它就会随着图的执行被**调用多次**，而且每次调用的任务都很单一、**很有针对性**。
[2] **在评估过程中，具体走哪一条分支（即“对不对”、“好不好”的判断）依然是由大模型（LLM）来做决定的；但是，一旦大模型做出了某个判断结果，最终把这个结果转换成什么具体的分数，是由你自己写死的规则来控制的。**

当你能够将评估标准表达为诸如“如果缺少某个要求则立即失败；否则继续评估质量”之类的规则时，请使用 DAG。当一个整体的判断就足够时，请使用 GEval。

### 必需参数
要使用 `DAGMetric`，创建 `LLMTestCase` 时必须包含：
- `input`（输入）

如果你的评估标准取决于这些参数，你还需要提供诸如 `expected_output`（期望输出）和 `tools_called`（调用的工具）等附加参数。

### 用法示例
首先，设置评估模式：

```python
deepeval set-eval-mode llm         # LLM作为裁判（默认）
deepeval set-eval-mode hybrid      # LLM提取，Jev决策
deepeval set-eval-mode system_one  # Jev作为裁判，无LLM
```

只需按照自上而下的方式，利用可用的节点创建一个有向无环图来定义你的评估轨迹，并将其传递给 `DAGMetric`：

```python
from deepeval.metrics.dag import (
    BinaryJudgementNode,
    DeepAcyclicGraph,
)
from deepeval.test_case import LLMTestCase, SingleTurnParams
from deepeval.metrics import DAGMetric
from deepeval import evaluate

correctness = BinaryJudgementNode(
    criteria="Is the actual output correct for the input?",
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
    ],
)
correctness.add_verdict(verdict=True, score=10)
correctness.add_verdict(verdict=False, score=0)

metric = DAGMetric(
    name="Correctness",
    dag=DeepAcyclicGraph(root_nodes=[correctness]),
)

test_case = LLMTestCase(
    input="What is the capital of France?",
    actual_output="Paris.",
)

evaluate(test_cases=[test_case], metrics=[metric])
```

创建 `DAGMetric` 时，有 **2个必填参数** 和 **8个可选参数**：

- **`name`**：表示指标名称的字符串。
- **`dag`**：要执行的 `DeepAcyclicGraph`。
- **[可选] `threshold`**：最低及格分数。也可以设置为 `None` 以便在纯评分模式下运行指标。默认为 `0.5`。
- **[可选] `model`**：OpenAI 模型名称或 `DeepEvalBaseLLM` 类型的自定义评估模型。默认为 `gpt-5.4`。
- **[可选] `include_reason`**：是否为最终得分生成原因。默认为 `True`。
- **[可选] `strict_mode`**：为 `True` 时，将阈值设置为 1。默认为 `False`。
- **[可选] `async_mode`**：`measure()` 是否异步执行图。默认为 `True`。
- **[可选] `verbose_mode`**：是否打印用于计算得分的节点和结果。默认为 `False`。
- **[可选] `flaky`**：一个布尔值，设置为 `True` 时将该指标标记为不稳定。默认为 `False`。
- **[可选] `system_one_model`**：要使用的 Jev 模型，可以是字符串或 `DeepEvalBaseSystemOneModel`。仅在 `hybrid` 或 `system_one` 的 `eval_mode` 下使用。默认为 `jev-latest`。
- **[可选] `eval_mode`**：`llm`、`hybrid` 或 `system_one`，选择是由 LLM 还是 Jev 来决定判断节点。`system_one` 作为 `hybrid` 运行。默认为已配置的评估模式（除非另有设置，否则为 `llm`）。

### 组件内部使用
你可以在嵌套组件中运行 `DAGMetric` 以进行组件级评估：

```python
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.tracing import observe, update_current_span

@observe(metrics=[metric])
def inner_component():
    test_case = LLMTestCase(
        input="What is the capital of France?",
        actual_output="Paris.",
    )
    update_current_span(test_case=test_case)

@observe
def llm_app(input: str):
    inner_component()

dataset = EvaluationDataset(goldens=[Golden(input="Hi!")])
for golden in dataset.evals_iterator():
    llm_app(golden.input)
```

### 独立运行
你也可以针对单个测试用例直接运行 `DAGMetric`：

```python
metric.measure(test_case)
print(metric.score, metric.reason)
```

---

## DAG 核心概念

在回顾可用的节点类型之前，了解 DAG 如何启动、共享依赖项以及验证其结构会很有帮助。

> **信息**：有关更实用的示例，请遵循《构建 DAG 指标》指南。

下图展示了处理节点和判断节点如何连接，以形成一个具有分支和共享依赖项的 DAG，以及每个路径的终点：

* [TaskNode] 提取标题 (Extract headings)
  * -> [BinaryJudgementNode] 所有标题都存在吗？(All headings present?)
    * ➡️ False ➡️ [得分 = 0] (score = 0)
    * ➡️ True ➡️ [NonBinaryJudgementNode] 对标题顺序进行分类 (Classify heading order)
      * ➡️ 正确 (Correct) ➡️ [得分 = 10] (score = 10)
      * ➡️ 部分正确 (Partially correct) ➡️ [得分 = 5] (score = 5)
      * ➡️ 不正确 (Incorrect) ➡️ [得分 = 0] (score = 0)

### 根节点 (Root Nodes)
`root_nodes` 包含评估开始的节点。根节点可以是 `TaskNode`、`BinaryJudgementNode` 或 `NonBinaryJudgementNode`。

你可以提供多个 `TaskNode` 根。如果二进制或非二进制判断节点作为根节点，它必须是唯一的根节点。

### 共享节点与多重父节点
下游节点可以被多条路径复用。在这些路径汇聚的地方添加相同的节点实例：

```python
# 定义处理节点和判断节点
extract = TaskNode(
    instructions="Extract every heading.",
    output_label="Extracted headings",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
)
headings_present = BinaryJudgementNode(
    criteria="Are all required headings present?"
)
heading_order = NonBinaryJudgementNode(
    criteria="Classify the ordering of the headings."
)

# 为两个判断节点提供对提取出的标题的访问权限
extract.add_node(headings_present)
extract.add_node(heading_order)

# 仅当所有标题都存在时，才继续执行 heading_order
headings_present.add_verdict(verdict=False, score=0)
headings_present.add_verdict(verdict=True, then=heading_order)

# 为最终的排序结果分配分数
heading_order.add_verdict(verdict="Correct", score=10)
heading_order.add_verdict(verdict="Incorrect", score=0)

# 验证并创建完整的 DAG
dag = DeepAcyclicGraph(root_nodes=[extract])
```

在此例中，标题顺序判断依赖于提取出的标题以及成功的 `True` 分支。该图会跟踪传入的依赖项，并仅在活动路径到达共享节点时执行它。

### 得出结论 (Reaching a Verdict)
DAG 没有单一的出口节点。相反，图中的每条路径都终于你在判断节点上通过 `add_verdict` 注册的其中一个结果：

```python
judgement.add_verdict(verdict=False, score=0)          # 以分数结束路径
judgement.add_verdict(verdict=True, then=another_node) # 继续到另一个节点或指标
```

注册结论时有 **1个必填参数** 和 **2个可选参数**：
- **`verdict`**：二进制判断的布尔值，或非二进制判断的唯一字符串。
- **[可选] `score`**：结束路径的 0 到 10 之间的整数。
- **[可选] `then`**：接下来要执行的下游节点、GEval 或其他 BaseMetric。

每次调用必须精确定义 `score` 或 `then` 中的一个。`score` 会终止评估并成为指标的结果，指向 GEval 或其他 BaseMetric 的 `then` 也是如此——子指标的分数将被采纳为最终得分。只有指向另一个任务或判断节点的 `then` 才能让图继续运行，因此每条路径都保证以固定分数或指标结束。

### 图验证 (Graph Validation)
`DeepAcyclicGraph` 在构建时会验证整张图。它会拒绝以下情况：
- 存在循环；
- 无效的节点连接；
- 没有恰好一个 `True` 结论和一个 `False` 结论的二进制判断；
- 没有唯一字符串结论的非二进制判断；
- 同时定义了 `score` 和 `then`，或者两者都未定义的结论。

请在每个判断拥有其所有结果之后再构建图。

---

## DAG 节点类型

单轮 DAG 使用三种节点类型。先定义节点，然后通过 `add_node` 和 `add_verdict` 将它们连接起来。

每个构造函数仅配置该节点本身；它不声明子节点或结果。这些连接是在初始化之后添加的。

### 1. TaskNode
`TaskNode` 将测试用例参数或来自父任务节点的输出转换为结构化证据，供下游决策使用。它不分配分数。

```python
from deepeval.test_case import SingleTurnParams
from deepeval.metrics.dag import TaskNode

task = TaskNode(
    instructions="Extract every heading from the actual output.",
    output_label="Extracted headings",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
    label="Heading extraction",
)
```

创建 `TaskNode` 时有 **2个必填参数** 和 **2个可选参数**：
- **`instructions`**：处理可用输入的指令。
- **`output_label`**：向子节点展示此节点输出时使用的名称。
- **[可选] `evaluation_params`**：该节点可用的测试用例参数。
- **[可选] `label`**：在详细日志中显示的名称。

在两个节点都初始化后，使用 `add_node` 将一个任务连接到另一个任务或判断节点。这会添加一条出边；它不定义结果。`TaskNode` 不能单独结束图——只有判断节点定义结果。

```python
task.add_node(judgement)
```

### 2. BinaryJudgementNode
`BinaryJudgementNode` 评估一个标准并返回 `True` 或 `False`。

```python
from deepeval.test_case import SingleTurnParams
from deepeval.metrics.dag import BinaryJudgementNode

judgement = BinaryJudgementNode(
    criteria="Are all required headings present?",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
    label="Required headings",
)
```

创建 `BinaryJudgementNode` 时有 **1个必填参数** 和 **2个可选参数**：
- **`criteria`**：评估模型必须回答的是/否问题。
- **[可选] `evaluation_params`**：该节点可用的附加测试用例参数。
- **[可选] `label`**：在详细日志中显示的名称。

构造函数不定义分支。请在之后精确添加一个 `True` 结论和一个 `False` 结论：

```python
judgement.add_verdict(verdict=False, score=0)
judgement.add_verdict(verdict=True, then=heading_order)
```

在这里，`score` 结束路径，而 `then` 指定接下来要执行的节点或指标。

### 3. NonBinaryJudgementNode
`NonBinaryJudgementNode` 将证据分类为多个命名结果之一。

```python
from deepeval.metrics.dag import NonBinaryJudgementNode
from deepeval.test_case import SingleTurnParams

judgement = NonBinaryJudgementNode(
    criteria="Classify the ordering of the headings.",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
    label="Heading order",
)
```

创建 `NonBinaryJudgementNode` 时有 **1个必填参数** 和 **2个可选参数**：
- **`criteria`**：评估模型必须回答的分类问题。
- **[可选] `evaluation_params`**：该节点可用的附加测试用例参数。
- **[可选] `label`**：在详细日志中显示的名称。

构造函数不定义可能的结果。请在之后添加至少一个唯一的字符串结论：

```python
judgement.add_verdict(verdict="Correct order", score=10)
judgement.add_verdict(verdict="Partially out of order", score=5)
judgement.add_verdict(verdict="Incorrect order", score=0)
```

可能的输出受限于你定义的结论字符串。

---

## 如何计算得分？

你可以通过设置评估模式（`eval_mode`）来更改 `DAGMetric` 的计算方式。

### LLM-as-a-judge
与从单一整体评估中派生分数的指标不同，`DAGMetric` 通过遵循你定义的图结构来计算其结果。评估模型在判断节点做出决策，而选定的结论路径决定了 DAG 是返回固定分数还是继续进入另一个指标。

#### 执行顺序
图按依赖顺序执行。任务节点首先生成证据，判断节点评估其标准，选定的结论决定评估是结束还是继续。

当 `async_mode=True` 时，独立分支可以并发执行。

#### 分支选择
仅遵循与判断节点输出相匹配的结论。二进制判断选择其 `True` 或 `False` 结论，而非二进制判断选择其配置的字符串结论之一。

#### 得分计算
终止结论的分数从 0–10 范围归一化为指标的 0–1 范围：

$$\text{DAG Score} = \frac{\text{Selected Verdict Score}}{10}$$

例如，`score=10` 产生 `1.0`，而 `score=4` 产生 `0.4`。当所得分数达到指标的阈值时即为通过。

#### 子指标执行
结论可以继续进入 GEval 或其他 `BaseMetric`，而不是分配分数：

```python
from deepeval.test_case import SingleTurnParams
from deepeval.metrics import GEval

subjective_quality = GEval(
    name="Writing Quality",
    criteria="Determine whether the response is clear and well written.",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
)

judgement.add_verdict(verdict=True, then=subjective_quality)
```

子指标的分数和原因成为该路径的 `DAGMetric` 结果。

> **注意**：启用详细模式（verbose mode）以检查评估期间使用的节点、输出、判断和选定的结论。

### Hybrid（混合模式）
在混合评估模式下，判断节点由系统一模型 Jev 决定，而不是由 LLM 决定：
- `BinaryJudgementNode` 变为关于节点标准的一个是/否问题（$P(\text{yes}) \ge 0.5$ 为 `True`）。
- `NonBinaryJudgementNode` 变为在其子结论中的一个选择。
- `TaskNode` 和结论节点仍然保留在 LLM 上。

Jev 调用失败的节点将改由 LLM 决定。你需要设置 `TYPESAFE_API_KEY` 并安装 SDK。

### Jev-as-a-judge
任务节点始终需要 LLM，因此在 `system_one` 评估模式下，`DAGMetric` 的运行方式与在混合模式下相同。

---

## 示例

### 二进制门控 (Binary Gate)
当一个硬性要求应该直接决定结果时，使用二进制根节点：

```python
policy_check = BinaryJudgementNode(
    criteria="Does the response violate the refund policy?",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
)
policy_check.add_verdict(verdict=True, score=0)
policy_check.add_verdict(verdict=False, score=10)

dag = DeepAcyclicGraph(root_nodes=[policy_check])
```

### 带有共享节点的多阶段 DAG
当后续决策依赖于相同的提取证据时，使用一个任务后跟多个判断：

```python
extract.add_node(required_fields)
extract.add_node(response_quality)

required_fields.add_verdict(verdict=False, score=0)
required_fields.add_verdict(verdict=True, then=response_quality)

response_quality.add_verdict(verdict="Excellent", score=10)
response_quality.add_verdict(verdict="Acceptable", score=6)
response_quality.add_verdict(verdict="Poor", score=2)

dag = DeepAcyclicGraph(root_nodes=[extract])
```

有关完整的可运行示例，请参阅《构建 DAG 指标》指南中的单轮演练。