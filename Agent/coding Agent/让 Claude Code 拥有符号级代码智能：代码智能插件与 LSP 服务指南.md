 


https://claude.com/resources/articles/how-claude-code-works-in-large-codebases-best-practices-and-where-to-start


在大型代码库中，通过运行 LSP 服务器，可以让 Claude 通过“符号（Symbol）”而不是“字符串（String）”来进行搜索。在庞大的代码库中用 `grep` 搜索一个常见的函数名会返回数千个匹配项，这会导致 Claude 消耗大量上下文（Context）去打开文件来弄清楚哪个才是真正重要的。而 LSP 仅返回指向同一符号的引用，因此过滤工作在 Claude 读取任何内容之前就已经完成了。要设置此功能，需要为你的编程语言安装代码智能插件以及对应的语言服务器二进制文件；Claude Code 文档涵盖了可用的插件及故障排查方法。

---

## 代码智能插件 (Code Intelligence Plugins)

https://code.claude.com/docs/en/plugins/code-intelligence


安装语言服务器插件，以便 Claude 在编辑后能看到类型错误并通过符号导航代码，同时回答 LSP 插件推荐对话框。

代码智能插件赋予了 Claude 与你的编辑器相同的实时诊断（ live diagnostics）和“跳转到定义（Go-to-definition）”能力，从而使 Claude 在你运行构建之前，就能捕获其自身编辑引入的类型错误和缺失的导入，并通过符号而非文本搜索来查找定义和引用。

每个插件通过语言服务器协议（LSP）将 Claude Code 连接到针对某种特定语言的语言服务器。你从 Anthropic 的官方市场安装插件，并在你的机器上安装语言服务器二进制文件。

代码智能插件在终端会话中工作。在云端会话（Cloud sessions）中，Claude Code 不会启动插件语言服务器，因此 Claude 在云端无法获得诊断信息或代码导航。要编写你自己的语言服务器插件，或连接没有官方插件的语言服务器，请参阅插件组件中的 LSP 服务器。

要开始使用，请在“安装代码智能插件”下方的表格中找到你的语言。该表中的插件均来自 Anthropic 的官方插件 marketplace。

如果你已经看到了 LSP 插件推荐对话框，请参阅“接受或关闭推荐对话框”以了解每个选项的作用。

---

## 1. 安装代码智能插件

代码智能插件告诉 Claude Code 哪个命令可以启动语言服务器以及它处理哪些文件扩展名。请先安装语言服务器二进制文件，然后安装插件，最后确认服务器已成功启动。

### 第一步：安装语言服务器二进制文件 (Install the language server binary)
在下表中找到你的语言并安装其对应行的二进制文件。如果未列出你的语言，请参阅“添加没有官方插件的语言”。

| 语言 (Language) | 插件 (Plugin) | 二进制文件 (Binary) |
| :--- | :--- | :--- |
| C/C++ | `clangd-lsp` | `clangd` |
| C# | `csharp-lsp` | `csharp-ls` |
| Go | `gopls-lsp` | `gopls` |
| Java | `jdtls-lsp` | `jdtls` |
| Kotlin | `kotlin-lsp` | `kotlin-lsp` |
| Liquid | `liquid-lsp` | `shopify`（来自 Shopify CLI） |
| Lua | `lua-lsp` | `lua-language-server` |
| PHP | `php-lsp` | `intelephense` |
| Python | `pyright-lsp` | `pyright-langserver` |
| Ruby | `ruby-lsp` | `ruby-lsp` |
| Rust | `rust-analyzer-lsp` | `rust-analyzer` |
| Swift | `swift-lsp` | `sourcekit-lsp` |
| TypeScript 和 JavaScript | `typescript-lsp` | `typescript-language-server` |

除 `liquid-lsp`（由 Shopify 维护并由官方 marketplace 列出）外，Anthropic 维护了表中的所有其他插件。

要查找安装二进制文件的命令，请点击表中插件的链接查看其 README。例如，对于 TypeScript，该命令为 `npm install -g typescript-language-server typescript`。

安装二进制文件后，请确认它位于你启动 `claude` 的 shell 的 `PATH` 环境变量中，例如使用 `which typescript-language-server`，或者在 PowerShell 中使用 `Get-Command typescript-language-server`。

### 第二步：安装插件 (Install the plugin)
在 VS Code 扩展或桌面应用中，请按照“安装插件”而不是此步骤操作。在终端中，通过运行 `claude` 启动 Claude Code，然后在提示符处输入以下内容（将 `typescript-lsp` 替换为第 1 步表中针对你的语言列出的插件）：
```bash
/plugin install typescript-lsp@claude-plugins-official
```

确认消息会说明插件当前是否处于活动状态，或者是否需要运行 `/reload-plugins`。如果安装失败并提示 `Marketplace "claude-plugins-official" not found`，请参考该错误的故障排查条目。要控制插件的安装位置，或者从你的 shell（而不是在 Claude Code 内部）运行安装，请参阅“安装插件”。

### 第三步：确认服务器启动 (Confirm the server starts)
语言服务器会在 Claude 第一次编辑带有插件扩展名的文件时启动。为了验证它是否工作，请让 Claude 在该语言的文件中引入一个类型错误，然后再修复它。然后检查对话中是否有诊断信息行：
* **出现诊断信息行**：显示 `Found N new diagnostic issues in M files (ctrl+o to expand)`（在引入错误的编辑下方），意味着服务器已启动。
* **没有出现诊断信息行**：运行 `/plugin` 并打开“错误（Errors）”选项卡。如果有一行读取 `Executable not found in $PATH: "<binary>"`，则说明了需要安装的二进制文件。如果选项卡中没有此类行，请参阅“代码智能故障排查”。

在你安装了缺失的二进制文件后，Claude Code 会在 Claude 下次编辑匹配文件时重试。如果你将二进制文件安装到了未包含在你启动 `claude` 的 shell 的 `PATH` 中的目录，请从包含该路径的新 shell 会话中启动。

---

## Claude 获得了什么？

配置语言服务器后，Claude 将获得以下诊断和代码导航能力：
* **编辑后的诊断信息**：每当 Claude 编辑或编写服务器处理的文件时，Claude 都会获得服务器报告的错误和警告。它无需运行编译器就能发现自己引入的类型错误、缺失的导入或语法错误。
* **代码导航**：Claude 获得了一个 LSP 工具，可以通过服务器查找符号，而不是在文本中搜索它们。该工具是**只读**的。有关 Claude 可以使用该工具查找的内容以及权限如何适用于它的信息，请参阅 LSP 工具行为。

### 亲自阅读诊断信息
在 Claude 编辑了服务器处理的文件后，对话中仅显示 `Found N new diagnostic issues` 摘要。要阅读具体的错误问题本身，请按 **Ctrl+O**。

---

## 接受或关闭推荐对话框 (Accept or dismiss the recommendation dialog)

如果语言服务器二进制文件已经存在于你的 `PATH` 中，但使用它的插件尚未安装，Claude Code 会在一个名为 `LSP plugin recommendation` 的对话框中主动为你提供安装该插件的选项。

### 当推荐对话框出现时
LSP plugin recommendation 对话框可能会在 Claude 编辑文件后出现。以下条件决定它是否出现以及提供哪个插件：
* **插件匹配**：你添加的某个 marketplace（或 Claude Code 为你注册的官方 marketplace）为该文件的扩展名列出了代码智能插件，且该插件的二进制文件已安装。
* **官方优先**：当多个 marketplace 为该扩展名提供插件时，对话框会优先提供官方 marketplace 的插件。
* **每次会话一次**：在一次会话中，该对话框最多出现一次（针对 Claude 编辑的第一个匹配文件）。
* **云端会话除外**：当你的终端附加到云端会话（例如用 `claude --cloud` 启动的会话）时，该对话框绝不会出现。

### 响应推荐对话框
LSP plugin recommendation 对话框会指明插件名称并提供以下选择：
* **Yes, install（是，安装）**：Claude Code 为你的用户帐户安装插件并打印 `<plugin> installed · restart to apply`。请启动一个新会话来加载服务器。
* **Not now（暂不）**：对话框关闭，后续会话可能会再次推荐该插件。按 `Esc` 键效果相同。
* **Never for this plugin（对此插件永不）**：对话框停止针对该特定插件出现。
* **Disable all LSP recommendations（禁用所有 LSP 推荐）**：对话框停止针对所有语言出现。

如果你不做出选择，Claude Code 会在 30 秒后将其关闭，并将其计为**已忽略**。此计数跨会话保留。在被忽略五次后，Claude Code 将停止推荐插件，这与你选择“Disable all LSP recommendations”的效果相同。

### 重新开启推荐
在选择“Disable all LSP recommendations”或被忽略五次后，LSP plugin recommendation 对话框将停止出现。
* **被禁用或被忽略五次**：要在任何一种情况下将其重新开启，请从 `~/.claude.json`（Claude Code 自身的配置文件）中移除 `lspRecommendationDisabled` 和 `lspRecommendationIgnoredCount` 键。
* **对此插件永不**：如果你选择了“Never for this plugin”并希望再次推荐该插件，请从同一文件中的 `lspRecommendationNeverPlugins` 列表中移除其 `name@marketplace` ID。

---

## 代码智能故障排查 (Troubleshoot code intelligence)

插件故障排查页面涵盖了代码智能插件专属的症状，位于“语言服务器无法启动、占用内存过多或报告错误的诊断信息”部分：
* **语言服务器无法启动**：你在 `/plugin` 的“错误（Errors）”选项卡中看到 `Executable not found in $PATH`，或者 Claude 从未报告该语言的诊断信息。
* **内存占用高**：当服务器对项目进行索引时，内存使用量会增加。
* **单体仓库中的误报诊断**：诊断信息将导入报告为未解析（实际上并非未解析）。

---

## 添加没有官方插件的语言 (Add a language without an official plugin)

如果你的语言不在官方插件表中，你依然可以连接语言服务器：
1. 编写一个带有 `.lsp.json` 文件的插件，该文件命名服务器命令及其处理的文件扩展名。
2. 然后使用 `--plugin-dir` 加载插件，或者将其发布到 marketplace。

有关该文件的字段和具体示例，请参阅插件组件中的 LSP servers。

---

## 后续步骤 (Next steps)
* **插件组件中的 LSP servers**：为没有官方插件的语言服务器编写 `.lsp.json`。
* **安装和管理插件**：作用域、更新和卸载。
* **插件故障排查**：超越本页语言服务器错误的加载错误。
* **在官方市场中查找插件**：浏览官方 marketplace 其余部分的位置。