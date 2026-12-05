我顺着 `bash_tool` 实际发起执行请求的代码(`BashExecutor.ts`,在外部 `@librechat/agents` 包里)查到了这条链路的完整细节,下面按实际流程拆开讲。

## 先说结论:**"抽取代码并运行"不是一步到位的动作,而是分成"文件先搬进去"和"命令再发过去"两步,在两次不同的网络请求里完成的**

## 第一步:技能文件早就已经"预先搬进"沙盒了,不是运行的时候才去找

我们之前讲过的 `primeSkillFiles()`/`handleSkillToolCall()`——当模型触发一个技能时,系统就已经把这个技能绑定的文件,**提前**上传给了外部 Code API 服务(带着 `kind: 'skill'`、`read_only: true` 这些标签),拿到了一批 `{id, resource_id, name, storage_session_id, kind, version}` 这样的文件引用信息。这一步跟"运行代码"本身是**两件分开发生的事**——打个比方,这就像你去图书馆借书,借书登记(上传文件)和你真正坐下来翻书(执行代码)是先后两个独立动作,不是你一边借书一边读。

## 第二步:模型真正要"执行代码"时,会调用 `bash_tool`,这时候才把"命令"和"之前已经准备好的文件引用"打包一起发出去

已验证 [BashExecutor.ts:289-337](https://claude.ai/agents-main%202/src/tools/BashExecutor.ts:289),这是 `bash_tool` 真正构造请求的核心代码:

```ts
const { session_id, _injected_files, _runtime_session_hint } =
  (config.toolCall ?? {}) as {
    session_id?: string;
    _injected_files?: t.CodeEnvFile[];
    _runtime_session_hint?: string;
  };

const postData: Record<string, unknown> = {
  lang: 'bash',
  code: command,
  ...
};

if (_injected_files && _injected_files.length > 0) {
  postData.files = _injected_files;
}
```

这里有个关键点:**模型本身在调用 `bash_tool` 时,只传了一个 `command` 参数(就是它想跑的那串 bash 命令文字)**——它并不需要、也没有能力去指定"把哪些文件挂载进来"。**真正决定"这次执行要带上哪些文件"的,是 `config.toolCall._injected_files` 这个字段**——这是**系统(具体说是 `@librechat/agents` 这个执行引擎,你之前问过的那个 LangGraph 状态图)在幕后悄悄附加进来的**,模型完全感知不到这个拼装过程,只看得到自己发了个命令、拿到了结果。

把这一步串起来理解:**之前技能被触发时拿到的那批文件引用信息(`fileId`/`storage_session_id`/`kind: 'skill'`),被系统保存下来,等到模型真的调用 `bash_tool` 要执行代码的这一刻,系统会把这批文件引用悄悄塞进 `_injected_files`,连同模型想跑的命令,一起打包成一个请求体**:

```json
{
  "lang": "bash",
  "code": "模型想跑的命令文本",
  "files": [
    { "id": "...", "resource_id": "技能ID", "name": "scripts/parse.sh", "storage_session_id": "...", "kind": "skill", "version": 3 }
  ]
}
```

## 第三步:这个请求体被 POST 给外部 Code API 服务的 `/exec` 接口

```ts
const execEndpoint = buildCodeApiEndpoint(params?.baseUrl ?? getCodeBaseURL(), 'exec');
```

**到这一步,LibreChat/agents 这一侧的代码职责就结束了**——它只负责"把正确的命令文本 + 正确的文件引用列表,打包发给外部服务",**真正"把这些文件引用变成沙盒里实实在在的文件、挂载到正确的路径(比如之前看到的 `/mnt/data/skill-技能名/scripts/parse.sh`)、再去执行那段 bash 命令"这个动作,发生在外部 Code API 服务(`codeapi`)内部**——这部分代码不在我们能读到的任何仓库里,属于彻底的外部依赖边界,无法继续往下追。

## 用一个比喻把整条链路串起来

你可以把这整个过程想象成"叫外卖做饭":

1. **技能触发时(`primeSkillFiles`)**:相当于你提前把"菜谱和食材"送到了一个中央厨房(Code API 服务)寄存起来,厨房给你发了张"寄存单"(`fileId`/`storage_session_id`)。
2. **模型调用 `bash_tool`(`BashExecutor`)**:相当于你现在说"我要做这道菜"(发出 `command`),但你自己不用管食材在哪——系统(执行引擎)会自动把之前那张"寄存单"附在你的点菜单后面一起交给厨房。
3. **POST 到 `/exec`**:点菜单(命令)+ 寄存单(文件引用)一起送进了厨房的窗口。
4. **厨房内部怎么把寄存的食材取出来、摆上灶台、按菜谱做出来**——这部分完全是厨房(外部 Code API 服务)自己的后厨操作,你在窗口外是看不到的,我们也没有这部分代码可以查。

## 回答你问题的核心

**"Code API 沙盒端是如何抽取 Skill 中的代码并运行的"——严格基于我们能读到的代码,只能回答到"LibreChat/agents 这一侧,是怎么把'要运行的命令'和'技能文件的引用信息'拼装、发送出去的"这一步**。真正在沙盒内部"把文件引用解析成磁盘上的真实文件、挂载到哪个路径、用什么运行时环境真正执行这段代码"——这些都是外部 Code API 服务(`codeapi`)内部的实现细节,不在 LibreChat 或 `@librechat/agents` 这两个我们能看到源码的仓库范围内,**我没有依据去描述这部分,只能明确标注为"外部黑盒,不可考"**。

如果你想继续往下挖这个"黑盒"里具体怎么做文件挂载和沙盒隔离,那需要找到 `codeapi` 这个服务本身的源码仓库——类似我们之前专门把 `librechat-rag-api-main` 拉下来看的做法,如果你手头能拿到这个仓库,我可以用同样的方法继续深挖。