https://deepeval.com/docs/evaluation-llm-tracing

追踪（Tracing）你的 LLM 应用可以记录其从头到尾的完整执行过程。这使得评估 AI 代理所采取的完整轨迹、调试单个组件以及监控任何 [LLM 交互]（无论应用变得多么复杂）成为可能。

---

## 快速摘要

一个 LLM 追踪（Trace）由多个单独的**跨度（Span）**组成。Span 是一个灵活的、用户定义的评估或 debugging 作用域。应用的完整 Trace 包含一个或多个 Span。

Trace 和 Span 如何映射到 `deepeval` 中的评估范围：
* **Trace（追踪）**：捕获完整的运行过程。其顶层的 [`LLMTestCase`](/docs/evaluation-test-cases) 字段支持[端到端评测](/docs/evaluation-end-to-end-llm-evals)，而其有序的 Span 树支持[基于轨迹的评测](/docs/evaluation-trajectory-based-llm-evals)。
* **Span（跨度）**：是用于[组件级评测](/docs/evaluation-component-level-llm-evals)的 `LLMTestCase`——参数完全相同，但它们描述的是**在该特定组件内部**发生了什么（检索器、工具、LLM 调用、代理步骤）。

因此，同一个 Trace 可以承载三种范围的评估：可观察到的结果、完整的代理轨迹以及选定的各个组件。你已经习惯用于单元式评测的原语（`LLMTestCase`、[指标](/docs/metrics-introduction)、金标准）可以跨这些范围工作。

> **深入了解：deepeval 的追踪是非侵入式的（Non-intrusive）**
> `deepeval` 的追踪是非侵入式的，它**只需要极少量的代码修改**且**不会给你的 LLM 应用增加延迟**。
> * **概念熟悉**：追踪 LLM 应用中的组件平均只需 3 行代码，使用的正是你已经熟悉的 `LLMTestCase` 和[指标](/docs/metrics-introduction)。
> * **不影响生产代码**：如果你担心追踪会影响生产环境中的 LLM 调用，完全不会。因为你为追踪添加的 `@observe` 装饰器只有在评估期间被显式调用时才会执行。
> * **非主观臆断（Non-opinionated）**：`deepeval` 不关心你把什么视为“组件”——事实上，只要你能在该范围内设置用于评估的 `LLMTestCase`，组件可以是任何东西、任何范围。

追踪只在你希望它运行的时候运行，只需 3 行代码（支持 Python 和 TypeScript）：
```python
from deepeval.tracing import observe, update_current_span
from deepeval.metrics import AnswerRelevancyMetric
from openai import OpenAI

client = OpenAI()

@observe(metrics=[AnswerRelevancyMetric()])
def get_res(query: str):
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": query}]
    ).choices[0].message.content

    update_current_span(input=query, output=response)
    return response
```

---

## 为什么需要追踪？

追踪将本地的评测循环——运行代理、检查追踪轨迹、识别失败的 Span、修改提示词或代码、再次运行评测——变成了一个你和编程助手都可以顺畅驱动的过程：

具体而言，追踪你的 LLM 应用可以让你：
* **动态生成测试用例**：许多组件依赖于上游输出。追踪允许你在数据流经系统时在运行时定义 `LLMTestCase`。
* **精准调试**：确切查看故障发生的位置和原因——无论是工具调用、中间输出还是上下文检索步骤。
* **对特定组件运行有针对性的指标**：将 `LLMTestCase` 附加到代理、工具、检索器或 LLM 上，并应用答案相关性（answer relevancy）或上下文精确度（context precision）等指标，而无需重构你的应用。
* **评估完整的代理轨迹**：将轨迹指标传递给 `evals_iterator()`，以分析计划、模型调用、工具、交接和中间步骤是如何协同工作的。
* **使用追踪数据运行端到端评测**：当你只需要对追踪的可观察输入和输出进行评分时，可以使用黑盒指标。

> **提示：轨迹评估必须依赖追踪**
> 仅靠输出无法证明代理是否遵循了计划、是否选择了高效的路径、或者是否从失败的步骤中恢复。追踪保留了有序的执行路径，以便[轨迹指标](/docs/evaluation-trajectory-based-llm-evals)在运行结束后对其进行评估。

---

## 设置你的第一个追踪

要在 LLM 应用中设置追踪，你需要理解两个核心概念：
* **Trace（追踪）**：应用的完整执行，其有序的 Span 构成了运行期间所走的轨迹。
* **Span（跨度）**：特定的组件或工作单元——如 LLM 调用、工具调用或文档检索。

追踪可以在本地运行，无需账号。如果要将追踪发送到 Confident AI，请登录：
```bash
deepeval login
```

`deepeval` 还为主流代理框架提供了**一流的集成（First-class integrations）**，只需零行或一行设置代码即可生成追踪。

*(支持手动埋点、LangChain、LangGraph、OpenAI、Pydantic AI、AgentCore、Strands、Anthropic、LlamaIndex、OpenAI Agents、Google ADK、CrewAI 等多种框架的开箱即用代码)*。

---

## 在 Trace 和 Span 上设置测试用例

这是本页**最重要的概念**：Trace 保留了顶层的测试用例和有序的 Span 树，而每个 Span 都可以携带自己的组件测试用例。

* **Trace = 端到端结果 + 代理轨迹**：Trace 级别的 `LLMTestCase` 描述了用户问了什么以及应用最终产生了什么，而嵌套的 Span 则保留了它们之间所走的路径。使用前者进行[端到端评测](/docs/evaluation-end-to-end-llm-evals)，使用完整的有序追踪进行[基于轨迹的评测](/docs/evaluation-trajectory-based-llm-evals)。通过 `update_current_trace` 设置 Trace 级别字段。
* **Span = 组件级 `LLMTestCase`**：参数相同，但范围限于**在该单个组件内部**发生的事情（检索器、工具、单个 LLM 调用）。用于[组件级评测](/docs/evaluation-component-level-llm-evals)。通过 `update_current_span` 设置。

两个函数接受**相同**的 `LLMTestCase` 参数，并且可以从 `@observe` 代码内部的任何地方调用。典型的模式是在你想要单独评分的组件内部设置 Span 级别的测试用例，让 Trace 级别的数据从这些 Span 累积，并保留完整的 Span 顺序供轨迹指标使用：

```python
from openai import OpenAI
from deepeval.tracing import observe, update_current_trace, update_current_span

@observe()
def retriever(query: str) -> list[str]:
    chunks = ["List", "of", "text", "chunks"]
    update_current_span(input=query, retrieval_context=chunks)   # Span 测试用例
    update_current_trace(retrieval_context=chunks)               # 贡献给 Trace 测试用例
    return chunks

@observe()
def llm_app(query: str) -> str:
    chunks = retriever(query)
    res = OpenAI().chat.completions.create(
        model="gpt-4o", messages=[{"role": "user", "content": f"{query}\n\n{chunks}"}],
    ).choices[0].message.content

    update_current_span(input=query, output=res)       # Span 测试用例
    update_current_trace(input=query, output=res)      # 完成 Trace 测试用例
    return res
```

你可以从不同的 Span **多次**调用这两个函数——数值会在多次调用之间进行合并，后调用的会覆盖先调用的。

---

## 将测试用例参数映射到 Trace 和 Span

`update_current_trace` 和 `update_current_span` 接受与 [`LLMTestCase`](/docs/evaluation-test-cases) 一一对应的关键字参数（`actual_output` 在 Trace/Span 上简化为 `output`）：

| `LLMTestCase` 参数 | `update_current_trace` / `update_current_span` 对应项 |
| :--- | :--- |
| `input` | `input` |
| `actual_output` | `output` |
| `expected_output` | `expected_output` |
| `retrieval_context` | `retrieval_context` |
| `context` | `context` |
| `tools_called` | `tools_called` |
| `expected_tools` | `expected_tools` |
| `tags` | `tags` *(仅限 Trace)* |
| `metadata` | `metadata` |

> **提示：在评测中使用标签和元数据**
> `tags` 和 `metadata` 不仅用于过滤和可视化——它们是真实的测试用例字段，像 [`GEval`](/docs/metrics-llm-evals) 这样的自定义指标可以读取它们。

---

## 为编程助手美化追踪（Prettifying Traces）

追踪不仅是给人看的。当你本地运行评测且指标失败时，失败的追踪也会被像 **Claude Code、Codex 和 Cursor** 这样的编程助手加载到上下文中，以判断到底是哪个提示词、检索器或工具引起了回归。

### 1. Trace 名称
默认情况下，Trace 没有名字。在运行时使用 `update_current_trace(name=...)` 设置一个名字，以便让失败的运行显示为“客户支持流程在检索器处失败”，而不是晦涩的函数名。

### 2. Span 类型
`@observe` 上的 `type` 参数是一个**标签（Label）**，而不是评测输入。它**不影响评分**——指标只关心 Span 的作用域。它的作用是将追踪树从通用的调用图变成带类型的图，以便编程助手能立刻识别。

内置的四种类型及特定参数：
* **`"llm"`**：语言模型调用。参数：`model`、`cost_per_input_token`、`cost_per_output_token`。
* **`"retriever"`**：从向量数据库获取文本块。参数：`embedder`。
* **`"tool"`**：LLM/代理调用的函数。参数：`description`。
* **`"agent"`**：自主决策步骤。参数：`available_tools`、`handoff_agents`。
* **其他任意值（默认）**：自定义或通用分组。

---

## 在运行时引用金标准（Reference Goldens at Runtime）

在 `deepeval` 中，**金标准（Golden）**是指标所使用的参考测试用例（例如用于比较实际输出与预期输出）。在评估期间，你可以读取活动的金标准并将其 `expected_output` 传递给 Span 或 Trace：

```python
from deepeval.dataset import get_current_golden
from deepeval.tracing import observe, update_current_span, update_current_trace

@observe()
def tool(input: str):
    result = ...  # 生产你的模型或工具输出

    golden = get_current_golden()                  # 当前测试的活动金标准
    expected = golden.expected_output if golden else None

    update_current_span(input=input, output=result, expected_output=expected)
    update_current_trace(input=input, output=result, expected_output=expected)
    return result
```

---

## 在关机前刷新追踪（Flushing Traces）

追踪是通过后台线程分批导出到 Confident AI 的，因此在最后一次追踪调用后立即终止的进程可能会在发送这些追踪之前退出。调用 `flush_traces()` 以等待它们发送完毕：

```python
import deepeval

def main():
    run_agent()

    if not deepeval.flush_traces(timeout=30.0):
        print("某些追踪在关机前未发送成功")
```
对于异步代码，请使用 `a_flush_traces()`。

---

## 评估生产追踪（Evaluating Production Traces）

以上所有内容完全在本地运行——你不需要账号。一旦你的应用上线，相同的追踪可以发送到 [Confident AI](https://www.confident-ai.com/products/llm-observability)，它会在任何人编写评测之前浮现失败的生产追踪，将其聚类为故障模式，并展示用户情绪和行为。

只需登录即可零额外代码实现：
```bash
deepeval login
```

登录后，带有 `@observe` 装饰的应用会实时流式传输其追踪。失败的追踪可以被路由给标注员，并转化为下一次评测的金标准。

---

## 下一步

现在你有了追踪，你可以评估端到端的观察结果、完整的代理轨迹或单个组件：
* **[端到端评测](/docs/evaluation-end-to-end-llm-evals)**：将可观察的输入和输出作为黑盒进行评分。
* **[基于轨迹的评测](/docs/evaluation-trajectory-based-llm-evals)**：对 AI 代理所走的完整有序路径进行评分。
* **[组件级评测](/docs/evaluation-component-level-llm-evals)**：对追踪内部选定的 Span 进行评分。