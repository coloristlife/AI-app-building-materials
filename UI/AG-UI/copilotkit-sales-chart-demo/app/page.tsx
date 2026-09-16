"use client";
// 同样的原因:page.tsx 默认也是 Server Component,而这里要直接 import
// @copilotkit/react-core/v2 的 CopilotSidebar。page.tsx 没有像
// layout.tsx 那样的 metadata 导出限制,所以直接标 "use client" 最简单。
import { CopilotSidebar } from "@copilotkit/react-core/v2";
import { SalesChartTool } from "@/components/SalesChartTool";

export default function Page() {
  return (
    <main>
      <h1>销售数据 Demo</h1>
      <p>
        点击右下角聊天图标，问它:"给我看看第一季度的销售额"。
        Agent 会调用 <code>renderSalesChart</code> 工具,
        由前端组件把参数渲染成图表,而不是输出一段文字。
      </p>
      {/* 注册工具 + 渲染器,组件本身不需要显示任何东西 */}
      <SalesChartTool />
      <CopilotSidebar />
    </main>
  );
}
