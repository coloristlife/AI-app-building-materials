

https://deepeval.com/docs/evaluation-multiturn-test-cases



**多轮测试用例（Multi-turn test case）** 是 `deepeval` 提供的一个蓝图，用于对一系列大模型（LLM）交互进行单元测试。在 `deepeval` 中，多轮测试用例由 `ConversationalTestCase` 表示，并具有以下参数：

* `turns`
* [可选] `scenario`
* [可选] `expected_outcome`
* [可选] `expected_tools`
* [可选] `context`
* [可选] `chatbot_role`
* [可选] `expectations`
* [可选] `expected_labels`


> **注意**：`deepeval` 假设多轮用例主要针对的是对话式聊天机器人（Conversational chatbots）。另一方面，代理（Agents）应该通过[组件级评估（Component-level evaluation）](/docs/evaluation-component-level-llm-evals)来评估，即单独评估代理工作流中的每个组件。


```python
from deepeval.test_case import ConversationalTestCase, Turn

test_case = ConversationalTestCase(
	scenario="User chit-chatting randomly with AI.",
	expected_outcome="AI should respond in friendly manner.",
	turns=[
		Turn(role="user", content="How are you doing?"),
		Turn(role="assistant", content="Why do you care?")
	]
)
```

---

## 多轮 LLM 交互（Multi-Turn LLM Interaction）

与[单轮 LLM 交互](/docs/evaluation-test-cases#what-is-an-llm-interaction)不同，多轮 LLM 交互封装了用户与对话代理/聊天机器人之间的来回交流，在 `deepeval` 中由 `ConversationalTestCase` 表示。
![[Pasted image 20261128202641.png]]

对话测试用例中的 `turns` 参数对于指定对话的角色和内容（采用 OpenAI API 格式）至关重要，它允许你提供任何可选的 `tools_called` 和 `retrieval_context`。其他可选参数（如 `scenario` 和 `expected outcome`）最适合在评估时将 [`ConversationalGolden`s](/docs/evaluation-datasets#goldens-data-model) 转换为测试用例的用户。

---

## 对话测试用例（Conversational Test Case）

虽然[单轮测试用例](/docs/evaluation-test-cases)代表单个 LLM 系统交互，但 `ConversationalTestCase` 封装了构成基于 LLM 的对话的一系列 `Turn`（轮次）。如果你希望评估用户与基于 LLM 的聊天机器人之间的对话，这会特别有用。

在使用指标评估 `ConversationalTestCase` 时，请使用**对话指标（Conversational metrics）**。

<Switch>
  <Case id="python">
    ```python title="main.py"
    from deepeval.test_case import Turn, ConversationalTestCase

    turns = [
        Turn(role="user", content="Why did the chicken cross the road?"),
        Turn(role="assistant", content="Are you trying to be funny?"),
    ]

    test_case = ConversationalTestCase(turns=turns)
    ```
  </Case>

  <Case id="typescript">
    ```typescript title="main.ts"
    import { Turn, ConversationalTestCase } from "deepeval/test-case";

    const turns = [
      new Turn({ role: "user", content: "Why did the chicken cross the road?" }),
      new Turn({ role: "assistant", content: "Are you trying to be funny?" }),
    ];

    const testCase = new ConversationalTestCase({ turns });
    ```
  </Case>
</Switch>

> **注意**：正如在未明确指定时术语“测试用例”指代 `LLMTestCase` 一样，在整个 `deepeval` 中，术语“指标（Metrics）”也默认指代非对话指标。

### 轮次（Turns）

`turns` 参数是一个 `Turn` 列表，基本上就是用户与 LLM 对话中的消息/交流列表。如果你使用的是 [`ConversationalGEval`](/docs/metrics-llm-evals)，你可能还想向 `Turn` 提供不同的参数。一个 `Turn` 由以下参数组成：

```python
class Turn:
    role: Literal["user", "assistant"]
    content: str
    user_id: Optional[str] = None
    retrieval_context: Optional[List[Union[str, RetrievedContextData]]] = None
    tools_called: Optional[List[ToolCall]] = None
```

> **信息提示**：只有当 `role` 为 `"assistant"` 时，你才应该提供 `retrieval_context` 和 `tools_called` 参数。

> **注意**：`retrieval_context` 参数接受字符串列表或 `RetrievedContextData` 对象。

```python
class RetrievedContextData(BaseModel):
    context: str
    source: str
```

`role` 参数指定特定轮次是由 `"user"`（最终用户）还是 `"assistant"`（LLM）发起的。这类似于 OpenAI 的 API。


  对于**语音对话**，`Turn` 包含记录实际说了什么、何时说以及回复是否被中断的额外字段：

  ```python
  class Turn:
      ...
      audio: Optional[Audio] = None
      latency_ms: Optional[float] = None
      interrupted: Optional[bool] = None
  ```

  * **`audio`** — 作为 [`Audio`](/docs/evaluation-voice#audio-data-model) 对象的该轮语音音频（剪辑长度为 `Audio.duration`）。
  * **`latency_ms`** — 用户说完后助手开始说话花费的时长（针对助手轮次）。
  * **`interrupted`** — 如果用户插话（barge-in）截断了此助手的回复，则为 `True`；否则为 `None`。

  其轮次带有音频的 `ConversationalTestCase` 会自动将其 `voice` 标志设为 `True`。有关这些字段在模拟中的含义，请参阅[语音（Voice）](/docs/evaluation-voice)。


### 场景（Scenario）

`scenario` 参数是一个**可选**参数，用于指定对话发生的环境或情况。


```python
from deepeval.test_case import Turn, ConversationalTestCase

test_case = ConversationalTestCase(scenario="Frustrated user asking for a refund.", turns=[Turn(...)])
```


```typescript
 import { Turn, ConversationalTestCase } from "deepeval/test-case";

const testCase = new ConversationalTestCase({
      scenario: "Frustrated user asking for a refund.",
      turns: [new Turn({ role: "user", content: "..." })],
});
```

### 预期结果（Expected Outcome）

`expected_outcome` 参数是一个**可选**参数，用于指定给定 `scenario` 的预期结果。


```python
    from deepeval.test_case import Turn, ConversationalTestCase

    test_case = ConversationalTestCase(
        scenario="Frustrated user asking for a refund.",
        expected_outcome="AI routes to a real human agent.",
        turns=[Turn(...)]
    )
```




### 预期工具（Expected Tools）

`expected_tools` 参数是助手在对话期间应调用的 `ToolCall` 的**可选**列表，由[对话工具正确性指标（conversation tool correctness metric）](/docs/metrics-conversation-tool-correctness)使用。


```python
    from deepeval.test_case import Turn, ConversationalTestCase, ToolCall

    test_case = ConversationalTestCase(
        scenario="User wants to book a flight to Tokyo.",
        expected_tools=[ToolCall(name="search_flights"), ToolCall(name="book_flight")],
        turns=[Turn(...)]
    )
```
  
### 期望（Expectations）


将 `expectations` 设置为 `Expectations` 对象，以定义**整个对话**的需求，包括其行动和最终状态。`expected_outcome` 描述了期望的最终状态；而 expectations 还可以指定达到该状态所需的步骤。这两个字段都可以独立提供。

```python
    from deepeval import evaluate
    from deepeval.dataset import Expectations
    from deepeval.test_case import ConversationalTestCase, ToolCall, Turn

    test_case = ConversationalTestCase(
        expected_outcome="The subscription is cancelled with the user's consent.",
        turns=[
            Turn(role="user", content="Cancel my subscription."),
            Turn(role="assistant", content="Please confirm you want to cancel."),
            Turn(role="user", content="Yes, cancel it."),
            Turn(
                role="assistant",
                content="Your subscription has been cancelled.",
                tools_called=[ToolCall(name="cancel_subscription", output={"cancelled": True})],
            ),
        ],
        expectations=Expectations(
            must=["Obtain the user's confirmation before calling cancel_subscription."],
            must_not=["Claim that a refund was issued."],
        ),
    )

    evaluate(test_cases=[test_case])
```

不需要指标。如果不提供任何指标或分类器，传递给 `evaluate()` 的每个测试用例必须至少具有一个 `must` 或 `must_not` 条件。传递给 `assert_test()` 的测试用例也适用相同的要求。缺失或空的 expectations 会在评估开始前引发 `ValueError`。`evaluate()` 和 `assert_test()` 会检查整个对话中的所有 `must` 和 `must_not` 条件。请使时间安排明确：“在取消之前（before cancelling）”、“确认后（after confirmation）”或“在对话结束时（by the end of the conversation）”。在判断行动时，请在相关的 `Turn` 上包含工具调用；缺少证据会产生评估错误。

创建 `Expectations` 对象时有 **4 个可选参数**：

* [可选] `must`：描述必须满足的条件的非空字符串列表。默认为 `[]`。
 * [可选] `must_not`：描述必须不存在的行为的非空字符串列表。请直接写出被禁止的行为，例如 "Claim a refund was issued"。默认为 `[]`。
 * [可选] `model`：模型名称字符串或 `DeepEvalBaseLLM` 类型的[自定义 LLM 模型](/docs/metrics-introduction#using-a-custom-llm)，用于在 `llm` 模式下评估条件。默认为 `None`（使用配置的默认评估模型）。保存数据集时会保留模型名称；自定义模型实例会序列化为 `null`，加载后必须重新附加。
  * [可选] `eval_mode`：`"llm"` 或 `"system_one"`，选择如何判断条件。默认为 `None`（使用配置的全局评估模式，如果未设置则为 `llm`）。显式的全局 `DEEPEVAL_EVAL_MODE` 设置会覆盖对象的 `eval_mode`。Expectations 不接受 `eval_mode="hybrid"`；全局的 `hybrid` 设置会解析为 `llm`，这与分类器相匹配。在 `system_one` 模式下，配置的默认系统一裁判无需调用 LLM 即可回答条件。它需要与指标相同的系统一设置，并且在出错时不会回退到 LLM。

评估 expectations 至少需要 `must` 或 `must_not` 中的一个条件。



### 聊天机器人角色（Chatbot Role）

`chatbot_role` 参数是一个**可选**参数，用于指定聊天机器人应该扮演什么角色。目前仅 `RoleAdherenceMetric` 需要此参数，它在角色扮演评估用例中特别有用。

```python
   from deepeval.test_case import Turn, ConversationalTestCase

   test_case = ConversationalTestCase(chatbot_role="A happy jolly wizard.", turns=[Turn(...)])
```
  
### 上下文（Context）

`context` 是一个**可选**参数，代表你的 LLM 应用作为黄金真实标准（Golden truth）的补充来源接收到的附加数据。你可以将其视为知识库中与特定输入作为支持信息相关的理想片段。上下文是**静态的**，不应动态生成。


```python
   from deepeval.test_case import Turn, ConversationalTestCase

   test_case = ConversationalTestCase(
       context=["Customers must be over 50 to be eligible for a refund."],
        turns=[Turn(...)]
    )
```


> **信息提示**：单轮 `LLMTestCase` 也包含 `context`。

  ### 预期标签（Expected Labels）

  `expected_labels` 参数是一个**可选**的 `Dict[str, Union[str, List[str]]]`，用于将[分类器（classifier）](/docs/classifiers-introduction)的 `name` 映射到此对话应当接收的标签（或者对于 `multi_label` 分类器，映射到标签列表）。只有当分类器的名称出现在此处时，它才会决定测试用例的通过或失败；否则其分类结果会被记录，但不会影响测试用例的状态。指标绝不会读取此参数。

  ```python
  from deepeval.test_case import Turn, ConversationalTestCase

  test_case = ConversationalTestCase(
      scenario="User asks to cancel a subscription.",
      turns=[Turn(...)],
      expected_labels={
          "resolution": "resolved",
          "issues": ["Asked For Account Twice", "Cancellation Not Confirmed"],
      },
  )
  ```

  列表用于多标签分类器（例如这里的 `issues`），并且只有在精确分配了这些标签时才通过。每个值必须是该名称的分类器上声明的标签之一，否则 `evaluate()` 会在任何裁判调用之前引发 `ValueError`。运行中与任何分类器都不匹配的键会被忽略并发出警告。

### **上面的代码解读：**
在 `deepeval` 中，`ConversationalTestCase` 里的 **`expected_labels`** 参数是用来配合**分类器（Classifiers）**进行多轮对话测试的。

它的核心作用是：**为当前的整段对话设定“标准分类标签”（Ground Truth Labels），用于检验你的分类器（Classifier）在评估这段对话时，分类结果准不准确。**

为了让你彻底理解，我们可以把它拆解为以下几个关键点：

#### 1. 它是给谁用的？——给“分类器（Classifiers）”用的
在 DeepEval 中，除了给对话打分的“指标（Metrics，比如 0~1 的分数）”之外，还有一种专门给对话贴标签的工具叫**分类器**（例如判断对话最终状态是 `resolved` 还是 `unresolved`，或者归纳出用户遇到了什么问题）。
* `expected_labels` 就是你这个测试用例的**标准答案（预期标签）**。

#### 2. 代码里具体是怎么运作的？
看你提供的代码片段：
```python
  test_case = ConversationalTestCase(
      scenario="User asks to cancel a subscription.",
      turns=[Turn(...)],
      expected_labels={
          "resolution": "resolved",
          "issues": ["Asked For Account Twice", "Cancellation Not Confirmed"],
      },
  )
```
* **`"resolution": "resolved"`**：这对应一个单标签分类器（比如名字叫 `resolution` 的分类器）。它的预期输出应该是 `"resolved"`（已解决）。
* **`"issues": ["Asked For Account Twice", "Cancellation Not Confirmed"]`**：这对应一个多标签分类器（比如名字叫 `issues` 的分类器）。它的预期输出应该是包含这两个具体问题的列表。

当你在评估（Evaluate）时，DeepEval 的分类器会对这段对话进行自动打标：
* 如果分类器打出来的标签和 `expected_labels` 里的**完全一致**，分类这一项就**通过（Pass）**。
* 如果分类器打错了（比如把 resolution 判成了 `unresolved`），分类这一项就会**失败（Fail）**。

#### 3. 如果不写 `expected_labels` 会怎么样？
* 官方文档中提到：*“A classifier only passes or fails a test case when its name appears here; otherwise its classification is recorded but does not affect the test case's status.”*
* 也就是说，如果你的测试用例里**不写** `expected_labels`，分类器依然会去给对话分类并记录结果，但**它不会去判定这个测试用例是过还是不过**。只有当你写了 `expected_labels`，它才承担起“自动对答案、判定对错”的校验职责。

#### 总结
`expected_labels` 就是多轮对话测试中的**“分类标准答案”**。你用它来告诉评测系统：“这段对话最终应该被分类为什么结果”，从而用来检验你的 AI 分类模型或路由逻辑准确与否。

---

## 包含图像（Including Images）

默认情况下，`deepeval` 支持使用 `MLLMImage` 对象在测试用例中传递文本和图像。`deepeval` 中的 `MLLMImage` 类用于引用测试用例中的多模态图像。它允许你使用本地图像、远程 URL 和 `base64` 数据创建测试用例。

 ```python
    from deepeval.test_case import ConversationalTestCase, MLLMImage, Turn

    shoes = MLLMImage(url='./shoes.png', local=True)

    test_case = ConversationalTestCase(
        turns=[
            Turn(role="user", content=f"What's the color of the shoes in this image? {shoes}"),
            Turn(role="assistant", content=f"They are blue shoes!")
        ],
        scenario=f"A person trying to buy shoes online by looking at a customer's photo {shoes}",
        expected_outcome=f"The assistant must clarify that the shoes in the image {shoes} are blue color.",
        context=[f"..."]
    )
 ```
  
> **信息提示**：当你在输入或输出中包含 `MLLMImage` 对象时，多模态测试用例会被自动检测到。你几乎可以将它们与所有 `deepeval` 指标一起使用。

### `MLLMImage` 数据模型

以下是 `deepeval` 中 `MLLMImage` 的数据模型：

```python
class MLLMImage:
    dataBase64: Optional[str] = None
    mimeType: Optional[str] = None
    url: Optional[str] = None
    local: Optional[bool] = None
    filename: Optional[str] = None
```

在初始化 `MLLMImage` 时，你**必须**提供 `url` 或者同时提供 `dataBase64` 和 `mimeType` 参数。对于本地存储的图像，`local` 属性应设为 `True`；对于在线托管的图像，应设为 `False`（默认值为 `False`）。

> **注意**：所有 `MLLMImage` 实例都会被转换为特殊的 `deepeval` 代码段（Slug），例如 `[DEEPEVAL:IMAGE:uuid]`。这就是将 `MLLMImage` 嵌入 f-string 后在测试用例中的外观：
>

>```python
>     from deepeval.test_case import ConversationalTestCase, Turn, MLLMImage
>
>     shoes = MLLMImage(url='./shoes.png', local=True)
>
>     test_case = ConversationalTestCase(
>         turns=[
>             Turn(role="user", content=f"What's the color of the shoes in this image? {shoes}"),
>             Turn(role="assistant", content=f"They are blue shoes!")
>         ]
>     )
>
>     print(test_case.turns[0].content)
>    ```

这会输出以下内容：
> ```
> What's the color of the shoes in this image? [DEEPEVAL:IMAGE:awefv234fvbnhg456]
> ```

> 想要自行访问图像以进行任何 ETL（提取、转换、加载）的用户，可以使用 `convert_to_multi_modal_array` 方法将测试用例转换为按顺序排列的字符串和 `MLLMImage` 列表。使用方法如下：

> ```python
> from deepeval.test_case import ConversationalTestCase, Turn, MLLMImage
> from deepeval.utils import convert_to_multi_modal_array
>
> shoes = MLLMImage(url='./shoes.png', local=True)
>
> test_case = ConversationalTestCase(
>     turns=[
>         Turn(role="user", content=f"What's the color of the shoes in this image? {shoes}"),
>         Turn(role="assistant", content=f"They are blue shoes!")
>     ]
> )
>
> print(convert_to_multi_modal_array(test_case.turns[0].content))
> ```

这将输出：
>
> ```
> ["What's the color of the shoes in this image? ", [DEEPEVAL:IMAGE:awefv234fvbnhg456]]
> ```
>
> 这里的 `[DEEPEVAL:IMAGE:awefv234fvbnhg456]` 实际上就是你在测试用例内部传递的 `MLLMImage` 实例。

---

## 将测试用例标记为不稳定（Mark Test Cases As Flaky）

`flaky` 是一个布尔类型的**可选**参数（默认为 `False`），用于将 `ConversationalTestCase` 标记为不稳定（Flaky）。不稳定测试用例的结果仍会像往常一样计算、记录和报告，但其失败不会阻塞你的 CI/CD 流水线——当不稳定的测试用例失败时，`assert_test()` 会打印警告，而不是引发 `AssertionError`。

```python
from deepeval.test_case import Turn, ConversationalTestCase

test_case = ConversationalTestCase(
    flaky=True,
    turns=[Turn(...)]
)
```

这对于你知道存在噪声的对话最有用——例如在多次运行之间在通过和失败之间摇摆的边界得分模拟对话——你仍然希望继续评估和跟踪它们，而又不想让它们把关部署。如果你登录了 Confident AI，`flaky` 状态会随运行结果一起发送。

> **信息提示**：单轮 `LLMTestCase` 也可以标记为 `flaky`，指标同样可以——一个不稳定的**指标**的失败永远不会决定其测试用例的通过/失败状态。

---

## 为 Confident AI 标记测试用例（Label Test Cases For Confident AI）

如果你登录了 Confident AI，这些可选参数会为发送到那里的每次运行中的测试用例打上标签。

### 名称（Name）

可选的 `name` 参数允许你提供一个字符串标识符来标记 `LLMTestCase` 和 `ConversationalTestCase`，以便你在 Confident AI 上轻松搜索和过滤。如果你从外部数据源导入测试用例，这会特别有用。

<Switch>
  <Case id="python">
    ```python
    from deepeval.test_case import ConversationalTestCase

    test_case = ConversationalTestCase(name="my-external-unique-id", ...)
    ```
  </Case>

  <Case id="typescript">
    ```typescript
    import { Turn, ConversationalTestCase } from "deepeval/test-case";

    const testCase = new ConversationalTestCase({
      name: "my-external-unique-id",
      turns: [new Turn({ role: "user", content: "..." })],
    });
    ```
  </Case>
</Switch>

### 标签（Tags）

或者，你也可以对测试用例打标签，以便在 Confident AI 上进行过滤和搜索：

```python
from deepeval.test_case import ConversationalTestCase

test_case = ConversationalTestCase(tags=["Topic 1", "Topic 3"], ...)
```



## 将测试用例用于评测（Using Test Cases For Evals）

你可以为两类评估创建测试用例：
* **端到端（End-to-end）**：将你的多轮 LLM 应用视为黑盒，并通过考虑每个轮次的输入和输出评估整体对话。
* **一次性独立（One-Off Standalone）**：针对单个测试用例执行单独的指标，用于调试或自定义评估管道。

与单轮测试用例不同，多轮用例不存在组件级评估（Component-level evaluation）的概念。



