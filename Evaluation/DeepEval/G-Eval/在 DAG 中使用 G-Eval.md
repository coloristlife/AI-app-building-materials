
https://deepeval.com/blog/top-5-geval-use-cases#using-g-eval-in-dag

DeepEval 的 DAG 指标（有向无环图，Deep Acyclic Graph）为 G-Eval 提供了一种更具确定性和模块化的替代方案。它使你能够通过定义确定性的分支工作流来构建精确的、基于规则的评估逻辑。

基于 DAG 的指标由构成评估有向无环图的节点组成。每个节点在拆分和控制评估执行方式方面都发挥着独特的作用：

- **任务节点 (Task Node)**：将 `LLMTestCase` 转换或预处理为所需的评估格式。例如，从 JSON 输出中提取字段。
- **二元判断节点 (Binary Judgement Node)**：评估是/否标准并返回 `True` 或 `False`。非常适合诸如“是否存在签名行？”之类的检查。
- **非二元判断节点 (Non-Binary Judgement Node)**：针对非二元标准，允许更具细微差别的评分（例如 0–1 的标度或类标签）。对部分正确的输出或相关性评分非常有用。
- **判定节点 (Verdict Node)**：一个必需的叶子节点，它汇总所有上游逻辑，并根据通过图形的路径确定最终的指标分数。

与 G-Eval 不同，DAG 显式且独立地评估每个条件，对评分提供细粒度控制。它非常适合代码生成或文档格式化等复杂任务。

## 示例

DAG 通过拆分逻辑以确定性方式处理上述用例，并且只有在通过此初始句子长度检查后，GEval 指标才会评估 `actual_output` 作为销售邮件的效果如何。

以下是 G-Eval + DAG 方法的示例：

```python
from deepeval.test_case import LLMTestCase, SingleTurnParams
from deepeval.metrics.dag import (
    DeepAcyclicGraph,
    TaskNode,
    BinaryJudgementNode,
    NonBinaryJudgementNode,
    VerdictNode,
)
from deepeval.metrics import DAGMetric, GEval

geval_metric = GEval(
    name="Persuasiveness",
    criteria="Determine how persuasive the `actual output` is to getting a user booking in a call.",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
)

conciseness_node = BinaryJudgementNode(
    criteria="Does the actual output contain less than or equal to 4 sentences?",
    children=[
        VerdictNode(verdict=False, score=0),
        VerdictNode(verdict=True, child=geval_metric),
    ],
)

# 创建 DAG
dag = DeepAcyclicGraph(root_nodes=[conciseness_node])
metric = DagMetric(dag=dag)

# 创建测试用例
test_case = LLMTestCase(input="...", actual_output="...")

# 测量
metric.measure(test_case)
```

G-Eval 非常适合语气、有用性或创造力等主观任务。但是，随着你的评估逻辑变得更加基于规则或多步骤，单靠 G-Eval 可能就不够了。

这就是 DAG 发挥作用的地方。它允许你将评估构建为模块化、客观的步骤——尽早发现幻觉、应用精确的阈值，并使每个决策都可追溯。通过将简单的 LLM 判断组合成确定性的图表，DAG 在你的所有评估管道中为你提供控制力、一致性、透明度和客观性。

```
conciseness_node = BinaryJudgementNode(
    criteria="Does the actual output contain less than or equal to 4 sentences?", # <-- 就是这里！
    children=[
        VerdictNode(verdict=False, score=0),
        VerdictNode(verdict=True, child=geval_metric),
    ],
)
```
这段代码定义了一个二元判断节点（BinaryJudgementNode），它的标准（criteria）就是问大模型：**“实际输出包含的句子是否小于或等于 4 句？”**（Does the actual output contain less than or equal to 4 sentences?）。

这两行代码定义了**当上一步的判断结果出来之后，流程该走向何方、给出什么结果**。它们是 conciseness_node（二元判断节点：检查实际输出是否小于等于 4 句话）的分支子节点（children）：

- **第一行：VerdictNode(verdict=False, score=0)**
    
    - **含义**：如果上一轮检查的结果是 **False**（即：实际输出的句子**超过了** 4 句话，不满足简练要求），那么流程在这里终止（作为叶子节点），并且**直接给出最终评分为 0 分**。
        
- **第二行：VerdictNode(verdict=True, child=geval_metric)**
    
    - **含义**：如果上一轮检查的结果是 **True**（即：实际输出确实在 4 句话以内，通过了字数精简检查），那么流程不会直接结束，而是**流转到下一个子节点（child）**——也就是前面定义好的 geval_metric（基于 G-Eval 的说服力评估指标）。接下来会由 G-Eval 继续对它进行深度打分。
        

**总结成一句话**：这两行代码就像是代码里的 if-else 分支。verdict=False 时直接判死刑得 0 分；verdict=True 时放行，进入下一关（G-Eval 说服力测试）。



在这段简化的代码中，**并没有显式创建或使用任务节点（TaskNode）**。

- **为什么没有？**  
    TaskNode 的主要作用是在进入下一步判断前，对测试用例的数据进行预处理、清洗、格式化或字段提取（例如从模型的复杂 JSON 输出中提取出特定的文本）。
    
- 在这个例子中，actual_output 直接拿来就能用（判断句子数量），不需要做额外的复杂清洗或格式转换，所以直接从根节点 BinaryJudgementNode（二元判断节点）开始了。如果需要任务节点，通常会在最前方写类似 TaskNode(action=...) 来对数据进行预处理。