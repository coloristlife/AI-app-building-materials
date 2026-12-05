---
内容生成: AI
---

在语言体系中，LSP（Language Server Protocol，语言服务器协议）规范了客户端（Client）与服务端（Server）之间的交互架构。当 Claude Code 作为 LSP 客户端（Client），而语言分析程序作为 LSP 服务端（Server）时，它们通过严格定义的消息格式进行协同工作。

以下是该工作流程在语言体系统中的具体执行步骤：

### 1. 客户端（Client）与服务端（Server）的角色分工
* **LSP 客户端（Client）**：在此场景中，Claude Code 充当客户端。它负责发起请求，例如当需要查找某个函数时，它会向服务端发送标准格式的查询指令。
* **LSP 服务端（Server）**：这是独立的语言分析进程（例如 TypeScript 的 `typescript-language-server` 或 Python 的 `pyright-langserver`）。服务端在后台持续读取整个代码库，并将其解析为**抽象语法树（AST，Abstract Syntax Tree）**以及符号索引表。

### 2. 具体的工作流程步骤

当 Claude 需要查找 `calculateTax` 函数的定义和所有引用时，客户端与服务端之间会严格按照 LSP 规范执行以下交互流程：

#### 第一步：客户端打包并发送请求（Request）
Claude Code（Client）不会直接去文本文件中盲目搜索字符串，而是按照 LSP 协议规范，构建一条符合 JSON-RPC 标准的请求消息。
* **请求方法**：客户端指定请求类型，例如查找定义使用 `textDocument/definition`，查找引用使用 `textDocument/references`。
* **参数传递**：客户端在请求参数中指明目标文件（URI）以及光标所在的精确位置（行号与字符偏移量）或目标符号名称（例如 `calculateTax`）。
* **传输通道**：该请求通过标准输入输出（stdio）或本地进程通信通道发送给语言服务器（Server）。

#### 第二步：服务端基于 AST（抽象语法树）进行语法查询
语言服务器（Server）接收到来自客户端的请求后，开始在内存中执行基于 AST 的查询：
1. **语义解析（Parsing & AST Generation）**：在项目启动或文件变动时，服务端已经将源码转换成了 AST（抽象语法树）。AST 将代码中的关键字、变量、函数声明解析成了层级结构明确的语法节点。
2. **符号表匹配（Symbol Resolution）**：服务端不进行简单的文本扫描，而是直接在内存的 AST 索引和符号表（Symbol Table）中查找名为 `calculateTax` 的节点。
3. **确定精准坐标**：通过 AST，服务端能够准确区分 `calculateTax` 是一个函数定义、函数调用、还是仅仅是一个同名的局部变量或字符串注释。它会计算出该符号在具体文件中的绝对路径、起始行号、结束行号等精确坐标。

#### 第三步：服务端返回结构化响应（Response）
语言服务器（Server）将查询结果打包成符合 LSP 规范的 JSON-RPC 响应消息，返回给客户端：
* 返回的数据不是一段含糊的文本段落，而是**结构化的精确位置数据**（例如：文件路径 `src/finance.ts`，行列范围 `Line 42, Character 10` 到 `Line 42, Character 22`）。

#### 第四步：客户端接收并处理结果
Claude Code（Client）接收到服务端的结构化响应后，直接获得了 `calculateTax` 的精确代码位置。随后，Claude 可以直接按需读取该特定位置的代码片段，从而完成了基于语法的精准导航。

### Source of Truth (官方依据)
该工作流程的规范定义来源于微软维护的 **Language Server Protocol Specification**（语言服务器协议官方规范）。其中明确规定了客户端与服务端之间通过 `textDocument/definition`、`textDocument/references` 等标准的 JSON-RPC 请求与响应来进行语法要素的查询交互。