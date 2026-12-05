

## 第一类:AI生成文字时的调节旋钮

先建立一个直觉:AI每次"说下一个字"的时候,脑子里其实是在算"接下来这个位置,每个候选字/词各有多大概率该被选中",然后按某种规则从候选里挑一个出来。**这些参数,本质上都是在调整"AI最后到底怎么从候选里挑"这个过程**。

- **`temperature`(创造性/随机性)**:想象AI脑子里给每个候选词打了个分,`temperature`调的是"要不要严格按最高分选,还是可以稍微随性一点"。数值低(比如0.1)→ 几乎每次都选分数最高的那个,回答很稳定、很保守,适合"帮我算数学题"这种需要精确的场景;数值高(比如1.5)→ 更愿意冒险选一些分数没那么高但也不差的候选,回答更有创意、更有变化,适合写故事、头脑风暴。
- **`top_p`/`top_k`/`min_p`(采样范围控制)**:这三个都是"先圈定一个候选范围,再从里面选"的不同圈法。`top_k`是"只看排名前K个候选"(比如只看前40名);`top_p`是"把候选按概率从高到低加起来,加到凑够90%的总概率就停,只在这个范围里选"(所以叫"核采样");`min_p`是"任何候选,只要它的分数不低于最高分的某个比例(比如5%),就有资格被选中"。三种圈法目的相同——**防止AI偶尔选到一个极其离谱、低概率的怪词**,只是划定"候选池"的方式不一样。
- **`max_tokens`(最多回复多长)**:限制AI这次最多能说多少个token(大致可以理解成"词"或"字的片段"),说到这个上限就被强制打断,防止AI没完没了地说下去。
- **`seed`(随机种子)**:AI"随机挑一个"这个动作,背后其实是靠一个数学上的随机数生成器。**给这个生成器一个固定的起始数字(种子),同样的问题、同样的种子,理论上能得到一模一样的回答**——这个参数是给"想要结果可复现"的场景用的(比如做实验对比、写自动化测试)。
- **`stop`(遇到什么字符就停止生成)**:告诉AI"看到这几个字/符号就立刻停下来,不要再往后说了"。比如设成换行符,AI一换行就停止,常用来控制输出格式的边界。
- **`frequency_penalty`/`presence_penalty`(减少重复用词)**:`frequency_penalty`是"这个词你已经用过几次了,用得越多,下次再用它的分数就扣得越多"(治"啰嗦重复");`presence_penalty`更简单粗暴,"只要这个词出现过一次,不管用了几次,都扣一个固定的分",更倾向于"逼AI去聊点新话题",而不只是单纯不重复用词。
- **`mirostat`/`mirostat_eta`/`mirostat_tau`**:这是一种比`top_p`/`top_k`更"聪明"的采样算法,目标是**实时监控AI输出的"意外程度"(困惑度),动态调整选词策略,让整体输出的"惊讶感"始终保持在一个目标水平附近**,而不是像`top_p`/`top_k`那样用一刀切的固定规则。`mirostat`是"要不要用这个算法/用哪个版本",`mirostat_eta`是"调整的步子迈多大",`mirostat_tau`是"目标的意外程度设成多少"。
- **`repeat_penalty`/`repeat_last_n`/`tfs_z`**:这几个是本地推理引擎(llama.cpp/Ollama这一路子)常用的说法,概念上和`frequency_penalty`类似——都是"防止重复"——`repeat_penalty`是惩罚力度,`repeat_last_n`是"往回看最近这么多个词,检查有没有重复过",`tfs_z`(Tail Free Sampling)是另一种圈定候选范围的算法,思路和`top_p`类似但计算方式不同。
- **`logit_bias`(对特定词汇提高/降低出现概率)**:可以指定"某个词,我要人为地把它的分数加多少/减多少",用来强制AI多说或者绝对不说某些特定的词。

**核实到的一个重要细节——这些参数不是每一个都能通用**:我翻了实际转发这些参数的代码,发现:

```python
# apply_model_params_to_body_openai —— 发给"OpenAI形状"服务商(Groq/OpenRouter等)时,实际会带上的参数
mappings = {
    'temperature': float, 'top_p': float, 'min_p': float, 'max_tokens': int,
    'frequency_penalty': float, 'presence_penalty': float, 'reasoning_effort': str,
    'seed': ..., 'stop': ..., 'logit_bias': ..., 'response_format': dict,
}
```

`[Ref: backend/open_webui/utils/payload.py:164-195]`

```python
# apply_model_params_to_body_ollama —— 发给本地Ollama时,还额外多支持这些
mappings = {
    'temperature': float, 'top_p': float, 'seed': ...,
    'mirostat': int, 'mirostat_eta': float, ...(还有更多)
}
```

`[Ref: backend/open_webui/utils/payload.py:198-233]`

**也就是说:`top_k`、`mirostat`系列、`repeat_penalty`系列、`tfs_z`这些参数,是Ollama/本地推理引擎(llama.cpp)这一路特有的概念,标准的OpenAI接口规范里根本没有这些字段**——所以如果你选的是Groq、OpenRouter这类"OpenAI形状"的服务,哪怕你在Open WebUI的模型编辑表单里填了`mirostat`的值,**这个值也不会被发送出去,会被这个函数的映射表悄悄过滤掉**,因为OpenAI映射表里压根没有这一项。只有`temperature`/`top_p`/`min_p`/`max_tokens`/`frequency_penalty`/`presence_penalty`/`seed`/`stop`/`logit_bias`/`reasoning_effort`这些,才是两边都认、能被真正发出去的"通用参数"。

## 第二类:Open WebUI自己发明的行为开关(不是发给AI服务商的,是控制Open WebUI自己怎么处理这轮对话)

- **`function_calling`(用原生工具调用还是传统模式)**:控制模型调用"工具"(比如查天气、搜索网页、操作记忆)这件事,走的是**AI服务商原生支持的"工具调用"协议**(更规范,模型直接返回结构化的调用指令),还是Open WebUI自己维护的一套**旧式的、靠解析文字来判断"AI是不是想调用工具"的兼容做法**——我们之前讲Memory/Web Search功能时反复看到过这两种模式的分支判断(`function_calling == 'legacy'`),就是这个开关在起作用。
- **`reasoning_effort`/`reasoning_tags`/`think`(推理过程展示相关)**:现在不少模型(比如带"思考"能力的模型)会先在内部"打草稿"想一想,再给出最终答案。这几个参数控制的是**"要不要展示AI的思考草稿给用户看""思考的力度调多深"**——`reasoning_tags`是告诉系统"AI输出里,哪一段文字应该被当作'内心独白'单独折叠展示,不算进正式回答里"。
- **`stream_response`/`stream_delta_chunk_size`(流式输出的细节控制)**:`stream_response`决定这次对话要不要开启我们前面详细讲过的"边生成边显示"的流式模式(还是等AI说完整段话再一次性显示);`stream_delta_chunk_size`控制"每次往前端推送的小碎片,攒够多大再推一次"——这是个性能调节参数,攒得越大,网络包数量越少但显示的连贯感会打折扣。
- **`compact_token_threshold`(上下文压缩阈值)**:我专门去确认了这个功能——它服务于一个叫"context compaction(上下文压缩)"的机制:随着一段对话越聊越长,历史消息会越堆越多,迟早会超出模型能处理的上下文上限。**这个参数设定一个token数量的门槛,一旦当前对话的历史消息量超过这个门槛,系统就会自动触发"压缩"(把旧的历史消息精简/摘要,只保留一部分,比如默认保留40%左右)**,而不是让对话直接因为超长而报错失败。`[Ref: backend/open_webui/utils/context_compaction.py:224-234]`
- **`use_mmap`/`use_mlock`(本地模型内存加载方式)**:这两个是专门给**本地跑的模型**(比如通过llama.cpp/Ollama这类引擎)准备的、跟操作系统内存管理相关的底层选项——`use_mmap`是"要不要用内存映射的方式读取模型文件"(通常能加快加载速度、节省内存,但可能牺牲一点稳定性);`use_mlock`是"要不要把模型强制锁在物理内存里、不允许被系统换出到硬盘的交换空间"(能防止模型运行中途因为内存不够被换出导致突然变慢,但代价是会一直占用这部分物理内存不释放给别的程序用)。这两个跟云端API服务商完全无关,只对"你自己电脑/服务器上跑的本地模型"有意义。

## 这些参数具体是怎么被"配置"进去的

不管是第一类还是第二类,配置入口都是同一个地方——**在"工作区→模型"里创建/编辑一个模型时,展开"高级参数(Advanced Params)"面板**(对应`AdvancedParams.svelte`这个前端组件),管理员在界面上一个个填/调这些数值,保存后就写进我们之前讲过的`Model`数据库表的`params`这个JSON字段里。之后每次有人选中这个模型发消息,系统会把这些配置**读出来、合并进请求体**,再交给`apply_model_params_to_body_openai`(或`_ollama`版本)按各自provider支持的字段清单,挑出真正能发出去的那部分,拼进最终发给AI服务商的请求里。

## 一句话总结

**第一类参数是AI服务商本身理解的、控制"生成文字这个动作具体怎么挑词"的行业通用旋钮,但不是每个参数都通用——`top_k`/`mirostat`系列/`repeat_penalty`系列这些属于本地推理引擎(Ollama/llama.cpp)专有的概念,发给Groq/OpenRouter这类标准OpenAI接口的服务商时会被自动过滤掉,不会真的发出去;第二类是Open WebUI自己发明的、纯粹用来控制"这套系统该怎么处理这轮对话"的行为开关(工具调用走哪种协议、要不要展示AI的思考过程、对话太长了要不要自动压缩历史),跟AI服务商本身完全无关。两类参数配置的入口都是同一个——模型编辑表单里的"高级参数"面板,保存后存进`Model`表的`params`字段,发消息时再按目标服务商能接受的字段清单原样转发或过滤掉。**