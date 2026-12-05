
https://deepeval.com/docs/evaluation-trajectory-based-llm-evals

基于轨迹的评估用于评估 AI 代理为完成任务而采取的**整个决策和行动链**。它专门为代理（Agent）和长视野代理（Long-horizon agents）设计，这类代理的质量不仅取决于最终答案，还取决于产生该答案的计划、工具调用、交接（handoffs）以及中间步骤。

---

## 什么是基于轨迹的评测？

代理轨迹（Agent trajectory）是指从接收到任务到产生结果之间，一系列有顺序的步骤。轨迹可能包含规划、LLM 生成、工具调用、重试、子代理交接以及其他中间操作。

基于轨迹的评测将这个序列作为一个整体进行评分。通过分析执行期间产生的完整追踪轨迹（Trace），它们可以判断代理是否完成了任务、是否遵循了计划、以及是否避免了不必要的步骤。

这使得基于轨迹的评估特别适用于：
* **使用工具的代理**：在响应之前做出多项决策。
* **长视野代理（Long-horizon agents）**：在多个步骤中进行规划、行动、观察和修正。
* **多代理系统（Multi-agent systems）**：在不同代理之间委派工作的系统。
* **代理工作流**：两次运行可以通过完全不同的路径产生相同的最终答案。

---

## 基于轨迹的评测 vs 其他评测

区别在于指标可见的**评估范围（Scope）**：
* **[端到端评估（End-to-end evaluation）](/docs/evaluation-end-to-end-llm-evals)**：将你的应用视为黑盒，评估其可观察的输入和输出。
* **基于轨迹的评估**：深入代理内部，但将完整的有序步骤链作为一个整体进行评估。
* **[组件级评估（Component-level evaluation）](/docs/evaluation-component-level-llm-evals)**：评估单个内部 Span，例如单个检索器、LLM、工具或子代理调用。

当路径本身会影响质量时，请使用基于轨迹的评测。你可以在一个评估策略中结合使用这三种方法：端到端评分最终结果、完整代理轨迹以及选定的关键组件。

---

## 基于轨迹的评测是如何工作的？

每个评估任务都会产生一个包含代理完整执行树的追踪轨迹（Trace）。轨迹中按顺序排列的 Span——例如计划、LLM 调用、工具调用和子代理交接——构成了指标所评估的轨迹。

1. `evals_iterator()` 产出（yields）包含代理任务的金标准（Golden）。
2. 你埋点（Instrumented）的代理运行任务并发出包含其内部步骤的追踪轨迹。
3. `deepeval` 将完成的追踪轨迹与该金标准关联。
4. 轨迹指标分析完整轨迹并返回分数和原因（reason）。
5. 轨迹及其指标结果一同存储在测试运行中。

与组件级评估不同，该指标不附属于单个 Span。它接收完整的轨迹，从而能够判断步骤之间的关系以及代理的整体执行情况。

---

## 评估代理轨迹

基于轨迹的评估需要[追踪（Tracing）](/docs/evaluation-llm-tracing)，因为指标需要访问代理的内部执行步骤。`evals_iterator()` 方法将每个数据集金标准与其捕获的追踪轨迹关联起来，并评估该轨迹。

### 步骤 1：构建数据集（Build Dataset）
创建一个包含代理代表性任务的 [`EvaluationDataset`](/docs/evaluation-datasets)。每个 [`Golden`](/docs/evaluation-datasets#what-are-goldens) 为一个代理轨迹提供输入。

你可以通过以下方式创建或加载数据集：
* **代码内直接定义**：适合快速开始和一次性评估。
* **从 Confident AI 拉取**：生产环境中失败的追踪轨迹会被路由给人工标注员，并在此处转为金标准。
* **从 CSV 或 JSON 加载**：支持批量导入查询和数据。

> **注意**：`EvaluationDataset` 只能容纳单轮或多轮金标准中的一种，不能两者混合，否则会报错。

### 步骤 2：给代理埋点（Instrument Agent）
使用 `deepeval` 的原生追踪功能或对应框架的集成来埋点你的代理。作为 Span 捕获的每一个决策、工具调用和嵌套操作，都成为指标可用的轨迹的一部分。


### 步骤 3：评估轨迹（Evaluate Trajectory）
将轨迹指标传给 `evals_iterator()`，然后为每个金标准调用一次你的埋点代理。

你可以使用内置指标、G-Eval 或 JevEval：

#### 1. 内置轨迹指标
```python
from deepeval.metrics import (
    TaskCompletionMetric,
    StepEfficiencyMetric,
    PlanAdherenceMetric,
)

metrics = [
    TaskCompletionMetric(),
    StepEfficiencyMetric(),
    PlanAdherenceMetric(),
]

for golden in dataset.evals_iterator(metrics=metrics):
    my_ai_agent(golden.input)
```

#### 2. 使用 G-Eval 自定义轨迹标准
不设置 `evaluation_params`，[G-Eval](/docs/metrics-llm-evals#evaluating-the-trajectory) 会根据你的 `criteria`（标准）对完整轨迹进行评判，而不是针对单个测试用例字段。
```python
from deepeval.metrics import GEval

tool_use = GEval(
    name="Tool Use",
    criteria="Judge whether the agent chose appropriate tools, passed them correct arguments, and grounded its final answer in what those tools returned.",
)

for golden in dataset.evals_iterator(metrics=[tool_use]):
    my_ai_agent(golden.input)
```

#### 3. 使用 JevEval 评估轨迹
不设置 `evaluation_params`，[JevEval](/docs/metrics-jev-eval#evaluating-the-trajectory) 将轨迹发送给 Jev，Jev 会用校准后的概率回答你关于代理运行的问题（需要 `TYPESAFE_API_KEY`）。
```python
from deepeval.metrics.jev_eval import Noul, Score
from deepeval.metrics import JevEval

tool_use = JevEval(
    name="Tool Use",
    questions=[
        Noul("Every tool the agent called was relevant to the user's request."),
        Noul("The agent's final output is consistent with what its tools returned.", weight=2),
        Score(
            "How directly did the agent reach its final output?",
            levels=["Wasteful", "Some redundant steps", "Mostly direct", "Direct"],
        ),
    ],
)

for golden in dataset.evals_iterator(metrics=[tool_use]):
    my_ai_agent(golden.input)
```

迭代器为每个金标准捕获一个追踪轨迹，并在代理完成后评估完整轨迹。每个指标的分数和原因都与追踪轨迹存储在一起，使你能够将失败与产生该失败的确切执行路径关联起来。

---

## 在 CI/CD 中运行

通过将相同的数据集、埋点的代理和指标放入 `pytest` 或 `vitest` 测试中，在每一个 Pull Request 上运行基于轨迹的评测。当任何轨迹指标低于其阈值时测试就会失败，从而阻止回归代码发布。

Python 示例：
```python
from deepeval.metrics import (
    TaskCompletionMetric,
    StepEfficiencyMetric,
    PlanAdherenceMetric,
)
from deepeval.dataset import EvaluationDataset, Golden
from deepeval import assert_test
from app import my_ai_agent
import pytest

dataset = EvaluationDataset(
    goldens=[Golden(input="Plan a three-day trip to Paris")]
)
metrics = [
    TaskCompletionMetric(),
    StepEfficiencyMetric(),
    PlanAdherenceMetric(),
]

@pytest.mark.parametrize("golden", dataset.goldens)
def test_agent_trajectory(golden: Golden):
    my_ai_agent(golden.input)
    assert_test(golden=golden, metrics=metrics)
```
运行命令：
```bash
deepeval test run test_agent_trajectory.py
```

你的代理必须在 CI 中保持埋点状态，以便断言能够捕获并评估其完整的追踪轨迹。

---

## 常见问题 (FAQs)

- **什么是基于轨迹的评估？**
  基于轨迹的评估对 AI 代理在完成一个任务的过程中，通过规划、模型调用、工具、交接和其他中间步骤所采取的完整有序路径进行评分。
- **基于轨迹的评估与端到端和组件级评估有什么区别？**
  端到端评估将应用视为黑盒并对其可观察结果评分；组件级评估对单个内部跨度（Span）评分；基于轨迹的评估则深入代理内部，将整个跨度链作为一个执行单元进行评分。
- **为什么基于轨迹的评估需要追踪（Tracing）？**
  指标需要代理的内部执行步骤，而不仅仅是最终输出。追踪将这些步骤捕获为有序的树结构，并将生成的轨迹与当前金标准关联起来。
- **基于轨迹的评测可以在 CI/CD 中运行吗？**
  可以。在 `pytest` 或 `vitest` 测试中运行你埋点的代理，并将轨迹指标传递给断言。当指标未达到配置的阈值时，测试就会失败。
- **本指南使用了哪些指标？**
  本指南使用了内置的 `TaskCompletionMetric`、`StepEfficiencyMetric` 和 `PlanAdherenceMetric`，以及用 `GEval` 和 `JevEval` 构建的自定义轨迹指标。
- **我可以结合使用基于轨迹的评估和组件级评估吗？**
  可以。将轨迹指标传递给迭代器或测试断言，然后将组件指标附加到你还想检查的各个单独跨度上。这两个范围可以在同一次追踪运行中进行评估。