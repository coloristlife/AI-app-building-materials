https://inspect.aisi.org.uk/reference/inspect_ai.solver.html#taskstate

`TaskState` 代表了正在为单个样本（Sample）运行的任务的内部状态。

在样本评估期间，`TaskState` 会被传递给每个求解器（Solver），并由每个求解器返回。它使我们能够维护被操纵的消息历史记录、模型可用的工具、模型的最终输出，以及任务是已完成还是已达到某种限制。

## 源码定义

```python
class TaskState
```

## 属性（Attributes）

* **`model`** (`ModelName`)：正在被评估的模型的名称。
* **`sample_id`** (`int | str`)：样本的唯一 ID。
* **`epoch`** (`int`)：样本的轮次（Epoch）编号。
* **`input`** (`str | list[ChatMessage]`)：来自样本的输入，应当被视为不可变的（Immutable）。
* **`input_text`** (`str`)：以字符串形式访问来自样本的初始输入的便捷函数。
  如果输入是一个 `list[ChatMessage]`，这将返回最后一条用户消息中的文本。如果该消息没有文本但具有非文本内容（例如图像），则会改为返回一个为每个部分命名的占位符（例如 `[image]`）。
* **`user_prompt`** (`ChatMessageUser`)：此状态的用户提示词。
  任务非常通用，可以具有多种类型的输入。然而，在许多情况下，求解器假定它们可以以可预测的方式将状态作为“聊天”进行交互（例如提示词工程求解器）。此属性能够对用户聊天提示词进行轻松的读写访问。如果没有用户提示词，则会引发异常。
* **`metadata`** (`dict[str, Any]`)：此 `TaskState` 的样本元数据。
* **`messages`** (`list[ChatMessage]`)：样本的聊天对话历史记录。
  每次对模型进行生成（Generate）调用时，通常都会向其中追加内容。这对于调试以及求解器/评分器评估模型性能或选择下一步操作都非常有用。
* **`output`** (`ModelOutput`)：完成所有求解后的“最终”模型输出。
  对于简单的评估，这可能只是对话历史记录中的最后一条消息，但更复杂的求解器可能会直接设置此项。
* **`store`** (`Store`)：用于共享数据的存储。
* **`tools`** (`list[Tool]`)：模型可用的工具。
* **`tool_choice`** (`ToolChoice | None`)：工具选择指令。
* **`message_limit`** (`int | None`)：每个对话允许的总消息数的限制。
* **`token_limit`** (`int | None`)：每个对话允许的 Token 数的限制。
* **`token_limit_type`** (`str`)：Token 限制所计量的 Token 类型（在样本初始化时固定）。
* **`token_usage`** (`int`)：当前样本已使用的总 Token 数。
* **`cost_limit`** (`float | None`)：每个样本允许的总成本（以美元为单位）限制。
* **`cost_usage`** (`float`)：当前样本已使用的总成本（以美元为单位）。
* **`completed`** (`bool`)：任务是否已完成。
  此外，还会检查是否有对样本的操作员中断（Operator interrupt）。
* **`target`** (`Target`)：此样本的评分目标。
* **`scores`** (`dict[str, Score] | None`)：通过运行任务产出的分数。
* **`uuid`** (`str`)：样本运行的全局唯一标识符。

## 方法（Methods）

* **`metadata_as`**
  元数据的 Pydantic 模型接口。
  ```python
  def metadata_as(self, metadata_cls: Type[MT]) -> MT
  ```
  * `metadata_cls` (`Type[MT]`)：Pydantic 模型类型。

* **`store_as`**
  存储的 Pydantic 模型接口。
  ```python
  def store_as(self, model_cls: Type[SMT], instance: str | None = None) -> SMT
  ```
  * `model_cls` (`Type[SMT]`)：Pydantic 模型类型（必须派生自 `StoreModel`）。
  * `instance` (`str | None`)：存储的可选实例名称（支持在单个样本中存在给定 `StoreModel` 类型的多个实例）。