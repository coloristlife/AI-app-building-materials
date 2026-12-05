https://github.com/topoteretes/cognee-integrations
- **包含的实战子项目**:
    
    - cognee-integration-langgraph / cognee-integration-crewai：展示如何让 LangGraph 或 CrewAI 中的智能体在多轮节点图中调用 Cognee 存取图谱记忆。
        
    - **聊天机器人后台**：包含了接入 **Slack** (cognee-integration-slack) 和 **Telegram** 的完整机器人代码，实现了“群聊上下文记忆”和“按需回忆”。
        
    - **第二大脑个人助手**：cognee-integration-second-brain 跨平台的个人记忆助手实现。
        
    - **VS Code 扩展插件**：cognee-vscode 让大模型读取并记住你的代码库结构

https://github.com/topoteretes/cognee/blob/main/examples/demos/company_brain_demo.py

https://github.com/samarth-chawla/cognee-project
- **这是什么**：一个**“拥有长期记忆的 AI 面试官”**系统[[1](https://www.google.com/url?sa=E&q=https%3A%2F%2Fvertexaisearch.cloud.google.com%2Fgrounding-api-redirect%2FAUZIYQGEralUUTSk_msXCt7I4j1kSzeFPTBO_CSiK9W8f16v5F5KJOtheLRnZtsckUaD1508-iSCxCrUT4jHJhwixHE4z3XV1PAsmy3-kIESySDVYA54gA6526eckGOfMbwIyfH30TGMsdc%3D)]。
    
- **技术栈**：Next.js + Prisma + PostgreSQL + Clerk (认证) + Deepgram (语音) + Cognee。
    
- **看点**：它展示了如何在完整的 SaaS 架构中调用 Cognee。系统会记住候选人历次面试的回答、知识盲点，并在下一次语音面试时动态调整问题。它的架构设计中，严格通过 services/cognee.service.ts 封装调用，非常规范。

调用的cognee的接口 ： cognee.service.ts
* data-plane calls — all remember / recall / improve / forget go here.


https://github.com/ScrapeGraphAI/Scrapegraph-ai
https://scrapegraphai.com/blog/scrapegraphai-cognee

**ScrapeGraphAI 结合项目**: （通常位于 cognee-community 库下）

- **看点**：展示了如何用 ScrapeGraphAI 爬取整个网站的网页，然后无缝交给 Cognee 的 cognify 管道，自动把全站网页提炼成可视化的知识图谱


https://github.com/agent0ai/a0-plugins
**Agent Zero 插件**: [agent0ai/a0-plugins](https://www.google.com/url?sa=E&q=https%3A%2F%2Fgithub.com%2Fagent0ai%2Fa0-plugins) 中的 a0_cognee。为 Agent Zero 提供图谱连接的知识保留和语义搜索增强功能