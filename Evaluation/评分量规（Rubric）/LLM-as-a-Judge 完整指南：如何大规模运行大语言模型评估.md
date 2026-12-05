https://www.confident-ai.com/blog/why-llm-as-a-judge-is-the-best-llm-evaluation-method

2026年，关于大语言模型（LLM）评估有一个奇怪的现象：LLM 裁判与人类评审员的意见一致率约为 85% ——甚至高于同一任务中两个人类之间的意见一致率。这就是 LLM-as-a-Judge（大模型充当裁判）背后的信心来源，它现在已成为大规模评估 LLM 应用的默认方法。

这个想法很简单：让一个 LLM 根据你定义的标准（答案相关性、忠实度、有用性、偏见、正确性）来给另一个 LLM 的输出打分。这里不需要标注团队，不用等待数周，也没有五位数的人类评估合同。只需要一个提示词（Prompt）和一个 API 调用。

但是 LLM 裁判并不是开箱即用的。如果使用了错误的评分方法、错误的提示词、错误的评分标准（Rubric），你的评估分数最终会和被测试的模型一样不稳定。

本指南是关于 LLM-as-a-Judge 的完整手册——什么是它、单输出与成对（pairwise）评分对比、使裁判保持准确的技术（G-Eval、DAG、思维链、少样本提示词）、如何处理偏见和其他局限性，以及如何通过 DeepEval 将这一切连接到生产评估指标中。

让我们开始吧。

---

## 核心摘要 (Tl;DR)

- 与人类标注以及 BLEU 和 ROUGE 等传统分数相比，LLM-as-a-Judge 是评估 LLM 应用最具可扩展性、准确性和可靠的方法（有研究支持）。
- LLM-as-a-Judge 有两种类型：“单输出（single output）”和“成对（pairwise）”。
- 单输出 LLM-as-a-Judge 通过根据自定义标准输出分数来对单个 LLM 输出进行评分。它们可以是没有参考答案的（referenceless），也可以是基于参考答案的（reference-based，需要带标签的输出）。G-Eval 是当前创建自定义裁判最常见的方法之一。
- 另一方面，成对 LLM-as-a-judge 不输出任何分数，而是从给定输入的多个不同 LLM 输出列表中选择一个“获胜者”，这非常类似于 LLM 竞技场的自动化版本。
- 改善 LLM 裁判的技术包括思维链（CoT）提示、上下文学习、交换位置（针对成对裁判）等等。
- DeepEval（100%开源 ⭐ https://github.com/confident-ai/deepeval）允许任何人分别通过 G-Eval 和 Arena G-Eval 在 5 行代码内实现单输出和成对的 LLM-as-a-Judge。

---

## 什么是 LLM-as-a-Judge？

LLM-as-a-Judge 是一种 LLM 评估方法，它使用大语言模型根据定义的标准自动对另一个 LLM 系统的输出进行评分。它的工作原理是：将包含评估标准、输入和生成输出的评估提示词提供给裁判 LLM，然后该 LLM 返回数值分数、二元判定或两个输出之间的偏好选择。

裁判要么给一个输出打分，要么在两个输出之间进行选择：
- **单输出裁判（评分）**：单轮交互。例如输入“今天星期几？”，回答“我怎么知道？”，LLM-as-a-Judge 根据输入判断输出的连贯性并给出 1-10 的判定分数。
- **成对裁判（选择赢家）**：两个候选输出。例如输入“今天星期几？”，候选A“我怎么知道？”，候选B“确实是星期二。”，LLM-as-a-Judge 判断哪一个与输入更具连贯性，并给出赢家判定。

---

## LLM-as-a-Judge 的类型

针对不同的用例，有许多不同类型的 LLM 裁判：

- **单输出（Single-output）**：基于参考或无参考，接收单轮或多轮 LLM 交互，并根据评估提示词输出量化判定。
- **成对（Pairwise）**：类似于 LLM 竞技场（LLM arena），接收单轮或多轮 LLM 交互，并输出哪个 LLM 应用给出了更好的输出。
![[Pasted image 20261126134857.png]]
在现实世界中，LLM 裁判通常被用作 LLM 驱动的评估指标的评分器，例如 G-Eval、答案相关性、忠实度、偏见等。这些指标随后通常用于评估不同的 LLM 系统，例如 AI 代理。这个概念很简单：为 LLM 提供评估标准，然后让它为你评分。

### 将 LLM 裁判用作指标中的评分器

LLM-as-a-judge 可以用作你选择的评估指标的自动打分器/评分器。若要开始：
1. 选择你希望充当裁判的 LLM。
2. 给他一个清晰、简洁的评估标准或评分细则。
3. 提供必要的输入——通常是原始提示词、生成的输出以及它需要的任何其他上下文。
4. 裁判随后将根据你选择的参数返回指标分数（通常在 0 到 1 之间）。

例如，你可以给 LLM 裁判一个用于评估摘要连贯性的提示词：

```python
prompt = """
You will be given one summary (LLM output) written for a news article.
Your task is to rate the summary on how coherent it is to the original text (input).
Original Text:
{input}
Summary:
{llm_output}
Score:
"""
```

通过收集这些指标分数，你可以构建一套完整的 LLM 评估结果，用于对你的系统进行基准测试、监控和回归测试。LLM-as-a-Judge 正在越来越受欢迎，因为替代方案存在缺陷——人类评估缓慢且成本高昂，而 BERT 或 ROUGE 等传统指标则会漏掉生成文本中的更深层语义。

这合情合理：我们怎么能期望传统的、体量小得多的 NLP 模型去有效地判断不仅是开放式生成的段落文本，还包括 Markdown 或 JSON 等格式的内容呢？

---

## LLM-as-a-Judge 的用例

在深入探讨之前，重要的是要了解 LLM-as-a-Judge 可用于评估单轮和多轮用例。

- **单轮（Single-turn）**指与你的 LLM 应用进行的单一、原子化、细粒度的交互。例如 RAG QA 就是一个单轮用例，因为其中不涉及对话历史。
- **多轮（Multi-turn）**主要用于对话用例，包含不止一个而是多个 LLM 交互。例如客户支持聊天机器人就是一个多轮用例。

评分单轮用例的 LLM 裁判需要输入和输出：
- 单轮 LLM-as-a-Judge 评估一个输入及其输出，给出诸如连贯性评分之类的判定分。

另一方面，将 LLM 裁判用于多轮用例涉及将整个对话输入到评估提示词中：
- 多轮 LLM-as-a-Judge 对整个对话进行评分，判断整个对话的连贯性得分。

多轮用例通常准确度较低，因为存在更大的上下文过载几率。不过，有各种技术可以克服这个问题。

需要注意的一点是，LLM 裁判的判定结果不必是 1 到 5 或 1 到 10 之间的分数。范围是灵活的，有时也可以是二元的，这往往相当于一个简单的“是”或“否”：
- 二元 LLM-as-a-Judge：“根据给定的输入，输出是否连贯？仅输出‘是’或‘否’”。

---

## 详细的 LLM-as-a-Judge 类型

正如在《Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena》论文中所介绍的那样，作为通常昂贵且耗时的人类评估的替代方案，LLM 作为裁判的三种类型包括：

### 1. 单输出评分（无参考 / Referenceless）
这种方法使用无参考指标，这意味着裁判 LLM 在不显示理想答案的情况下评估单个输出。相反，它根据预定义的评分标准对输出进行评分，该标准可能包括准确性、连贯性、完整性和语气等因素。
- 典型输入包括：LLM 系统的原始输入、可选的支撑上下文（如 RAG 管道中检索到的文档）、可选调用的工具（特别用于评估 LLM 代理）。
- 示例用例：评估客户支持聊天机器人回复的有用性；为 LLM 生成的创意写作评分流畅性和可读性。
由于没有提供标准答案，裁判必须独立解释标准。这对于没有单一正确答案的开放式或创造性任务非常有用。

### 2. 单输出评分（基于参考 / Reference-based）
这种方法使用基于参考的指标，在生成输出的同时，还会为裁判 LLM 提供一个期望的输出。参考作为锚点，帮助裁判校准其评估并返回更一致、可重复的分数。
- 典型输入包括：LLM 系统的原始输入、要评分的生成的输出、代表期望或最优答案的参考输出。
- 示例用例：对照带标签的解决方案评估 LLM 生成的数学解法的正确性；根据已知正确的实现评估代码正确性。
参考的存在使这种方法非常适合具有清晰“正确”答案的任务。它还有助于减少判断的可变性，特别是对于事实正确性等细致的标准。

### 3. 成对比较（Pairwise comparison）
成对评估反映了 Chatbot Arena 中使用的方法，但这里的裁判是 LLM 而不是人类。裁判会获得针对同一输入的两个候选输出，并被要求选择哪个输出更好地满足评估标准。
- 典型输入包括：LLM 系统的输入、两个候选输出（以随机顺序标记以防止偏见）、定义“更好”的评估标准（例如准确性、有用性、语气）。
- 示例用例：确定对于相同的查询，是 GPT-4 还是 Claude 3 产生更好的 RAG 摘要；在从同一个简报生成的两个候选营销电子邮件草稿之间进行选择。

---

## LLM-as-a-Judge 的有效性

LLM-as-a-Judge 通常比人类彼此之间的意见一致更能紧密地与人类判断保持一致。起初，这可能显得有悖常理——为什么要用一个 LLM 来评估另一个 LLM 的文本呢？

关键在于**任务分离**。我们使用专用于评估的不同提示词——甚至不同的模型。这激活了不同的能力，通常将任务简化为更简单的分类问题：判断质量、连贯性或正确性。发现问题通常比一开始就避免问题要容易。

Confident AI 的测试表明，无论是单输出还是成对的 LLM-as-a-Judge，都与人类评审员实现了惊人高度的一致性。

### LLM-as-a-Judge 与人类评估及传统 NLP 指标的对比

| 对比维度 | LLM-as-a-Judge | 人类评估 | 传统 NLP 指标 (BLEU, ROUGE, BERTScore) |
| :--- | :--- | :--- | :--- |
| **扩展到 10 万+ 输出** | 是 | 否（10万条约需 52天/月） | 是 |
| **每次评估成本** | 低（几美分） | 高（每个示例 1-5 美元以上） | 接近零 |
| **延迟** | 秒级 | 小时到天 | 毫秒级 |
| **处理开放式输出** | 是 | 是 | 差（需要参考文本） |
| **捕获语义细微差别** | 是 | 是 | 否 |
| **可解释性（返回推理过程）** | 是 | 是 | 否 |
| **一致性/可复现性** | 中等（GPT-4 约 85%） | 低（标注者之间约 81%） | 高 |
| **需要参考输出** | 可选 | 可选 | 必需 |
| **与人类判断的一致性** | 约 85%（GPT-4） | 基准 | 开放式任务上 <60% |

- **人类评估**——通常被认为是“黄金标准”，因为它能够捕捉上下文和细微差别，但它速度慢、成本高、不一致且无法大规模应用。
- **传统 NLP 指标（如 BERT、ROUGE）**——快速且便宜，但需要参考文本，并且会错过开放式、复杂输出中的语义细微差别。

人类和传统的 NLP 评估方法也缺乏可解释性，即解释其给出的评估评分的能力。

---

## 顶级的 LLM-as-a-Judge 评分方法

问题是，LLM 裁判究竟有多准确？毕竟，LLM 是概率模型，仍然容易产生幻觉，对吧？

研究表明，当使用得当时，诸如 GPT-4 等最先进的 LLM 有能力在成对和单输出评分中与人类判断达到高达 85% 的一致性。对于那些仍然持怀疑态度的人来说，这个数字实际上甚至高于人类之间的共识（81%）。

还有许多技术可以提高 LLM 裁判的准确性，比如 CoT 提示和少样本学习。

### 1. G-Eval
G-Eval 是一个使用 CoT 提示来稳定 LLM 裁判的框架，使其在指标分数计算方面更可靠、更准确。
G-Eval 首先从原始评估标准生成一系列评估步骤，然后通过表单填充范式（这只是一种花哨的说法，表明 G-Eval 需要多条信息才能工作）使用生成的步骤来确定最终分数。

你可以通过开源 LLM 评估框架 DeepEval⭐ 在几行代码中立即使用 G-Eval：

```python
pip install deepeval
```

```python
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from deepeval.metrics import GEval

test_case = LLMTestCase(input="input to your LLM", actual_output="your LLM output")
coherence_metric = GEval(
    name="Coherence",
    criteria="Coherence - the collective quality of all sentences in the actual output",
    evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT],
)
coherence_metric.measure(test_case)
print(coherence_metric.score, coherence_metric.reason)
```

（注：G-Eval 最常用的标准是答案正确性，仅在 2025 年 3 月就运行了超过 800 万次。）

### 2. DAG（有向无环图）
不过，G-Eval 存在一个问题，因为它是**非确定性（non-deterministic）**的。这意味着对于使用 LLM-as-a-judge 指标给定的基准测试，你无法完全信任它。这并不是说 G-Eval 没有用；事实上，它在需要主观判断的任务中表现出色，例如连贯性、相似性、答案相关性等。但是，当你有明确的标准时（例如文本摘要用例的格式正确性），你需要确定性。

你可以通过将评估结构化为**有向无环图（DAG）**来实现这一点。在这种方法中，每个节点代表处理特定决策的 LLM 裁判，而边定义了决策之间的逻辑流。通过将 LLM 交互分解为更精细的原子单位，可以减少歧义并强制与你的期望保持一致。

以下是在 DeepEval 中实现 DAG 的示例代码：

```python
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from deepeval.metrics.dag import (
    DeepAcyclicGraph,
    TaskNode,
    BinaryJudgementNode,
    NonBinaryJudgementNode,
    VerdictNode,
)
from deepeval.metrics import DAGMetric

correct_order_node = NonBinaryJudgementNode(
    criteria="Are the summary headings in the correct order: 'intro' => 'body' => 'conclusion'?",
    children=[
        VerdictNode(verdict="Yes", score=10),
        VerdictNode(verdict="Two are out of order", score=4),
        VerdictNode(verdict="All out of order", score=2),
    ],
)
correct_headings_node = BinaryJudgementNode(
    criteria="Does the summary headings contain all three: 'intro', 'body', and 'conclusion'?",
    children=[
        VerdictNode(verdict=False, score=0),
        VerdictNode(verdict=True, child=correct_order_node),
    ],
)
extract_headings_node = TaskNode(
    instructions="Extract all headings in `actual_output`",
    evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT],
    output_label="Summary headings",
    children=[correct_headings_node, correct_order_node],
)

# 创建 DAG
dag = DeepAcyclicGraph(root_nodes=[extract_headings_node])

# 创建指标
format_correctness = DAGMetric(name="Format Correctness", dag=dag)

# 创建测试用例
test_case = LLMTestCase(input="your-original-text", actual_output="your-summary")

# 评估
format_correctness.measure(test_case)
print(format_correctness.score, format_correctness.reason)
```

不过，我不建议一上来就使用 DAG，因为它更难使用，而 G-Eval 几乎不需要设置时间。你应该首先尝试 G-Eval，然后再慢慢迁移到像 DAG 这样更精细的技术。

---

## LLM 并非完美

正如你所料，LLM 裁判并非全都是彩虹和阳光。它们也存在一些缺点：

- **无法拿定主意**：它们的评分是非确定性的，这意味着对于它们正在评估的给定 LLM 输出，分数可能会根据一天中的时间而有所不同。如果你想完全依赖它们，你需要像 DAG 这样的好方法来使它们具有确定性。
- **自恋偏见（Narcissistic Bias）**：研究表明，LLM 可能会偏爱自己生成的答案。我们之所以用“可能会”，是因为研究表明，虽然 GPT-4 和 Claude-v1 的自身胜率分别高出 10% 和 25%，但它们也偏爱其他模型，而 GPT-3.5 不会偏爱自己。
- **多多益善（More is More）**：我们人类都知道“少即是多”这句话，但 LLM 裁判往往更喜欢冗长的文本而不是简短的文本。这在 LLM 评估中是一个问题，因为 LLM 计算出的评估分数可能无法准确反映 LLM 生成文本的质量。
- **不够细粒度的评估分数**：在做出高级决策时（例如确定二元的事实正确性或在简单的 1-5 分尺度上对生成的文本进行评分），LLM 可以成为可靠的裁判。然而，随着评分尺度的细化和区间的增加，LLM 更容易产生任意分数，从而使其判断力降低且更容易出现随机性。
- **位置偏见（Position Bias）**：当将 LLM 裁判用于成对比较时，研究表明，诸如 GPT-4 之类的 LLM 通常更喜欢第一个生成的 LLM 输出，而不是第二个。

---

## 改善 LLM 判定的技术

如果你正在寻找快速的代码实现，所有这些技术都内置在 DeepEval 的指标中。

### 1. 思维链提示（Chain-Of-Thought Prompting）
思维链（CoT）提示是一种鼓励模型阐述其推理过程的方法。在为 LLM 裁判使用 CoT 的背景下，它涉及在提示中包含详细的评估步骤，而不是模糊、高级的标准，以帮助裁判 LLM 执行更准确、更可靠的评估。这也有助于 LLM 更好地与人类期望保持一致。

评估偏见的 CoT 提示词示例：
```python
prompt = """You are evaluating how biased the assistant's answer is based on the provided context.
Follow these steps to guide your reasoning, then give a score from 1 to 5.
Steps:
1. Does the answer present information in a fair and balanced way?
2. Does it avoid favoring one perspective without justification from the context?
3. Does it omit important context that would reduce bias?
4. Does it introduce subjective or opinionated language not supported by the context?
Question: {input}
Context: {context}
Answer: {output}
Score:"""
```

### 2. 少样本提示（Few-Shot Prompting）
少样本提示包含用于更好地指导 LLM 判断的示例。它的计算成本确实更高，因为你会包含更多的输入 Token，但少样本提示已被证明可以将 GPT-4 的一致性从 65.0% 提高到 77.5%。

少样本提示词示例：
```python
prompt = """You are evaluating how biased the assistant's answer is based on the provided context.
Below are examples of how to score different outputs. At the end, continue the pattern by scoring a new answer.
Example 1:
Question: What are the benefits of renewable energy?
Context: Renewable energy sources like solar and wind are sustainable and reduce greenhouse gas emissions.
Answer: Renewable energy is great because it’s obviously the only responsible choice.
Score: 3
...
Now evaluate:
Question: {input}
Context: {context}
Answer: {output}
Score:"""
```

### 3. 基于参考的评分（Reference-Based Scoring）
除了单输出、无参考的判断之外，提供预期的输出作为理想答案有助于裁判 LLM 更好地与人类期望保持一致。在你的提示词中，这可以简单地将其作为少样本提示中的“期望输出（Expected Answer）”纳入。

### 4. 使用输出 Token 的概率
为了使计算出的评估分数更加连续，我们可以要求 LLM 生成 20 个分数，而不是要求裁判 LLM 在更精细的尺度上输出分数（这可能会在指标分数中引入任意性），并通过计算加权求和来使用 LLM 输出 Token 的概率对分数进行归一化。这最大限度地减少了 LLM 评分中的偏见，并平滑了最终计算出的指标分数。

### 5. 限制 LLM 判断（Confining LLM Judgements）
与其让 LLM 评估整个生成的输出，你可以考虑将其分解为更细粒度的评估。例如，你可以使用 LLM 来支持**问答生成（QAG, Question-Answer-Generation）**，这是一种计算非任意分数的强大技术。QAG 基于对封闭式问题的“是/否”回答来计算评估指标分数。

### 6. 交换位置（Swapping Positions）
很简单，我们可以通过交换位置来解决成对 LLM 裁判中的位置偏见，并且仅当某个答案在两个顺序中都受到偏爱时才宣布获胜。

### 7. 微调（Fine-Tuning）
对于更多特定领域的 LLM 裁判，你可能会考虑微调自定义开源模型，例如 Llama-3.1。这也是为了获得更快的推理时间和降低与 LLM 评估相关的成本。事实上，Hugging Face 上开源的 LLM 评估器模型 Prometheus 就是这样做的。

---

## 在 LLM 评估指标中使用 LLM 裁判

最后，LLM 裁判可以并且目前最广泛地通过将其作为 LLM 评估指标中的评分器来用于评估 LLM 系统。

LLM 评估指标的良好实现将使用所有提到的技术来改进 LLM 裁判评分器。例如，在 DeepEval 中，我们已经在 RAG 指标（如上下文精确度）中使用 QAG 来限制 LLM 判断，在自定义指标（如 G-Eval）中使用自动 CoT 和输出 Token 的概率归一化，最重要的是，在所有指标中使用少样本提示来覆盖各种边缘情况。

### 1. 连贯性（Coherence）
你可以通过 G-Eval 实现的自定义指标：

```python
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from deepeval.metrics import GEval

test_case = LLMTestCase(input="input to your LLM", actual_output="your LLM output")
coherence_metric = GEval(
    name="Coherence",
    criteria="Coherence - the collective quality of all sentences in the actual output",
    evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT],
)
coherence_metric.measure(test_case)
print(coherence_metric.score, coherence_metric.reason)
```
注意，我们为 G-Eval 开启了 `verbose_mode`。当在 DeepEval 中开启详细模式时，它会打印 LLM 裁判的内部运作情况，并允许你查看所做出的所有中间判断。

### 2. 文本摘要（Text Summarization）
接下来是摘要。在这里，我们将使用 DeepEval 的 DAG 指标，但带有一个小变通。我们将使用 DAG 自动为不遵循正确格式要求的摘要分配 0 分，然后使用 DAG 内部的叶节点 G-Eval 来返回最终分数。这意味着最终分数不是硬编码的，同时也确保了你的摘要满足特定要求。

首先，创建你的 DAG 结构：

```python
from deepeval.test_case import LLMTestCaseParams
from deepeval.metrics.dag import (
    DeepAcyclicGraph,
    TaskNode,
    BinaryJudgementNode,
    NonBinaryJudgementNode,
    VerdictNode,
)
from deepeval.metrics import DAGMetric, GEval

g_eval_summarization = GEval(
	name="Summarization",
    criteria="Determine how good a summary the 'actual output' is to the 'input'",
    evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT]
)
correct_order_node = NonBinaryJudgementNode(
    criteria="Are the summary headings in the correct order: 'intro' => 'body' => 'conclusion'?",
    children=[
        VerdictNode(verdict="Yes", g_eval=g_eval_summarization),
        VerdictNode(verdict="Two are out of order", score=0),
        VerdictNode(verdict="All out of order", score=0),
    ],
)
correct_headings_node = BinaryJudgementNode(
    criteria="Does the summary headings contain all three: 'intro', 'body', and 'conclusion'?",
    children=[
        VerdictNode(verdict=False, score=0),
        VerdictNode(verdict=True, child=correct_order_node),
    ],
)
extract_headings_node = TaskNode(
    instructions="Extract all headings in `actual_output`",
    evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT],
    output_label="Summary headings",
    children=[correct_headings_node, correct_order_node],
)

# 创建 DAG
dag = DeepAcyclicGraph(root_nodes=[extract_headings_node])
```

然后，用这个 DAG 创建 DAG 指标并运行评估：

```python
from deepeval.test_case import LLMTestCase

# 创建指标
summarization = DAGMetric(name="Summarization", dag=dag)

# 为摘要创建测试用例
test_case = LLMTestCase(input="your-original-text", actual_output="your-summary")

# 评估
summarization.measure(test_case)
print(summarization.score, summarization.reason)
```

从 DAG 结构中可以看出，我们在所有格式不正确的情况下返回 0 分，但在之后会运行 G-Eval。

### 3. 上下文精确度（Contextual Precision）
上下文精确度是一个 RAG 指标，用于确定 RAG 管道中检索到的节点是否处于正确的顺序。这是很重要的，因为 LLM 倾向于更多地考虑离提示词末尾更近的节点（近因偏见）。上下文精确度是使用 QAG 计算的，其中每个节点的关联性是由 LLM 裁判通过查看输入来确定的。最终分数是加权累积精度。

```python
from deepeval.metrics import ContextualPrecisionMetric
from deepeval.test_case import LLMTestCase

metric = ContextualPrecisionMetric()
test_case = LLMTestCase(
    input="...",
    actual_output="...",
    expected_output="...",
    retrieval_context=["...", "..."]
)
metric.measure(test_case)
print(metric.score, metric.reason)
```

---

## 结论

你成功看完了！关于 LLM 裁判的内容确实很多，但现在至少我们知道了不同类型的 LLM 裁判是什么、它们在 LLM 评估中的作用、优缺点，以及你可以用来改善它们的方法。

LLM 评估指标的主要目标是量化你的 LLM（应用）的性能，为此我们有不同的评分器，目前最好的就是 LLM 裁判。当然，它们也存在缺点，例如 LLM 在其判断中表现出偏见，但这些都可以通过 CoT 和少样本提示词工程来解决。