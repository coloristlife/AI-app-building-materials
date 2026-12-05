
### `function`表(存Filter/Action/Pipe)

class Function(Base):
    __tablename__ = 'function'
    id = Column(String, primary_key=True, unique=True)
    user_id = Column(String, index=True)
    name = Column(Text, nullable=False)
    type = Column(Text, nullable=False)
    content = Column(Text, nullable=True)
    meta = Column(JSONField, nullable=True)
    valves = Column(JSONField, nullable=True)
    is_active = Column(Boolean, default=False)
    is_global = Column(Boolean)
    updated_at = Column(BigInteger)
    created_at = Column(BigInteger)

    __table_args__ = (Index('is_global_idx', 'is_global'),)

`[Ref: backend/open_webui/models/functions.py:19-34]`

| 字段                        | 大白话解释                                                                                        |
| ------------------------- | -------------------------------------------------------------------------------------------- |
| `id`                      | 这条记录的唯一编号(主键)                                                                                |
| `user_id`                 | 谁创建了这个插件——注意这只是"作者"信息,不是"谁能用它"的权限控制                                                          |
| `name`                    | 显示给人看的名字(比如"敏感词过滤器")                                                                         |
| **`type`**                | 我们前面讲过的——虽然是提前存下来的一个字符串(`pipe`/`filter`/`action`/`event`),但这个值本身是**加载代码时反射检测出来的结果**,不是用户手动选的 |
| **`content`**             | 整段Python源代码原文,`exec()`执行的就是这里存的文本                                                            |
| `meta`                    | 一个JSON字典,存描述文字、清单信息(`manifest`)这类展示用的元数据                                                     |
| **`valves`**              | 这个插件自己的可配置项(比如它需要一个API Key、一个开关),存成JSON                                                      |
| `is_active`               | 这个插件当前是不是"启用"状态——默认是`False`(**新建的插件默认是关闭的,得手动打开才生效**)                                        |
| `is_global`               | 我们上一轮讲过的——`True`就意味着自动挂载到每一轮对话,不需要单独关联到具体模型                                                  |
| `updated_at`/`created_at` | 修改/创建时间戳                                                                                     |

**有一个索引值得一提**:`Index('is_global_idx', 'is_global')`——专门给`is_global`这一列建了索引,说明系统需要频繁地做"查一下有哪些全局Filter"这种查询,提前做了性能优化。

### `tool`表(存用户自己写的Tool)

class Tool(Base):
    __tablename__ = 'tool'
    id = Column(String, primary_key=True, unique=True)
    user_id = Column(String, index=True)
    name = Column(Text)
    content = Column(Text)
    specs = Column(JSONField)
    meta = Column(JSONField)
    valves = Column(JSONField)
    updated_at = Column(BigInteger, nullable=False)
    created_at = Column(BigInteger, index=True)

`[Ref: backend/open_webui/models/tools.py:21-33]`

|字段|大白话解释|
|---|---|
|`id`|唯一编号|
|`user_id`|创建者|
|`name`|显示名字|
|`content`|Python源代码原文,跟`function`表的`content`是同一个概念|
|**`specs`**|**这是`function`表没有、`tool`表独有的字段**——存的是这个工具的"函数调用规格说明书"(JSON格式,声明这个工具叫什么、需要什么参数),专门给AI模型看,让AI知道怎么正确调用它|
|`meta`|同样是描述性元数据|
|`valves`|跟`function`表一样,存这个工具自己的可配置项|
|`updated_at`/`created_at`|时间戳|

**跟`function`表比,少了`type`(因为Tool天生就是一种类型,不需要分辨)、少了`is_active`/`is_global`(这两个概念是给自动挂载流程用的,Tool是靠AI主动调用,不需要这套开关)。**

#### 一个额外发现:`ToolModel`比数据库表本身多了一个`access_grants`字段

class ToolModel(BaseModel):
    ...
    access_grants: list[AccessGrantModel] = Field(default_factory=list)

`[Ref: backend/open_webui/models/tools.py:42-55]`

跟我们之前讲Knowledge/Model权限时看到的**是同一套机制**——Tool的访问权限也不是存在`tool`表自己身上的一列,而是通过独立的`AccessGrant`表(`resource_type='tool'`)关联查出来的,`ToolModel`这个返回给API用的Pydantic模型,把这部分权限信息**拼接**进了最终结果里,不是数据库表原生就有这一列。

### 顺手确认了一个之前没讲过、跟安全直接相关的细节:`valves`字段是**有加密能力的**,但默认关闭

我看到两张表的定义文件里,都import了这两个函数:

from open_webui.utils.valves import decrypt_valves, encrypt_valves

翻到具体实现:

def encrypt_valves(valves: dict) -> dict | str:
    if not ENABLE_VALVE_ENCRYPTION:
        return valves                                    # 开关没开,原样存回去,不加密
    return _fernet().encrypt(JSONCodec.dumps(valves).encode()).decode()  # 开了,就用对称加密算法加密

def decrypt_valves(valves) -> dict:
    ...
    decrypted = JSONCodec.loads(_fernet().decrypt(valves.encode()).decode())

`[Ref: backend/open_webui/utils/valves.py]`

`_fernet()`用的是`cryptography`这个成熟第三方库的`Fernet`对称加密算法,密钥来自服务器自己的`WEBUI_SECRET_KEY`。**这意味着`valves`这个字段(可能存着某个插件需要的API Key之类的敏感配置),是有能力被真正字段级加密存进数据库的**——这跟我们前几轮批判过的"`openai.api_keys`完全没有任何加密能力"是不一样的情况,`valves`至少**有一套现成的、正经的加密机制**。

**但我查了一下这个开关的默认值**:

ENABLE_VALVE_ENCRYPTION = os.getenv('ENABLE_VALVE_ENCRYPTION', 'False').lower() == 'true'

`[Ref: backend/open_webui/env.py:752]`

**默认是关闭的**——跟"整库SQLCipher加密"那个例子是同样的模式:能力具备,但不是开箱即用,**部署时如果没人特意去把这个环境变量设成`true`,插件的`valves`配置一样是明文存在数据库里的**。

### 一句话总结

**`function`表存Filter/Action/Pipe,核心字段是`content`(代码)+`type`(运行时反射出来的类型)+`is_active`/`is_global`(启用与自动挂载开关);`tool`表存用户自己写的工具,结构类似但多了一个`specs`字段(专门给AI看的函数调用说明书),少了跟"自动挂载"相关的字段(因为Tool靠AI主动调用,不需要这套机制)。两张表都有一个`valves`字段用来存插件自己的配置,而且这个字段确实具备用`Fernet`对称加密算法做字段级加密的能力——只是这个能力默认是关闭的,想要真正加密存储,需要部署时手动把`ENABLE_VALVE_ENCRYPTION`这个环境变量设成`true`。**


-----
# content 字段
就是`content`这个字段,两张表里都是——**存的是完整的Python源代码文本(字符串)**,包括函数/类的定义、方法体里的每一行逻辑代码,不是别的什么摘要或引用。

# function表(Filter/Action/Pipe)
content = Column(Text, nullable=True)   # ← 这里,存Pipe/Filter/Action类的完整源代码

# tool表
content = Column(Text)                   # ← 这里,存Tools类的完整源代码

也就是说,管理员在网页上"新建函数/新建工具"那个大文本框里,从`class Pipe:`(或`Filter`/`Action`/`Tools`)开始,一直到最后一行代码,**整段文字原封不动地存进这一列**。系统真正执行的时候,就是把`content`这一列的内容取出来,交给我们前面讲过的`exec(content, module.__dict__)`这一行,当作真正的Python程序跑起来。

### 顺便区分一下,避免跟`specs`/`meta`搞混

|字段|是什么|举例|
|---|---|---|
|**`content`**|**真正会被执行的代码本身**|`class Tools:\n def search_weather(self, city: str):\n return get_weather(city)` 这一整段文字|
|`specs`(只有tool表有)|**描述这段代码"长什么样"的说明书**,是从`content`里的函数签名和docstring**自动分析生成**的JSON,给AI模型看|`{"name": "search_weather", "parameters": {"city": {"type": "string"}}}`|
|`meta`|更表层的展示信息|`{"description": "查询天气的工具"}`|

**`specs`不是代码,只是"关于代码的描述"**——它是系统读完`content`之后,用`inspect`模块分析函数签名、解析docstring自动生成出来的,**目的是让AI在不需要"读懂Python代码"的情况下,也能知道这个工具叫什么名字、需要传什么参数**。真正被执行、真正决定"调用这个工具之后到底会发生什么"的,只有`content`这一列。

### 一句话总结

**`content`字段就是具体的函数体/类体源代码本身,是唯一会被`exec()`执行的字段;`specs`和`meta`都只是围绕这段代码衍生出来的描述性/展示性信息,本身不包含任何可执行逻辑**