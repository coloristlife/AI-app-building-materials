# CopilotKit 销售图表 Demo(可运行版)

对应之前讨论的四个步骤,用 CopilotKit v2(当前官方推荐的 API,v1 的 `useCopilotAction` 已废弃)重写成一个真的能跑起来的 Next.js 项目。

## 目录结构

```
app/
  api/copilotkit/route.ts   # 后端 Copilot Runtime(用官方内置的 BuiltInAgent 直连 OpenAI)
  layout.tsx                 # Server Component,只 import 自己的 Providers,不直接 import CopilotKit
  page.tsx                   # "use client",挂载聊天侧边栏和图表工具
  globals.css
components/
  Providers.tsx                # "use client",真正 import <CopilotKit> 的地方
  SalesChartTool.tsx          # 核心:用 useComponent 注册"渲染型"工具
```

## 运行步骤

1. 安装依赖:

   ```bash
   npm install
   ```

2. 复制 `.env.local.example` 为 `.env.local`,填入你自己的 OpenAI API key:

   ```bash
   cp .env.local.example .env.local
   ```

3. 启动:

   ```bash
   npm run dev
   ```

4. 打开 http://localhost:3000,点右下角聊天图标,输入:

   ```
   给我看看第一季度的销售额,1月2000,2月3500,3月2800
   ```

   Agent 会调用 `renderSalesChart` 工具,页面上直接出现一个柱状图,而不是一段文字。

## 和原来那段示意代码的三个关键差异

1. **`useCopilotAction` → `useComponent`**:v1 的 `useCopilotAction`(只写 `render` 不写 `handler`)已经被官方标记为废弃。v2 里"只注册、只渲染、不执行"的场景由 `useComponent`(内部基于 `useFrontendTool`)负责,你不需要手写 handler,它自动帮你注册好工具定义,LLM 才能"看到"这个工具。
2. **`status` 的判断**:原示意代码里判断 `status === "executing"` 来显示 loading,这是不准的。真实状态是 `"inProgress" | "executing" | "complete"` 三态,参数流式传输、还没收全的阶段是 `"inProgress"`。这个 demo 换成了检查 `months`/`revenue` 数组是否完整来决定要不要显示骨架屏,更稳妥。
3. **后端不是空气**:原来的例子只画了 SSE 事件流,没有真正的后端。这里用 `@copilotkit/runtime` 的 `CopilotRuntime` + `BuiltInAgent` 把一个真的会调用 OpenAI 的后端接了起来,工具 schema 靠 `zod` 定义,由 CopilotKit 自动转换、通过 AG-UI 协议流式传给前端 —— 你不需要自己拼 `TOOL_CALL_ARGS` 事件。

## 已知限制

- 没有配置 OpenAI key 之前,页面能正常打开,但点聊天发消息会报错(后端要真的调用模型)。
- 这里为了减少依赖,图表是纯 CSS 画的柱状图,不是 recharts;真实项目里可以把 `BarChart` 换成任意图表库组件,`useComponent` 的用法不变。

## 故障排查:`export *` in a client boundary

如果 `npm run build`(或 `next dev`)报:

```
Error: It's currently unsupported to use "export *" in a client boundary. Please use named exports instead.
./node_modules/@copilotkit/react-core/dist/v2/index.mjs
```

原因不是你自己的代码写错了,是 `@copilotkit/react-core` 这个包本身的打包方式导致的:它的 `dist/v2/index.mjs` 用 `export * from "./xxx"` 把所有 hooks/组件重新导出,而这些被导出的文件里有标了 `"use client"` 的。

关键在于:这个报错**只在"从 Server Component 直接 import 这个包"时才会触发**。Next.js 只有在跨越 Server→Client 边界时,才需要静态分析出每一个具名导出、生成一份跨界引用清单——而 `export *` 让它没法在编译期知道具体导出了哪些名字,这一步就直接报错。如果这个 import 发生在一个本来就已经是 `"use client"` 的文件里,就不存在"跨界"这件事,Next 不需要生成清单,报错也就不会出现。这是社区里 wagmi、chakra-ui 等库踩到同一个 Next.js 限制([vercel/next.js#49324](https://github.com/vercel/next.js/issues/49324))时公认有效的修复方式([wagmi 讨论区里的验证](https://github.com/wevm/wagmi/discussions/3207))。

之前让你加的 `transpilePackages` 并不能解决这个问题(它解决的是"要不要重新编译这个包的语法",不是"跨边界引用清单怎么生成"),所以留着没关系但不是真正的修复点。真正修复分两处:

1. **新增 `components/Providers.tsx`**(标了 `"use client"`),把 `import { CopilotKit } from "@copilotkit/react-core/v2"` 挪到这个文件里面,导出一个 `Providers` 组件包一层 `<CopilotKit>`。
2. **`app/layout.tsx` 改成 import 这个 `Providers`**,不再直接 import `@copilotkit/react-core/v2`。因为 layout.tsx 要保留 `export const metadata`,不能自己标 `"use client"`,所以必须把真正的 CopilotKit import 移到别的、已经是 client 的文件里。
3. **`app/page.tsx` 直接加上 `"use client"`**:它没有 metadata 导出的限制,直接标 `"use client"` 就能让它对 `CopilotSidebar` 的 import 也躺在 client 边界内部,不再报错。

这三处已经改好了。重新 `npm run dev` 应该就不会再看到这个报错。

如果换了别的 CopilotKit 组件/hook 以后又踩到同样的报错,规律都是一样的:**检查是不是某个 Server Component(没写 `"use client"` 的 `.tsx` 文件)在直接 import `@copilotkit/react-core/v2`**,挪进一个 `"use client"` 文件里(或者直接给那个文件顶部加 `"use client"`,前提是它没有 `metadata` 之类只能在 Server Component 里用的导出)。
