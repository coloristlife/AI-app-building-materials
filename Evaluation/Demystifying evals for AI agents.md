https://www.anthropic.com/research/demystifying-evals-for-ai-agents

## Types of graders for agents

![[Pasted image 20261202134734.png]]


![[Pasted image 20261202134743.png]]

 ![[Pasted image 20261202134755.png]]

### How to think about non-determinism in evaluations for agents

Regardless of agent type, agent behavior varies between runs, which makes evaluation results harder to interpret than they first appear. Each task has its own success rate—maybe 90% on one task, 50% on another—and a task that passed on one eval run might fail on the next. Sometimes, what we want to measure is how _often_ (what proportion of the trials) an agent succeeds for a task.

Two metrics help capture this nuance:

[**pass@k**](https://proceedings.neurips.cc/paper/2019/file/7298332f04ac004a0ca44cc69ecf6f6b-Paper.pdf) measures the likelihood that an agent gets at least one correct solution in _k_ attempts. As _k_ increases, pass@k score rises: more “shots on goal” means higher odds of at least 1 success. A score of 50% pass@1 means that a model succeeds at half the tasks in the eval on its first try. In coding, we’re often most interested in the agent finding the solution on the first try—pass@1. In other cases, proposing many solutions is valid as long as one works.

[**pass^k**](https://arxiv.org/abs/2406.12045) measures the probability that _all k_ trials succeed. As _k_ increases, pass^k falls since demanding consistency across more trials is a harder bar to clear. If your agent has a 75% per-trial success rate and you run 3 trials, the probability of passing all three is (0.75)³ ≈ 42%. This metric especially matters for customer-facing agents where users expect reliable behavior every time.

![[Pasted image 20261202134851.png]]


Here is a clean, well-structured, and easy-to-read formatting of the table overview on approaches for understanding AI agent performance:

---

### **Overview of Approaches for Understanding AI Agent Performance**

#### **1. Automated Evals**
* **Description:** Running tests programmatically without real users.
* **Pros:**
  * Faster iteration & fully reproducible (no user impact).
  * Can run on every commit.
  * Tests scenarios at scale without requiring a prod deployment.
* **Cons:**
  * Requires more up-front investment to build.
  * Requires ongoing maintenance as the product and model evolve to avoid drift.
  * Can create false confidence if it doesn’t match real usage patterns.

#### **2. Production Monitoring**
* **Description:** Tracking metrics and errors in live systems.
* **Pros:**
  * Reveals real user behavior at scale.
  * Catches issues that synthetic evals miss.
  * Provides ground truth on how agents actually perform.
* **Cons:**
  * Reactive; problems reach users before you know about them.
  * Signals can be noisy.
  * Requires investment in instrumentation & lacks ground truth for grading.

#### **3. A/B Testing**
* **Description:** Comparing variants with real user traffic.
* **Pros:**
  * Measures actual user outcomes (retention, task completion).
  * Controls for confounds.
  * Scalable and systematic.
* **Cons:**
  * Slow; takes days or weeks to reach significance and requires sufficient traffic.
  * Only tests changes you deploy.
  * Less signal on the underlying “why” for changes without thoroughly reviewing transcripts.

**A/B 测试（A/B Testing）**是一种在产品开发和运营中常用的**科学对照实验方法**。

简单来说，它的核心思想是：**把真实的用户流量随机分成两组（或多组），让每一组用户体验不同版本的系统或功能，然后通过统计学方法对比哪一个版本的表现更好。**

在 AI 智能体（AI Agent）或软件功能的评估场景中，A/B 测试的具体运作方式与优缺点体现在：

---

##### 1. 核心组成部分
* **A 版本（Control / 对照组）：** 通常是现有的旧版本（比如现有的 AI 提示词、旧的推荐算法或旧界面）。
* **B 版本（Variant / 实验组）：** 改进后的新版本（比如更新了 Claude 模型的提示词、调整了 RAG 检索策略、或者优化了 Agent 的工具调用逻辑）。
* **真实用户流量：** 让活生生的真实用户在日常使用中去触发这两个版本，而不是靠模拟测试。

---

##### 2. 优点（Pros）分析
* **衡量真实的用户成果（Measures actual user outcomes）：** 
  它不看实验室里的模拟分数，而是直接看真实指标，比如：用户是否完成了任务（Task completion）、留存率（Retention）有没有提高、用户对 AI 的满意度如何。
* **控制混杂变量（Controls for confounds）：** 
  因为是**随机分配**流量，两组用户在时间、背景、偏好上是对等的。如果 B 组的表现明显好于 A 组，你可以确信是因为“改动了功能”导致的，而不是因为碰巧今天星期几或者来了特殊用户。
* **可扩展且系统化（Scalable and systematic）：** 
  一旦搭建好了 A/B 测试的基建（基础设施），它就可以自动化、规模化地对各种新功能进行排期测试。

---

##### 3. 缺点（Cons）分析
* **速度慢（Slow）：** 
  为了得出具有统计学意义（Statistical significance）的可靠结论，你需要**足够多的真实用户流量**，并且可能需要运行**几天甚至几周**。对于需要快速迭代的 AI 产品来说，周期较长。
* **只能测试已部署的改动（Only tests changes you deploy）：** 
  你必须先把代码或新策略发布到生产环境（Production）里才能测。如果新版本有个致命 Bug，可能会直接影响到这部分真实用户的体验。
* **知其然而不知其所以然（Less signal on the underlying “why”）：** 
  A/B 测试能告诉你“B 版本的转化率比 A 版本高了 5%”（结果导向），但它**很难告诉你“为什么”**。如果不去人工翻看大量的对话日志（Transcripts），你很难精准定位用户究竟是因为哪一句话、哪一个步骤喜欢或讨厌 B 版本。

#### **4. User Feedback**
* **Description:** Explicit signals like thumbs-down or bug reports.
* **Pros:**
  * Surfaces problems you didn't anticipate.
  * Comes with real examples from actual human users.
  * Feedback often correlates with product goals.
* **Cons:**
  * Sparse and self-selected (skews toward severe issues).
  * Users rarely explain why something failed (not automated).
  * Relying primarily on users to catch issues can cause negative user impact.

#### **5. Manual Transcript Review**
* **Description:** Humans reading through agent conversations.
* **Pros:**
  * Builds intuition for failure modes.
  * Catches subtle quality issues automated checks miss.
  * Helps calibrate what "good" looks like and grasp details.
* **Cons:**
  * Time-intensive and doesn't scale.
  * Coverage is inconsistent (reviewer fatigue or differences affect signal quality).
  * Typically only gives qualitative signal rather than clear quantitative grading.

#### **6. Systematic Human Studies**
* **Description:** Structured grading of agent outputs by trained raters.
* **Pros:**
  * Gold-standard quality judgements from multiple human raters.
  * Handles subjective or ambiguous tasks.
  * Provides signal for improving model-based graders.
* **Cons:**
  * Relatively expensive and slow turnaround.
  * Hard to run frequently (inter-rater disagreement requires reconciliation).
  * Complex domains (legal, finance, healthcare) require human experts.


![[Pasted image 20261202135338.png]]