https://deepeval.com/docs/getting-started

DeepEval is an open-source evaluation framework for LLMs. DeepEval makes it extremely easy to build and iterate on LLM (applications) and was built with the following principles in mind:

- Easily "unit test" LLM outputs in a similar way to Pytest.
- Plug-and-use 30+ LLM-evaluated metrics, most with research backing.
- Supports both end-to-end and component level evaluation.
- Evaluation for RAG, agents, chatbots, and virtually any use case.
- Synthetic dataset generation with state-of-the-art evolution techniques.
- Metrics are simple to customize and covers all use cases.
- Red team, safety scan LLM applications for security vulnerabilities.


DeepEval 是一个偏向开发者的 LLM 评测框架。它的使用方式与软件自动化测试比较接近，可以在 Python 测试流程中定义评测用例和断言。

它可以评测：

- 答案是否正确。
- 输出是否符合要求。
- 回答是否忠于提供的上下文。
- 是否存在幻觉。
- RAG 应用的检索与生成质量。
- Agent 的任务执行效果。
- 自定义业务指标。

举个例子，你的 AI Security Review 系统输出了一组安全威胁。

你可以定义以下指标：

|指标|含义|
|---|---|
|Threat Recall|应识别的威胁中，实际识别出了多少|
|Threat Precision|识别出的威胁中，实际成立的比例|
|Evidence Accuracy|是否正确提取和引用证据|
|Hallucination Rate|是否编造不存在的事实或证据|
|Output Compliance|输出是否符合规定的结构|
|Task Success Rate|是否正确完成整个评审任务|

这些指标中，有些可以用程序确定性计算，有些则需要人工标注或经过校准的 LLM Judge。

DeepEval 的价值在于，你可以将评测变成自动化测试，而不是每次修改 Prompt 后都手动检查结果。

**适合：** 希望使用 Python 建立系统化评测、将评测集成到开发和测试流水线中的团队。
# use cases

- https://levelup.gitconnected.com/building-the-entire-rag-ecosystem-and-optimizing-every-component-8f23349b96a4#fe06
