在处理 Word（`.docx`）等 Office 文档时，**DrawingML** 和 **VML** 是微软在不同历史时期用来描述“图形、图片、形状”的两种截然不同的 **XML 底层标准（规范）**。

理解这两个概念，以及它们在外部链接识别、计数、过滤和去重上的两条路径，是搞定复杂文档智能解析的核心。

---

### 一、 怎么理解 DrawingML 和 VML？

简单来说，它们代表了 **“新标准”** 与 **“老古董”** 的区别：

1. **DrawingML (`<w:drawing>` / 命名空间通常带 `a:` 或 `wp:`)**
   * **定义**：这是微软从 **Office 2007** 开始引入的现代图形标准（基于 OpenXML 标准）。
   * **特点**：现在你用现代 Word 插入的所有图片、形状、SmartArt、图表，底层几乎 100% 都是 DrawingML。它的结构非常规范，图片通常是以引用的形式（通过 `r:embed="rIdX"`）指向文档内部的媒体文件（如 `word/media/image1.png`），或者通过链接指向外部。
2. **VML (Vector Markup Language / 命名空间通常带 `v:`)**
   * **定义**：这是微软在 **Office 2007 之前（Office 2003 及更老版本）** 使用的遗留图形标准。
   * **特点**：虽然老旧，但为了绝对的**向下兼容**，现代 Office 在处理很多老旧文档、或者某些特殊排版（如早期版本的浮动批注、特定文本框、旧版批注框、或者从网页复制过来的图形）时，依然会保留 VML。在 XML 里，它通常表现为 `<v:shape>`、`<v:imagedata>` 等标签。它的外部链接或图片路径通常藏在 `v:imagedata` 的 `r:id` 或者 `src` 属性里。

---

### 二、 针对段落或表格的执行步骤：DrawingML 与 VML 双路径

在一个健壮的文档解析器（或 RAG 切片工具）中，遍历每一个段落（Paragraph）或表格（Table）时，不能只看纯文字，必须**双管齐下**同时处理这两条路径：

#### 路径 A：DrawingML 路径（现代图形）
1. **遍历与识别**：在段落的运行区（Run, `<w:r>`）或表格单元格中，查找 `<w:drawing>` 标签。
2. **外部链接识别与计数**：
   * 检查内部是否包含 `<wp:inline>` 或 `<wp:anchor>`。
   * 顺着里面的图形数据（如 `<a:blip>`）查找其关联的关系 ID（`r:embed` 或 `r:link`）。
   * 如果 是 `r:link`（外部链接），则记录为一个外部图片/资源链接，并在计数器中 **+1**。
1. **过滤（Filtering）**：
   * 判断这个 DrawingML 对象是否需要被过滤掉（例如：如果是微小的装饰性图标、不可见的线条、或者用户配置了 `exclude_images=True`），如果符合条件则在解析树中直接丢弃或跳过。
4. **标记重复（Deduplication）**：
   * 提取该图片或图形在底层的唯一标识（例如它的 `rId`，或者计算图片的二进制 Hash / 针对矢量图计算其 XML 结构签名）。
   * 如果在全局的 `seen_resources` 集合中已经存在相同的哈希/ID，则将其标记为**重复资源**，在最终输出时只保留引用或进行去重计数，防止大模型被重复的页眉 Logo 或相同图标淹没。

#### 路径 B：VML 路径（遗留图形）
1. **遍历与识别**：在段落、单元格、甚至文本底层备用区，查找 `<w:pict>` 标签或直接搜索 `<v:shape>` / `<v:imagedata>`。
2. **外部链接识别与计数**：
   * 检查 VML 节点的 `<v:imagedata>` 标签。
   * 它可能通过 `r:id` 关联内部资源，也可能直接通过 `src` 属性包含一个**外部 URL 链接**（例如 `src="http://example.com/img.jpg"`）。
   * 如果 `src` 是一个网络链接，或者关系映射是一个外部 URL，则识别为一个 VML 外部链接，计数器 **+1**。
3. **过滤（Filtering）**：
   * 很多 VML 往往是 Word 自动生成的兼容性占位符或旧版画布边框。如果检测到它是无实际内容的空白 VML 形状，直接过滤。
4. **标记重复（Deduplication）**：
   * 提取 VML 节点的 `id` 属性或者其 `src` 路径字符串。
   * 同样与全局的 `seen_resources` 进行比对。如果这个外部链接或 VML 形状之前已经出现过（比如多页重复的背景水印 VML），则标记为重复并过滤。

---

### 三、 总结：双路径的协同

在对每个段落或表格执行解析时，标准的架构逻辑是：
1. **抽文本**：走常规的 `<w:t>` 提取文字。
2. **走 DrawingML 路径**：处理现代图片/图表/对象 $\rightarrow$ 识别外部链接/内部图 $\rightarrow$ 过滤 $\rightarrow$ 去重。
3. **走 VML 路径**：处理遗留图形/旧版文本框 $\rightarrow$ 识别 `src` 外部链接 $\rightarrow$ 过滤 $\rightarrow$ 去重。
4. **插锚点**：在它们原本所在的正文字符流位置埋下我们在前面讨论的**“零宽插入点”（如 `U+200B`）**，将这些处理好的图块（无论是 DrawingML 还是 VML 转化来的）与上下文精准绑定。


### 附录：网页粘贴图片的隐式外链与 Word 元数据机制

在处理通过网页复制并粘贴至 Word（`.docx`）文档中的图片时，很多用户会误以为其行为与本地插入的图片完全一致。然而，Word 底层的 XML 结构和关系映射揭示了一个独特的存储与记录机制：**即使页面上没有任何可见的超链接文本，文档的底层元数据和关系表中也可能静静地藏着通往外部服务器的实时网络链接。**

以某份实际解析的文档为例，我们可以通过剖析其内部的 XML 结构来还原这一行为：

1. **关系表中的外部纽带 (`_rels/document.xml.rels`)**
   在解压后的 `.docx` 包中，关系映射文件 `word/_rels/document.xml.rels` 里往往会包含类似下面的一条显式外部引用记录：
   ```xml
   <Relationship Id="rId6" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="https://docs.aws.amazon.com/images/step-functions/latest/dg/images/wfs_main_01.png" TargetMode="External"/>
   ```
   这里的關鍵属性是 `TargetMode="External"`，它明确告知解析引擎：该资源的目标地址并不在本地的 `word/media/` 压缩包内部，而是位于文件外部的互联网上。

2. **正文中的双轨制：本地副本与外部溯源**
   在正文的 XML 文件（`word/document.xml`）中，当定位到该图片所在的段落时，会发现 Word 采用了一种“双保险”的混合存储策略：
   * **本地副本支撑渲染**：正文通常会通过另一个关系 ID（例如 `rId5`）指向文档内部自带的缓存图片文件。这意味着即使断网，用户在 Word 界面上依然能正常看到这张图。
   * **域代码记录出处**：在底层的域结构（Field Code）中，会包含诸如 `INCLUDEPICTURE "https://docs.aws.amazon.com/…/wfs_main_01.png"` 的指令，同时在图形属性或形状定义行中带有 `r:href="rId6"`（指向前述关系表中的外部链接）。

3. **这一行为对文档数据处理的启示**
   这是 Microsoft Word 自身特有的粘贴行为：**当用户从网页（如 AWS 官方文档、博客或在线论坛）直接复制图片并粘贴进 Word 时，Word 会自动将图片本体（Binary）下载并封存进本地文档作为副本以供展示，但同时也会在底层元数据里悄悄记下它最初诞生时的网络绝对路径。**

对于从事大模型文档解析、RAG 知识库构建或隐私合规审计的技术人员来说，这一机制具有重要的警示意义：
* **合规与隐私风险**：如果直接将此类文档喂给大模型或自动化解析工具，这些隐藏的外部 `TargetMode="External"` 链接可能会被误读、外泄，甚至在某些支持联网检索的智能代理（AI Agent）中触发不必要的外部图片动态加载请求。
* **解析对齐挑战**：在对图片进行统计、去重或分类时，解析引擎不能仅仅依赖肉眼可见的图文，必须同步审查底层的 `document.xml.rels` 和域代码，才能准确区分“纯本地离线图片”与“附带外部溯源地址的网页粘贴图片”。



您可以用这两条命令自己验证：
```
unzip -p eval/examples/example-project-a/architecture-design.docx word/_rels/document.xml.rels

unzip -p eval/examples/example-project-a/architecture-design.docx word/document.xml | grep -o 'INCLUDEPICTURE[^<]*'
```
