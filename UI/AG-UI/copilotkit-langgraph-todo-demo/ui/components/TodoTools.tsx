"use client";

import { useState } from "react";
import { z } from "zod";
import {
  useFrontendTool,
  useHumanInTheLoop,
  ToolCallStatus,
} from "@copilotkit/react-core/v2";

/**
 * 这个组件不渲染待办列表以外的东西,它的主要工作是注册两个工具:
 *
 * 1. addTodo —— useFrontendTool:有 handler,Agent 一调用就立刻执行,
 *    不需要人干预。对应"agent 自己能做的事"。
 * 2. confirmClearTodos —— useHumanInTheLoop:没有 handler,而是
 *    Agent 调用后会卡住(status 变成 Executing),直到用户在 UI 上
 *    点了"确认"或"取消",调用 respond(...) 才会继续。
 *    对应"agent 决定要不要做,但必须由人拍板"。
 *
 * 两者背后走的都是同一条 AG-UI 工具调用协议(TOOL_CALL_START/ARGS/END),
 * 区别只在于:有没有 handler 自动执行,以及要不要等 respond。
 */
export function TodoTools() {
  const [todos, setTodos] = useState<string[]>([]);

  useFrontendTool(
    {
      name: "addTodo",
      description: "Add a new item to the user's todo list.",
      parameters: z.object({
        text: z.string().describe("The todo item text to add"),
      }),
      handler: async ({ text }) => {
        setTodos((prev) => [...prev, text]);
        return `Added "${text}" to the todo list.`;
      },
    },
    [],
  );

  useHumanInTheLoop(
    {
      name: "confirmClearTodos",
      description:
        "Ask the user to confirm before clearing the entire todo list. Call this before actually clearing anything.",
      parameters: z.object({
        itemCount: z.number().describe("How many items are on the list right now"),
      }),
      render: ({ args, status, respond }) => {
        if (status === ToolCallStatus.InProgress) {
          return <div className="loading-skeleton">准备确认框…</div>;
        }

        if (status === ToolCallStatus.Executing && respond) {
          return (
            <div className="confirm-card">
              <p>
                确定要清空全部 {args.itemCount ?? todos.length} 条待办吗?
              </p>
              <button
                className="approve"
                onClick={() => {
                  setTodos([]);
                  respond({ confirmed: true });
                }}
              >
                清空
              </button>
              <button
                className="cancel"
                onClick={() => respond({ confirmed: false })}
              >
                取消
              </button>
            </div>
          );
        }

        return null;
      },
    },
    [todos.length],
  );

  return (
    <div className="todo-card">
      <h4>待办列表({todos.length})</h4>
      {todos.length === 0 ? (
        <p style={{ color: "#888" }}>还没有待办事项</p>
      ) : (
        <ul className="todo-list">
          {todos.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
