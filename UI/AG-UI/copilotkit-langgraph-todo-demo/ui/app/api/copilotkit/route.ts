// 后端桥:Next.js 这边不跑 LangGraph,LangGraph agent 是单独一个
// Python 进程(见 agent/ 目录,用 `langgraph dev` 启动)。
// CopilotRuntime 只是把请求转发给那个进程,自己不执行任何 agent 逻辑。
import {
  CopilotRuntime,
  createCopilotRuntimeHandler,
} from "@copilotkit/runtime/v2";
import { HttpAgent } from "@ag-ui/client";

// 注意:HttpAgent 只是"指向一个说 AG-UI 协议的 HTTP 地址"，
// 不是 LangGraph 专用的东西——跟之前 BuiltInAgent demo 里的写法
// 是同一个 "agents: {...}" map,只是把 agent 实例换成了指向本地
// LangGraph 进程的 HttpAgent。
//
// 这里的 URL 端口(8000)要和你启动 `langgraph dev` 时用的
// --port 参数一致。如果连不上(Inspector -> Agents 里看不到
// default 这个 agent,或者一直转圈),按下面顺序排查:
//   1. 确认 agent/ 目录下 `langgraph dev --port 8000` 正常跑着,
//      终端没有报错。
//   2. 如果 URL 本身对但连不上,尝试把 URL 换成
//      "http://localhost:8000/todo_agent"(带上 langgraph.json 里
//      注册的 graph 名字)——不同版本的 langgraph-cli 对暴露路径的
//      约定不完全一致。
const runtime = new CopilotRuntime({
  agents: {
    // 用 "default" 这个名字注册,CopilotSidebar/CopilotChat 等预制组件
    // 会自动用它,不需要在前端每处都手动传 agentId。
    default: new HttpAgent({ url: "http://localhost:8000" }),
  },
});

const handler = createCopilotRuntimeHandler({
  runtime,
  basePath: "/api/copilotkit",
  mode: "single-route",
});

export { handler as POST };
