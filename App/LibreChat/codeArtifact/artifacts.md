https://www.librechat.ai/docs/features/artifacts

## 1. 核心渲染链路 (Core Execution Pipeline)

链路分四段，均可在源码中定位：

**① 系统提示词注入。** `generateArtifactsPrompt()`（[api/app/clients/prompts/artifacts.js:520](https://claude.ai/epitaxy/api/app/clients/prompts/artifacts.js:520)，TS 副本 [packages/api/src/prompts/artifacts/index.ts:406](https://claude.ai/epitaxy/packages/api/src/prompts/artifacts/index.ts:406)）根据 `agent.artifacts` 字段（`DEFAULT`/`SHADCNUI`/`CUSTOM`，定义于 [packages/data-provider/src/artifacts.ts](https://claude.ai/epitaxy/packages/data-provider/src/artifacts.ts)）决定是否把这段提示词拼进 system prompt；`CUSTOM` 时返回 `null`，即完全关闭。调用点在 [packages/api/src/agents/initialize.ts:2287](https://claude.ai/epitaxy/packages/api/src/agents/initialize.ts:2287)，条件是 `typeof agent.artifacts === 'string' && agent.artifacts !== ''`。这是**每个 Agent 可单独配置**的开关，不是全局硬编码。

**② LLM 输出格式约定。** 提示词要求模型输出的**不是** `<antArtifact>` 这类 XML 标签（那是 Anthropic 官方 claude.ai 的语法，本仓库并未采用），而是 **remark-directive 风格的 Markdown 容器语法**，原文verbatim（[artifacts.js:41-44](https://claude.ai/epitaxy/api/app/clients/prompts/artifacts.js:41)）：

```
:::artifact{identifier="unique-identifier" type="mime-type" title="Artifact Title"}
```

Your artifact content here





`type` 允许值在提示词里枚举：`text/html`、`image/svg+xml`、`text/markdown`、`application/vnd.mermaid`、`application/vnd.react`。

**③ 前端提取。** 这里出现一个关键事实,和常规直觉不同：真正解析这个语法块的**不是**某个手写正则/状态机去"抠"文本，而是标准的 `remark`/`unified` Markdown 管线。[client/src/components/Artifacts/Artifact.tsx:13-36](client/src/components/Artifacts/Artifact.tsx:13) 导出一个 `artifactPlugin`（remark 指令插件），把 `:::artifact{...}` 这个 directive 节点变成一个 `artifact` AST 元素；`Artifact()` 组件（[Artifact.tsx:42](client/src/components/Artifacts/Artifact.tsx:42)）再从 `props.identifier/title/type` 和 `extractContent(props.children)` 里取出内容,写入 Recoil store。

**流式过程中**还有一个独立、并行运作的**纯文本行扫描器** `hasEnclosedArtifact()`（[client/src/hooks/Artifacts/useArtifacts.ts:99](client/src/hooks/Artifacts/useArtifacts.ts:99)），它逐行扫描原始文本，判断 `:::artifact` 块是否已经闭合，一旦闭合就把当前 Tab 切到 "preview"（[useArtifacts.ts:263-274](client/src/hooks/Artifacts/useArtifacts.ts:263)）。**这是两套独立维护的解析逻辑**（第三套在后端，见下文第 6 点），并非同一份代码复用。

**④ 装载入沙盒。** `Artifact` 对象（结构见 [client/src/common/artifacts.ts:26-37](client/src/common/artifacts.ts:26)：`{id, lastUpdateTime, identifier, content, title, type, messageId, ...}`)写入 Recoil atom `artifactsState`（[client/src/store/artifacts.ts:5-18](client/src/store/artifacts.ts:5)),`ArtifactTabs.tsx` 根据 `type` 决定走 `SandboxArtifactTabs`（HTML/React/SVG 走 Sandpack）还是内联 Mermaid 渲染器（`MERMAID_ARTIFACT_TYPE` 专门分支,不进沙盒),最终由 `ArtifactPreview.tsx` 把内容和模板一起交给 `SandpackProvider`。

## 2. 沙盒与依赖管理 (Sandboxing & Dependency Management)

**沙盒技术：确认为第三方运行时 `@codesandbox/sandpack-react`，不是自研 iframe/srcdoc。**验证过的 import（[client/src/components/Artifacts/ArtifactPreview.tsx:2](client/src/components/Artifacts/ArtifactPreview.tsx:2)）：

```ts
import { SandpackPreview, SandpackProvider } from '@codesandbox/sandpack-react/unstyled';
```

`ArtifactPreview.tsx` 内渲染 `SandpackPreview`,并显式关闭 `showOpenInCodeSandbox`、`showRefreshButton`。模板映射（`artifactTemplate`，[client/src/utils/artifacts.ts:48-84](client/src/utils/artifacts.ts:48)）：`'static'` 用于 HTML/SVG/Markdown/默认情况,`'react-ts'` 用于 `application/vnd.react` 与（有趣的是）`application/vnd.mermaid`——但 Mermaid 实际走的是内联渲染分支,并不真正进入 Sandpack。

**依赖注入方式：** `standardDependencies`（[utils/artifacts.ts:240-279](client/src/utils/artifacts.ts:240)）是一份**硬编码、版本号写死**的 npm 依赖清单,直接塞进每个 React/HTML 沙盒的 `SandpackProviderProps.customSetup.dependencies`：`three@^0.167.1`、`lucide-react@^0.394.0`、`recharts@2.12.7`、一整套 `@radix-ui/react-*`、`date-fns@^3.3.1`、`vaul`、`dat.gui` 等。Tailwind **不是** npm 依赖,而是通过 CDN 脚本注入：`TAILWIND_CDN = 'https://cdn.tailwindcss.com/3.4.17#tailwind.js'`（[utils/artifacts.ts:337](client/src/utils/artifacts.ts:337)),写进 `externalResources`。shadcn/ui 组件源码作为静态文件（`sharedFiles`)直接塞进沙盒文件系统,来自 `packages/data-provider/src/artifacts.ts` 里导出的字符串常量。

沙盒真正运行代码的 bundler 服务地址(`SANDPACK_BUNDLER_URL`/`SANDPACK_STATIC_BUNDLER_URL`)是可配置的环境变量,经 `api/server/routes/config.js` 传到前端 `startupConfig.bundlerURL/staticBundlerURL`,由 `buildSandpackOptions()`（[utils/artifacts.ts:345-358](client/src/utils/artifacts.ts:345)，已验证）读取。**若运营方未自行配置这两个变量,沙盒会回退到 CodeSandbox 官方托管的 bundler 基础设施**——这意味着默认部署下,artifact 预览 iframe 依赖的是第三方(非自持)的执行环境,而这一点在本仓库源码里找不到任何显式的域名白名单或说明。

## 3. 系统真实存在的脆弱点与边缘场景 (Real Pitfalls & Edge Cases)

- **未闭合代码块**：`Artifact.tsx` 没有专门的"未闭合标签"缓冲逻辑——它只是在每次 markdown AST 重新解析后,用 25ms 节流(`throttledUpdateRef`,[Artifact.tsx:57-61](client/src/components/Artifacts/Artifact.tsx:57))重渲染当前 `props.children`。真正判断"块是否闭合"的逻辑在 `useArtifacts.ts` 的 `hasEnclosedArtifact()`,它只影响**要不要自动切到预览 Tab**,并不阻止不完整内容被渲染进代码编辑器。也就是说,流式过程中沙盒是可能拿到不完整代码去尝试编译的——**没有找到显式的"等待闭合才渲染"门槛**。
- **无限循环 `while(true)`**：在客户端一侧的 `Artifact.tsx`、`ArtifactPreview.tsx`、`SandboxArtifactTabs.tsx` 中**未发现任何超时、Web Worker 隔离或 watchdog 机制**。Sandpack 本身是在独立 iframe(其内部实现属于第三方包,不在本仓库范围内)里跑用户代码,理论上不会直接卡死宿主页面的主线程,但本仓库**没有任何针对性的资源限制/终止逻辑**——这是纯粹依赖第三方包的默认行为,LibreChat 自身零处理。
- **依赖缺失**：`ArtifactPreview.tsx` / `SandboxArtifactTabs.tsx` 中**没有找到**任何"依赖找不到时的降级 UI 或 error boundary"。如果 LLM `import` 了 `standardDependencies` 清单之外的包,行为完全交给 Sandpack 自身的安装失败提示,LibreChat 没有包装任何友好提示或自动降级路径。
- **安全性 / XSS**：本仓库前端代码中**全局搜索不到任何 `sandbox="..."` 的 iframe 属性字符串**——这个属性(如果存在)是 `@codesandbox/sandpack-react` 内部设置的,LibreChat 自身代码里没有主动加固。CSP 方面,[packages/api/src/security/csp.ts:103](packages/api/src/security/csp.ts:103) 的默认 `frame-src` 是 `["'self'", 'https:', 'blob:', 'data:', 'about:']`——已验证,这几乎等于放行任意 HTTPS 源,并**不专门白名单 CodeSandbox/Sandpack 的域名**;而且 CSP 整体是**默认关闭**的,需要显式设置 `CSP_ENABLED` 才生效。换言之,默认部署下这条防线可能根本没有开启。

## 4. 架构优点与最佳实践 (Strengths & Best Practices)

- **把"是否解析完成"和"是否渲染"解耦**：Tab 自动切换只依赖 `hasEnclosedArtifact()`,而实际展示走 remark AST,两者独立演进,不会因为一处判断错误就整体阻塞渲染,读写职责边界清晰。
- **版本/标识键设计朴素但有效**：`artifactKey = ${identifier}_${type}_${title}_${messageId}`（已验证,[Artifact.tsx:70](client/src/components/Artifacts/Artifact.tsx:70)）把同一条消息内的重复更新收敛为覆盖式写入(而非无限堆积新条目),同时用 `lastUpdateTime` 排序作为多 Artifact 场景下的 Tab 排序依据([useArtifacts.ts:148-159](client/src/hooks/Artifacts/useArtifacts.ts:148))——是一个足够轻量、不需要额外后端状态机的方案。
- **Bundler 地址可配置**:通过 `SANDPACK_BUNDLER_URL`/`SANDPACK_STATIC_BUNDLER_URL` 让自托管部署有机会摆脱对 CodeSandbox 公共服务的依赖,这是留给运营方的一个合理逃生舱口,虽然默认值未强制。
- **后端"编辑"走纯文本替换而非重新生成整段消息**：`replaceArtifactContent()`([packages/api/src/artifacts/update.ts:297](packages/api/src/artifacts/update.ts:297))只在原始消息字符串里做精确子串替换,再规范化收尾空行(`normalizeBeforeClosingArtifactFence`),避免了整段重写带来的意外内容丢失风险。

## 5. 给我的重构与改进建议 (Actionable Advice)

1. **用真正的解析器替代双重手写扫描器。** 现状是客户端 `useArtifacts.ts` 的行扫描器和后端 `packages/api/src/artifacts/update.ts` 的边界扫描器各写一份、逻辑不共享(这也违反了本仓库自己 CLAUDE.md 里"DRY"的规则)。企业级实现应该用同一份基于 AST(如 `remark-directive` 的规范输出,或自定义 `unist` 节点)的解析结果,前后端共享 schema,而不是各自维护字符串边界查找。
2. **不要依赖第三方托管 bundler 作为默认执行环境。** 若要做生产级 Artifacts,应默认强制自托管 Sandpack bundler 或彻底转向 **WebContainers**(StackBlitz)这种可以完全离线、进程级隔离、并暴露文件系统事件的方案,同时在 CSP 里显式收紧 `frame-src` 到自己控制的域名,而不是 `https:` 通配。
3. **显式的执行资源限制。** 引入沙盒侧的 CPU/内存/执行时长限制(WebContainers 支持进程级 kill,Pyodide 可配合 `SharedArrayBuffer`+超时中断),并在 UI 层提供"停止执行"按钮和明确的运行状态(running/timeout/crashed),而不是把这一切完全交给第三方包的默默行为。
4. **依赖缺失要有可观测的降级路径。** 引入一层"沙盒依赖白名单校验",在把代码发给 Sandpack 之前先静态扫描 `import`/`require`,命中未授权依赖时直接给用户一个可读的错误提示,而不是让编译失败静默发生在 iframe 内部。
5. **未闭合代码块应该有显式的流式渲染门槛。** 建议增加一个"最小可渲染完整性"判断(比如括号/引号配对、AST 是否报语法错误),在流没结束前只展示代码视图,预览视图等待一个明确的"完整性置信度"信号,而不是依赖行扫描器的 best-effort 判断。
6. **合并三处几乎重复的 Prompt 文本为单一真源。** `api/app/clients/prompts/artifacts.js` 与 `packages/api/src/prompts/artifacts/index.ts` 内容几乎相同,应该只保留 TS 版本,JS 侧改为薄封装调用(这正是本仓库 CLAUDE.md 自己要求的模式)。

## 6. 真实核心源码地图 (Key Files Map)

| 文件 | 作用(已验证) |
|---|---|
| [api/app/clients/prompts/artifacts.js](api/app/clients/prompts/artifacts.js:41) / [packages/api/src/prompts/artifacts/index.ts](packages/api/src/prompts/artifacts/index.ts:406) | 定义 `:::artifact{...}` 语法的系统提示词文本,按 endpoint(Anthropic/其他)和 `agent.artifacts` 模式选择要注入哪份提示 |
| [client/src/components/Artifacts/Artifact.tsx](client/src/components/Artifacts/Artifact.tsx:13) | remark 指令插件 `artifactPlugin` + React 组件,把 directive AST 转成 Artifact 对象并写入 Recoil store,计算 `artifactKey` |
| [client/src/hooks/Artifacts/useArtifacts.ts](client/src/hooks/Artifacts/useArtifacts.ts:99) | 流式文本行扫描器 `hasEnclosedArtifact()`,判断块是否闭合以决定是否自动切到预览 Tab |
| [client/src/components/Artifacts/ArtifactPreview.tsx](client/src/components/Artifacts/ArtifactPreview.tsx:2) | 真正调用 `@codesandbox/sandpack-react` 的 `SandpackProvider`/`SandpackPreview` 完成沙盒渲染 |
| [client/src/utils/artifacts.ts](client/src/utils/artifacts.ts:48) | 模板映射、硬编码依赖清单(`standardDependencies`)、Tailwind CDN 注入、bundler URL 构建 |
| [packages/api/src/artifacts/update.ts](packages/api/src/artifacts/update.ts:248) | 后端"编辑已有 Artifact"逻辑:纯文本边界查找 + 子串替换,无版本历史模型 |
| [packages/api/src/security/csp.ts](packages/api/src/security/csp.ts:103) | CSP 策略定义,默认 `frame-src` 极宽松且整体默认关闭 |

## 未知 / 超出本仓库范围的外部依赖

`@codesandbox/sandpack-react` 包内部如何设置 iframe `sandbox` 属性、如何做进程隔离、CodeSandbox 默认 bundler 的具体域名——这些实现细节都在 `node_modules` 第三方包内,**不在本地代码库中**,本报告不对其行为做任何猜测。

需要我深入某个具体文件(例如完整读一遍 `useArtifacts.ts` 的行扫描算法,或对比 `api/app/clients/prompts/artifacts.js` 和 TS 版本的逐字差异)吗？


---
## 用大白话讲一遍：LibreChat 的"Artifacts（代码画布）"到底是怎么运作的

想象一下你在跟 AI 聊天,AI 说"我给你写个网页/图表/React 组件",然后旁边弹出一个独立窗口,能实时看到代码效果——这就是 Artifacts 功能。下面拆开讲清楚它每一步到底干了什么。

---

### 第一步：怎么"教"AI 生成这种特殊格式

AI 本身不知道什么是 Artifact,得靠"系统提示词"(system prompt,你看不到但每次对话都会偷偷塞给模型的说明书)去告诉它规则。

这份说明书写在 [api/app/clients/prompts/artifacts.js](https://claude.ai/epitaxy/api/app/clients/prompts/artifacts.js) 这个文件里(还有一份 TypeScript 的重复版本)。它要求 AI 按这个固定格式输出：

```
:::artifact{identifier="唯一标识" type="内容类型" title="标题"}
（这里是代码内容）
:::
```

打个比方,这就像让 AI 写作文时,必须用"『开始』……『结束』"这种固定的标记把某一段内容框起来,这样程序才知道"框里的东西是要单独显示的代码,不是普通聊天文字"。

**这个开关不是全局固定打开的**——每个"智能体"(Agent)可以单独设置要不要开启这个功能,如果关掉(`CUSTOM` 模式),AI 根本不会被教这套格式,也就不会生成 Artifact。

有意思的一点是:很多人以为 Anthropic 的 Claude 官方产品用的是类似 `<antArtifact>` 这种"尖括号标签"格式,但**这个仓库里用的完全不是这种格式**,而是 Markdown 里一种叫"指令块"(directive)的语法,用三个冒号 `:::` 当边界——这是本项目自己的实现方式,不是照抄 Claude 官方那套。

---

### 第二步：AI 说话说到一半时,前端怎么知道"这是个代码块"

AI 是一个字一个字"流式"吐出来的,不是一次性发完。所以前端在文字还没说完的时候,就得开始判断:"这段话里是不是正在冒出一个 Artifact?"

这里有个挺关键的发现:**真正负责"读懂"这段特殊格式的,不是某个专门写的正则表达式**,而是借用了处理 Markdown 的标准工具(叫 `remark`),这个工具本来是用来把 `**加粗**`、`# 标题` 这类 Markdown 符号变成网页元素的,项目组给它加了个"插件"([Artifact.tsx](https://claude.ai/epitaxy/client/src/components/Artifacts/Artifact.tsx)    client/src/components/Artifacts/Artifact.tsx),让它顺便认识 `:::artifact{...}` 这种自定义写法,然后把里面的内容抠出来,变成一个"Artifact 对象"存起来。
这里有个挺关键的发现:**真正负责"读懂"这段特殊格式的,不是某个专门写的正则表达式**,而是借用了处理 Markdown 的标准工具(叫 `remark`),这个工具本来是用来把 `**加粗**`、`# 标题` 这类 Markdown 符号变成网页元素的,项目组给它加了个"插件"([Artifact.tsx](https://claude.ai/epitaxy/client/src/components/Artifacts/Artifact.tsx)  ),让它顺便认识 `:::artifact{...}` 这种自定义写法,然后把里面的内容抠出来,变成一个"Artifact 对象"存起来。

同时还有另外一套**独立的、逐行扫文字的小程序**([useArtifacts.ts](https://claude.ai/epitaxy/client/src/hooks/Artifacts/useArtifacts.ts)  client/src/hooks/Artifacts/useArtifacts.ts),它的唯一工作是判断"这个代码块有没有说完(闭合)",一旦确认说完了,就自动把界面切换到"预览"标签页,让你直接看效果图,而不是还停留在看代码的页面。

**注意:这是两套各自独立运作的解析逻辑**,一套管"内容怎么显示",一套管"要不要自动切换标签页",它们是分开写的,没有共用同一份代码——这在工程上不算特别优雅,但功能上够用。

---

### 第三步：代码到底是在哪儿"跑"起来给你看效果的

这是最核心的问题:AI 生成的 HTML/React 代码,是怎么变成你眼前看到的可交互画面的?

**答案:用了一个叫 Sandpack 的第三方工具(属于 CodeSandbox 公司),不是项目自己拿一个简单的 iframe 手写的沙盒。**

Sandpack 本质上就像是把一个"迷你版的在线代码编辑器+浏览器预览"塞进了页面里,它会真的启动一个小型的打包构建流程,把代码编译好,再显示出来。项目里可以确认这行代码([ArtifactPreview.tsx](https://claude.ai/epitaxy/client/src/components/Artifacts/ArtifactPreview.tsx))：

```ts
import { SandpackPreview, SandpackProvider } from '@codesandbox/sandpack-react/unstyled';
```

根据 AI 生成的是纯网页(HTML/SVG)还是 React 组件,项目会选不同的"模板"给 Sandpack 用。比较特殊的是:Mermaid 流程图(一种用文字描述图表的格式)其实**根本没进 Sandpack**,而是走了另一条专门的内联渲染通道直接画出来——虽然代码里把它标成了 React 模板,但实际渲染逃过了这条路。

**这个"沙盒"跑在哪台服务器上?** 默认情况下,如果运维人员没有专门配置(`SANDPACK_BUNDLER_URL` 这个环境变量),它会去连 CodeSandbox 公司自己在网上托管的服务器来完成编译。也就是说,**默认部署下,你的代码预览其实经过了一个第三方公司的服务器**,不是完全在自己公司内部封闭运行——这一点值得留意,如果你的公司对数据出境/第三方依赖比较敏感,这是需要手动配置改掉的默认行为。

---

### 第四步：AI 用到 Tailwind、Recharts 这些库,是怎么"塞"进沙盒的

AI 生成代码时经常会 `import` 一些常用的库,比如画图表用 Recharts、做界面动效用 Radix UI。这些库不是运行时现查现下的,而是**项目组提前写好了一份"标准依赖清单"**([utils/artifacts.ts](https://claude.ai/epitaxy/client/src/utils/artifacts.ts)),把一堆库名和固定版本号(比如 `recharts@2.12.7`)硬编码在代码里,每次开启沙盒时都无脑塞给 Sandpack,让它提前装好。

比较特别的是 **Tailwind(一个很流行的 CSS 框架)不是走"库依赖"这条路,而是直接用一个 `<script>` 标签从网上的 CDN(`cdn.tailwindcss.com`)加载**——跟系统提示词里告诉 AI"外部脚本只能从另一个 CDN(cdnjs.cloudflare.com)加载"这句话,其实**并不完全一致**,算是提示词文案和实际系统行为之间的一处小小的"说的和做的不一样"。

如果 AI 生成的代码 `import` 了一个清单之外、系统没准备的库呢?**代码里没有任何"友好提示、自动降级"的处理逻辑**——它会直接交给 Sandpack 自己去尝试安装,失败了就是失败了,用户看到的可能是个不太好懂的报错,而不是"哦这个库暂不支持"这种明确提示。

---

### 第五步：几个让人担心的"边缘情况",到底处理没处理

这部分我是带着挑刺的心态去查代码的,以下是真实结论(不是我猜的):

- **代码还没说完(没闭合)会怎样?** 没有专门的"等说完再显示"的保护机制。理论上,不完整的代码可能就直接被扔进沙盒尝试渲染或编译了。
- **AI 生成了死循环(`while(true)`)会不会把浏览器卡死?** 项目自己的代码里**完全没有**超时保护、强制终止之类的机制。是不是会卡死,完全取决于 Sandpack 这个第三方工具本身有没有做隔离防护——项目组自己什么都没加。
- **有没有 XSS(跨站脚本攻击)风险?** 项目自己的前端代码里,**一次也没有**手动给 iframe 设置那个用来限制权限的 `sandbox` 安全属性——这个属性(如果存在)完全是 Sandpack 内部自己加的,项目没有主动加固这一层。另外,整个网站级别的安全策略(CSP)**默认是关闭的**,需要运维手动打开才生效,而且打开后默认规则也相当宽松,几乎允许任何 HTTPS 网站被当成 iframe 来源,并没有专门只允许 CodeSandbox 这类信任的域名。

---

### 第六步：这套设计有哪些做得不错的地方

- 把"判断代码块有没有说完"和"怎么把内容显示出来"这两件事拆开处理,互不干扰,一个出问题不会连带另一个也崩。
- 给每个 Artifact 生成一个由"标识符+类型+标题+消息ID"拼起来的唯一编号,同一条消息里反复更新同一个 Artifact 时会自动覆盖旧的,不会越堆越多——设计很朴素但够用,不需要一套复杂的版本管理系统。
- 沙盒服务器地址允许自己配置,给愿意自建、不想依赖第三方公司服务器的公司留了一个口子。

---

### 如果我要自己重新做一个更"生产级"的版本,该往哪几个方向改

1. 前端和后端各自维护了一套解析同一种格式的代码,应该统一成一份,两边共用,减少以后改一处漏改另一处的风险。
2. 别默认依赖第三方公司的服务器跑代码,应该强制自己搭建,或者换成更彻底的隔离方案(比如 WebContainers 这种能在浏览器里跑出一个完整的、进程级隔离的小型系统)。
3. 给沙盒加真正的资源限制:执行时间上限、内存上限,并在界面上给用户一个明确的"停止运行"按钮,而不是把这一切交给第三方工具默默处理。
4. 生成的代码在真正发给沙盒之前,先检查一下用到的库是不是在支持清单里,如果不在,直接给用户一句人话解释,而不是让它在沙盒内部悄悄报错。
5. 收紧安全策略,把允许当 iframe 来源的网站范围从"几乎所有 HTTPS 网站"改成"只信任自己搭建的那几个域名"。

需要我针对某一部分(比如"沙盒怎么真正防止死循环"或者"Tailwind 那处提示词和实际不一致的地方")再挑出具体代码逐行讲吗？

---
# AI解读
这份报告是一份非常专业的**“源码级”体检报告**，主要是对 LibreChat 的代码预览功能（Artifacts）进行了彻底的拆解。里面充满了大量的程序员黑话（比如 AST、Recoil、Sandpack 等）。

为了让你看得轻松，我把这些技术黑话全部翻译成了**大白话和打比方**。我们可以把 LibreChat 想象成一个**“全自动厨房”**，AI 是厨师，Artifacts 预览面板就是“试吃餐厅”。

以下是这份报告的通俗详细解读：

---

### 一、 核心流程：AI 写的代码，是怎么跑到右侧预览的？

当 AI 开始写代码时，系统主要做了以下几件事：

1. **暗号识别（支持哪些类型）：**
   系统规定 AI 只能生成特定类型的产物，比如：网页（HTML）、矢量图（SVG）、流程图（Mermaid）或交互页面（React）。
2. **前端怎么把代码“抠”出来？（非常巧妙的设计）**
   一般人以为，网页是靠简单的“查找替换”把代码切出来的。但实际上，LibreChat 用了更高级的做法：
   * **第一套班底（结构解析员）**：它用了一套专业的文本排版工具（类似于把一本书拆解成目录、章节），精准地把 AI 生成的“代码块”提取出来，存到临时仓库里。
   * **第二套班底（盯梢保安）**：同时，还有一个独立运行的“扫描器”，它什么都不干，就一行一行地盯着 AI 吐出来的字。一旦它看到 AI 写下了“代码结束”的符号，它就立刻按下开关，把你的网页画面**自动切换到右侧的“预览（Preview）”页面**。
3. **送进“安全屋”运行（装载沙盒）**：
   提取出来的代码不能直接在聊天网页上跑（会把网页搞崩溃）。系统会把这些代码送进一个叫 **Sandpack** 的“安全屋（沙盒）”里运行。如果是流程图，就用画图工具直接画出来；如果是网页，就在沙盒里跑。

---

### 二、 代码在哪跑？能用什么工具？（沙盒与依赖）

这部分揭示了系统背后的“外部依赖”，也就是**它并没有我们想象的那么独立**。

1. **用的是别人的“安全屋”**：
   LibreChat 并没有自己研发运行代码的沙盒，而是直接拿了第三方公司（CodeSandbox）的现成开源工具（`@codesandbox/sandpack-react`）来用。
2. **定死的“工具箱”**：
   如果 AI 写的代码需要用到画图、日历、图标等工具库（程序员叫“依赖库”），系统会怎么做？系统早就给 AI 准备好了一个**写死的、固定版本的工具箱**（比如固定版本的 React、图表库 Recharts 等）。
3. **⚠️ 最大的隐患（代码其实送到了外网编译）**：
   如果你自己部署了 LibreChat，但没有专门去改配置文件，那么**沙盒里运行的代码，实际上会被悄悄送到 CodeSandbox（第三方公司）的官方服务器上去编译**，然后再传回你的网页显示。这意味着，如果不做特殊设置，你的私有化部署其实极度依赖外部网络和第三方服务。

---

### 三、 系统目前存在的“坑”与安全隐患（脆弱点）

原作者翻阅源码后，指出了目前 LibreChat 这个功能比较“糙”的四个地方：

1. **心急吃不了热豆腐（没写完就硬跑）**：
   AI 还在一行行写代码，还没写完呢，系统就把半截代码丢进沙盒里去尝试运行了。**系统没有设置“等代码全写完再运行”的门槛**，这会导致在流式输出的过程中，沙盒可能会不停地报错。
2. **遇到“死循环”会卡死整个浏览器**：
   如果 AI 脑子抽风，写了一个 `while(true)` 的死循环代码。由于 LibreChat **没有做任何超时强退、内存限制或急刹车机制**，这块代码会在沙盒里一直跑，理论上可能会把你当前的网页卡死。
3. **找不到工具就“装死”**：
   如果 AI 调用的某个工具不在刚才说的“固定工具箱”里，代码会运行失败。但是，LibreChat **没有设计友好的报错提示**，沙盒里面白屏了或者报错了，外面根本不知道发生了什么。
4. **安全防线大门敞开（XSS风险）**：
   为了防止恶意代码攻击，网页一般会有安全策略（CSP）。但作者发现，LibreChat 默认把安全防线的门开得特别大（允许加载几乎所有 HTTPS 的东西），甚至默认情况下，这套安全防线压根就是**关闭**的。这就带来了一定的安全隐患。

---

### 四、 架构设计得好的地方（优点）

虽然有坑，但作者也表扬了几个设计得很聪明的地方：

1. **分工明确，互不干扰**：刚才提到的“解析代码”和“自动切换预览画面”是两拨人独立干的，哪怕一个卡住了，另一个也不会让整个网页崩溃。
2. **聪明的覆盖更新**：如果你让 AI 修改刚才写的代码，系统不会重新给你刷一大堆新的聊天记录，而是利用简单的标识符，**原地覆盖**旧代码。又轻量又干净。
3. **留了“逃生通道”**：虽然默认依赖第三方的编译服务器，但源码里预留了配置接口。有实力的企业可以配上自己的服务器，彻底摆脱对外部的依赖。
4. **修改文本很安全**：当后台需要编辑代码文本时，它采用的是“精准查找替换”，而不是把整段话推翻重写，这样避免了不小心把其他聊天记录搞丢的风险。

---

### 五、 专家给出的“重构与改进建议”

基于上面的分析，原作者给 LibreChat 的开发者（或者想做企业级二开的团队）提出了 6 条非常中肯的改进建议：

1. **统一工具**：别再用两套不同的方法去扫描文本了，前后端应该统一标准，省时省力。
2. **切断对外网服务器的依赖**：既然要做企业级的私有化部署，就彻底改用可以在本地浏览器里完全离线运行的技术（比如 WebContainers），并把安全门关紧。
3. **加上“急刹车”按钮**：必须给代码运行加上时间限制和内存限制。在界面上做一个“停止运行”的按钮，别让恶意代码卡死系统。
4. **友好的报错提示**：在把代码丢给沙盒之前，先扫描一遍，如果发现 AI 用了没见过的工具，直接弹窗用大白话告诉用户：“缺少某某工具，运行失败”。
5. **等代码写完再运行**：加个判断，等括号配对了、代码写完整了再展示预览画面，别着急忙慌地展示半成品。
6. **清理重复代码**：源码里有几个地方写着一模一样的 AI 提示词，应该合并成一个，方便以后修改。

---

**一句话总结这份报告：**
LibreChat 的代码预览功能用了很多巧妙的方法，体验很棒。但它目前的底层实现有些**过度依赖第三方工具**，且缺乏**防备极端情况（死循环、缺工具、半截代码）的保护机制**。如果要在企业里正儿八经地用，必须按照第 5 部分的建议进行一波“大修”和加固。