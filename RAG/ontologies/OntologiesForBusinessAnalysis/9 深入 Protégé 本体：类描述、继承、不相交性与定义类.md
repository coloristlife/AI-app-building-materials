

类描述的提供正是让我们的本体成为“重量级”本体的原因，换句话说，也就是具备数学上的严谨性——这非常有利于以计算形式捕获语义。我们何不去看看我们的《业务分析核心》（BusinessAnalysisEssentials）本体中的类描述到底长什么样！

## 一、 探索“Requirement”（需求）类的描述

所以，让我们首先切换回 **Classes** 选项卡，并选择 **“Requirement”** 类。在 **Description（描述）** 窗口中，我们可以看到一堆描述。
![[Pasted image 20261122161250.png]]

这些描述本质上所表达的是：
* 要成为类“Requirement”的成员，它**必须**具备某些相关的需求特征；
* 必须与需求生命周期相关联；
* 必须来自某个来源，该来源可以来自文档、人力资源或两者兼有；
* 必须具备某种状态；
* 必须是从需求形成活动中收集的；
* 并且它也可能具有某种替代用途。

这些描述为我们提供了成为“Requirement”类成员的具体准确语义。

## 二、 继承与不相交性（Disjointness）：以“User Requirement”为例

如果我们现在再深入一点，比如看 **“User Requirement”（用户需求）** 类，我们可以看到 User Requirement 继承了这些描述，因为它是 Requirement 的子类，这完美地诠释了子类与父类之间的继承理念。
![[Pasted image 20261122170343.png]]

现在，这里还发生了一些其他事情：我们有了额外的类描述，例如：
* 要成为用户需求，它**必须**派生自某些业务需求。
* 并且我们还有这样的语义：如果我们有一个用户需求，那么它**必须与业务需求、功能性需求和非功能性需求不相交（disjoint）**。

这意味着父类“Requirement”的子类全都是截然不同的事物——也就是说，一个需求不能同时既是业务需求又是用户需求。因此，这就阐明了在分类法中捕获语义和专业化的全部理念。

## 三、 原始类（Primitive Classes）与定义类（Defined Classes）：“Business Analyst”解析

让我们来看看另一个类，在我们的本体中这是一个非常重要的类——**“Business Analyst”（业务分析师）**类，它是 **Role（角色）** 的子类。

我选择将其做成 Role 的子类而不是它的实例的原因是：我想能够捕获该类角色的描述，作为一类角色，而不是单个的角色实例——换句话说，在本体的范围内，专注于不同种类的角色是合乎逻辑的。

### 1. 不同的图标与定义类（Defined Class）
你在这里注意到的第一件事是：类 **Business Analyst** 具有不同的图标——这是因为在本体中它是一个**定义类（defined class）**，而其他在 OWL 行话中被称为**原始类（primitive classes）**。
![[Pasted image 20261122171202.png]]
一个定义类有点特殊，因为除了说明其成员需要满足一堆条件之外，它们还标识了**匿名的个体集合**。但这是什么意思呢？

### 2. 定义类的本质
例如，以 Business Analyst 类为例，我们的类描述是：
要成为该类的成员，它需要是一个 Role，并且：
* 获取某些需求（elicit some requirement）
* 处理某些冲突（handle some conflict）
* 管理某些需求（manage some requirement）
* 推荐某些解决方案（recommend some solution）
* 理解某些生命周期（understand some lifecycle）
* 理解某些利益相关者的利益（understand the interests of some stakeholder）
* 编写某些需求交付物（write some requirements deliverable）。

但作为类描述，这也意味着**任何东西**——无论它是不是 Business Analyst——只要它是满足这些描述的 Role，**本质上就是一个 Business Analyst**。

这就是定义类的精髓：你创造了一些条件，这些条件决定了话语宇宙中的事物或事物集合应当如何表现。

因此，我想让你在结束本讲座之前做的事情是：花一些时间浏览一下类层次结构，感受一下我们本体中捕获的类描述。