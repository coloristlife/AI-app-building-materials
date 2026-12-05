

MCP/OpenAPI这部分调研完成,信息量很大(尤其是"审批流程"和"没有找到统一的tool注册函数,MCP是单独合并进来的"这两个发现)。还差插件动态加载与沙箱安全那部分调研,这是最关键的安全审查内容,等它回来我一次性给你完整报告。

两个后台调研全部完成,而且这次的核心发现相当严重——**这套插件系统的动态代码执行完全没有任何沙箱隔离**,这是一个需要重点、明确标注的安全发现。下面是完整报告,按你的6节结构组织。

---



## 1. 扩展生态全景图

### 概念界定

| 类型         | 数据库表                         | 怎么被识别出类型                   | 在请求生命周期里的作用阶段                                                  |
| ---------- | ---------------------------- | -------------------------- | -------------------------------------------------------------- |
| **Filter** | `function`表,`type='filter'`  | 提交的Python代码里定义了一个`Filter`类 | **Pre-request(`inlet`)/ Post-response(`outlet`)**——自动挂在每一轮对话前后 |
| **Action** | `function`表,`type='action'`  | 代码里定义了`Action`类            | **UI Trigger(用户主动点击)**——不参与自动流程,只在用户点某条消息旁边的按钮时才触发             |
| **Pipe**   | `function`表,`type='pipe'`    | 代码里定义了`Pipe`类              | **LLM Execution(伪装成模型本身)**——被选中时,直接替代对真实AI服务商的调用               |
| **Tool**   | 独立的`tool`表(不属于`function`表体系) | 代码里定义了`Tools`类             | **LLM Execution中途**——由AI模型自己决定要不要在对话过程中调用它                     |
|            |                              |                            |                                                                |

`[File: backend/open_webui/models/functions.py:19-34]`、`[File: backend/open_webui/models/tools.py:21-33]`

**一个值得注意的细节**:`Function`表虽然有`type`这一列,但**实际的类型不是靠这一列硬编码决定的,而是每次加载代码时,动态检查执行完的模块里定义了`Pipe`/`Filter`/`Action`/`Event`这几个类名里的哪一个**——这是"运行时反射"而不是"提前声明"的设计。

### 各自的生命周期挂载点

- **Filter的`inlet`**:在`process_chat_payload()`里,**真正调用AI模型之前**执行,能修改这次要发给模型的内容。`[File: backend/open_webui/utils/middleware.py:2624-2645]`
- **Filter的`outlet`**:AI已经回复完、`assistant_message`已经生成好之后才执行,能对最终展示的内容做二次加工。`[File: backend/open_webui/utils/middleware.py:3984-3988, 4165-4171]`
- **Pipe**:通过`get_function_models()`**伪造成一个可以在模型下拉框里被选中的"模型"**,一旦被选中,系统压根不会去调用任何真实的Groq/OpenAI/Ollama,而是**直接执行这段Pipe代码**,把它的返回值想办法"翻译"成一段看起来像AI回复的内容。`[File: backend/open_webui/functions.py:153-358]`
- **Action**:完全独立于以上自动流程,只能通过`POST /api/chat/actions/{action_id}`这个专门的接口、由用户点击某条具体消息旁边的按钮触发。`[File: backend/open_webui/main.py:2083-2098]`
- **Tool**:AI在对话过程中,自己判断"这时候该调用哪个工具",由模型的function-calling能力驱动。
[[四大核心扩展能力（代码插件）解剖]]
## 2. 动态加载与执行机制

### 用户上传的Python代码,是怎么变成能跑的程序的——这是这次审查里最关键的一段

```python
# backend/open_webui/utils/plugin.py:206-256(Tool)/259-315(Function)
module_name = f'tool_{tool_id}'
module = types.ModuleType(module_name)     # ① 现造一个空的Python模块
sys.modules[module_name] = module          # ② 把它注册进系统的模块表
...
exec(content, module.__dict__)             # ③ 把数据库里存的这段代码文本,当作真正的Python程序跑起来
...
if hasattr(module, 'Tools'):               # ④ 检查跑完之后,这个模块里有没有一个叫Tools的类
    return module.Tools(), frontmatter
```

**`content`就是管理员/用户当初在网页上粘贴/上传的那段Python源代码,直接原样存在数据库的`content`字段里,取出来之后就是一句`exec(content, ...)`把它当成真代码执行**。执行前唯一做的"预处理"是`replace_imports()`,但这**只是把老版本插件里的`from utils import xxx`这种旧路径写法,替换成`from open_webui.utils import xxx`这种新路径——这是个兼容性补丁,不是安全过滤**。`[File: backend/open_webui/utils/plugin.py:187-201, 241, 291]`

**更值得警惕的一点**:如果插件代码的文档注释里声明了`requirements`(需要额外安装的Python包),系统会真的执行:

```python
subprocess.check_call([sys.executable, '-m', 'pip', 'install'] + ...)
```

`[File: backend/open_webui/utils/plugin.py:422-447]`

**这会把插件自己声明的任意PyPI包,安装进正在运行的生产服务器自己的Python环境里**(受`ENABLE_PIP_INSTALL_FRONTMATTER_REQUIREMENTS`这个开关控制)。

### MCP/OpenAPI怎么被"翻译"成AI模型能调用的工具

- **OpenAPI工具服务器**:`convert_openapi_to_tool_payload()`去读目标服务的`openapi.json`,把每一个带`operationId`的接口,转换成`{name, description, parameters}`这种标准的"函数调用"格式——参数部分还会递归解析`$ref`引用,把嵌套的JSON Schema结构完全展开。`[File: backend/open_webui/utils/tools.py:1071-1167]`
- **MCP协议**:有一个专门的客户端(`utils/mcp/client.py`),用的是官方MCP Python SDK,走**Streamable HTTP**这一种传输方式(没有实现stdio或者纯SSE这两种MCP支持的其他连接方式)。因为MCP工具协议本身用的就是标准JSON Schema描述参数,**不需要像OpenAPI那样做复杂的格式转换,直接原样拿来当`parameters`用**。`[File: backend/open_webui/utils/mcp/client.py:88-107]`
- **最终汇总**:不管来源是本地Python代码、OpenAPI服务器、还是MCP服务器,最后都被包装成同一种形状——一个`{'callable': 异步函数, 'spec': 标准函数调用格式, 'type': 来源标签}`的字典,塞进同一个`tools_dict`交给模型。**但要澄清一点**:代码里**没有一个真正统一处理三种来源的函数**——`get_tools()`这个函数明确跳过MCP类型(`else: continue`),MCP是在`middleware.py`里**单独用另一段代码**处理、再手动合并进最终字典的——"统一"体现在**最终数据结构一致**,而不是"一套代码逻辑处理所有来源"。

## 3. 架构优点与最佳实践

**① Pipe的返回值处理极其灵活,不强制要求返回标准格式**——一个Pipe函数可以返回字符串、字典、Pydantic模型、生成器、异步生成器、甚至直接返回一个`StreamingResponse`,框架自己负责把这些五花八门的返回类型,统一"翻译"成AI回复该有的样子。`[File: backend/open_webui/functions.py:153-358]` 这对插件开发者非常友好,几乎不需要学习任何框架细节就能快速写出一个可用的Pipe。

**② 工具执行的分发逻辑真正做到了"来源无关"**——不管一个工具背后是本地Python函数、OpenAPI远程调用、还是MCP协议,执行时都统一是`await function(**params)`这一行代码,分发器完全不需要关心"这个工具到底是从哪来的",复杂性被完全封装在each工具自己的闭包里,这是一个很干净的"接口一致性"设计。

**③ 人工审批流程是真实存在、能用的机制,不是摆设**——`tool_approval_mode`支持"全自动"和"每次都要人工点确认"两种模式,审批状态会被持久化存进对话记录里(`status: 'pending'/'queued'`),支持"先暂停等用户点头,再继续执行"这种真正的人机协作流程,这是很多同类项目里容易被忽略的一环。`[File: backend/open_webui/utils/middleware.py:3238-3435]`

**④ 工具执行失败的错误处理很到位,不会把整个对话搞崩**——不管是OpenAPI调用超时、MCP服务器连不上、还是模型自己生成了格式错误的调用参数,全部被兜住并转换成结构化的错误信息**反馈给AI模型自己**,让模型有机会重试或者向用户解释,而不是让整个请求直接报错失败。`[File: backend/open_webui/utils/middleware.py:5731-5741]`

**⑤ Tool/OpenAPI/MCP这三条外部通信路径本身都是正确的异步实现**——用的是`aiohttp`/`httpx.AsyncClient`,没有发现任何会阻塞事件循环的同步网络调用。

## 4. 脆弱点、安全风险与不足(这是重点,严格基于代码)

### ① 最严重的问题:动态执行用户代码,完全没有任何沙箱隔离——这是一个确凿无疑的安全设计缺陷

我让子agent专门、穷举式地搜索了整个插件相关代码目录,查找`RestrictedPython`、`resource.setrlimit`、`seccomp`、`sandbox`、`__builtins__`覆写、基于AST的危险导入检测——**结果是零命中**。真相是:

```python
exec(content, module.__dict__)
```

**就是这一行光秃秃的`exec()`调用**,没有受限的`__builtins__`字典,没有在执行前扫描代码、拒绝`import os`/`import subprocess`/`import socket`这类危险导入,没有丢进独立子进程/容器/独立操作系统用户去跑,也没有任何CPU/内存/执行时长的资源限制。

**这意味着什么**:**任何能创建/上传一个Filter、Action、Pipe或Tool的用户,写的代码是在跟主应用完全相同的Python进程里、拥有完全相同权限运行的**——理论上可以:

- 读取服务器上任意这个进程有权限访问的文件(包括数据库文件、`.env`配置文件、SSH密钥等)
- 对外发起任意网络请求(数据外泄、内网探测)
- 执行任意系统命令(`import os; os.system(...)`)
- **直接读写Open WebUI自己的进程内存里的东西**(比如我们前几轮讨论过的、明文存储的API Key配置,理论上一段恶意插件代码完全可以直接读取`request.app.state`或数据库连接,把所有配置好的provider密钥原样发送到外部)

**再叠加"pip install任意依赖包"这一条**,风险进一步放大——一个插件甚至不需要自己写恶意逻辑,只要在frontmatter里声明一个被投毒的、看似正常的PyPI包名,就能让服务器自动帮它安装一个供应链攻击载荷进生产环境。

**这个风险是不是理论上的、能不能被利用,取决于"谁能创建Function/Tool"这件事本身的权限控制**——如果只有可信的管理员能创建插件,这个风险的实际严重程度会低很多(等价于"给了管理员在服务器上跑代码的能力",这本身在很多系统里也算合理);**但如果这个权限被开放给普通用户**(这次调研没有专门核实创建插件的权限门槛具体设成了什么级别),那就是一个任何注册用户都能直接拿到服务器完整权限的严重漏洞。**这一点值得你在实际部署前重点核实清楚"谁能创建插件"这个权限边界。**

### ② 同步插件代码会直接冻结整个服务器,不是只拖慢当前这一个请求

```python
async def run_filter_handler(handler, params):
    if inspect.iscoroutinefunction(handler):
        return await handler(**params)
    return handler(**params)          # ← 同步函数直接原地调用,没有丢给线程池
```

`[Ref: backend/open_webui/utils/filter.py:159-162]`

Filter、Pipe、Action、Tool**四种插件类型,一模一样的模式**——如果插件作者写的是普通的同步函数(没有用`async def`),这个函数会**直接在事件循环所在的那个线程上原地执行**,没有用`asyncio.to_thread`或者线程池把它挪走。**这次调研里唯一用到`asyncio.to_thread`的地方,是给pip安装依赖包用的,插件自己的业务逻辑完全没有这层保护**。

**实际后果**:如果一个插件写了`time.sleep(30)`,或者用了阻塞版本的`requests.get()`卡住了10秒——**这不只是这一个用户的这次请求变慢,而是整个FastAPI服务器在这段时间内对所有用户的所有请求都无响应**,因为Python的异步事件循环是单线程的,一旦被同步代码占住,谁都动不了。这是一个非常容易被"一个写得不好的插件"意外触发、影响面是"全站瘫痪"级别的性能隐患。

### ③ 没有任何针对插件/工具执行的速率限制

专门检查了`utils/rate_limit.py`这个通用限流工具类的实际使用情况——**它只被接到了登录接口上,插件和工具的执行路径完全没有限流保护**。这意味着一个恶意或者写得糟糕的自动化脚本,理论上可以疯狂高频调用某个工具(比如一个调用外部付费API的工具),没有任何频率上的兜底保护。

### ④ 部分错误处理会把插件的原始异常信息直接暴露给最终用户

```python
# actions.py
raise Exception(f'Error: {e}')
# main.py路由层
except Exception as e:
    raise HTTPException(status_code=400, detail=str(e))
```

Action报错时,**插件代码抛出的原始异常文本会被原样塞进HTTP 400响应的`detail`字段里,直接返回给前端**——如果插件的异常信息里包含文件路径、内部变量值、数据库连接细节这类内部信息,这些会被无意间泄露给客户端。相比之下,Tool的错误处理更规矩一些(异常被转换成`{'error': str(e)}`喂给模型,不直接暴露给终端用户的HTTP响应)。

### ⑤ MCP只实现了一种传输方式,连接失败的排错空间有限

只支持Streamable HTTP,没有实现MCP协议本身也支持的stdio(本地子进程通信)方式——这意味着没法接入那些设计成"本地子进程"运行的MCP服务器,覆盖面打了折扣。

## 5. 给你的企业级重构建议

1. **动态代码执行必须上沙箱,这是不可妥协的底线**——建议评估这几种方案按隔离强度排序:①最强:每个插件跑在独立的、资源受限的容器/微虚拟机里(gVisor、Firecracker),通过gRPC/IPC跟主进程通信,插件代码物理上无法访问主进程内存和文件系统;②折中:用WebAssembly(Wasm)运行时(比如Wasmtime配合`wasmtime-py`),把插件编译/转译到Wasm沙箱里执行,天然限制了系统调用能力;③最低限度:哪怕暂时做不到完全隔离,至少应该用`RestrictedPython`这类库替换掉裸的`exec()`,配合基于AST的静态扫描,在执行前就拒绝掉包含`import os`/`subprocess`/`socket`等危险模块的代码。
    
2. **同步插件函数必须强制走线程池,不能直接内联调用**——把`run_filter_handler`/`execute_pipe`这类调度函数统一改造成:检测到是同步函数,自动用`asyncio.to_thread()`或者专门的线程池`run_in_executor`包一层,确保任何插件的阻塞行为最多只拖慢它自己所在的那个线程,不会冻结整个事件循环。
    
3. **给插件/工具执行加上独立的速率限制和超时熔断**——复用项目里已经写好的`RateLimiter`类,按"每个插件/每个用户/每分钟"这个维度加限流;同时给每次插件调用设一个硬性超时上限,超时强制中断,不依赖插件自己写得规矩。
    
4. **`pip install`任意声明的依赖这个功能,建议默认关闭,即使开启也要走白名单机制**——不应该允许插件的docstring随随便便声明一个包名就自动安装进生产环境,至少要有一个管理员审核确认的环节,或者限定只能从一个预先审核过的包清单里选。
    
5. **统一错误处理策略,永远不要把原始异常文本直接暴露给最终用户**——所有插件类型的错误处理都应该遵循同一个原则:详细异常信息只写进服务端日志,返回给客户端的永远是一个脱敏过的、通用的错误提示,由日志里的关联ID去反查详情,而不是像Action现在这样直接把`str(e)`塞进HTTP响应体。
    
6. **明确、审计"谁有权限创建/上传插件代码"这件事,并且把它当作一个高权限操作对待**——鉴于插件代码等价于"服务器RCE",创建插件的权限至少应该是管理员专属,理想情况下还应该有代码审查/双人复核的流程,而不是普通用户自助上传就能生效。
    
7. **对MCP补上stdio传输支持**,扩大能接入的MCP服务器覆盖范围。
    

## 6. 核心源码地图

|文件|作用|
|---|---|
|`backend/open_webui/utils/plugin.py`|动态代码加载的核心实现,`exec()`发生的地方,是这次安全审查最关键的文件|
|`backend/open_webui/utils/filter.py`|Filter的`inlet`/`outlet`调度逻辑|
|`backend/open_webui/functions.py`|Pipe的执行与返回值归一化逻辑|
|`backend/open_webui/utils/actions.py`|Action的触发与执行逻辑|
|`backend/open_webui/utils/tools.py`|原生Python工具 + OpenAPI工具服务器的解析与统一封装|
|`backend/open_webui/utils/mcp/client.py`|MCP协议客户端实现|
|`backend/open_webui/utils/middleware.py`|整个聊天管道的编排中枢,Filter挂载点、MCP工具合并、审批流程都在这里|
|`backend/open_webui/models/functions.py`、`backend/open_webui/models/tools.py`|Filter/Action/Pipe/Tool的数据库模型定义|

---

**最需要你重点关注的一条**:这次调研最重要的发现是"零沙箱"这一条,这不是一个可以慢慢优化的性能细节,而是一个架构层面的安全前提缺失——如果你打算把类似的插件系统开放给非完全可信的用户群体,**建议把"引入沙箱隔离"作为整个重构项目里优先级最高的一项,而不是放在"最佳实践建议"里泛泛而谈**。

需要我接着深入看"谁有权限创建Function/Tool"这个具体的权限门槛设成了什么级别吗?这直接决定了刚才这个安全发现的实际严重程度。