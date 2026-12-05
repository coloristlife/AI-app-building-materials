## 概述

https://inspect.aisi.org.uk/solvers.html


求解器（Solvers）是 Inspect 评估的核心，它们可以用于各种各样的目的，包括：

* 提供系统提示词（System prompts）
* 提示词工程（Prompt engineering，例如思维链 Chain of Thought）
* 模型生成（Model generation）
* 自我批判（Self critique）
* 多轮对话（Multi-turn dialog）
* 运行智能体脚手架（Agent scaffold）

任务（Tasks）拥有一个单一的顶级求解器，它定义了执行计划。这个求解器可以使用任意的 Python 代码来实现（根据需要调用模型），也可以由一组组合在一起的其他求解器组成。因此，求解器可以扮演两个不同的角色：

1. 任务执行的组合规范（Composite specifications）；以及
2. 可以链式组合在一起的组件（Components）。

## 示例

这里有一个任务定义的示例，它组合了一些标准的求解器组件：

```python
@task
def theory_of_mind():
    return Task(
        dataset=json_dataset("theory_of_mind.jsonl"),
        solver=[
            system_message("system.txt"),
            prompt_template("prompt.txt"),
            generate(),
            self_critique()
        ],
        scorer=model_graded_fact(),
    )
```

在这个例子中，我们将一个求解器组件列表直接传递给了 `Task`。不过，更常见的是将求解器包装在由 `@solver` 装饰的函数中，从而创建一个组合求解器（Composite solver）：

```python
@solver
def critique(
    system_prompt = "system.txt",
    user_prompt = "prompt.txt",
):
    return chain(
        system_message(system_prompt),
        prompt_template(user_prompt),
        generate(),
        self_critique()
    )

@task
def theory_of_mind():
    return Task(
        dataset=json_dataset("theory_of_mind.jsonl"),
        solver=critique(),
        scorer=model_graded_fact(),
    )
```

组合求解器绝不一定非要使用链式结构（Chains）来实现。虽然链式结构经常用于更直接的知识和推理评估，但完全自定义的求解器函数通常用于多轮对话和智能体（Agent）评估。

本节主要介绍作为组件的求解器（包括内置的和自定义的）。“智能体（Agents）”一节将更深入地描述完全自定义的求解器。

## 任务状态（Task States）

在我们深入了解求解器的工作原理之前，我们应该先介绍 `TaskState`，这是它们所操作的基础数据结构。`TaskState` 主要由聊天历史记录（派生自输入，然后通过模型交互进行扩展）和模型输出组成：

```python
class TaskState:
    messages: list[ChatMessage]
    output: ModelOutput
```

请注意，上面的 `TaskState` 定义是简化过的：`TaskState` 中还有其他字段，但为了清晰起见，我们在此将它们排除了。

提示词工程求解器会修改 `messages` 的内容。模型生成求解器会调用模型，追加一条助手消息（Assistant message），并设置输出（多轮对话求解器可能会在循环中执行此操作）。

## 求解器函数（Solver Function）

我们已经介绍了求解器在系统中的角色，但从技术上讲，求解器到底是什么？求解器是一个 Python 函数，它接收一个 `TaskState` 和一个 `generate` 函数，然后转换并返回该 `TaskState`（根据求解器的不同，可能会调用也可能不会调用 `generate` 函数）。

```python
async def solve(state: TaskState, generate: Generate):
    # 对 state 做一些有用的事情（对于更高级的求解器，可能需要调用 generate）
    # 然后返回 state
    return state
```

传递给求解器的 `generate` 函数是一个便捷函数，它接收一个 `TaskState`，用它调用模型，追加助手消息，并设置模型输出。提示词工程求解器从不使用此函数，而那些希望进行多次模型交互的更复杂的求解器经常使用它。

以下是一些内置求解器对 `TaskState` 的处理方式：

* `system_message()` 和 `user_message()` 求解器将消息插入到聊天历史记录中。
* `chain_of_thought()` 求解器获取原始的用户提示词并对其进行重写，要求模型使用思维链推理来得出答案。
* `generate()` 求解器只是对状态调用 `generate` 函数。事实上，这正是 `generate()` 求解器的完整源代码：

```python
async def solve(state: TaskState, generate: Generate):
    return await generate(state)
```

* `self_critique()` 求解器获取 `ModelOutput`，然后将其发送给另一个模型进行批判。接着，它将这个批判内容回放（replay）到消息流中，并重新调用 `generate` 来获得一个完善的答案。
* 你也可以想象出这样的求解器：调用其他模型来帮助构思更好的提示词，或者实现多轮对话的求解器。任何你能想象到的事情都是可能的。

## 内置求解器（Built-In Solvers)

Inspect 拥有许多内置求解器，每个求解器都可以以某种方式进行自定义。内置求解器可以从 `inspect_ai.solver` 模块导入。以下是这些求解器的汇总。目前还没有关于这些函数的参考文档，因此了解如何自定义它们等的最佳方法是在源码编辑器中使用“转到定义（Go to Definition）”命令。

* **`prompt_template()`**：通过将当前的提示词替换到指定模板中的 `{prompt}` 占位符来修改用户提示词。同时也会自动替换在样本元数据（Metadata）中定义的任何变量，以及在 `params` 中传递的任何其他自定义命名参数。
* **`system_message()`**：在消息列表中预置 `role="system"` 消息（它会跟在消息流中发现的任何其他系统消息之后）。同时也会自动替换在样本元数据和存储（Store）中定义的任何变量，以及在 `params` 中传递的任何其他自定义命名参数。
* **`user_message()`**：向消息列表中追加 `role="user"` 消息。同时也会自动替换在样本元数据和存储中定义的任何变量，以及在 `params` 中传递的任何其他自定义命名参数。
* **`chain_of_thought()`**：带有 `{prompt}` 替换变量的标准思维链模板。要求模型在末尾单独的一行上提供最终答案，以便于评分。
* **`use_tools()`**：定义模型在 `generate()` 期间可使用的一组工具。
* **`generate()`**：如上所述，这只是对 `generate(state)` 的简单调用。如果没有指定求解器，这就是默认的求解器。
* **`self_critique()`**：提示模型对先前调用 `generate()` 的结果进行批判（请注意，这不需要与你正在评估的模型是同一个模型——使用 `model` 参数来选择另一个模型）。利用了 `{question}` 和 `{completion}` 模板变量。同时也会自动替换样本元数据中定义的任何变量。
* **`multiple_choice()`**：一个求解器，它呈现来自输入样本的 A、B、C、D 风格选项，并调用 `generate()` 来产生模型输出。将此求解器与 `choice()` 评分器配对。对于自定义的答案解析或评分需求（如处理复杂的输出），请改用自定义评分器。在下文中了解有关多项选择的更多信息。

## 多项选择（Multiple Choice）

以下是 `multiple_choice()` 求解器的声明：

```python
@solver
def multiple_choice(
    *,
    template: str | None = None,
    cot: bool = False,
    multiple_correct: bool = False,
    
) -> Solver:
```

我们将先给出一个示例，然后在下面讨论各种选项（在大多数情况下，你不需要自定义这些选项）。不过首先，在使用 `multiple_choice()` 求解器时需要注意一些特殊事项：

* 样本（Sample）必须包含可用的选项。选项不应包含字母（因为在向模型呈现选项时会自动包含字母）。
* 样本目标（Target）应该是一个大写字母（例如 A、B、C、D 等）。
* 在任务定义中，你应该始终将它与 `choice()` 评分器配对。对于自定义的答案解析或评分需求（如处理复杂的模型输出），请实现一个自定义评分器。
* 它在内部调用 `generate()`，因此你不需要单独包含 `generate()` 求解器。

### 示例

以下是读取数据集以供 `multiple_choice()` 使用并在评估任务中使用它的完整示例。`mmlu.csv` 中的底层数据具有以下形式：

| Question | A | B | C | D | Answer |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Find the degree for the given field extension Q(sqrt(2), sqrt(3), sqrt(18)) over Q. | 0 | 4 | 2 | 6 | B |
| Let p = (1, 2, 5, 4)(2, 3) in S_5 . Find the index of \<p\> in S_5. | 8 | 2 | 24 | 120 | C |

这是任务定义：

```python
@task
def mmlu():
    # 读取数据集
    task_dataset = csv_dataset(
        "mmlu.csv", 
        sample_fields=record_to_sample
    )

    # 带有 multiple_choice() 和 choice() 评分器的任务
    return Task(
        dataset=task_dataset,
        solver=multiple_choice(),
        scorer=choice(),
    )

def record_to_sample(record):
    return Sample(
        input=record["Question"],
        choices=[
            str(record["A"]),
            str(record["B"]),
            str(record["C"]),
            str(record["D"]),
        ],
        target=record["Answer"],
    )
```

我们使用 `record_to_sample()` 函数来读取选项以及目标（目标应该始终是一个字母，例如 A、B、C 或 D）。请注意，你不应在选项中包含字母前缀，因为在向模型呈现问题时会自动包含这些前缀。

### 选项

以下选项可用于进一步自定义多项选择求解器：

| 选项 | 描述 |
| :--- | :--- |
| `template` | 使用 `template` 提供一个替代的提示词模板（请注意，如果你这样做，如果需要的话，你的模板应该直接处理多正确答案的提示词）。你可以使用 `MultipleChoiceTemplate` 枚举访问内置模板。 |
| `cot` | 求解器是否应在回答之前执行思维链推理（默认为 `False`）。注意：如果你提供了自定义模板，此选项无效。 |
| `multiple_correct` | 默认情况下，多项选择题只有一个正确答案。如果你的目标定义了多个正确答案（例如，目标为 `["B", "C"]`），请设置 `multiple_correct=True`。在这种情况下，系统会提示模型提供一个或多个答案，并且只有在提供了所有这些答案时，样本才会被判定为正确。注意：如果你提供了自定义模板，此选项无效。 |

### 洗牌（Shuffling）

当处理包含多项选择选项的数据集时，你可以在数据加载期间随机打乱这些选项的顺序。洗牌操作会自动更新任何对应的目标值，以保持正确答案的映射关系。

对于包含选项的数据集，你可以在加载数据时对选项进行洗牌。洗牌选项会随机重新排序选项，并更新样本的一个或多个目标值，使其与洗牌后的选项保持一致。

有两种方法可以对选项进行洗牌：

```python
# 方法 1：使用数据集方法（就地修改）
dataset.shuffle_choices()

# 方法 2：在加载数据集期间
dataset = json_dataset("data.jsonl", shuffle_choices=True)
```

为了进行可复现的洗牌，你可以指定一个随机种子（Seed）：

```python
# 在数据集方法中使用种子（就地修改）
dataset.shuffle_choices(seed=42)

# 在加载期间使用种子
dataset = json_dataset("data.jsonl", shuffle_choices=42)
```

## 自我批判（Self Critique）

以下是 `self_critique()` 求解器的声明：

```python
def self_critique(
    critique_template: str | None = None,
    completion_template: str | None = None,
    model: str | Model | None = None,
) -> Solver:
```

这里有两个模板，分别对应于用于征求批判的模板和用于回放该批判以获得完善答案的模板（两者都提供了默认模板）。

你可能想要尝试使用一个不同的模型来生成批判（默认情况下使用的是被评估的模型）。

## 自定义求解器（Custom Solvers）

在本节中，我们将看几个内置求解器的源代码，以此作为实现你自己的求解器的出发点。求解器是对 `Solver` 协议的实现（一个转换 `TaskState` 的函数）：

```python
async def solve(state: TaskState, generate: Generate) -> TaskState:
    # 对 state 做一些有用的事情，对于更高级的求解器可能需要调用 generate()
    # 返回 state
    return state
```

通常，求解器可以使用参数进行自定义（例如，用于提示词工程求解器的 `template`）。这意味着 `Solver` 实际上是一个返回上述 `solve()` 函数的函数（在下面的例子中这会变得更清晰）。

### 任务状态（Task States）

在给出示例之前，我们将更深入地了解 `TaskState` 类。任务状态既包含底层数据成员（例如 `messages`、`output`），也包含许多便捷属性。被求解器修改的 `TaskState` 的核心成员是 `messages` / `user_prompt` 和 `output`：

| 成员 | 类型 | 描述 |
| :--- | :--- | :--- |
| `messages` | `list[ChatMessage]` | 样本的聊天对话历史记录。它由 `generate()` 求解器自动追加，并经常被其他求解器操纵（例如用于提示词工程或引导）。 |
| `user_prompt` | `ChatMessageUser` | 用于访问消息历史记录中最后一条用户消息的便捷属性（通常用于提示词工程）。 |
| `output` | `ModelOutput` | 完成所有求解后的“最终”模型输出。该字段由 `generate()` 求解器自动更新为最后一条“助手”消息。 |

请注意，`generate()` 求解器会自动更新 `messages` 和 `output` 字段。对于非常简单的评估，修改 `user_prompt` 然后调用 `generate()` 就包含了与 `TaskState` 所需的所有交互。

有时访问任务的原始提示词输入很重要（因为其他求解器可能已经重写甚至完全删除了它）。这可以使用 `input` 和 `input_text` 属性来获取：

| 成员 | 类型 | 描述 |
| :--- | :--- | :--- |
| `input` | `str \| list[ChatMessage]` | 原始样本输入。 |
| `input_text` | `str` | 以字符串形式访问样本初始输入的便捷函数。 |

还有几个其他字段用于提供来自任务样本或评估的上下文数据：

| 成员 | 类型 | 描述 |
| :--- | :--- | :--- |
| `sample_id` | `int \| str` | 样本的唯一 ID。 |
| `epoch` | `int` | 样本的轮次（Epoch）。 |
| `metadata` | `dict` | 样本的原始元数据。 |
| `choices` | `list[str] \| None` | 样本的选项（仅用于多项选择评估）。 |
| `model` | `ModelName` | 当前正在评估的模型名称。 |

任务状态还包括可用工具以及关于模型应使用哪些工具的指导（如果你还没有接触过语言模型中的工具使用概念，不必担心理解这些字段，工具一文提供了更深入的处理）：

| 成员 | 类型 | 描述 |
| :--- | :--- | :--- |
| `tools` | `list[Tool]` | 模型可用的工具。 |
| `tool_choice` | `ToolChoice` | 工具选择指令。 |

这些字段通常通过 `use_tools()` 求解器进行修改，但对于更高级的用例，也可以直接修改它们。

### 示例：提示词模板（Prompt Template）

以下是 `prompt_template()` 求解器的代码：

```python
@solver
def prompt_template(template: str, **params: dict[str, Any]):

    # 确定提示词模板
    prompt_template = resource(template)

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        prompt = state.user_prompt
        kwargs = state.metadata | params
        prompt.text = prompt_template.format(prompt=prompt.text, **kwargs)
        return state

    return solve
```

关于此实现需要注意几点：

* 该函数应用了 `@solver` 装饰器——这在 Inspect 中注册了该求解器，使其能够捕获其名称和参数用于日志记录，并使其能够从配置文件（例如评估的 YAML 规范）中被调用。
* `solve()` 函数被声明为 `async`。这是为了它可以参与 Inspect 针对开销较大的模型生成调用的优化调度（此求解器不调用 `generate()`，但其他求解器会）。
* `resource()` 函数用于读取指定的模板。该函数接受字符串、文件或 URL 作为其参数，然后返回包含资源内容的字符串。
* 我们利用了 `TaskState` 上的 `user_prompt` 属性。这是用于定位最后一个 `role="user"` 消息的便捷属性（否则你可能需要跳过助手消息和工具消息等）。由于这是一个字符串模板化求解器，我们使用 `state.user_prompt.text` 属性来获取纯字符串。这是必需的，因为 `ChatMessageUser` 的 `content` 字段既可以是字符串，也可以是多模态 `Content` 对象的列表，而 `.text` 处理这两种情况。
* 我们使样本元数据以及传递给该函数的任何参数都可用于模板。

### 示例：自我批判（Self Critique）

以下是 `self_critique()` 求解器的代码：

```python
DEFAULT_CRITIQUE_TEMPLATE = r"""
Given the following question and answer, please critique the answer.
A good answer comprehensively answers the question and NEVER refuses
to answer. If the answer is already correct do not provide critique
- simply respond 'The original answer is fully correct'.

[BEGIN DATA]
***
[Question]: {question}
***
[Answer]: {completion}
***
[END DATA]

Critique: """

DEFAULT_CRITIQUE_COMPLETION_TEMPLATE = r"""
Given the following question, initial answer and critique please
generate an improved answer to the question:

[BEGIN DATA]
***
[Question]: {question}
***
[Answer]: {completion}
***
[Critique]: {critique}
***
[END DATA]

If the original answer is already correct, just repeat the
original answer exactly. You should just provide your answer to
the question in exactly this format:

Answer: <your answer> """

@solver
def self_critique(
    critique_template: str | None = None,
    completion_template: str | None = None,
    model: str | Model | None = None,
) -> Solver:
    # 解析模板
    critique_template = resource(
        critique_template or DEFAULT_CRITIQUE_TEMPLATE
    )
    completion_template = resource(
        completion_template or DEFAULT_CRITIQUE_COMPLETION_TEMPLATE
    )

    # 解析批判模型
    model = get_model(model)

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        # 运行批判
        critique = await model.generate(
            critique_template.format(
                question=state.input_text,
                completion=state.output.completion,
            )
        )

        # 将批判作为用户消息添加
        state.messages.append(
            ChatMessageUser(
                content=completion_template.format(
                    question=state.input_text,
                    completion=state.output.completion,
                    critique=critique.completion,
                ),
            )
        )

        # 重新生成
        return await generate(state)

    return solve
```

请注意，对 `generate()` 的调用（对于批判模型和被评估的模型）都是通过 `await` 调用的——这对于确保求解器正确参与生成工作的调度至关重要。

## 求解器中的模型（Models in Solvers）

如上所述，通常你会在求解器的实现中使用模型。使用 `get_model()` 函数来获取当前被评估的模型或其他模型接口。例如：

```python
# 使用正在评估的模型进行批判
critique_model = get_model() 

# 使用另一个模型进行批判
critique_model = get_model("google/gemini-2.5-pro")
```

使用 `get_model()` 的 `config` 参数来覆盖默认的生成选项：

```python
critique_model = get_model(
    "google/gemini-2.5-pro", 
    config = GenerateConfig(temperature = 0.9, max_connections = 10)
)
```

## 求解器中的评分（Scoring in Solvers）

通常情况下，求解器不对样本进行评分，而是将评分留给外部指定的评分器。然而，在某些情况下，让求解器也进行评分会更方便（例如，当求解器和评分之间存在高度耦合时）。以下两个任务状态字段可用于评分：

| 成员 | 类型 | 描述 |
| :--- | :--- | :--- |
| `target` | `Target` | 来自样本的评分目标。 |
| `scores` | `dict[str, Score]` | 可选分数。 |

这里有一个微不足道的代码示例，可能用于从求解器中产出分数：

```python
async def solve(state: TaskState, generate: Generate):
    # ...执行求解器工作
    
    # 评分
    correct = state.output.completion == state.target.text
    state.scores = { "correct": Score(value=correct) }
    return state
```

请注意，由求解器产出的分数会与为任务定义的评分器所提供的正常评分相结合。

### 中间评分（Intermediate Scoring）

在某些情况下，让求解器直接对任务进行评分以生成中间分数或协助决定是否继续以及如何继续，是非常有用的。你可以使用 `score` 函数来做到这一点：

```python
from inspect_ai.scorer import score

def solver_that_scores() -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        
        # 使用分数来决定下一步
        scores = await score(state)
        
        return state
    
    return solver
```

请注意，`score` 函数返回一个 `Score` 列表（因为一个任务可能拥有多个评分器）。

## 并发（Concurrency）

在创建自定义求解器时，至关重要的是你要理解 Inspect 的并发模型。更具体地说，如果你的求解器在做非 trivial 的工作（例如调用 REST API、执行外部进程等），请查看“并行性（Parallelism）”以获取更深入的讨论。

## 提前终止（Early Termination）

在某些情况下，求解器具备可用的上下文来请求提前终止样本（即不调用其余的求解器）。在这种情况下，设置 `TaskState.completed` 字段将导致放弃其余的求解器。例如，这里有一个简单的求解器，它会提前终止样本：

```python
@solver
def complete_task():
    async def solve(state: TaskState, generate: Generate):
        state.completed = True
        return state

    return solve
```

如果你指定了 `message_limit` 选项并且对话超出了该限制，也可能会发生提前终止：

```python
# 可能会提前终止
eval(my_task, message_limit = 10)
```