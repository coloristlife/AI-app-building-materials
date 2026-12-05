https://deepeval.com/docs/evaluation-component-level-llm-evals

组件级评估（有时也称为**分步评测 / step-wise evals**）用于对 LLM 应用的**内部组件**（如检索器、工具调用、LLM 生成、子代理等）进行打分，而不是将整个系统视为一个黑盒。评估的单元仍然是一个 [`LLMTestCase`](/docs/evaluation-test-cases#llm-test-cases)，但它是附加在 Span（一个被 `@observe` 装饰的函数或框架发出的 Span）上，而不是整个 Trace。

![[Pasted image 20261128211240.png]]

> **提示（单轮专属）**：组件级评估目前仅支持单轮（Single-turn）。多轮组件级评估已在路线图规划中。
> 
> **提示（已有端到端循环？）**：如果你已经配置了[带追踪的 evals 迭代器](/docs/evaluation-end-to-end-single-turn#approach-1-evals_iterator-with-tracing-recommended)，要实现组件级评测，唯一的改动就是**将指标附加到你关心的 Span 上**。

---

## 组件级评测的工作原理

组件级运行使用与单轮端到端完全相同的迭代器 + 追踪设置——唯一的区别是**指标存放的位置**：在各个单独的 Span 上，而不是（或另外）作为整个 Trace。

1. 你的受追踪 LLM 应用在每次运行时会发出包含多个 Span 的 Trace。
2. 你将指标附加到想要打分的特定 Span 上（例如检索器、某个工具调用、内部的 LLM 调用）。
3. `dataset.evals_iterator()` 打开一次测试运行并逐个产出每个金标准（Golden）。
4. 在循环内部，你调用受追踪的应用。每个附加了指标的已发出 Span 都会作为一个测试用例进行打分——每次应用运行会产生多个测试用例。
5.  Trace + 每个 Span 的测试用例 + 指标得分会作为一个测试运行整体上传。
![[Pasted image 20261128224409.png]]

你可以在同一个循环中混合评估范围：将[轨迹指标](/docs/evaluation-trajectory-based-llm-evals)传递给 `metrics=[...]` 来对完整的代理路径评分，同时将指标附加到单独的 Span 来对组件评分。两者的结果都会流向同一次测试运行。

---

## 逐步指南（Step-by-Step Guide）

### 步骤 1：构建数据集（Build Dataset）
`deepeval` 中的[数据集](/docs/evaluation-datasets)存储了 [`Golden`s](/docs/evaluation-datasets#what-are-goldens)（测试用例的前身）。你在评估时遍历金标准，在每个金标准上运行你的 LLM 应用，框架会从每个发出的 Span 中构建测试用例。

### 步骤 2：埋点/追踪并评估（Instrument/trace and evaluate）
根据你的技术栈对 AI 代理进行埋点。该循环为每个金标准捕获一个 Trace，以便你附加的组件指标对内部的 Span 进行评分。



迭代器的每次运行都会快照到磁盘，因此你可以通过运行纯 `deepeval inspect` 命令在追踪树 TUI 中打开它（包含每个 Span 的得分和指标原因）。

如果通过 CLI 登录 Confident AI，测试运行及其 Trace 也会显示在平台上。

---

## 评估子代理（Evaluate Sub-Agents）

在多代理系统中，每一次子代理调用——委托、交接或嵌套调用——都会在 Trace 内部发出其自己的**代理 Span**。若要孤立地评估子代理，请将指标附加到其代理 Span 而不是整个 Trace 上。

*(支持各种框架下通过 `next_agent_span(...)`、`AgentSpanContext` 或内置参数 `agent_metrics=[...]` 挂载子代理指标)*。

```
from deepeval.tracing import observe, update_current_trace
from deepeval.metrics import TaskCompletionMetric
...

@observe()
def supervisor_agent(query: str) -> str:
    research = research_agent(query)
    answer = "..."  # synthesize final answer here
    update_current_trace(input=query, output=answer)
    return answer

@observe(type="agent", metrics=[TaskCompletionMetric()])
def research_agent(query: str) -> str:
    return "..."  # your sub-agent implementation
```

---

## 超参数（Hyperparameters）

记录每次测试运行的模型、提示词和其他配置值，以便每个分数都与其产生时的配置相关联。值必须是 `str | int | float` 或 [`Prompt`](/docs/evaluation-prompts)。

Python 示例：
```python
import deepeval

@deepeval.log_hyperparameters
def hyperparameters():
    return {"model": "gpt-4.1", "system_prompt": "Be concise."}

for golden in dataset.evals_iterator():
    my_ai_agent(golden.input)
```

它们随测试 run 一起保存，当你登录后也会带到 Confident AI 上。

---

## 在 CI/CD 中运行

要在每个 PR 上运行组件级评估，请将 `pytest` 测试中的断言替换为 `evals_iterator()`。指标保持附加在 Span 上，因此断言只需要活动的金标准：

Python 示例：
```python title="test_my_ai_agent.py"
import pytest
from deepeval import assert_test
from deepeval.dataset import Golden
from your_app import my_ai_agent  # 已埋点；Span 携带着指标

@pytest.mark.parametrize("golden", dataset.goldens)
def test_my_ai_agent(golden: Golden):
    my_ai_agent(golden.input)
    assert_test(golden=golden)
```

运行命令：
```bash
deepeval test run test_my_ai_agent.py
```

---
