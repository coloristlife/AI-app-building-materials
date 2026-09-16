"use client";

import { CopilotSidebar } from "@copilotkit/react-core/v2";
import { TodoTools } from "@/components/TodoTools";

export default function Page() {
  return (
    <main>
      <h1>Todo Agent Demo</h1>
      <p>
        试着跟聊天框说:"帮我加一条待办:买咖啡豆"(会立刻执行,
        对应 <code>useFrontendTool</code>);再说 "把待办清空"(会先弹出
        确认框等你点按钮,对应 <code>useHumanInTheLoop</code>)。
      </p>
      <TodoTools />
      <CopilotSidebar />
    </main>
  );
}
