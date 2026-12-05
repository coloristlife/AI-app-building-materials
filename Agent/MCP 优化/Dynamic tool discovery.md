Dynamic tool discovery for the **Model Context Protocol (MCP)** addresses a major scaling bottleneck in agentic AI: **context window bloat**. 

When building AI agents connected to multiple MCP servers, registering dozens or hundreds of tools upfront (via static definitions) consumes thousands of tokens just for JSON schemas and descriptions—often before the agent even begins its task. This degrades model accuracy, increases latency, and wastes tokens.

Based on frameworks like the **AWS Prescriptive Guidance for MCP Strategies**, architectural proposals (such as SEP-1821), and production patterns, dynamic tool discovery utilizes several core strategies:

---

### 1. Primary Tool Discovery Approaches

#### A. Static Definition (The Baseline)
* **How it works:** All tool definitions from the MCP server are loaded into the agent's context window during initialization.
* **Trade-offs:** Simple to implement and works well for small environments (1–5 tools). However, it scales poorly; registering 20 tools can easily consume 5,000–10,000 tokens of context.

#### B. Dynamic Discovery / Meta-Tool Routing (On-Demand Loading)
* **How it works:** Instead of loading every tool schema, the agent is initialized with a single **"discovery" or "meta-tool"** (or a lightweight catalog). When an agent needs to perform an action, it first queries the catalog or uses a search/filtering mechanism to pull down only the relevant tool definitions mid-session.
* **Trade-offs:** Keeps context windows exceptionally lean, allowing access to hundreds of backend tools without token exhaustion. It introduces a minor latency overhead due to the extra search step.

#### C. Search Function & Semantic Filtering
* **How it works:** The agent leverages semantic search or pattern-matching capabilities (either natively on an MCP Gateway or via custom middleware) to match user intent against tool descriptions. 
* **Implementation example:** Proposals like **SEP-1821** extend standard `tools/list` capabilities by adding optional query or filtering parameters, enabling servers/gateways to return only subsets matching tags, domains, or semantic intent.
	https://github.com/modelcontextprotocol/modelcontextprotocol/issues/1821
---

### 2. Architectural Patterns for Implementation

* **The MCP Gateway Pattern:** Instead of an agent talking to 10 different local MCP servers directly, it talks to a single centralized gateway (such as Amazon Bedrock AgentCore Gateway, Docker MCP Gateway, or enterprise control planes like Speakeasy). The gateway handles authentication, routing, and dynamic tool aggregation.
* **Server-Side State & Change Notifications:** MCP supports native protocol notifications via `notifications/tools/list_changed`. Servers can dynamically update their exposed tool sets based on context (e.g., hiding admin tools if a user isn't authenticated, or exposing project-specific file tools only when a folder is open). The server pushes these updates, and the agent dynamically adjusts its available tool register.

---

### 3. Best Practices for Design

1. **Preserve the Context Window:** Treat the LLM's context window as a scarce resource. Restrict always-loaded schemas to core utilities, and defer heavy tool sets using lazy-loading discovery patterns.
2. **Keep Parameters Lean:** AWS guidance recommends keeping tool parameter counts around **8 or fewer per tool** to avoid confusing the LLM. Break multi-purpose monolithic tools into granular, single-purpose functions that can be discovered on-demand.
3. **Combine Names and Summaries for Search:** If implementing a tool-search mechanism, ensure your index retains a lightweight footprint (e.g., keeping just the tool name and a one-line summary always-loaded so the agent knows *what* to search for).


# tools:
https://github.com/aurelio-labs/semantic-router


# References
## RAG-MCP: Mitigating Prompt Bloat in LLM Tool Selection via Retrieval-Augmented Generation
https://arxiv.org/html/2505.03275v1