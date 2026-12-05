
DB表 `Model` 覆盖在provider动态发现结果之上

```
class Model(Base):    id, user_id, base_model_id, name, params(JSONField), meta(JSONField), is_active, ...
```

`[File: backend/open_webui/models/models.py:123-133]`  
合并逻辑在utils/models.py的`get_all_models`里分两种情况:改写已有provider模型(按id匹配,覆盖名字,把整条DB记录塞进`model['info']`;`is_active=False`会让这个模型从列表里彻底消失)、新建"预设(preset)"模型(`base_model_id`指向某个真实模型,继承其能力但套一层自定义外壳,`params`字段被特意剔除"避免暴露敏感信息")。
### 先理解这两份"清单"是谁

- **`models`(动态清单)**:每次实时问各个AI服务商"你现在有哪些模型",汇总出来的结果——这是"后厨实际能做出来的菜",数据不存在Open WebUI自己的数据库里,是现查现得的。
- **`custom_models`(数据库里的`Model`表)**:管理员在后台自己手动配置、存进数据库的一批"自定义调整记录"——这是"老板对菜单做的批注",跟后厨没关系,完全是应用自己保存的数据。

**这段合并逻辑要解决的问题就是:把"老板的批注"应用到"后厨报上来的现成菜单"上,生成用户最终在下拉框里看到的那份菜单。**

### 情况一:`base_model_id`是空的——这是"改写一道已经存在的菜"

if custom_model.base_model_id is None:
    model = base_model_lookup.get(custom_model.id)   # 拿这条批注的id,去动态清单里找同名的那道菜
    if model:
        if custom_model.is_active:
            model['name'] = custom_model.name              # 改名字
            model['info'] = custom_model.model_dump()       # 把整条数据库记录塞进 info 字段
            ...
            if 'params' in model['info']:
                del model['info']['params']                 # 把params字段删掉
        else:
            models = [m for m in models if m is not model]  # 直接把这道菜从清单里彻底划掉

**具体怎么运作**:这条数据库记录的`id`,必须和动态清单里某个真实模型的`id`**完全一样**,才能对上号(比如后厨报上来一道叫`gpt-4o`的模型,数据库里也存了一条`id`是`gpt-4o`的自定义记录,两者才能匹配)。匹配上之后:

- **如果这条记录标记为"启用"(`is_active=True`)**:把这个模型的显示名字改掉,再把**整条数据库记录原样塞进这个模型的`info`字段里**——这个`info`字段之后会被前端读取,用来显示自定义的描述文字、头像、能力标签这些东西。
- **如果这条记录标记为"停用"(`is_active=False`)**:**不是给这道菜打上"暂停供应"的标签让顾客看到,而是直接把这道菜从整份清单里删掉**——用户完全看不到这个模型存在过,就像它从来没在后厨报过一样。这也印证了我们之前提到的"关掉一个模型,它会彻底消失、不会显示成灰色禁用状态"这个行为。
- **如果这条记录的id在动态清单里根本找不到对应的**(比如管理员当初针对某个Ollama模型做了自定义配置,后来这个模型被从Ollama上删掉了):**什么都不会发生,这条记录被静默忽略**,不会报错,也不会凭空造出一个不存在的模型。

### 情况二:`base_model_id`指向了别的模型——这是"发明一道新菜,但底子用的是现成的食材"

elif custom_model.is_active:
    if custom_model.id in existing_ids:
        continue                                        # 如果这个新id跟已有菜单冲突,直接放弃
    base_model = base_model_lookup.get(custom_model.base_model_id)   # 找到"底子"是哪道真实模型
    model = {
        'id': f'{custom_model.id}',                      # 全新的id
        'name': custom_model.name,
        'owned_by': base_model.get('owned_by', ...),      # 继承底子模型"归谁管"(比如是不是Ollama)
        'preset': True,                                   # 打上"这是自定义预设"的标记
        ...
    }
    info = custom_model.model_dump()
    if 'params' in info:
        del info['params']                                # 同样把params删掉
    model['info'] = info
    models.append(model)                                  # 追加进清单,不是替换

**具体怎么运作**:管理员完全**自己发明一个新的模型入口**(比如取名叫"客服专用助手"),但这个新入口背后**不是真的对接了一个新的AI服务**,而是`base_model_id`字段**指向了某个真实存在的模型**(比如指向`llama3`)。系统会:

1. 先找到`llama3`这个"底子"真实模型,**把它的`owned_by`(归属于Ollama还是OpenAI兼容连接)、`pipe`、`provider`这些"这个模型该怎么被调用"的关键信息,原样继承过来**——这一步很关键,意味着**用户选中"客服专用助手"发消息时,系统最终还是会像调用`llama3`一样去调用它,只是套了一层自定义的名字/描述外壳**。
2. 打上`'preset': True`标记,表明"这是一个套壳出来的预设,不是provider真实报上来的原生模型"。
3. **`params`字段被特意删掉不放进`info`里**——为什么要单独强调这个:代码里能看到`custom_model.params`里至少存着一个`system`字段(`custom_model.params.model_dump().get('system')`,用来生成这个模型的自定义系统提示词变量),推测很可能还存着其他调用参数(比如温度、top_p这类生成设置)。这些是**管理员配置给这个"预设模型"用的、相对底层的调用参数**,不适合原样暴露给最终使用这个预设的用户看到——所以在把这条记录变成"清单展示信息"的时候,特意把这部分内容摘掉,只保留名字、描述这些"面向用户"的展示信息。
4. 最后是**追加(`models.append`)**,不是覆盖——这条新的"预设"模型和它的"底子"模型`llama3`会**同时**出现在最终的下拉框里,是两个独立的选项。

### 打个完整的类比帮你记住这两种情况的区别

- **情况一**就像是:餐厅老板拿着便签条,直接**贴在某道现有菜品的菜单牌上**,改个名字、换张图片,或者干脆把这块菜单牌**摘下来藏起来**(停用=从清单消失)。
- **情况二**就像是:老板**发明了一个全新的菜名**印在菜单上,挂上去当"新品",但后厨接到这个新菜名的订单时,其实做的还是那道叫`llama3`的老菜,只是不告诉顾客底层配方细节(`params`)——顾客看到的只是"客服专用助手"这个包装过的名字和介绍。

### 一句话总结

**这套合并逻辑用同一个数据库表`Model`,实现了两种完全不同的效果:一种是"精确匹配id,直接改写/隐藏一个真实存在的模型"(改名、加描述,或者is_active=False时让它彻底从列表消失,不留痕迹);另一种是"发明一个全新的展示入口,但背后继承并复用某个真实模型的调用方式"(套壳预设),两者都会把数据库记录里除了`params`(内部调用参数,可能含系统提示词等配置细节)之外的信息,塞进最终返回给前端的`info`字段里供界面展示。**
[[Param]]

----

# 在现实中到底是为了解决什么痛点

为了帮你更进一步“消化”这个逻辑，我们可以从**“产品经理/系统管理员的真实业务需求”**角度，来看看这两种情况（Use Case）在现实中到底是为了解决什么痛点。

### 情况一：改写/隐藏已有模型（直接在原菜单上贴条/划掉）

**真实业务痛点：API 提供的模型列表太乱、太丑、太多。**

*   **场景 1：给用户“减负”（对应 `is_active=False`）**
    *   **发生什么：** 当你接通 OpenAI 的 API 或者本地的 Ollama 时，它们会一股脑把所有模型都报上来。比如 OpenAI 会返回 `babbage-002`、`dall-e-2`、`tts-1`，Ollama 会返回一堆 Embedding 模型（纯向量转换，不能对话）。
    *   **怎么用：** 管理员不想让小白用户看到这几十个乱七八糟的选项（选错了还会报错）。于是管理员在后台创建配置，把那些不需要的模型设为 `is_active=False`。
    *   **效果：** 它们从前端下拉列表里**彻底消失**了。老板把那些不赚钱或者没法单点的配菜，直接从菜单上划掉了。
*   **场景 2：重命名与美化（对应修改 `name` 和 `info`）**
    *   **发生什么：** 比如 API 返回的名字是冰冷的 `gpt-4o-2024-05-13`。
    *   **怎么用：** 管理员建一条同 ID 记录，把名字改成 `GPT-4o (最强旗舰)`，并且在 `info` 里上传一个漂亮的 OpenAI Logo。
    *   **效果：** 用户在下拉框看到的是带图标、带中文描述的友好选项，而不是干巴巴的代码代号。

---

### 情况二：预设模型 Preset（发明新菜名，复用老配方）

**真实业务痛点：同一个大模型，需要扮演不同的“专家角色”，还要防止用户改乱。**

*   **场景 1：打造“开箱即用”的数字员工**
    *   **发生什么：** 公司买了一个强大的大模型（比如 `claude-3-opus`），想要员工用它来做“公文润色”和“代码审查”。
    *   **怎么用：** 管理员不需要去部署两个新模型。他利用情况二，创建两个预设（Preset）：
        *   **入口 A：** 名字叫 `公文润色大师`，底层 `base_model_id` 选 `claude-3-opus`。
        *   **入口 B：** 名字叫 `无情代码Reviewer`，底层也选 `claude-3-opus`。
    *   **效果：** 员工打开下拉框，看到的是两个功能明确的助手。员工点进去直接聊就行了，完全不需要知道它们背后都是 Claude。
*   **场景 2：为什么必须删掉 `params`？（保护配方与权限控制）**
    *   **发生什么：** 接上例，为了让 `公文润色大师` 表现得专业，管理员在它的 `params` 里写了很长、很牛的**系统提示词（System Prompt）**，甚至锁死了**生成温度（Temperature = 0.1，让模型不瞎编）**。
    *   **怎么用（代码逻辑的精妙之处）：** 这段代码在组装给前端看的菜单时，**刻意执行了 `del info['params']`**。
    *   **效果：** 
        1. **防窃取（IP保护）：** 提示词（Prompt）现在是一种资产。如果不删掉，懂技术的用户按一下 `F12` 查看网络请求，就能把管理员辛辛苦苦写的“公文润色提示词”全扒走。
        2. **强制规范：** 用户在使用这个预设时，只能按照管理员定死的温度和人设来用，界面上不会给用户展示这些底层参数，用户也改不了。**（老板把秘方锁在后厨，端给你的只是一盘菜，你不必也不能知道里面放了多少盐）。**

---

### 总结你的理解

你的理解 100% 正确。Open WebUI 的这个设计非常聪明（也是目前很多类似开源套壳 UI 常见的做法）：

它用**同一张数据库表**和**同一套合并逻辑**，完美分离了：
1. **基础设施层（后厨）：** Provider 有啥模型就报啥。
2. **业务展示层（大堂经理）：** 通过情况一（修剪/美化原生模型）和情况二（套壳/注入提示词变身新角色），最终拼凑出一张**对小白用户极其友好、且被管理员完全掌控的“菜单”**。


----
# `custom_models`到底为什么要存在

## 三个不可替代的原因

**① provider根本不知道、也没法帮你存的"展示层信息"**——Ollama的`/api/tags`、OpenAI的`/v1/models`这些接口,返回的东西非常简陋,基本就是"这个模型的id叫什么、什么时候创建的",**没有中文友好名字、没有描述文字、没有头像、没有"支持不支持记忆/支持不支持视觉"这种能力标签、更没有"选中这个模型时自动带上什么系统提示词"这种行为配置**。这些东西必须要有个地方**长期保存**,而动态清单本身是"用完即扔"的,没法承载这些需要跨越多次刷新、多次重启依然保留下来的自定义信息——这就是`Model`表存在的第一个理由:**给provider清单里那些"干巴巴的原始条目",挂上一层持久化的、人类友好的包装**。

**② 我刚验证到的一个更关键的作用:它是"普通用户能不能看到这个模型"的开关闸门,不只是锦上添花的装饰**

model_info = model_infos.get(model['id'])
if model_info:
    if (... or model['id'] in accessible_model_ids):
        filtered_models.append(model)
elif user.role == 'admin':
    # No DB entry means no access control configured yet;
    # only admins can see unconfigured models.
    filtered_models.append(model)

`[Ref: backend/open_webui/utils/models.py:498-548]`

这段代码翻译过来是:**一个模型如果在`Model`表里完全没有对应记录(`model_info`是空的),那么只有管理员能看到它,普通用户看不到**。也就是说,`custom_models`表**不只是"给模型加个好看的名字"这么简单**——它实际上扮演着**"这个模型算不算正式对外开放"的准入闸门**。哪怕Ollama那边确确实实报上来了一个模型,只要没有管理员在`Model`表里给它建过记录,普通用户在下拉框里**根本看不到这个选项存在**。

**③ 承载"发明一个全新入口,但复用某个真实模型"这种纯Open WebUI层面才有的概念**——就是我们上一轮讲的"预设(preset)"那种情况,比如"客服专用助手"这个选项,provider那边压根不知道这个东西存在,它是纯粹活在Open WebUI这一层、需要一个独立身份长期保存下来的虚拟条目。

### 用一个类比理解这个设计的必要性

如果没有`custom_models`这张表,系统就只能"provider报什么就原样甩给用户看什么"——用户会看到一堆干巴巴的技术id(比如`llama3.1:70b-instruct-q4_K_M`这种),没有介绍、没有分类、没法关掉不想让普通员工用的模型、也没法给某个模型配一句"你是我们公司的客服助手"这种专属系统提示词。**`custom_models`存在的意义,就是在"provider动态报上来的原始技术清单"和"用户最终在界面上看到的、经过管理员筛选和包装的菜单"之间,插入一层持久化的、由应用自己掌控的编辑层**。

### 一句话总结

**`custom_models`不是为了备份/持久化provider动态清单本身(那份清单永远是现查现得、用完即弃的),而是为了持久化"provider永远不会知道、但系统必须长期记住"的那部分东西:自定义名字/描述/图标/能力标签、自定义系统提示词、"预设"虚拟入口这类纯Open WebUI层面的构造。更重要的是,我这次验证到它还兼任着一道访问权限闸门——一个模型如果在这张表里没有任何记录,普通用户根本看不到它,只有管理员能看到,这意味着这张表某种程度上决定了"provider报上来的模型,到底要不要真的开放给普通用户使用"。**




---
# 编辑层包含什么信息
讓我直接读一下`ModelParams`和`ModelMeta`这两个Pydantic类的完整字段定义,给你一个精确的清单,而不是猜测。

包含,而且我直接在前端表单里找到了确凿证据。这一层信息实际上分成两个独立的JSON字段(`params`和`meta`),各自装着不同性质的东西,分开讲清楚。

## 先确认:系统提示词(system prompt)确实存在这一层里

```javascript
// ModelEditor.svelte
let system = '';
...
info.params.system = system.trim() === '' ? null : system;   // 存进 params.system
...
system = model?.params?.system ?? '';   // 编辑时,从 params.system 读回来
```

`[Ref: src/lib/components/workspace/Models/ModelEditor.svelte:78, 359, 430]`

对应的输入框提示文字写得很直白:

```
'Write your model system prompt content here\ne.g.) You are Mario from Super Mario Bros, acting as an assistant.'
```

`[Ref: src/lib/components/workspace/Models/ModelEditor.svelte:792]`

**确认无疑:管理员在创建/编辑一个模型时填的"系统提示词"(比如"你是Mario,扮演一个助手"这种设定),就存在`params`这个字段里的`system`这个key下面。**

## `params`字段——后端其实没有写死具体有哪些key,是个"开放口袋"

```python
class ModelParams(BaseModel):
    """Parameters for model inference (temperature, top_p, etc.)."""
    model_config = ConfigDict(extra='allow')   # 允许任意额外字段,类定义里没有声明任何具体字段
```

`[Ref: backend/open_webui/models/models.py:72-75]`

**这个类本身是空的**——Python后端层面没有规定`params`里必须有哪些具体字段,靠`extra='allow'`允许塞任何东西进去。**真正决定"里面到底装了什么"的,是前端表单实际往里写了什么**。我去翻了模型编辑表单(`AdvancedParams.svelte`),确认`params`这个口袋里实际装的是:

- **`system`**——系统提示词(刚确认过)
- **一整套经典的LLM生成参数**:`temperature`(创造性)、`top_p`/`top_k`/`min_p`(采样范围控制)、`max_tokens`(最多回复多长)、`seed`(随机种子)、`stop`(遇到什么字符就停止生成)、`frequency_penalty`/`presence_penalty`(减少重复用词)、`mirostat`/`mirostat_eta`/`mirostat_tau`(一种更高级的采样控制算法)、`repeat_penalty`/`repeat_last_n`/`tfs_z`(本地模型常见的重复惩罚参数)、`logit_bias`(对特定词汇提高/降低出现概率)
- **一些Open WebUI自己的行为开关**:`function_calling`(用原生工具调用还是传统模式)、`reasoning_effort`/`reasoning_tags`/`think`(推理过程展示相关)、`stream_response`/`stream_delta_chunk_size`(流式输出的细节控制)、`compact_token_threshold`(上下文压缩阈值)、`use_mmap`/`use_mlock`(本地模型内存加载方式)

`[Ref: src/lib/components/chat/Settings/Advanced/AdvancedParams.svelte]`

## `meta`字段——跟`params`是分开的另一个口袋,专门装"展示层"和"能力声明"

```python
class ModelMeta(BaseModel):
    profile_image_url: str | None = None
    description: str | None = None
    capabilities: dict | None = None
    knowledge: list[Any] | None = None
    model_config = ConfigDict(extra='allow')
```

`[Ref: backend/open_webui/models/models.py:78-86]`

这个类相对`params`要规整一些,明确声明了几个字段:

- **`profile_image_url`**——这个模型的头像图标
- **`description`**——用户能看到的一句话介绍
- **`capabilities`**——一个字典,声明这个模型支不支持某些能力(我们之前反复提到过的`model.info.meta.capabilities.memory`这种"这个模型是否允许使用记忆功能"的开关,就是存在这里)
- **`knowledge`**——绑定给这个模型的知识库/文件列表(选中这个模型时自动挂载哪些RAG知识来源)
- 因为也开了`extra='allow'`,标签(`tags`)、访问权限授权(`access_grants`,虽然在`ModelModel`里被单独声明成正式字段,但存储上也走这个JSON列)这类附加信息也塞在这里

## 两者的分工区别

| |`params`|`meta`|
|---|---|---|
|管的是什么|**这个模型该怎么"表现"**——生成行为、系统提示词、采样策略|**这个模型该怎么"被展示和归类"**——名字、图标、描述、能力标签、挂载的知识库|
|后端有没有写死结构|没有,完全开放,靠前端表单约定|有部分正式字段,但同样允许额外扩展|
|典型例子|`system: "你是Mario"`、`temperature: 0.8`|`description: "客服专用助手"`、`capabilities: {memory: false}`|

## 一句话总结

**这一层持久化编辑层确实包含系统提示词(存在`params.system`里),而且远不止提示词这一项——`params`这个字段还装着一整套采样/生成参数(温度、top_p、最大长度等)和几个Open WebUI自己的行为开关;跟它并列的另一个字段`meta`,专门装名字/头像/描述这类展示信息、能力声明(比如是否允许用记忆功能)、以及绑定的知识库列表。两者都是JSON格式的"开放口袋",后端Python代码里对具体该有哪些key基本没做硬性约束,实际内容由前端的模型编辑表单决定往里面写什么。**