明白，不用比喻，直接按代码的实际逻辑用平实的语言重新讲一遍：

这段脚本是一个完整的可运行示例，演示的是：**如何自定义一套数据结构（这里是“编程语言”和“应用领域”），让 Cognee 按照你规定的结构从文本里提取信息、存进图数据库，最后进行搜索和可视化。**

---

### 一、 为什么前面有三个转换函数？

在 Cognee 中，要想把一个类的数据存进图数据库，**这个类必须继承 `DataPoint`**（因为 `DataPoint` 里带有 `id`、`version`、`created_at`、`source_pipeline` 等数据库需要的系统字段）。

但实际使用中会遇到两个问题：
1. **用户自己写模型，或者通过网络接口传配置时，往往是普通的 `BaseModel` 或一段 JSON Schema（用来描述数据结构的一段字典），并没有继承 `DataPoint`。**
2. **反过来，如果一个类已经继承了 `DataPoint`，直接把它导出成 JSON Schema 时，会把 `id`、`version`、`created_at` 等一堆系统内部字段也导出来。** 这些内部字段不需要让大模型去提取，也不需要展示给用户。

上面那三个函数就是用来解决“普通模型 / JSON Schema”与“`DataPoint` 模型”之间互相转换的：

#### 1. `datapoint_model_to_basemodel(model, strip_metadata=False)`
* **作用**：把一个继承自 `DataPoint` 的类，转成一个不继承 `DataPoint` 的普通 `BaseModel` 类。
* **为什么要这样做**：  
    当你把一个原本要在 Cognee 里存库的模型（它里面带有一堆诸如 id、version、created_at 等数据库底座字段）拿来导出成通用的 JSON 图纸时，如果不把这些系统字段剥掉，图纸里就会包含一堆数据库内部的东西，导致大模型或者其他不相关的模块在读取结构时被干扰。
* **具体做法**：
  * 如果传入的 `model` 本身就没继承 `DataPoint`，直接原样返回。
  * 如果继承了 `DataPoint`，它会遍历这个类的所有字段，**剔除掉 `DataPoint` 自带的系统字段**（如 `id`、`version`、`created_at` 等），只保留你自己定义的业务字段（如果 `strip_metadata=True`，连 `metadata` 也一起剔除）。
  * 如果某个字段里还嵌套了其他的 `DataPoint` 子类（比如在 `list[...]`、`dict[...]`、`tuple`、`Union` 里），`_replace_datapoint_types` 会递归把里面的子类也一起转换掉；同时用 `cache` 字典记录已经转换过的类，防止两个类互相引用时出现死循环。

#### 2. `graph_model_to_graph_schema(graph_model)`
* **作用**：把一个 Python 模型类，转换成标准的 **JSON Schema 字典**（即用字典描述这个类有哪些字段、分别是什么类型）。
* **为什么要这样做**：  
    在程序运行过程中，活生生的 Python 类代码没法直接当成纯文本传输出去，或者交由代码生成工具处理。必须先把 Python 类翻译成纯文本的 JSON 格式（写明有哪些字段、类型是什么），才能做后续的动态代码生成。它内部会先调用上面的 datapoint_model_to_basemodel 确保导出的图纸是干净的。
	
	为什么要把中间的 JSON Schema 叫 graph_schema？因为这份 JSON Schema 的终极使命，不是去校验普通的网页表单，而是**为了传给大模型、或者交由代码生成器去重新生成一个可以直接构建图数据库（Graph Database）的图模型**。

* **具体做法**：
  * 先调用上面的 `datapoint_model_to_basemodel`，确保 `DataPoint` 的系统字段不会被导出。
  * 再调用 Pydantic 的 `model_json_schema()` 生成 JSON Schema 字典。
  * 里面自定义了 `GenerateJsonSchemaWithoutDefaultTitles`，作用是去掉 Pydantic 默认给每个字段自动加上的冗余 `title` 字段，让生成的 Schema 更简洁。

#### 3. `graph_schema_to_graph_model(pydantic_json_schema)`
* **作用**：把一个 JSON Schema 字典，**动态还原成继承自 `DataPoint` 的 Python 类**（这样 Cognee 的图引擎就能直接使用了）。
* **为什么要这样做**：  
    当用户（或者外部接口）传过来一段纯文本的 JSON 数据结构图纸时，Cognee 的图数据库引擎不认识它，因为**它没有继承 DataPoint 作为基类**。这个函数通过代码生成工具，强制让新生成的类去继承 DataPoint，从而让这张图纸变成一个合法的、可以直接被 Cognee 存进图数据库的 Python 模型类。
* **具体做法**：
  1. 调用第三方库 `datamodel_code_generator` 的 `generate()` 函数，根据 JSON Schema 生成一段 Python 源代码字符串，并在配置中指定生成的类**统一继承 `cognee.infrastructure.engine.DataPoint`**。
  2. 用正则把生成代码里多余的占位类 `DataPointModel` 删掉，把引用全部替换成真正的 `DataPoint`。
  3. 在内存里创建一个临时模块 `cognee.shared._generated_graph_models`，通过 `exec()` 执行这段生成的 Python 代码，让这些类真正生效。
  4. 调用 `model_rebuild()` 刷新类之间的嵌套引用关系，最后把主类（比如 `ProgrammingLanguage`）返回出去。

---

### 二、 `main()` 里的实际执行步骤

下面 `main()` 函数按顺序执行了 6 步：

1. **清空历史数据**：
   调用 `cognee.prune.prune_data()` 和 `cognee.prune.prune_system(metadata=True)`，把之前运行留下的文件和数据库记录清空。

2. **存入原始文本**：
   调用 `await cognee.add(text)`，放入一段介绍 Python 的英文文本（创建者是 Guido van Rossum，1991 年发布，广泛用于数据分析、Web 开发和机器学习）。

3. **定义自定义数据模型**：
   定义了 4 个普通的 `BaseModel` 类（注意这里没有直接继承 `DataPoint`）：
   * `FieldType`：领域类型（默认 `name="Field"`）
   * `Field`：具体领域，包含名字 `name` 和所属类型 `is_type`
   * `ProgrammingLanguageType`：语言类型（默认 `name="Programming Language"`）
   * `ProgrammingLanguage`：编程语言，包含 `name`、应用领域列表 `used_in: list[Field]`、所属类型 `is_type`
   * 每个类里都写了 `metadata: dict = {"index_fields": ["name"]}`，用来告诉 Cognee 之后建索引时使用 `name` 字段。

4. **转成 Schema 再转回 `DataPoint` 类**：
   ```python
   graph_model_schema = graph_model_to_graph_schema(ProgrammingLanguage)
   graph_model = graph_schema_to_graph_model(graph_model_schema)
   ```
   先将 `ProgrammingLanguage` 转成 JSON Schema 字典，再通过 `graph_schema_to_graph_model` 重新生成一套**继承自 `DataPoint`** 的新类。经过这一步后，`graph_model` 就已经具备了存入 Cognee 图数据库所需的全部系统属性。

5. **提取并构建图谱**：
   调用 `await cognee.cognify(graph_model=graph_model)`。
   大模型会严格按照 `ProgrammingLanguage` 的字段结构从刚才的文本中提取信息（例如提取出 `Python` 以及三个 `Field`：`data analysis`、`web development`、`machine learning`），然后由 Cognee 存入图数据库。

6. **查询与可视化**：
   * 调用 `cognee.search(query_type=SearchType.GRAPH_COMPLETION, query_text="Tell me about Python and Rust")`，基于刚建好的图谱回答问题并打印结果。
   * 调用 `visualize_graph()`，将图数据库里的节点和关系导出成一个交互式网页文件，保存在 `~/graph_visualization.html`。