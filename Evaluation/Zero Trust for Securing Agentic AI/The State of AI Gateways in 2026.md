https://www.aklivity.io/state-of-ai-gateways-2026#report
## Evolution of the gateway boundary
![[Pasted image 20261110143059.png]]


### Generation One: The LLM Proxy

The first gateway centralized model connectivity: API keys, proxying, basic logs, simple limits, and one application endpoint. Its boundary was narrow because the application called a model and the gateway governed that call.

### Generation Two: The Multi-Model Gateway

As provider portfolios expanded, gateways added normalization, routing, retries, fallback, load balancing, token accounting, budgets, quotas, caching, and model telemetry. Model access became shared infrastructure rather than repeated application integration.

### Generation Three: The Enterprise AI Gateway

Production use brought identity, authorization, data-loss controls, content safety, policy, audit, networking, self-service access, and organizational cost controls. The gateway became part of enterprise security and governance, not just a developer convenience.

### Generation Four: The Agentic AI Gateway

Agentic systems extend the boundary to MCP tools, APIs, agents, and data. Microsoft now describes governance across models, MCP servers, and A2A APIs; Google exposes existing APIs as MCP tools through Apigee; and Envoy AI Gateway combines multi-provider LLM access with tool routing, filtering, authorization, and observability.

The center of gravity is moving from **governing the model request** to **governing the agent interaction**.


## The 2026 AI gateway taxonomy
![[Pasted image 20261110143250.png]]

### LLM Gateways

LLM gateways center on provider abstraction, routing, resilience, token and spend controls, caching, guardrails, and model telemetry. Their natural unit of control is the model request. They remain valuable for heterogeneous model estates, but their design assumes that the primary governed resource is a model.

### API Gateways Extended for AI

API-management platforms begin with identity, authorization, traffic policy, lifecycle management, networking, portals, and observability. Microsoft, Google, and Kong are extending those foundations to models, MCP, and agent traffic. The open question is whether request-oriented API abstractions can fully represent tool discovery, delegated authority, long-running activity, and agent-to-agent interaction.

### Cloud and Edge AI Gateways

Cloud and edge platforms emphasize routing, availability, caching, resilience, latency, telemetry, and cost control. They are strong operational control points for inference, though their eventual role in governing broader agent actions remains unsettled.

### MCP and Agent Gateways

This newer lineage begins with tool and agent connectivity. Arcade federates MCP tools while connecting access to end-user identity and downstream OAuth. Agentgateway proposes one data plane for HTTP, gRPC, LLM, MCP, and A2A traffic. Its premise is simple: **the agent is the new client**.