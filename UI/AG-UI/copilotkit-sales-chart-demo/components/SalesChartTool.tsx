"use client";

import { z } from "zod";
import { useComponent } from "@copilotkit/react-core/v2";

// 1. 工具的参数 schema —— 对应原文里"给 Agent 看的说明书"。
//    CopilotKit 的 runtime 会自动把这个 schema 转成模型能理解的
//    tool定义,不需要你手写 JSON Schema。
const salesChartSchema = z.object({
  months: z.array(z.string()).describe("月份标签,例如 ['1月','2月','3月']"),
  revenue: z.array(z.number()).describe("对应每个月份的销售额数字"),
});

type SalesChartArgs = z.infer<typeof salesChartSchema>;

function BarChart({ months, revenue }: SalesChartArgs) {
  const max = Math.max(...revenue, 1);
  return (
    <div className="bar-chart">
      {months.map((month, i) => (
        <div className="bar-chart-col" key={month}>
          <div
            className="bar-chart-bar"
            style={{ height: `${(revenue[i] / max) * 100}%` }}
          />
          <span>{month}</span>
          <strong>{revenue[i]}</strong>
        </div>
      ))}
    </div>
  );
}

/**
 * 这是"前端拦截"的核心:
 * useComponent 内部调用 useFrontendTool 注册了一个叫
 * "renderSalesChart" 的工具(所以 Agent 才知道有这个工具存在),
 * 但它不需要你写 handler —— 它只负责把工具参数(args)
 * 转成 props 传给 BarChart 组件。
 *
 * 对应流式阶段:数据还没收全时 status 是 "inProgress",
 * 此时 args 可能不完整,所以要判断一下再渲染。
 */
export function SalesChartTool() {
  useComponent(
    {
      name: "renderSalesChart",
      description:
        "当用户要求查看销售数据 / 销售额趋势时调用此工具来展示柱状图,不要输出纯文字总结。",
      parameters: salesChartSchema,
      render: (props) => {
        const { months, revenue } = props;
        const ready =
          Array.isArray(months) &&
          Array.isArray(revenue) &&
          months.length > 0 &&
          months.length === revenue.length;

        if (!ready) {
          return <div className="loading-skeleton">图表生成中…</div>;
        }

        return (
          <div className="gen-ui-card">
            <h4>为您生成的销售图表</h4>
            <BarChart months={months} revenue={revenue} />
          </div>
        );
      },
    },
    [],
  );

  return null;
}
