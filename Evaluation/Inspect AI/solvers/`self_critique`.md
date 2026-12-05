
https://inspect.aisi.org.uk/reference/inspect_ai.solver.html#self_critique

结合 Inspect AI 官方文档对 `inspect_ai.solver.self_critique` 的定义，`self_critique` 具体指的是：

**一个用于“让模型对自身原始回答进行批判（Critique）并据此改进”的内置求解器组件（Solver Component）。**

在 Inspect 框架中，它的具体技术规格和行为包括：

1. **核心功能**：它会调用一个模型（默认是被评估的模型，也可以通过参数指定另一个模型）来审查（Critique）上一轮生成的答案，找出其中的不足或错误，然后把批判意见作为上下文反馈给模型，促使其重新生成一个更正确、更完善的最终回答。
2. **在代码中的位置**：它是 `inspect_ai.solver` 模块下的一个标准内置函数。你既可以把它直接放进 `Task` 的 `solver=[...]` 列表里组合使用，也可以在自定义的 `@solver` 函数中通过 `chain()` 将它与其他提示词、生成步骤串联起来。