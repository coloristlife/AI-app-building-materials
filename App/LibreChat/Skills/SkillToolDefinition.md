我把 `getSkillToolDefinition()`、`handleSkillToolCall()`(实际处理这个工具调用的函数,[packages/api/src/agents/handlers.ts:5056-5254](https://claude.ai/epitaxy/packages/api/src/agents/handlers.ts:5056))完整读了一遍,现在可以精确拆解这个机制。

## 先搞清楚:这个 `skill` Tool 到底长什么样

它本质上是一个标准的"函数调用"定义——模型看到的是一个带固定参数格式的工具,[packages/api/src/agents/tools.ts:659-661](https://claude.ai/epitaxy/packages/api/src/agents/tools.ts:659)：

```ts
export function getSkillToolDefinition(skillAuthoringAvailable: boolean): LCTool {
  return skillAuthoringAvailable ? AUTHORING_SKILL_TOOL_DEF : SKILL_TOOL_DEF;
}
```

**注意这里有个细节**:系统会根据当前场景提供**两种不同版本**的工具定义——如果这次对话允许模型"创作新技能"(`skillAuthoringAvailable`),就给一个功能更丰富的版本;否则就是基础版本。模型实际看到的参数(从 `handleSkillToolCall` 读取参数的方式能反推出来)是:

```ts
const args = tc.args as { skillName?: string; args?: string };
```

也就是说,模型调用这个工具时,**只需要传两样东西**:`skillName`(要触发哪个技能,按名字)和可选的 `args`(给这个技能传一些自定义参数)。

## 关键点:工具调用本身"返回"的东西,和技能真正的内容,走的是两条完全不同的管道

这正是这句话想强调的核心。我们看 `handleSkillToolCall` 里实际发生的事情(已验证 [handlers.ts:5149-5165](https://claude.ai/epitaxy/packages/api/src/agents/handlers.ts:5149))：

```ts
let body = skill.body;
if (args.args) {
  body = body.replace(/\$ARGUMENTS/g, args.args);
}
...
const injectedMessages: InjectedMessage[] = [buildSkillPrimeMessage({ name: skill.name, body })];

let contentText = `Skill "${args.skillName}" loaded. Follow the instructions below.`;
```

**这里出现了两个完全不同的产出物**:

1. **`contentText`**——这才是这次"函数调用"字面意义上的返回值,内容是一句**固定的、极其简短的提示语**:"技能 X 已加载,请遵循下面的指令"。这就是模型在"工具调用结果"这个位置实际读到的东西,**跟技能本身几千字的正文完全没关系**。
    
2. **`injectedMessages`**——这才是真正装着技能正文(`skill.body`)的东西,被打包成一条 `buildSkillPrimeMessage()` 构造出来的**合成消息**,通过一个完全独立于"工具返回值"的通道,被"注入"进对话的消息列表里(就是我们之前讨论过的,插在用户最新一条消息前面的那个 `HumanMessage`)。
    

用大白话讲:**这就像你给客服打电话说"帮我查一下订单 A 的详情",客服嘴上只回你一句"好的,订单详情已经发到你邮箱了",而订单详情本身是作为一封独立的邮件发过来的,不是客服口头念给你听的**——"工具调用返回的那句话"相当于客服的口头确认,"订单详情"相当于技能正文,两者走的是两条不同的渠道,一条是"函数调用的直接返回值",另一条是"消息注入"。

## 为什么要这样设计,而不是直接把技能正文塞进 `contentText` 里返回

这里有个很现实的技术考量:**函数调用(Tool Call)的返回值,在大多数 LLM 的消息结构里,通常被归类为"工具结果"(Tool Result)这种特殊的消息类型,它在模型看来的"地位"跟普通对话消息不完全一样**。而技能正文本质上是一段**指令性的上下文**——你希望模型把它当成"接下来该怎么做的说明书"来认真读,这种"地位"更接近于一条正常的对话消息(`HumanMessage`),而不是一个函数返回的数据块。所以系统选择**让工具调用的返回值保持极简**(只起到"确认已触发"的作用),**而把真正要模型认真处理的指令内容,单独包装成一条消息插进对话历史里**——这样可以更精确地控制这段内容在整个对话结构里"看起来像什么""处于什么位置",而不是被模型当成一段函数调用产生的"数据"去对待。

## 这个工具调用触发的瞬间,还同时做了别的事——参数替换和文件准备

值得一提的是,`$ARGUMENTS` 这个占位符替换([handlers.ts:5150-5152](https://claude.ai/epitaxy/packages/api/src/agents/handlers.ts:5150))——如果模型在调用工具时额外传了 `args` 参数,系统会在把技能正文塞进消息之前,**先把正文里所有 `$ARGUMENTS` 字样,替换成模型传进来的那段文字**。这让技能可以写成"通用模板"的形式(比如技能作者在 `SKILL.md` 里写"请处理以下内容:`$ARGUMENTS`"),每次被不同参数调用时,正文内容会动态变化,而不是每次注入进去的都是一字不差的同一份固定文本。

同一个函数里,紧接着还触发了我们之前详细讲过的**技能文件准备流程**(`primeSkillFiles()`,[handlers.ts:5200](https://claude.ai/epitaxy/packages/api/src/agents/handlers.ts:5200))——如果这个技能绑定了文件、并且当前对话开启了代码执行能力,系统会在这一步把这些文件打上 `read_only: true` 标签、送进沙盒。所以严格说,**一次 `skill` 工具调用,触发的其实是一整套"组装合成消息 + 替换参数 + 按需搬运绑定文件进沙盒"的连锁动作**,而工具调用本身的返回值只是这整套动作完成后,给模型的一句"任务已完成"式的简短反馈。

## 一句话总结这句话到底在说什么

**"`skill` 这个 Tool 的作用只是触发动作本身"**,具体体现在代码里就是:模型调用这个工具,拿到的函数返回值永远只是一句固定的确认文字("技能已加载"),技能真正的内容(`skill.body`,可能带参数替换)是通过另一条独立的"合成消息注入"机制塞进对话历史的,这两者在代码层面是完全分开构造、分开传递的两个产出物——**"调用工具"和"获得技能内容"这两件事,表面上看起来是一次性发生的,但在底层实现上,是两条各自独立、只是恰好在同一个函数调用里被先后触发的处理路径**。