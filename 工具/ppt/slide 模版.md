给 **Claude Code** 用 Slide 模板，有一个很关键的前提：**不要直接把网上下的花哨 `.pptx` 裸文件丢给它**——因为 Claude Code 更擅长写代码（HTML/CSS/Markdown），如果你直接让它硬写复杂 `.pptx` XML，排版很容易错位。

最稳的做法分两条路线，我按**“最推荐的开源模板库”**、**“如果一定要输出 `.pptx` 的方案”**，以及**“一份拿来就能直接喂给 Claude Code 的清爽基准模板”**整理给你：

---

### 一、 最推荐：开源“AI 专属极简 Slide 模板库”（还原度最高）

#### 1. `zarazhangrui/beautiful-html-templates` + `frontend-slides`（强烈推荐）
https://github.com/zarazhangrui/frontend-slides
https://github.com/zarazhangrui/beautiful-html-templates
这是 GitHub 上专门为 Claude Code 等编码 Agent 设计的 HTML 幻灯片模板库（34 套高质量模板，零外部依赖，直接浏览器全屏演示或打印成 PDF），专门治各种“白底紫渐变”的廉价 AI 模板味。

* **里面最清爽、最适合专业汇报的几款模板名**：
  * **`Swiss Modern`**：包豪斯/瑞士国际主义网格风，极度干净的线条、留白和几何排版，适合产品发布、技术或商业方案。
  * **`Cobalt Grid`**：钴蓝 + 高对比结构化网格，非常像头部咨询公司或科技大厂的汇报knowledge-graphs-for-enterprise-ai-a-practical-guide风。
  * **`Electric Studio`**：极简分屏双栏布局，干练专业。
  * **`Soft Editorial` / `Editorial Forest`**：杂志编辑级衬线排版 + 温和米白/森林绿配色，高级又克制，非常适合理念宣讲、年度总结或故事型演示。
* **怎么直接给 Claude Code 用**：
  * **方法 A（装成 Skill 插件）**：在 Claude Code 里依次发送这两条指令安装：
    1. `/plugin marketplace add https://github.com/zarazhangrui/frontend-slides`
    2. `/plugin install frontend-slides@frontend-slides`
  * **方法 B（直接克隆模板库）**：对 Claude Code 说：
    > *“Clone `https://github.com/zarazhangrui/beautiful-html-templates` 并在里面选用 `Swiss Modern`（或 `Cobalt Grid`）模板，严格按仓库里的 `AGENTS.md` 规范，把我的内容做成一套同等风格的 HTML Slides。”*

#### 2. **Slidev**（开发者/极客最爱的 Markdown 极简演示框架）
如果你习惯用 Markdown 维护内容（比如和你的 Obsidian 笔记打通），**Slidev** 配合它的极简主题非常清爽，写完既能网页演示也能导出高清 PDF/PPTX：
* **推荐清爽主题**：
  * **`apple-basic`**：致敬 Apple Keynote 黑白基础风格，大字、极简留白，高级感拉满。 
  https://sli.dev/resources/theme-gallery
  * **`seriph`**：正式且克制的衬线排版风格。
  * **`vercel` / `eloc` / `default`**：高质感极简极客风，非常适合架构汇报与简洁对比。
* **用法**：直接让 Claude Code 在项目里初始化 Slidev 并指定 `theme: apple-basic`（或 `seriph`）即可。

---

### 二、 如果你必须交付可编辑的 `.pptx` 文件

如果客户或团队必须要求交 `.pptx`，不要让 Claude Code 从零画图，建议用 **“极简 `.pptx` 母版 + 母版解析 Skill”** 的组合：

1. **找一套干净的 `.pptx` 母版**：
   * 去 **SlidesCarnival（Minimalist 分类）** 或 **Slidesgo（Clean / Minimalist 分类）** 挑一套**颜色不超过 2 种主色、没有花哨背景装饰、且自带完整母版版式（封面、目录、双栏、图文、数据页）**的免费 `.pptx` 模板。
   https://www.slidescarnival.com/tag/minimalist
	https://slidesgo.com/minimalist
1. **给 Claude Code 装上“读母版”的 Skill**：
   * 安装 **`tristan-mcinnis/pptx-from-layouts-skill`**（放入 `~/.claude/skills/pptx-from-layouts/`，需要 `pip install python-pptx` https://powerpoint.md/skills/pptx-from-layouts-skill.html ），或者搭配 Anthropic 官方的 **`presentations-pptx`** Skill。
   https://www.mdskills.ai/plugins/presentations-pptx
   * **原理**：它会先读取你 `.pptx` 母版里真实的占位符坐标与字体样式，再把你写的 Markdown 大纲精准填进去，**不会破坏原有母版的 Logo、字体和版式**。
	https://powerpoint.md/skills/pptx-from-layouts.html

---

### 三、 拿走即用：一份《极简瑞士网格风》基准模板（直接喂给 Claude Code）

如果你不想折腾 GitHub 仓库，想**现在就试效果**，可以把下面这段代码保存为项目文件夹里的 `template.html`（它专门做了中文字体适配、16:9 锁定视口、极简灰白底色 + 钴蓝点缀 + 4 种核心商务版式，并且**支持在浏览器按 `Ctrl/Cmd + P` 直接无边距导出为标准 16:9 高清 PDF**）：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Clean Executive Slide Template</title>
  <style>
    :root {
      --bg: #F8FAFC;
      --surface: #FFFFFF;
      --text-main: #0F172A;
      --text-muted: #64748B;
      --border: #E2E8F0;
      --accent: #2563EB;
      --accent-soft: #EFF6FF;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", "Inter", sans-serif;
      background: #0F172A;
      color: var(--text-main);
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }

    .deck {
      width: 100vw;
      height: 100vh;
      position: relative;
    }

    .slide {
      position: absolute;
      inset: 0;
      display: none;
      flex-direction: column;
      justify-content: space-between;
      padding: 56px 72px;
      background: var(--bg);
    }

    .slide.active { display: flex; }

    /* 顶部极简页眉 */
    .slide-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--text-muted);
      border-bottom: 1px solid var(--border);
      padding-bottom: 16px;
    }

    .tag {
      color: var(--accent);
      background: var(--accent-soft);
      padding: 4px 10px;
      border-radius: 4px;
      font-weight: 600;
    }

    /* 主内容区 */
    .slide-body {
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 28px;
    }

    h1 { font-size: 54px; font-weight: 700; line-height: 1.18; letter-spacing: -0.02em; }
    h2 { font-size: 36px; font-weight: 700; line-height: 1.25; letter-spacing: -0.015em; }
    p.lead { font-size: 20px; color: var(--text-muted); line-height: 1.6; max-width: 780px; }

    /* 网格与卡片 */
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 32px; }
    .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; }

    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 32px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .card-num { font-size: 40px; font-weight: 700; color: var(--accent); line-height: 1.1; }
    .card-title { font-size: 19px; font-weight: 600; }
    .card-desc { font-size: 15px; color: var(--text-muted); line-height: 1.65; }

    ul.clean-list { list-style: none; display: flex; flex-direction: column; gap: 14px; }
    ul.clean-list li {
      font-size: 17px;
      line-height: 1.6;
      padding-left: 20px;
      position: relative;
    }
    ul.clean-list li::before {
      content: "";
      position: absolute;
      left: 0;
      top: 10px;
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--accent);
    }

    /* 金句高亮页 */
    .quote-box {
      border-left: 4px solid var(--accent);
      padding-left: 36px;
      max-width: 900px;
    }
    .quote-text { font-size: 38px; font-weight: 600; line-height: 1.4; }
    .quote-author { margin-top: 20px; font-size: 16px; color: var(--text-muted); }

    /* 页脚 */
    .slide-footer {
      display: flex;
      justify-content: space-between;
      font-size: 13px;
      color: var(--text-muted);
    }

    /* 打印 / 导出 16:9 PDF 专用 */
    @media print {
      @page { size: 13.333in 7.5in; margin: 0; }
      body { background: none; overflow: visible; }
      .deck { width: auto; height: auto; }
      .slide {
        position: relative;
        display: flex !important;
        width: 13.333in;
        height: 7.5in;
        page-break-after: always;
        break-after: page;
      }
    }
  </style>
</head>
<body>
  <div class="deck">

    <!-- 版式 1：极简封面 -->
    <section class="slide active">
      <div class="slide-header">
        <span>PROJECT PROPOSAL · 2026</span>
        <span class="tag">EXECUTIVE BRIEF</span>
      </div>
      <div class="slide-body">
        <h1>这里放清晰有力的主标题<br />尽量控制在两行以内</h1>
        <p class="lead">用一句话概括本份演示文稿的核心结论或解决的核心问题，保持克制与专业。</p>
      </div>
      <div class="slide-footer">
        <span>汇报人 / 团队名称</span>
        <span>01 / 04</span>
      </div>
    </section>

    <!-- 版式 2：三栏数据 / 核心结论卡 -->
    <section class="slide">
      <div class="slide-header">
        <span>01 · KEY METRICS</span>
        <span>核心概览</span>
      </div>
      <div class="slide-body">
        <h2>用数据或三个核心支柱支撑论点</h2>
        <div class="grid-3">
          <div class="card">
            <div class="card-num">3.2x</div>
            <div class="card-title">关键指标提升</div>
            <div class="card-desc">用 1~2 句精炼文字解释这一指标背后的业务价值与变化原因。</div>
          </div>
          <div class="card">
            <div class="card-num">68%</div>
            <div class="card-title">效率优化比例</div>
            <div class="card-desc">避免堆砌大段文字，每张卡片保持字数均衡、视觉呼吸感一致。</div>
          </div>
          <div class="card">
            <div class="card-num">14天</div>
            <div class="card-title">预计落地周期</div>
            <div class="card-desc">突出明确的交付节点或可衡量的结果，增强汇报可信度。</div>
          </div>
        </div>
      </div>
      <div class="slide-footer">
        <span>PROJECT PROPOSAL</span>
        <span>02 / 04</span>
      </div>
    </section>

    <!-- 版式 3：左右对比 / 结构拆解 -->
    <section class="slide">
      <div class="slide-header">
        <span>02 · COMPARISON</span>
        <span>方案对比</span>
      </div>
      <div class="slide-body">
        <h2>现状痛点与目标方案的清晰对比</h2>
        <div class="grid-2">
          <div class="card">
            <div class="card-title" style="color: var(--text-muted);">现状与挑战</div>
            <ul class="clean-list">
              <li>流程分散在多个工具中，沟通成本高</li>
              <li>缺少统一的数据口径与复盘机制</li>
              <li>重复性手工操作占用核心精力</li>
            </ul>
          </div>
          <div class="card" style="border-color: var(--accent);">
            <div class="card-title" style="color: var(--accent);">改进后方案</div>
            <ul class="clean-list">
              <li>建立单一数据源与标准化工作流</li>
              <li>关键指标自动化追踪，实时暴露瓶颈</li>
              <li>释放团队时间聚焦高价值创意决策</li>
            </ul>
          </div>
        </div>
      </div>
      <div class="slide-footer">
        <span>PROJECT PROPOSAL</span>
        <span>03 / 04</span>
      </div>
    </section>

    <!-- 版式 4：大字金句 / 结语过渡页 -->
    <section class="slide">
      <div class="slide-header">
        <span>03 · TAKEAWAY</span>
        <span>核心结语</span>
      </div>
      <div class="slide-body">
        <div class="quote-box">
          <div class="quote-text">“少即是多。每一页幻灯片只传递一个清晰的观点，剩下的交给留白。”</div>
          <div class="quote-author">—— 下一步行动：确认试点范围 · 本周五前完成启动对齐</div>
        </div>
      </div>
      <div class="slide-footer">
        <span>THANK YOU</span>
        <span>04 / 04</span>
      </div>
    </section>

  </div>

  <script>
    const slides = document.querySelectorAll('.slide');
    let idx = 0;
    function show(n) {
      slides[idx].classList.remove('active');
      idx = (n + slides.length) % slides.length;
      slides[idx].classList.add('active');
    }
    document.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight' || e.key === ' ') show(idx + 1);
      if (e.key === 'ArrowLeft') show(idx - 1);
    });
  </script>
</body>
</html>
```

#### 把它交给 Claude Code 的标准提示词：
把上面保存为 `template.html` 后，直接在 Claude Code 中发送：
> **“请严格阅读当前目录下的 `template.html`，完全复用它的配色变量、字体规范、留白比例、页眉页脚样式和 `@media print` 导出设置。帮我把下面这份内容（粘贴你的文档或大纲）扩写成一套 8~10 页的完整 HTML 演示文稿，保存为 `slides.html`。要求：每页严格不超出 100vh 高度不出现滚动条、重点内容精炼、版式在封面/数据卡/双栏对比/金句页之间合理切换。”**

*(提示：生成 `slides.html` 后，用 Chrome/Edge 打开即可用方向键全屏翻页演示；按 `Ctrl/Cmd + P` -> 选“另存为 PDF”并勾选“背景图形”，就能直接得到一套排版精准的 16:9 高清 PDF 幻灯片。)*