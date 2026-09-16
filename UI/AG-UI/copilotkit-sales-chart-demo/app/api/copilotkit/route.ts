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
});

export { handler as POST };
