# CopilotKit + LangGraph(Python)Todo Demo

Next.js + React 前端(CopilotKit v2),配一个独立跑着的 LangGraph Python agent,演示 `useFrontendTool`(真正执行)和 `useHumanInTheLoop`(暂停等人确认)怎么在同一个 agent 里配合使用。

## 目录结构

```
agent/                # LangGraph Python agent,单独一个进程
  langgraph.json
  requirements.txt
  agent.py            # create_agent + CopilotKitMiddleware,自己不注册任何 tools
  .env.example
ui/                    # Next.js 前端
  app/
    api/copilotkit/route.ts   # CopilotRuntime,转发到本地跑着的 agent 进程
    layout.tsx
    page.tsx
  components/
    Providers.tsx
    TodoTools.tsx      # useFrontendTool(addTodo) + useHumanInTheLoop(confirmClearTodos)
```

**为什么是两个独立进程**:LangGraph agent 不是跑在 Next.js 里面的——CopilotKit 官方的架构就是"前端 + Runtime"和"LangGraph agent"分开跑,中间用 AG-UI 协议(HTTP/SSE)通信。`ui/app/api/copilotkit/route.ts` 只是个转发层,自己不执行任何 agent 逻辑。

## 运行步骤(需要两个终端)

### 终端 1:LangGraph agent

```bash
cd agent
python -m venv .venv && source .venv/bin/activate   # 或你习惯的方式
pip install -r requirements.txt
cp .env.example .env   # 填入 OPENAI_API_KEY
langgraph dev --port 8000
```

看到类似 `Uvicorn running on http://0.0.0.0:8000` 就说明起来了。

### 终端 2:Next.js 前端

```bash
cd ui
npm install
npm run dev
```

打开 http://localhost:3000,在聊天框里试:

1. "帮我加一条待办:买咖啡豆" —— 应该立刻出现在待办列表里(`addTodo`,`useFrontendTool`,有 handler,agent 一调用就自动执行)。
2. "把待办清空" —— 应该先弹出一个红色确认框,点"清空"或"取消"之前,agent 会一直等着(`confirmClearTodos`,`useHumanInTheLoop`,没有 handler,靠你点按钮调 `respond(...)` 才继续)。

## 这两个 hook 的核心区别

| | `useFrontendTool` | `useHumanInTheLoop` |
|---|---|---|
| 谁执行 | 你写的 `handler` 函数,自动执行 | 没有 handler,靠用户点 UI 触发 `respond(...)` |
| agent 会不会卡住等 | 不会,`handler` 跑完就继续 | 会,`status` 停在 `Executing` 直到 `respond` 被调用 |
| 适合 | agent 能自己安全做的操作 | 有风险 / 不可逆、需要人拍板的操作 |

两者背后走的是同一套 AG-UI 工具调用协议(`TOOL_CALL_START/ARGS/END`),`useHumanInTheLoop` 本质上是 `useFrontendTool` 的一个特例:内部自动生成了一个"等 respond 被调用才 resolve"的 handler。

## 排查:如果前端连不上 agent

`route.ts` 里用 `HttpAgent({ url: "http://localhost:8000" })` 直接指向本地跑着的 LangGraph 进程。如果打开 Inspector(页面里应该有个按钮)在 Agents 里看不到 agent,或者聊天一直转圈没反应:

1. 确认终端 1 里 `langgraph dev --port 8000` 还在跑,没报错退出。
2. 确认 `agent/.env` 里的 `OPENAI_API_KEY` 填对了。
3. 如果端口和 URL 都对,但还是连不上,尝试把 `route.ts` 里的 URL 换成 `"http://localhost:8000/todo_agent"`(带上 `langgraph.json` 里注册的 graph 名字 `todo_agent`)——不同版本的 `langgraph-cli` 对外暴露路径的约定不完全一样,这是这套 demo 里唯一没能 100% 确认、需要你跑起来后用 Inspector 亲自核实的一处。

## 已知限制

- 两个进程都要手动分别装依赖、分别启动,没有做成一条 `npm run dev` 就全起来(官方 `npx copilotkit@latest create` 脚手架会帮你把这些接好,想要更省事可以直接用那个命令生成项目)。
- Python 依赖(`langgraph-cli`、`copilotkit` 等)需要你本地有 Python 3.10+ 环境。
