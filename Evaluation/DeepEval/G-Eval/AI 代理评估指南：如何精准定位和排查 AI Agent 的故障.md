https://deepeval.com/guides/guides-ai-agent-evaluation

**AI 代理评估（AI agent evaluation）** 是指衡量代理在推理、选择并调用工具、以及完成任务方面的表现，其评估范围要能够匹配每一种故障模式（Failure Mode），从而让你能够精确指出到底是哪里出了问题。但在开始之前，什么是 AI 代理？

AI 代理是一个由大模型（LLM）驱动的系统，它能够自主围绕任务进行推理、制定计划，并使用外部工具执行操作以达成用户目标。与只响应单个提示词的简单 LLM 应用不同，代理在循环中运行——进行推理、采取行动、观察结果并调整方法，直到任务完成。

> **信息提示**：AI 代理包含两层：**推理层**（由大模型驱动）负责规划和决策，而**动作层**（由函数调用等工具驱动）在现实世界中执行操作。这两层迭代地协同工作，直至任务完成。

由于代理的成功输出既依赖于推理又依赖于动作，因此 AI 代理评估采用了三种互补的评估范围：
* **端到端（黑盒输出）**：仅评估代理可观察到的输入和最终输出，不检查内部执行过程。
* **基于轨迹的（Trajectory-based）**：评估完整、有序的执行追踪轨迹——包括推理、工具调用、观察和中间步骤——以此判断代理是如何得出最终结果的。
* **组件级（逐层/step-wise）**：孤立地评估单个 Span（跨度）或决策，例如选择工具并生成其参数的 LLM Span。

本指南将使用轨迹指标来评估完整的全链路规划与执行质量，并使用组件级指标来评估单个工具调用决策。有关完整的范围模型，请参阅[基于轨迹的评估](/docs/evaluation-trajectory-based-llm-evals)。 [[基于轨迹的评估（Trajectory-Based Evaluation）]]

无论你使用什么技术栈，你都可以在下方找到适用于 **10+ 个主流代理框架**（LangChain、LangGraph、OpenAI Agents、Pydantic AI、CrewAI、Google ADK 等）真实且可直接复制的代码。

---

## AI 代理管道中的常见陷阱

AI 代理管道涉及推理（规划）和动作（工具调用）步骤，这些步骤会不断循环直到任务完成。推理层决定**做什么**，而动作层负责**怎么做**。
![[Pasted image 20261128121605.png]]

### 1. 推理层（Reasoning Layer）
由大模型驱动的推理层负责规划和决策，通常包括：
1. **理解用户意图**(**Understanding the user's intent**)：通过分析输入来确定潜在的任务和目标。
2. **分解复杂任务** (Decomposing complex tasks )：将复杂任务拆分为可串行或并行执行的更小、可管理的子任务。
3. **制定连贯的策略** (**Creating a coherent strategy**) ：勾勒出完成任务所需的步骤。
4. **根据当前上下文决定使用哪些工具以及顺序**。

推理质量主要受以下因素影响：
* **大模型选择**：不同模型的推理能力各异（如 `gpt-4o` 或 `claude-3.5-sonnet` 通常比小模型推理更好，但成本和延迟更高）。
* **提示词模板**：给大模型的系统提示词和指令极大地影响了其处理任务的方式。
* **温度（Temperature）**：较低的温度产生更具确定性、更集中的推理。

> **提示**：提示词模板可以说是改善推理层最重要的因素。

AI 代理评估旨在解决推理层的关键问题：
* 你的代理是否在创建**有效的计划**？
* 计划的**范围是否适当**？
* 计划是否**考虑了依赖关系**？
* 你的代理是否在**遵循自己的计划**？

### 2. Action Layer（动作层）
动作层是代理通过工具（函数调用、API、数据库等）与外部系统交互的地方，这里往往最容易出问题。通常包括：
1. 从可用选项中**选择正确的工具**。
2. 根据输入和上下文为工具调用**生成正确的参数**。
3. 在存在操作依赖时**以正确的顺序调用工具**。
4. **处理工具输出**并将其传回推理层。

> **注意**：工具使用失败是 AI 代理中最常见的问题之一。即使是最先进的大模型，也可能在选择适当工具、生成有效参数以及遵守工具调用顺序方面遇到困难。

AI 代理评估旨在解决动作层的关键问题：
* 你的代理是否在**选择正确的工具**？
* 你的代理是否调用了**正确数量的工具**？
* 你的代理是否以**正确的顺序**调用工具？
* 你的代理是否提供了**正确的参数**？
* 参数值是否从上下文中**正确提取**？
* 工具描述是否**足够清晰**？

### 3. Overall Execution（整体执行）
整体执行包含了推理层和动作层迭代工作的代理循环（Agentic loop），包括：
* 代理是否**完成了任务**？
* 代理的执行是否**高效**（没有不必要或冗余的步骤）？
* 代理是否在妥善**处理错误和边缘情况**？
* 代理是否**专注于任务**而不偏离主题？

---

## 开发中的代理评测（Agent Evals in Development）


1. **开发期评测的本质**：
   * 核心是通过**数据集（Datasets）** 和**指标（Metrics）** 来进行基准测试。
   * 你的指标可以对“黑盒输出”、“完整轨迹”或“单个组件”进行打分；而数据集则能确保你在**同一套金标准（Goldens）** 上，公平地对比代理的不同迭代版本。

2. **开发期评测能解决哪些灵魂拷问？**
   * **哪个版本的代理表现最好？** 在相同数据集上并排对比不同的实现。
   * **改动提示词（Prompt）会影响整体成功率吗？**  测试不同的提示词变体，并衡量它们对任务完成度的影响。
   * **新加的工具是在帮倒忙还是在帮忙？** 评估添加或修改工具是否真的提升了代理的性能。
   * **代理究竟死在哪一步？** 精准定位问题是源于糟糕的规划、选错了工具、还是传错了参数。

3. **前置条件：必须先进行 LLM 追踪（LLM Tracing）**
   * 在指标能够正常工作之前，你必须通过追踪告诉 `deepeval` 你的 AI 代理内部包含哪些组件。
   * 方法非常简单：只需在 AI 代理内部的函数上添加一个 `@observe` 装饰器。这能帮助 `deepeval` 绘制(map out) 出整个代理的执行轨迹树（Trace），且**不会为你的 AI 代理引入任何延迟**。

[[LLM 追踪（LLM Tracing）]]

https://deepeval.com/docs/evaluation-datasets

### 示例：为旅行预订代理配置追踪
```python
import json
from openai import OpenAI
from deepeval.tracing import observe
from deepeval.dataset import Golden, EvaluationDataset

client = OpenAI()
tools = [...]  # 工具 Schema

@observe(type="tool")
def search_flights(origin, destination, date):
    return [{"id": "FL123", "price": 450}, {"id": "FL456", "price": 380}]

@observe(type="tool")
def book_flight(flight_id):
    return {"confirmation": "CONF-789", "flight_id": flight_id}

@observe(type="llm")
def call_openai(messages):
    response = client.chat.completions.create(
        model="gpt-4o", messages=messages, tools=tools
    )
    return response

@observe(type="agent")
def travel_agent(user_input):
    messages = [{"role": "user", "content": user_input}]
    response = call_openai(messages)
    tool_call = response.choices[0].message.tool_calls[0]
    args = json.loads(tool_call.function.arguments)

    flights = search_flights(args["origin"], args["destination"], args["date"])
    cheapest = min(flights, key=lambda x: x["price"])
    
    messages.append({"role": "assistant", "content": f"Found flights. Booking cheapest: {cheapest['id']}"})
    booking = book_flight(cheapest["id"])
    return f"Booked flight {cheapest['id']} for ${cheapest['price']}. Confirmation: {booking['confirmation']}"
```

通过 `@observe()` 装饰，`deepeval` 会自动捕获嵌套的执行树结构，供后续指标分析。

在这段文字中，官方进一步解释了如何通过 `@observe()` 装饰器将代理的各个组件组装成一个完整的**执行追踪树（Execution Trace Tree）**。

### 核心要点总结：

1. **组件的角色分工与 `@observe(type=...)` 标记**：
   * **`@observe(type="tool")`**（用于 `search_flights` 和 `book_flight`）：标记为**工具 Span**，代表代理与外部系统交互的**动作层（Action Layer）**。
   * **`@observe(type="llm")`**（用于 `call_openai`）：标记为 **LLM Span**，代表大模型决定调用哪个工具的**推理层（Reasoning Layer）**。
   * **`@observe(type="agent")`**（用于 `travel_agent`）：标记为**顶层代理 Span**，负责统筹整个流程。

2. **嵌套执行与树状结构**：
   * 当调用顶层函数 `travel_agent()` 时，`deepeval` 会自动捕获这种层层嵌套的执行过程：代理 Span 内部包含了 LLM Span（推理）和工具 Span（动作），从而组合成一个**树状结构（Tree Structure）**。
   * 这个树状结构就是后续各种评估指标（Metrics）能够进行深度分析的基础。

3. **关于 `type` 参数的提示**：
   * `type` 参数虽然是可选的，但**强烈建议填写**。
   * 它能帮助 `deepeval` 理解你的代理架构，并决定把哪个特定的评估指标应用到哪个对应的 Span 上。如果不指定，它就会默认当成普通的自定义 Span。


---

### 评估推理层（Evaluating the Reasoning Layer）
`deepeval` 提供了两个轨迹指标来评估代理的推理和规划能力：
* [`PlanQualityMetric`]：评估生成的**计划**是否合乎逻辑、完整且高效。
	https://deepeval.com/docs/metrics-tool-correctness
* [`PlanAdherenceMetric`]：评估代理在执行过程中是否**遵循了自身的计划**，还是偏离了预期策略。
  [[计划依从度（Plan Adherence）指标详解]]
```python
from deepeval.metrics import PlanQualityMetric, PlanAdherenceMetric
from deepeval.dataset import EvaluationDataset, Golden

plan_quality = PlanQualityMetric()
plan_adherence = PlanAdherenceMetric()

dataset = EvaluationDataset(goldens=[
    Golden(input="Book a flight from NYC to London for next Monday")
])

for golden in dataset.evals_iterator(metrics=[plan_quality, plan_adherence]):
    travel_agent(golden.input)
```

---

### 评估动作层（Evaluating the Action Layer）
`deepeval` 提供了两个组件级指标来评估代理的工具调用能力：
* [`ToolCorrectnessMetric`]：评估代理是否**选择了正确的工具**并以期望的方式调用它们。
	https://deepeval.com/docs/metrics-tool-correctness
* [`ArgumentCorrectnessMetric`]：评估代理是否为每个工具调用**生成了正确的参数**。
	https://deepeval.com/docs/metrics-argument-correctness

这些指标应当直接挂载在 LLM 组件的 `@observe` 上：
```python
from deepeval.metrics import ToolCorrectnessMetric, ArgumentCorrectnessMetric

tool_correctness = ToolCorrectnessMetric()
argument_correctness = ArgumentCorrectnessMetric()

@observe(type="llm", metrics=[tool_correctness, argument_correctness])
def call_openai(messages):
    ...
```

---

### 评估整体执行（Evaluating Overall Execution）
`deepeval` 提供了两个轨迹指标来评估整体执行质量：
* [`TaskCompletionMetric`](/docs/metrics-task-completion)：评估代理是否通过完整的有序执行轨迹**成功完成了任务**。
* [`StepEfficiencyMetric`](/docs/metrics-step-efficiency)：评估代理是否通过检查轨迹来**高效完成任务**（避免不必要的冗余步骤）。

代理可能会完成任务，但执行效率低下，从而浪费了 Token 和时间。相反，一个无法完成任务的高效代理也无法提供任何价值。这两项指标对于全面的执行评估来说都至关重要。

这些指标通过分析完整的、有序的代理追踪轨迹（Trace），来全面评估其执行质量。
```python
from deepeval.metrics import TaskCompletionMetric, StepEfficiencyMetric

task_completion = TaskCompletionMetric()
step_efficiency = StepEfficiencyMetric()

# Create dataset
dataset = EvaluationDataset(goldens=[ Golden(input="Book the cheapest flight from NYC to LA for tomorrow")])

for golden in dataset.evals_iterator(metrics=[task_completion, step_efficiency]):
    travel_agent(golden.input)
```

---
TaskCompletionMetric 将评估代理是否确实按要求预订了机票，而 StepEfficiencyMetric 则会评估代理是否走了一条最直接的路线来完成任务。

> **信息提示**：  
> TaskCompletionMetric 和 StepEfficiencyMetric 均属于轨迹指标（Trajectory metrics）。它们**不能**独立使用，**必须**配合追踪（Tracing），并通过 evals_iterator 或 @observe 装饰器来使用。


## 端到端 vs 轨迹 vs 组件级评测总结
AI 代理评估可以在三个不同的范围（Scopes）内进行：

- **端到端评测（End-to-end evals）**：从代理的输入和输出对最终的黑盒结果进行评分，既不需要也不检查其内部的追踪轨迹（Trace）。
    
- **轨迹评测（Trajectory evals）**：将推理指标（PlanQualityMetric、PlanAdherenceMetric）和执行指标（TaskCompletionMetric、StepEfficiencyMetric）传递给 evals_iterator(metrics=[...])。它们需要追踪支持，并评估推理、工具调用、观察结果和其他步骤组成的完整有序序列。
    
- **组件级评测（Component-level evals）**：将动作层指标（ToolCorrectnessMetric、ArgumentCorrectnessMetric）通过 @observe(metrics=[...]) 直接附加到 LLM 组件的 @observe 装饰器上。它们评估的是做出工具调用决策的单个跨度（Span）。
    

这种区分至关重要，因为不同的指标需要不同的评估范围：

| 指标类型 | 评估范围 (Scope) | 核心原因 |
| :--- | :--- | :--- |
| **最终输出质量** | 端到端（黑盒） | 仅对结果评分，不依赖内部实现细节 |
| **推理与执行** | 轨迹（Trajectory） | 需要完整的有序追踪来评估规划、依从性、完成度和效率 |
| **工具选择与参数** | 组件级（Component-level） | 对做出工具调用决策的单个 LLM 跨度（Span）进行评分 |


你可以通过查阅[端到端评测](https://deepeval.com/docs/evaluation-end-to-end-llm-evals)、[基于轨迹的评测](https://deepeval.com/docs/evaluation-trajectory-based-llm-evals)以及[组件级评测](https://deepeval.com/docs/evaluation-component-level-llm-evals)的官方文档，来深入了解每种方法具体在何时使用。

https://deepeval.com/docs/evaluation-end-to-end-llm-evals
https://deepeval.com/docs/evaluation-trajectory-based-llm-evals [[多轮测试用例（Multi-Turn Test Case）]]
https://deepeval.com/docs/evaluation-component-level-llm-evals [[组件级 LLM 评估（Component-Level LLM Evaluation）]]

如果你需要评估某些自定义标准（如保持专业语气、遵循公司指南），可以使用 [`GEval`](/docs/metrics-llm-evals) 编写纯英文的自定义自然语言标准。

## 使用自定义评测（Using Custom Evals）

前面介绍的代理指标虽然很有用，但它们相对比较通用。如果你需要评估一些特定于你的业务场景的内容——比如你的代理是否保持了专业的语气、是否遵守了公司准则、或者是否清晰地解释了其推理过程？

这就是 **GEval** 派上用场的地方。GEval 是一个框架，它利用大模型作为裁判（LLM-as-a-judge），根据你用纯英文定义的**任何自定义标准**来评估输出。根据测试用例和评估目标的不同，它既可以应用于黑盒输出，也可以应用于特定的组件。




## 在 CI/CD 中运行 AI 代理评测

一旦你的代理在开发阶段通过了测试，你就会希望在每次推送（push）或提交 PR 时防止发生性能退化（regressions）。deepeval 通过 assert_test() 和 deepeval test run 命令无缝接入了 pytest，因此你的代理评测可以像运行其他任何测试套件一样运行——既可以在本地开发时执行，也可以在 CI/CD 中自动运行。

根据你的技术栈对代理进行埋点（instrument），然后针对你的金标准（goldens）对 pytest 测试进行参数化（parametrize），并调用 assert_test()。由于你的代理已经被追踪（traced），deepeval 会自动构建每一个测试用例——无需手动提取输入和输出：

```
import pytest
from deepeval import assert_test
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.metrics import TaskCompletionMetric
from deepeval.tracing import observe, update_current_trace

# 1. Load your dataset of goldens
dataset = EvaluationDataset(goldens=[Golden(input="What is pi rounded to 2 decimal places?")])

# 2. Instrument your agent
@observe()
def my_ai_agent(query: str) -> str:
    answer = "Pi rounded to 2 decimal places is 3.14."
    update_current_trace(input=query, output=answer)
    return answer

# 3. Evaluate end-to-end on each golden
@pytest.mark.parametrize("golden", dataset.goldens)
def test_llm_app(golden: Golden):
    my_ai_agent(golden.input)
    assert_test(golden=golden, metrics=[TaskCompletionMetric()])
    
```
*(支持 Python 的 LangChain、LangGraph、OpenAI、Pydantic AI、CrewAI 等多种主流框架，以及 TypeScript 的 Vitest 集成。)*

```bash
deepeval test run test_llm_app.py
```


---

## 使用编程助手进行代理评测 (Coding Assistants)

随着越来越多的代理开始由 Claude Code 或 Cursor 等编程助手编写，代码助手自带的框架（如 `CLAUDE.md`、插件等）通常**没有原生衡量代理输出是否对齐真实标准（Ground Truth）的概念**。

`deepeval` 填补了这一空白。只需安装一次技能：
```bash
npx skills add confident-ai/deepeval --skill "deepeval"
```
之后，你就可以对 Claude Code 说：“*给这个仓库添加评测并修复失败项*”，它会自己驱动整个 EDD 循环（生成数据集、运行测试、读取失败原因并迭代修复）。

想要全面了解评测框架在 AI 代理技术栈中所处的位置，以及它是如何无缝接入编程助手（Coding Agent）自身的框架中的，请阅读相关文章: https://deepeval.com/blog/what-is-an-eval-harness
[[评测框架（Eval Harness）：它是什么、如何使用以及为什么你应该关心它]]

---

## 生产环境中的代理评测 (Production Evals)

在生产环境中，重点从基准测试转变为**捕捉失败的轨迹**。真实用户总会找到你未曾预料的失败模式：
* 异步运行，不阻塞代理响应。
* 避免本地资源开销。
* **反哺下一次评测**：每一次失败的追踪轨迹都会转化为测试集里缺少的金标准。

通过运行 `deepeval login`，DeepEval 会在后台将失败的追踪轨迹导出到 [Confident AI 平台](https://www.confident-ai.com/products/llm-observability)，将其自动聚类并转化为下一次开发的测试用例。

---

## 总结

AI 代理可能会在多个层面上失败：
1. **推理层**：计划糟糕、忽略依赖、偏离计划。
2. **动作层**：选错工具、参数错误、调用顺序错误。
3. **整体执行**：任务未完成、步骤低效、偏离主题。

`deepeval` 针对不同范围提供了对应的指标（端到端、轨迹级、组件级）。通过将开发测试与生产监控相结合，你可以先于用户发现回归问题，精准定位代理故障，并持续保障 AI 代理的质量。