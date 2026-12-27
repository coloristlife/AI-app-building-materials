#### Code-Graph-RAG / Graph-Code (vitali87/code-graph-rag)
**适用场景**：多语言开源代码仓库、大型软件工程项目
**它是怎么工作的**：
它不依赖大模型去盲目猜代码关系，而是利用静态代码分析工具（如 **Tree-sitter** 语法解析器）直接把整仓库的代码文件、类（Class）、函数（Function）、方法以及调用关系（AST 抽象语法树）解析成一张**精确的代码结构知识图谱**
当你问：“validate_session 函数被哪些模块调用了？如果它抛出异常会引发什么后果？”时，向量检索经常会因为切片断开而抓瞎，但 Code-Graph-RAG 会直接执行**图遍历（Graph Traversal）**，沿着真实的函数调用边（Call Edges）精确给出答案