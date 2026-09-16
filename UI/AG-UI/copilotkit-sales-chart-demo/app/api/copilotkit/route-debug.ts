// 后端：Copilot Runtime。
// 这里用 CopilotKit 内置的 BuiltInAgent 直接调用 OpenAI 模型，
// 你不需要自己写 Agent 循环 —— 前端通过 useComponent 注册的工具
// 会被运行时自动转成模型的 tools schema（对应文章里"第一步"）。
import {
  CopilotRuntime,
  createCopilotRuntimeHandler,
  BuiltInAgent,
} from "@copilotkit/runtime/v2";

const runtime = new CopilotRuntime({
  agents: {
    // "default" 是 <CopilotKit> provider 默认连接的 agent 名字。
    default: new BuiltInAgent({ model: "openai/gpt-4o-mini" }),
  },
});

// 用单路由模式：只需要一个 POST /api/copilotkit，
// 不需要 [...slug] 这种 catch-all 路由文件夹。
const handler = createCopilotRuntimeHandler({
  runtime,
  basePath: "/api/copilotkit",
  mode: "single-route",
  hooks: {
    // 调试用:把浏览器 POST 过来的原始请求体打到终端里。
    // 这是唯一能在"我们自己写的代码"里,亲眼确认前端注册的工具
    // (renderSalesChart)真的被打包进了这次请求的地方——
    // SalesChartTool.tsx 和这里之间没有任何直接的函数调用,
    // 是 @copilotkit/react-core 在背后把工具注册表序列化成了
    // AG-UI 协议里 RunAgentInput.tools 这个字段,再通过网络传过来。
    // 想验证的话:发一条聊天消息,然后看这个项目的终端输出,
    // 找 JSON 里的 "tools" 字段,应该能看到 renderSalesChart。
    onRequest: async ({ request }) => {
      try {
        const body = await request.clone().json();
        // 单路由模式下,真正的 AG-UI RunAgentInput 在 body.body 里
        // (外面包了一层 {method, params, body} 的调度信封)。
        const runInput = body?.body ?? body;
        console.log(
          "[debug] 收到的 tools:",
          JSON.stringify(runInput?.tools, null, 2),
        );
      } catch {
        // 不是 JSON body(比如 GET /info)就忽略,不影响正常请求。
      }
    },
  },
});

export { handler as POST };
