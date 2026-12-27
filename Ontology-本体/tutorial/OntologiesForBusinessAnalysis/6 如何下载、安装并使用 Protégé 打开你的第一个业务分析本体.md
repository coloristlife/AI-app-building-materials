https://www.youtube.com/watch?v=LQ4iW3PO36E

在开始探索我们的示例本体之前，你需要下载并安装 Protégé。虽然还有其他应用程序可用于建模 OWL 本体，但 Protégé 被认为是用于该目的最成熟的本体编辑工具，并且它还得到了活跃用户社区的支持。

## 一、 下载与安装 Protégé

好了——为了开始操作，请打开你最喜欢的浏览器，搜索“Protégé ontology editor”，或者在地址栏中输入 `protege.stanford.edu` 并按回车键。这应该会带你来到 Protégé 官方网站。

你需要安装 Protégé 桌面应用程序——下载过程应该非常直接。在创建本课程时，你应该能够下载该应用程序的 zip 文件。然后，你将 zip 文件解压到你选择的位置——在本例中，我只需将其解压到我的桌面上。

一旦你完成了 Protégé 的安装，接下来要做的事情就是运行它——例如，在我的情况下，我必须双击 `run.bat` 文件。我目前运行的是 Protégé 5.0 版本，但该应用程序的其他版本看起来也会非常相似——如果你发现自己在任何时候卡住了，只需按照 Protégé 网站上的安装指南操作即可。

## 二、 了解“Active Ontology”与 IRI

默认的着陆屏幕是“Active Ontology”（活动本体）选项卡。请注意，Protégé 会打开一个空项目，并在“Ontology IRI”字段中为其赋予一个系统定义的值。

**IRI（国际化资源标识符，International Resource Identifier）**基本上是统一资源标识符（Uniform Resource Identifier，即 URI）的继任者——它基本上是你的本体的唯一标识符。只要符合 IRI 的规范，你可以在此字段中输入任何内容，或者你可以选择根本没有任何 IRI——但我建议通过遵循编写网络地址的规范来为你的本体使用一个 IRI。

## 三、 导入并打开示例本体

现在要做下一件事是：切换到本讲座的“资源（Resources）”选项卡，并保存包含我们要探索的本体的 zip 文件。将内容解压到你选择的位置。

一旦完成，回到 Protégé 界面，转到 **File**（文件）菜单并选择 **Open**（打开），浏览到你解压 zip 文件的位置，然后选择文件 `BusinessAnalysisEssentials.owl`。

现在，在“Active Ontology”选项卡中，你可以清楚地看到本体 IRI 长什么样，并且还提供了一条作为注释（comment）的注解，它用自然语言捕获了我们本体的描述。