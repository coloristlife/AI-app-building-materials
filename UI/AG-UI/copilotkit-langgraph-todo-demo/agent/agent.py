"""LangGraph (Python) agent for the todo-list demo.

关键点:这个 graph 自己不注册任何 tools(tools=[])。
真正会被调用的两个工具——addTodo(useFrontendTool)和
confirmClearTodos(useHumanInTheLoop)——都是在前端 React 代码里
用 zod 定义的。CopilotKitMiddleware 会在每一轮对话里,自动把前端
注册的工具 schema 转发给这个 LLM,让模型"看到"它们、决定要不要调用。
这就是为什么这里的 Python 代码里完全找不到 "addTodo" 这几个字——
跟之前聊过的 AG-UI RunAgentInput.tools 是同一套机制。
"""

from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from copilotkit import CopilotKitMiddleware

graph = create_agent(
    model=ChatOpenAI(model="gpt-4o-mini"),
    tools=[],
    middleware=[CopilotKitMiddleware()],
    system_prompt=(
        "You are a helpful todo-list assistant. "
        "When the user asks to add an item, call the addTodo tool. "
        "When the user asks to clear/delete all items, call the "
        "confirmClearTodos tool first and wait for the user's confirmation "
        "before treating the list as cleared."
    ),
)
