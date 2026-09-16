```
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
```

# 如何理解 ToolCallStatus.Executing

为了让你更容易理解，可以这样区分：
*   **`TOOL_CALL_END`** 是一个 **网络协议事件 (Event)**，它发生在一个“瞬间”。（属于后端 AG-UI 协议）
*   **`ToolCallStatus.Executing`** 是一个 **前端 UI 状态 (State)**，它是一个“持续的过程”。（属于前端 React 状态机）

我们可以把它们放在同一个时间线里，看看它们是如何配合的：

---

### 1. `TOOL_CALL_END`：Agent 告诉前端“我说完了”
在这个 17 种 AG-UI 事件流中，当大模型（Agent）决定调用一个前端工具时，它是以流式（Stream）发送数据的。
*   Agent 发送 `TOOL_CALL_START`（开始调用）
*   Agent 连续发送 `TOOL_CALL_ARGS`（像打字机一样把参数 `{ "co`, `lor":`, ` "red" }` 一点点传过来）
*   Agent 发送 **`TOOL_CALL_END`**

**`TOOL_CALL_END` 的含义是**：大模型已经把这个工具需要的所有参数**全部传输完毕**了。这仅仅是一个网络通讯结束的信号。

### 2. `ToolCallStatus.Executing`：前端说“好的，我正在办”
当你前端的 CopilotKit SDK 接到了上述那个 `TOOL_CALL_END` 信号后，它知道所有的参数都齐了，可以开始干活了。

这时候，CopilotKit 会自动把这个工具调用的 React 状态（State）切换为 **`ToolCallStatus.Executing`**。

在这个状态下，前端正在执行你写的业务逻辑：
*   如果你用的是 `useFrontendTool`，它此时正在运行你的 `handler` 函数去修改网页背景。
*   如果你用的是 `useHumanInTheLoop`，它此时**会一直停留在 `Executing` 状态**，并且在屏幕上弹出一个确认框，静静地等待用户点击“Approve（同意）”或“Reject（拒绝）”。

### 总结：完整的工作流串联

你可以把这个过程想象成“老板（Agent）给员工（前端）派活”：

1. **[网络事件]** 老板打电话给你布置任务细节（`TOOL_CALL_ARGS`）。
2. **[网络事件]** 老板说：“任务交代完了，你去办吧。”并挂断了电话（这就是 **`TOOL_CALL_END`**）。
3. **[前端状态]** 电话挂断后，你开始埋头干活，或者拿着审批单找经理签字（这就是 **`ToolCallStatus.Executing`**，它是一个持续的状态）。
4. **[网络事件]** 你把活干完了，主动给老板回拨电话汇报结果（前端发送 `TOOL_CALL_RESULT` 给 Agent）。
5. **[前端状态]** 这个任务的状态变成了 `ToolCallStatus.Complete`（完成）。

**所以，`TOOL_CALL_END` 是扣动扳机的瞬间，而 `ToolCallStatus.Executing` 是子弹飞行的过程。** 这个区分在调试 `useHumanInTheLoop` 时特别有用，因为你会发现事件早就 `END` 了，但状态会一直卡在 `Executing` 等待人类操作。




# Headless Hook

https://discuss.google.dev/t/integrating-google-adk-agents-with-modern-frontends-using-the-ag-ui-protocol/298415





### [](https://discuss.google.dev/t/integrating-google-adk-agents-with-modern-frontends-using-the-ag-ui-protocol/298415#p-847760-what-exactly-is-ag-ui-2)What exactly is AG-UI?

[**AG-UI** (Agent-User Interaction)](https://docs.ag-ui.com/concepts/events) is an open standard protocol designed to unify how AI agents communicate with user interfaces.

You might see references to “17 events” in some places and “30+” in others. This is because the protocol is evolving rapidly. The “Core 17” cover the essentials—text streaming, tool calls, and state updates. But as agents get smarter, the protocol expands to include things like “Draft Proposals,” “Human-in-the-loop” interruptions, and “Activity Snapshots.”

### [](https://discuss.google.dev/t/integrating-google-adk-agents-with-modern-frontends-using-the-ag-ui-protocol/298415#p-847760-where-does-copilotkit-fit-in-3)Where does CopilotKit fit in?

CopilotKit is a framework built _on top_ of AG-UI. It takes that stream of raw events and gives you:

1. **Rich UI Components:** Pre-built chat bubbles (`<CopilotChat />`) that handle loading states, markdown rendering, and tool calls automatically.
    
2. **Headless Hooks:** Low-level hooks (like `useCopilotChat` or `useAgent`) that give you raw access to the data so you can build _anything_—like the custom debugger you’re about to see.

In CopilotKit v1.5+, you can use the `useAgent` hook to subscribe directly to these events.



## 什么是headless
这段话非常精准地概括了现代前端开发中一个极其流行的高级设计模式：**“Headless（无头）”**。

结合你刚才看到的 `AgentDebugger` 代码，我们把这句话拆开来，用大白话一点点解释：

### 1. 什么是 "Headless (无头)"？
在前端术语里：
*   **"Head (头)"** 指的是**可见的用户界面（UI）**，比如聊天气泡、发送按钮、输入框、CSS 颜色。
*   **"Body (身体)"** 指的是**背后的逻辑和数据**，比如管理 WebSocket 连接、保存聊天记录数组、处理加载状态。

所以，**Headless（无头）的意思是：只给你提供强大的底层逻辑和原始数据，但绝对不替你画任何 UI。界面长什么样，完全由你（开发者）自己写 HTML/CSS 来决定。**

### 2. CopilotKit 中的“有头” vs “无头”

为了让你直观理解，我们做个对比：

*   **“有头”的组件（Prebuilt UI）：**
    比如官方的 `<CopilotChat />` 组件。你只要把这行代码扔进项目里，屏幕上**瞬间就会出现一个跟 ChatGPT 几乎一模一样的聊天窗口**。
    *   *优点：* 极度简单，1分钟集成完毕。
    *   *缺点：* 样式被锁死了。如果你想把这个聊天框改成圆形的，或者想把它做成一个 3D 虚拟人的对话面板，会非常困难，因为 UI 是官方写死的。

*   **“无头”的 Hooks（Headless Hooks，如 `useCopilotChat` 或 `useAgent`）：**
    当你调用 `const { agent } = useAgent()` 时，**屏幕上什么都不会发生，没有任何 UI 出现**。它只是在暗中把底层那 17 种 AG-UI 事件流接通了，然后把**原始数据（Raw data）**交到你手里。
    *   *优点：* 拥有 100% 的终极控制权。

### 3. "Give you raw access to the data so you can build anything"
（给你对数据的原始访问权，让你能构建任何东西）

这半句话完美解释了你上一个问题中提到的那个 `AgentDebugger`（调试器）代码是怎么来的。

*   如果 CopilotKit 只有“有头”组件，那么你收到的数据只能被迫显示为一条普通的聊天消息（比如显示“正在调用工具...”）。
*   但是因为有了 `useAgent` 这个 **Headless Hook**，你拿到了最底层的 `event.delta` 和 `type: "TOOL_CALL_ARGS"` 这样的**原始数据包**。

因为 UI 的控制权在你手里，所以你没有去画一个聊天气泡，而是用这些原始数据画出了一个带有颜色高亮、带有 `JSON.stringify` 原始视图的 **监控面板（GenericEventCard）**。

### 💡 核心总结（一个比喻）

*   **普通的 UI 组件** 就像是**买了一辆组装好的遥控车**。拆开包装就能玩，但你只能把它当车开。
*   **Headless Hooks (如 `useAgent`)** 就像是**买了一套强劲的电机、电池和无线电接收器芯片**（Raw access to data）。虽然它不是一辆现成的车（No UI），但你可以把它装在木板上做成遥控船，或者装在骨架上做成遥控飞机（Build anything）。

CopilotKit 提供 Headless Hooks 的目的，就是为了不限制开发者的想象力，让你不仅能做标准的 AI 聊天框，还能做出 Agent 状态监控大屏、AI 游戏 NPC 对话框，甚至任何你脑洞大开的前端交互。


## 理解useAgent headless Hook

~~~
"use client";

import React, { useState, useEffect } from "react";
import { useAgent } from "@copilotkitnext/react";

export function AgentDebugger() {
  const [events, setEvents] = useState<any[]>([]);
  
  const { agent } = useAgent({
    agentId: "data_science_agent"
  });

  useEffect(() => {
    if (agent) {
        const subscriber = {
            // Catch-all handler for the raw stream
            onEvent: ({ event }: { event: any }) => {
                // Enrich with local timestamp if missing
                const enrichedEvent = { 
                    ...event, 
                    _receivedAt: Date.now() 
                };
                setEvents((prev) => [enrichedEvent, ...prev]); 
            }
        };

        const subscription = agent.subscribe(subscriber);
        return () => subscription.unsubscribe();
    }
  }, [agent]);

  return (
      <div className="flex flex-col gap-2 h-96 overflow-y-auto bg-slate-50 p-4 rounded border">
        {events.map((event, idx) => (
          <GenericEventCard key={event.id || idx} event={event} />
        ))}
      </div>
  );
}
~~~

这段代码之所以能工作，**完全是靠 `useAgent` 这个 Hook 作为“桥梁”支撑起来的。** 

我们可以把这段代码和刚才讲的 Hook 概念结合起来，从以下三个层次来理解它们的关系：

### 1. `useAgent` 是这扇“底层大门”的钥匙
注意看这段代码的这一行：
```javascript
const { agent } = useAgent({
  agentId: "data_science_agent"
});
```
这里的 `useAgent` 就是 CopilotKit 提供的高层 Hook 之一。但在这个场景下，它的作用跟 `useFrontendTool` 不太一样。

*   `useFrontendTool` 像是一个**全自动洗衣机**（你丢进去配置，它自动洗完告诉你）。
*   `useAgent` 在这里像是一个**引擎盖开关**。它返回了一个 `agent` 对象（大模型的底层实例）。你拿到这个对象后，就可以对底层进行精细操作了。

### 2. 从“Hook 声明式”走向了“原生命令式”
拿到 `agent` 对象后，代码进入了 `useEffect`：

```javascript
useEffect(() => {
  if (agent) {
      // 手动订阅底层事件流！
      const subscription = agent.subscribe(subscriber);
      return () => subscription.unsubscribe();
  }
}, [agent]);
```
**这一步非常关键。** 
正常情况下，CopilotKit 的其他 Hook（比如 `useFrontendTool` 或 `useHumanInTheLoop`）**在它们自己的源码内部，就是这样调用 `agent.subscribe()` 的**。它们在内部帮你监听事件、切换 `Executing` 状态，然后暴露给你一个干净的结果。

但是，因为这个作者想要做一个**调试器 (Debugger)**，他需要看到最原始的数据流。所以他利用 `useAgent` 拿到 `agent` 实例后，**自己手动写了 `subscribe` 去监听那 17 种原生的 AG-UI 事件**，然后把每一次微小的变化（比如吐出一个字母的 `event.delta`）塞进 React 的 `useState` 里，渲染到屏幕上。

### 3. 这就是 CopilotKit 架构的“优雅逃生舱”
这段代码完美展示了 CopilotKit 架构的灵活性：

*   **对于 90% 的普通开发者**：你只需要用 `useFrontendTool`，完全不用管 `agent.subscribe` 和 `event.delta`，SDK 会自动帮你处理那 17 种事件。
*   **对于 10% 的高阶玩家（比如写这段 Debugger 代码的作者）**：如果 SDK 封装好的 Hook 满足不了需求，SDK 并没有把路死死堵住。你可以通过 `useAgent` Hook 拿到原始对象，自己写监听逻辑，自己解析底层协议。

### 总结
这段代码**强依赖于 Hook (`useAgent`)**，但它并没有把 Hook 当作“结果”来用，而是把 Hook 当作了**获取底层数据流的“入口”**。这证明了我们在上一个问题里讨论的：`GenericEventCard` 确实是在处理最底层的原生事件流，而 `useAgent` 就是带它进入底层的引路人。