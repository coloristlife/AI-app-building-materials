**将 LLM 驱动的多步 Tool Orchestration，转换成 Server-side Deterministic Workflow。**

这是一个合理而且值得采用的 MCP Server 设计模式，尤其适用于企业内部的业务系统集成、Security Review Automation、ITSM、代码仓库管理等场景。

事实上，AWS 在其 MCP Tool Design 指南中明确建议：

- 按照完整的用户工作流组合常用操作。
    
- 如果一个工作流通常需要三次或更多独立 Tool Calls，可以考虑合并成一个工具。
    
- 优先采用确定性执行。
    
- 对于无法用确定性代码轻易实现的复杂动态工作流，再考虑使用 Agent-as-a-Tool。
    

这与你描述的 Composite Tools 思路高度一致。

AWS Prescriptive Guidance

但我建议把你的原始描述调整成下面这个更严谨的技术模型。

## **1. Composite Tools：你的理解基本正确**

先区分两个概念：

- **Atomic Tools**：提供单一、独立的操作能力。
    
- **Composite Tools**：把多个底层操作封装成一个面向业务目标的高层工具。
    

举个例子：

**原子工具模式：LLM 负责整个流程**

**LLM / Agent**

自主决定调用顺序、传递参数、处理返回值

get_user_id

check_inventory

create_order_record

deduct_balance

4 次独立调用，模型负责控制整个执行链

**组合工具模式：Server 负责整个流程**

**LLM / Agent**

**submit****_****complete****_****order**

一个高层 MCP Tool

**MCP Server 内部执行**

1

get_user_id

2

check_inventory

3

create_order_record

4

deduct_balance

LLM 只负责提交业务意图，Server 负责执行工作流

这里有一个重要区别：

**Composite Tool 并不意味着必须把四个底层 MCP Tools 再调用一遍。**

如果这些操作都属于同一个 MCP Server，通常更好的实现是直接调用内部业务函数、Service Layer 或 API Client，而不是让 Server 再通过 MCP 协议调用自己的工具。

例如：

```
async def submit_complete_order(    user_name: str,    item_id: str,    quantity: int):    user = await get_user(user_name)    inventory = await check_inventory(        item_id, quantity    )    if not inventory.available:        raise InsufficientInventory()    async with database.transaction():        order = await create_order(            user.id, item_id, quantity        )        await deduct_balance(            user.id, order.total        )    return {        "order_id": order.id,        "status": "completed"    }
```

这里的 MCP Tool Handler 只是一个入口，真正的工作流由内部程序执行。