https://github.com/promptfoo/promptfoo#readme
https://qaskills.sh/blog/promptfoo-vs-deepeval-2026
Promptfoo 的核心思路是：**定义测试用例，让不同模型或不同版本的 Prompt 执行相同任务，再比较结果。**

例如，你的 Security Review 自动化程序接收一份应用架构描述，需要识别其中的安全风险。

可以定义以下测试用例：

|测试用例|输入|预期结果|
|---|---|---|
|TC-001|应用通过 API 调用外部 LLM|识别外部模型调用相关风险|
|TC-002|Agent 可以调用外部工具|识别工具调用及权限风险|
|TC-003|用户输入可能包含恶意指令|识别 Prompt Injection 风险|
|TC-004|应用缺少访问控制信息|识别证据不足，不得假定控制已实现|
|TC-005|架构信息没有说明数据存储位置|明确指出信息缺失，而不是编造结论|

你可以比较：

- 原始 Prompt 与优化后的 Prompt。
- 不同模型的输出。
- 不同版本的 Agent。
- 同一个模型在不同测试场景中的表现。

还可以把测试接入 CI/CD，在 Prompt 或代码变更后自动运行测试，检测回归问题。

Promptfoo 也支持安全红队测试，因此可以进一步评估 Prompt Injection、越狱和其他应用层风险。

**我的判断：如果你想快速搭建一个可运行的 AI 功能 Benchmark，Promptfoo 是最值得优先研究的工具之一。**