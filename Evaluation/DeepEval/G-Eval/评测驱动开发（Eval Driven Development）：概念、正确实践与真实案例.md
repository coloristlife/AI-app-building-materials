https://deepeval.com/blog/eval-driven-development


在构建 AI 应用时，通常有两种方法。**自下而上（Bottom-up）**的方法是默认的：直接开始构建，把代理（agent）连起来，过后再去琢磨它到底好不好用。而**自上而下（Top-down）**的方法则颠倒了顺序——你首先定义好“优秀的 AI 应用”与“平庸的 AI 应用”之间的标准，然后朝着这个标准去构建。

评测驱动开发（Eval Driven Development, EDD）就是这种自上而下的方法，而其中的标准就是你的**评测（evals）**。

它借鉴了测试驱动开发（TDD）的精神，但如果你把它当成 TDD 来死板执行，就会烧光你的 API 预算，并且吸取到错误的教训。

这篇文章将涵盖什么是评测驱动开发、如何正确实践它、那些悄悄浪费大家时间的错误，以及整个流程是如何结合在一起的——无论你是自己写代码，还是让编程代理为你代劳。

---

## 什么是评测驱动开发？

评测驱动开发（EDD）是使用评测来迭代 LLM 应用和 AI 代理的过程。它是一个包含以下 3 个步骤的循环：

1. 精心整理一个包含合理数量金标准（约 100 个）的数据集，最好包含期望输出（expected outputs）。
2. 定义 3 到 5 个与你的 AI 代理表现高度相关的指标。
3. 不断迭代，直到所有测试用例的指标全部通过。

以下是该流程的可视化图表：
![[Pasted image 20261127201205.png]]
* **开发者** -> *精选约 100 个金标准（输入和期望输出）* -> **数据集**
* **开发者** -> *定义 3-5 个核心指标* -> **评估器**
* **循环直到通过**：
  * **开发者** -> *更新提示词、模型或逻辑* -> **代理**
  * **代理** -> *为测试用例生成输出* -> **评估器**
  * **评估器** -> *返回指标分数* -> **开发者**

如果你在构建 AI 代理，这些指标也可能会扩展到评估子代理——我们称之为[组件级评估](/guides/guides-ai-agent-evaluation)。

如果你出身于传统的软件工程背景，这听起来可能像是 AI 版本的 **测试驱动开发（TDD）**。尽管核心哲学相似，但如果把 EDD 完全当作 TDD 来对待——试图将它们的概念 1:1 映射——很快就会导致瓶颈、高昂的 API 成本和沮丧的情绪。

---

## 如何正确进行评测驱动开发

开发者在采纳 EDD 时犯的最大错误，就是把它当成传统的 TDD。原因在于它们有以下鲜明区别：

| 特性 | 评测驱动开发 (EDD) | 测试驱动开发 (TDD) |
| :--- | :--- | :--- |
| **数量与质量** | 高质量，低数量（约 100 个金标准） | 尽可能多的测试 |
| **成本** | 昂贵，涉及 LLM API 调用 | 基本上免费 |
| **速度** | 需要时间（LLM 生成和评估） | 瞬时完成 |
| **性质** | 主观（[LLM-as-a-judge](/blog/llm-as-a-judge)、模糊匹配） | 客观（通过/失败） |

好消息是，虽然 EDD 天生比 TDD 更难、成本更高，但这并不意味着你不能取得同样的成功。关键区别在于，EDD 迫使你关注真正重要的事情，而不是去优化虚荣指标或追求 100% 的测试覆盖率。

由于评测驱动开发成本高且运行需要时间，你必须依赖高质量的数据集，而不是盲目追求体量。在与数十家[企业客户](/enterprise)合作后，我们的建议很简单：**从 100 个金标准开始，最多扩展到 500 个**。你犯下的最大错误，就是自动生成如此多的测试用例，以至于你的数据集退化成了毫无意义的 AI 垃圾。

事实上，正如 [LIMA: Less Is More for Alignment](https://arxiv.org/abs/2305.11206) 论文所展示的那样，仅仅 1,000 个精心策划的示例就可以让一个 65B 参数的模型对齐到媲美 GPT-4 的水平。同样的原则也适用于评测：一个由约 100 个金标准组成的小型、高质量数据集，远比数千个低质量、自动生成的测试用例有效得多。

---

## 在评测驱动开发中真正重要的评测

当你要为每次测试运行付费、还要等待 LLM 去评估其他 LLM 时，你根本无法承担测试一切的开销。

所以真正的问题变成了：**对你的 AI 应用而言，“成功”到底长什么样？**

这是最困难的部分，也是大多数人被卡住的地方。我收到的最常见问题基本上都是这些变体：
* “你能告诉我你们行业内其他公司用什么指标吗？”
* “我正在为一个[插入用例]构建代理，我该选哪个指标？”

我完全理解为什么会出现这些问题。当你处于早期阶段并且背负着按时交付的压力时，很自然地会去寻找别人已经验证过的检查清单。但老实说，团队之外没有人能直接塞给你这样一份清单——这其实不是限制，反而是个好消息。为什么？因为**这就是护城河的来源**——你对产品的深刻见解是别人无法轻易复制的。

### 寻找真正重要的东西

我无法为客户挑选指标的原因在于，我不知道成功对他们的 AI 应用意味着什么，而且往往我也没见过他们的客户是如何与 AI 交互的。

不过，我确实知道 [`TaskCompletionMetric`](/docs/metrics-task-completion) 几乎在所有地方都适用——而那些真正能够推动性能提升的自定义 [`G-Eval`](/docs/metrics-llm-evals) 标准，则必须来自于你对用户眼中“好”的理解。

当对“好”的定义可以被写成明确的边界问题时，[JevEval](/blog/introducing-jev-as-a-judge) 为你提供了另一条自定义指标的路径：Jev 用校准后的概率回答每个问题，而 DeepEval 则通过固定的数学公式计算出分数。

这就是人工参与（human-in-the-loop）标注派上用场的地方：将工作分摊到你的团队中，标注约 100 个 AI 输出实际表现如何，然后找出哪种指标组合与这些人类判断具有最高的一致性。但那是另一天要讨论的话题了。

---

## 评测驱动开发的测试框架类型（Harnesses）

为 EDD 设置测试时，实际上需要决定两个维度。第一个维度是关于关注点的性质：

* **安全性（Security）**：提示词注入（Prompt injection）、毒性、PII（个人身份信息）泄露和越狱。这些是不可妥协的——如果你的代理是不安全的，其他一切都毫无意义。
* **功能性（Functionality）**：代理真的做了它理应做的事吗？这涵盖了任务完成度、工具调用准确性和事实正确性（幻觉）。

而第二个维度是围绕你的评测驱动开发工作流设置的[评测框架类型（eval harness）](/blog/what-is-an-eval-harness)：

* **单元测试（Unit tests）**：这些用于评估代理的特定组件。例如，如果你的代理有一个检索步骤，你应该独立于最终生成来评估上下文精确度和召回率。如果它使用了工具，则评估工具选择的准确性。
* **回归测试（Regression tests）**：这些是对你精心策划的金标准数据集运行的端到端评估。每当你更改提示词、更换模型或调整代理架构时，都要运行这些测试，以确保你没有降低整体性能。

这两者都可以工作，并且它们并非水火不容。下面的示例展示了如何对不同类型的 AI 应用运行单元测试，前提是你能够访问正在构建的 AI 应用的源代码。

### 示例 1：AI 代理

通常这包括相同的三个步骤：**加载你的数据集**、**给代理埋点（instrument）** 以及**评估** 。

在软件开发和 AI 领域，**"instrument your agent"**（给你的代理埋点 / 植入监控代码）的意思是：**在你的 AI 代理代码里加上一些“追踪和监测”的工具（代码或回调函数），好让外部的监控/评测工具（比如 DeepEval）能够“看清”它内部是怎么运行的。**

#### 为什么要这么做？
一个 AI 代理（Agent）在运行的时候，内部往往很像一个“黑盒”：
1. 用户输入一句话。
2. 代理可能会思考、调用工具（Tool）、查数据库、让多个子模型互相讨论、最后再吐出答案。

如果我们只看最终的结果（输入和输出），是很难知道它中间哪个步骤出了错的（比如：是检索环节漏了信息？还是工具调用参数传错了？还是最后总结的时候瞎编了？）。

因此，**"instrument your agent"（埋点）** 就是在它的运行路径上装上“摄像头”和“传感器”。

#### 埋点后能干嘛？
正如你在前面代码里看到的，埋点的方式有很多种（比如加 `@observe()` 装饰器、传入 `CallbackHandler`、或者引入专属的 `instrument_...()` 函数）。一旦完成了“埋点”：
* **自动记录过程**：DeepEval 就能自动捕获到代理在执行时的每一个关键动作（比如它调用了什么工具、检索了什么上下文、消耗了多少 Token、中间生成的对话是什么）。
* **方便打分评估**：有了这些内部运行的详细数据（Trace），评测指标（如任务完成度、忠实度、工具调用准确性）才能针对性地去检查代理在哪个环节掉了链子。

**一句话总结：** “埋点（Instrument）”就是**给 AI 代理安上监控设备，方便我们在它工作时进行观察和评测。**

以下是它在一些常见 AI 代理框架中的实现：

#### Python 示例（以 Manual Instrumentation 为例）
```python
import pytest
from deepeval import assert_test
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.metrics import TaskCompletionMetric
from deepeval.tracing import observe, update_current_trace

# 1. 加载你的金标准数据集
dataset = EvaluationDataset(goldens=[Golden(input="What is pi rounded to 2 decimal places?")])

# 2. 给你的代理埋点
@observe()
def my_ai_agent(query: str) -> str:
    answer = "Pi rounded to 2 decimal places is 3.14."
    update_current_trace(input=query, output=answer)
    return answer

# 3. 对每个金标准进行端到端评估
@pytest.mark.parametrize("golden", dataset.goldens)
def test_llm_app(golden: Golden):
    my_ai_agent(golden.input)
    assert_test(golden=golden, metrics=[TaskCompletionMetric()])
```
> *(注：DeepEval 还支持 LangChain、LangGraph、OpenAI、Pydantic AI、AgentCore、Strands、Anthropic、LlamaIndex、OpenAI Agents、Google ADK、CrewAI 等多种 Python 框架的开箱即用埋点集成。)*

#### 对上面代码的解读

这段代码的意思是：**写一个自动化测试，用来检查你写的 AI 代理（Agent）能不能正确回答数学问题。**

我们可以把这段代码拆成 3 个非常通俗的步骤来看：

---

##### 第 1 步：准备“标准答案”（考题）
```python
dataset = EvaluationDataset(goldens=[Golden(input="What is pi rounded to 2 decimal places?")])
```
* **大白话**：出了一道模拟考题。考题内容（`input`）是：“圆周率保留两位小数是多少？”
* 这个 `dataset`（数据集）和里面的 `Golden`（金标准/考题）就是用来考试的标准。

##### 第 2 步：写你的 AI 代码并安上“监控”（埋点）
```python
@observe()
def my_ai_agent(query: str) -> str:
    answer = "Pi rounded to 2 decimal places is 3.14."
    update_current_trace(input=query, output=answer)
    return answer
```
* **大白话**：这就是你写的 AI 代理函数 `my_ai_agent`。
* `@observe()` 和 `update_current_trace(...)` 就是前面提到的**“埋点（Instrument）”**。它们像是一个隐形摄像头，把 AI 接收到的问题（`input`）和最终吐出的回答（`output`）暗中记录下来，方便一会交给裁判检查。

##### 第 3 步：开始考试并打分
```python
@pytest.mark.parametrize("golden", dataset.goldens)
def test_llm_app(golden: Golden):
    my_ai_agent(golden.input)
    assert_test(golden=golden, metrics=[TaskCompletionMetric()])
```
* **大白话**：这是标准的单元测试写法（用了 Python 的 `pytest` 框架）：
  1. 把第 1 步的考题拿出来，塞进你的 AI 里运行一遍 (`my_ai_agent(golden.input)`)。
  2. 运行完后，用 `assert_test` 喊来一个裁判指标——`TaskCompletionMetric`（**任务完成度指标**）。
  3. 这个裁判会去检查刚才监控记录下来的表现：看看 AI 有没有好好完成任务。如果完成得好，测试通过；如果没答对，测试就报错（Fail）。

```
@pytest.mark.parametrize("golden", dataset.goldens) 
def test_llm_app(golden: Golden):
```
它的作用是**“自动循环出题”**。

- **背景**：在写测试时，你通常不希望只有 1 道题，而是可能有 100 道题（在前面的代码里，dataset.goldens 列表里装着你的所有考题）。
    
- **装饰器的工作原理**：Python 的装饰器（带 @ 的语法）会在测试运行前，自动把 dataset.goldens 里的每一道题（每一个 Golden 对象）**单独拿出来**，作为参数传递给下面的 test_llm_app 函数。
    
- **效果**：如果你的数据集里有 3 道题，Pytest 就会自动把 test_llm_app 复制执行 3 次：
    
    - 第 1 次运行：golden = 第 1 道题
        
    - 第 2 次运行：golden = 第 2 道题
        
    - 第 3 次运行：golden = 第 3 道题
        

如果没有这个装饰器，你就得自己写一个 for 循环去遍历题目，而用了它，Pytest 会把每一道题当成一个**独立的测试用例**来展示和报错。

```
my_ai_agent(golden.input)
assert_test(golden=golden, metrics=[TaskCompletionMetric()])
```
第一行：my_ai_agent(golden.input)

- **它是做什么的？**  
    让你的 AI 代理去回答当前这道题。
    
- **幕后发生了什么？**  
    因为我们在前面给 my_ai_agent 加了 @observe() 埋点，所以当它执行时，DeepEval 的后台会自动把**“用户问了什么（input）”**、**“AI 答了什么（output）”**以及中间的运行轨迹全部悄悄打包好，存到一个临时的“考试档案袋”里。

第二行：assert_test(golden=golden, metrics=[TaskCompletionMetric()])
- **它是做什么的？**  
    这是 DeepEval 的裁判进场打分。
    
- **幕后发生了什么？**
    
    1. assert_test 会打开刚才那个“考试档案袋”，拿出 AI 的实际回答，再对照 golden 里的标准答案。
        
    2. 它把这些数据交给我们指定的裁判指标：TaskCompletionMetric()（任务完成度指标）。
        
    3. 裁判开始打分（比如通过大模型评估或逻辑判断，算出这道题得了多少分，比如 1.0 分表示完美完成）。
        
    4. **最关键的 assert（断言）动作**：
        
        - 如果分数达到了及格线，assert_test 什么都不会说，测试顺利通过（Green）。
            
        - 如果分数没达标（AI 答砸了），assert_test 会立刻抛出一个错误（AssertionError），导致整个测试失败（Red），并在终端打印出详细的失分原因（比如：“AI 答非所问，因为……”）。
##### 总结
这段代码就是一个**最经典的 AI 自动化测试脚本**：**出题 ➡️ AI作答并被监控 ➡️ 裁判打分。** 以后你每次改了 AI 的提示词或代码，只要运行一下它，就能立刻知道你的 AI 有没有变笨。

#### TypeScript 示例（以 Manual Instrumentation 为例）
```typescript
import { it, expect } from "vitest";
import { EvaluationDataset, Golden } from "deepeval/dataset";
import { TaskCompletionMetric } from "deepeval/metrics";
import { observe, updateCurrentTrace } from "deepeval/tracing";
import "deepeval/vitest";

// 1. 加载你的金标准数据集
const dataset = new EvaluationDataset({
  goldens: [new Golden({ input: "What is pi rounded to 2 decimal places?" })],
],});

// 2. 给你的代理埋点
const myAiAgent = observe({
  type: "agent",
  fn: async (query: string): Promise<string> => {
    const answer = "Pi rounded to 2 decimal places is 3.14.";
    updateCurrentTrace({ input: query, output: answer });
    return answer;
  },
});

// 3. 对每个金标准进行端到端评估
it.each(dataset.goldens as Golden[])(
  "completes the task #%$",
  async (golden) => {
    await expect(golden).toPass([new TaskCompletionMetric()], {
      task: (g) => myAiAgent(g.input),
    });
  },
);
```
> *(注：TypeScript 同样支持 LangChain、Mastra、LangGraph、OpenAI、OpenAI Agents、Vercel AI SDK 等集成。)*

然后用一条命令运行整个测试套件：
```bash
deepeval test run test_llm_app.py
```
这就完成了。你可以通过[AI 代理评估快速入门](/docs/getting-started-agents)查看完整演练。

---

### 示例 2：RAG 管道

对于 RAG（检索增强生成），同样适用这三个步骤，区别在于你要使用诸如答案相关性（Answer Relevancy）和忠实度（Faithfulness）等 RAG 指标，根据检索到的文本块（chunks）来对答案进行评分。关键在于在评估时捕获 `retrieval_context`，因为这是忠实度等指标用来校验答案的依据：

```python
import pytest
from deepeval import assert_test
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.tracing import observe, update_current_trace
from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric

# 1. 加载金标准数据集
dataset = EvaluationDataset(goldens=[Golden(input="How do I reset my password?")])

# 2. 给你的 RAG 管道埋点（捕获 retrieval_context 以用于扎根验证）
@observe()
def rag_pipeline(query: str) -> str:
    chunks = retrieve(query)            # 你的检索逻辑
    answer = generate(query, chunks)    # 你的 LLM 调用
    update_current_trace(input=query, output=answer, retrieval_context=chunks)
    return answer

# 3. 端到端评估
@pytest.mark.parametrize("golden", dataset.goldens)
def test_rag(golden: Golden):
    rag_pipeline(golden.input)
    assert_test(golden=golden, metrics=[AnswerRelevancyMetric(), FaithfulnessMetric()])
```

运行命令：
```bash
deepeval test run test_rag.py
```

That's it. You can get started with the full walkthrough in the [RAG evaluation quickstart](https://deepeval.com/docs/getting-started-rag).

---

### 示例 3：多轮聊天机器人

对于聊天机器人，评估的单位是**整个对话**，而不是单次响应。你无需预先编写对话轮次，而是从一个 `scenario`（场景）开始，让 `ConversationSimulator`（对话模拟器）驱动针对你聊天机器人的多轮对话，然后使用诸如轮次相关性（Turn Relevancy）和知识保留（Knowledge Retention）等多轮指标来对每次模拟的对话进行评分：

```python
import pytest
from typing import List
from deepeval import assert_test
from deepeval.dataset import EvaluationDataset, ConversationalGolden
from deepeval.test_case import Turn
from deepeval.simulator import ConversationSimulator
from deepeval.metrics import TurnRelevancyMetric, KnowledgeRetentionMetric

# 1. 加载对话金标准数据集
dataset = EvaluationDataset(goldens=[
    ConversationalGolden(
        scenario="User wants to buy a VIP ticket to a Coldplay concert.",
        expected_outcome="Successful purchase of a ticket.",
    ),
])

# 2. 通过用回调包装你的聊天机器人来模拟对话
async def model_callback(input: str, turns: List[Turn], thread_id: str) -> Turn:
    response = await your_chatbot(input, turns, thread_id)  # 你的聊天机器人
    return Turn(role="assistant", content=response)

simulator = ConversationSimulator(model_callback=model_callback)
test_cases = simulator.simulate(conversational_goldens=dataset.goldens, max_user_simulations=10)

# 3. 端到端评估每个模拟对话
@pytest.mark.parametrize("test_case", test_cases)
def test_chatbot(test_case):
    assert_test(test_case=test_case, metrics=[TurnRelevancyMetric(), KnowledgeRetentionMetric()])
```

运行命令：
```bash
deepeval test run test_chatbot.py
```

#### code解析

这段代码的作用是：**给聊天机器人（Chatbot）套上一层“统一的外衣”，让 DeepEval 的自动化测试工具能够顺利地和你的机器人进行对话。**

为了让你彻底听懂，我们可以把它比作**“找一个专业的替身演员去和机器人对戏”**。

---

##### 背景：为什么需要这个函数？

测试普通的 AI 问答很简单（问一句，答一句）。但测试**多轮聊天机器人（Chatbot）**就麻烦了：
1. 聊天是连续的，得记住上下文（比如用户聊了半天，机器人得知道前面说了啥）。
2. DeepEval 的“对话模拟器（ConversationSimulator）”需要去跟你的机器人聊天，但**模拟器并不认识你写的聊天机器人函数叫什么名字，也不知道你的代码长啥样**。

为了解决这个问题，DeepEval 规定了一个**统一的接口规范**：*“不管你的机器人怎么写，你必须给我提供一个固定格式的函数。我只要把‘用户输入’、‘历史聊天记录’和‘线程ID’塞给它，它就必须给我返回一个标准的‘机器人回复对象（Turn）’。”*

这段代码，就是你按照 DeepEval 的规矩写的一个 **“适配器函数（Adapter）”**。

---

##### 逐行拆解与大白话解释

```python
async def model_callback(input: str, turns: List[Turn], thread_id: str) -> Turn:
```
* **`async def model_callback`**：这是一个异步函数。名字叫什么其实无所谓（这里叫 `model_callback`），它是专门用来回调（响应）的。
* **参数说明**：
  * `input: str` —— 用户刚刚说的一句话（比如：“我想买张机票”）。
  * `turns: List[Turn]` —— **前情提要（聊天历史记录）**。里面记录了之前用户和机器人聊过的内容，用来保持上下文连贯。
  * `thread_id: str` —— 会话 ID（就像一个房间号），用来区分不同用户的聊天。
* **`-> Turn`**：表示这个函数最终必须返回一个 `Turn` 对象（代表机器人说的话）。

---

```python
    response = await your_chatbot(input, turns, thread_id)  # your chatbot
```
* **这一行是核心桥梁**：
  * `your_chatbot(...)` 代表**你辛辛苦苦自己写的、真实的聊天机器人**。
  * 你把模拟器传过来的 `input`（当前输入）、`turns`（历史记录）和 `thread_id`（房间号），原封不动地转发给你自己的机器人。
  * 因为你自己的机器人可能也是异步的，所以前面加了 `await`，等待它思考并返回回答文字（存在 `response` 变量里）。

---

```python
    return Turn(role="assistant", content=response)
```
* **标准化打包**：
  * 你自己机器人吐出来的 `response` 可能只是个普通的字符串（比如 `"好的，请问您要飞往哪里？"`）。
  * 但 DeepEval 的测试框架不认纯字符串，它要统一格式。所以这里用 `Turn(role="assistant", content=response)` 把字符串包装成一个标准的“回合（Turn）”对象。
  * `role="assistant"` 明确告诉测试框架：这是**助手（AI）**说的话，而不是用户的。

---

##### 总结：它到底怎么工作的？

你可以把 `model_callback` 想象成一个**“传话筒兼翻译官”**：
1. **测试模拟器**（想跟机器人聊天）把话丢给这个传话筒。
2. **传话筒**（`model_callback`）接住话，顺便带上历史记录，转头对**你写的机器人**（`your_chatbot`）说：“用户刚说了这个，以前聊过这些，你接话吧！”
3. **你写的机器人**回了一句话。
4. **传话筒**把这句话套上标准的“身份铭牌”（`Turn(role="assistant", ...)`），再递回给测试模拟器。

通过这样一层包装，DeepEval 的对话模拟器就能毫无阻碍地驱动、测试你任何复杂的聊天机器人了！

---

## 在 Claude Code 或任何其他编程助手中进行评测驱动开发

上面所有的内容都假设测试文件是由你亲手编写的。但越来越多的情况并非如此——它们是由你的**编程代理（coding agent）**编写的。开发者不再像以前那样亲手编写那么多代码；我们描述我们想要什么，然后让 Claude Code（或 Cursor、Codex 等）来负责敲键盘。

这种转变正是评测框架比以往任何时候都更加重要的原因。我写过一整篇文章来探讨[什么是评测框架（eval harness）](/blog/what-is-an-eval-harness)，以及为什么它是编程代理自身的框架中唯一缺少的组件：对于“这个响应是否忠实？”并没有现成的 `assertEqual` 断言。编程代理可以编写确定性代码，并用代码检查工具（lint）和单元测试来检验它，但它无法自行判断**它刚刚写出来的那个代理**表现究竟好不好——除非你递给它一个评测框架来衡量。

DeepEval 就是那个框架。只需安装一次 [DeepEval 技能（skill）](/docs/vibe-coder-quickstart)：

```bash
npx skills add confident-ai/deepeval --skill "deepeval"
```

然后对你的代理说类似的话：*“给这个仓库添加评测并修复那些失败的测试。”* 从那时起，你的编程代理就会自己驱动 EDD 循环——生成数据集、运行 `deepeval test run`、读取失败原因，并不断迭代，直至所有指标全部通过：
 ![[Pasted image 20261127211131.png]]

* **你输入的提示词**："添加评测并修复失败项" -> **编码代理编写/修改你的 AI 应用** -> **代理运行 `deepeval test run`** -> **检查：所有指标都通过了吗？**
  * **否** -> **代理检查失败的追踪轨迹和指标原因** -> 回到“编码代理编写/修改”
  * **是** -> **发布经受住评测考验的版本**

这个结果微妙但极其重要：你不再是直接发布模型在第一轮写出来的代码，而是发布**经受住评测考验的版本**——这是一个深思熟虑的选择，而不是模型碰巧表现好的副作用。完整的循环（包括代理调用的每一个 CLI 命令）记录在 [Vibe Coding with DeepEval](/docs/vibe-coding) 中。

---

## 结论：小步快跑，快速迭代

评测驱动开发并不是指从第一天起就建立一个庞大的测试套件。它是关于建立一个质量基线，从而给你放手迭代 AI 代理的信心。从一个小型、高质量的数据集开始，挑选几个真正重要的指标，并用它们来指导你的开发。

DeepEval 专为这种工作流构建，为你提供进行 EDD 所需的指标、数据集管理和测试基础设施。它是免费且 100% [在 ⭐ GitHub 上开源的](https://github.com/confident-ai/deepeval)。

---

## 常见问题 (FAQs)

- **什么是评测驱动开发 (EDD)？**
  一个包含三步的循环：精选约 100 个金标准，定义 3 到 5 个与应用表现相关的指标，然后不断迭代直到这些指标全部通过。
- **EDD 和测试驱动开发 (TDD) 有什么区别？**
  TDD 的测试是客观的、免费且即时的，所以你可以写尽可能多的测试。而 EDD 的评测是主观的（通常是[LLM-as-a-judge](/blog/llm-as-a-judge)）、需要花钱而且耗时——所以你需要保持数据集的小巧和高质量。
- **EDD 需要多少个金标准？**
  从大约 100 个高质量金标准开始，最多扩展到 500 个。质量胜过数量（可参考 [LIMA 论文](https://arxiv.org/abs/2305.11206)），自动生成数千个低质量用例只会让你的数据集变成 AI 垃圾。
- **究竟应该评估什么？**
  **安全性**（提示词注入、毒性、PII 泄漏）和**功能性**（任务完成度、工具调用准确性、事实正确性）。具体哪些指标最重要取决于你的产品——标注约 100 个你的输出，然后挑选与这些人类判断一致性最高的指标。
- **EDD 应该用单元测试还是回归测试？**
  两者都要。单元测试孤立地对单个组件进行评分（[组件级评测](/guides/guides-ai-agent-evaluation)），而回归测试则在你每次更改提示词、模型或架构时，针对你的完整数据集进行端到端运行。
- **我可以用 Claude Code 或 Cursor 这样的编程代理来做 EDD 吗？**
  可以。安装 DeepEval [评测框架](https://deepeval.com/blog/what-is-an-eval-harness)技能（`npx skills add confident-ai/deepeval --skill "deepeval"`），你的代理就会自己驱动这个循环。详见 [Vibe Coding with DeepEval](/docs/vibe-coding)。
- **EDD 对企业团队是如何工作的？**
  DeepEval 在本地运行并且是[开源](https://github.com/confident-ai/deepeval)的，它涵盖了 EDD 的开发端：数据集、回归测试和 CI 门禁。对于企业团队，[Confident AI](/enterprise) 作为一套统一的 AI 质量系统在生产环境中闭环：失败的生产追踪轨迹会变成下一次评测的金标准，AI 治理则在所有项目的发布环节强制执行门禁。