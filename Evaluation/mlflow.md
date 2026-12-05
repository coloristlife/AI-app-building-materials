https://github.com/mlflow/mlflow

MLflow 的 GenAI 相关能力涵盖应用评测、实验追踪和运行过程分析。

它可以帮助你：

- 保存不同版本的评测结果。
- 记录模型、Prompt 和参数。
- 对比不同实验的表现。
- 记录评测指标。
- 跟踪应用运行过程。
- 为持续评测和质量分析提供基础设施。

例如：

|版本|模型|Prompt|Threat Recall|Evidence Accuracy|
|---|---|---|---|---|
|V1|Model A|P1|82%|91%|
|V2|Model A|P2|89%|93%|
|V3|Model B|P2|91%|88%|

这些数字仅用于说明评测结果的组织方式，并非真实的模型测试结果。

你可以看到，某个版本的威胁识别率提高了，但证据准确性反而下降。

这种情况比只比较一个综合得分更有意义。


https://mlflow.org/articles/zero-trust-llm-agents/
[[零信任 (Zero Trust) 与双控制面架构]]
