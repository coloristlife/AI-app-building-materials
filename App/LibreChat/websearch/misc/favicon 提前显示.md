

基于刚才读到的完整源码,把这处"favicon 提前显示"的优化拆解成具体的实施步骤,每一步都对应确切的代码位置。

## 背景:数据分两个阶段到达前端

先说清楚为什么会有这个问题。一次 Web Search 从后端传到前端,数据到达分两个明显的时间点：

- **第一阶段(快)**:搜索引擎(Serper/SearXNG 等)的原始结果——标题、链接、摘要——几乎是搜索请求一发出就能拿到。数据类型是 `OrganicResult`/`TopStoryResult`,此时**没有** `content`/`highlights` 这些字段。
- **第二阶段(慢,而且慢慢地陆续到达)**:后端要把这些链接逐个丢给 Firecrawl 这类抓取服务去抓正文、再送去重排序,这一步在真正实现里是并行跑的(`webScraper.scrapeMany` 里的 `Promise.all`),但即便并行,里面**最慢的那一个来源**也可能要等好几秒。抓完的来源在类型上会多出 `content`/`highlights`,并且被打上 [packages/data-provider/src/types/web.ts:30](https://claude.ai/epitaxy/packages/data-provider/src/types/web.ts:30) 里定义的 `processed?: boolean` 标记——一个来源被判定为"已处理完"的标志位。

如果前端的逻辑是"等所有来源都 `processed === true` 才显示网站图标",那么用户看到的加载动画就会卡在"正在搜索网络"这行字上,直到最慢的那一个来源抓完为止——哪怕另外 4 个来源半秒钟就抓完了,界面上什么反馈都没有。这就是注释里说的"the agents scrape barrier would otherwise freeze the stack"(如果按抓取完成度来卡,favicon 堆叠会被冻结在那儿)。

## 具体实施步骤

**第一步:把"当前所有已知来源"和"是否已经全部完成"两件事分开算。**

在 [WebSearch.tsx:135-151](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/WebSearch.tsx:135) 有一个 `allSources` 的 `useMemo`,它把当前这条消息(或流式过程中)拿到的所有 `attachments` 里带 `Tools.web_search` 标记的数据,交给 [sources.ts:collectSources()](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/sources.ts:6) 去处理。`collectSources()` 的实现很直白:遍历每个 turn 的 `organic`/`topStories` 数组,**只要这条记录有 `link` 字段就往 `Map` 里塞**(`sourceMap.set(s.link, s)`,[sources.ts:14](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/sources.ts:14))——注意它完全不检查这条记录的 `processed` 字段是不是 `true`。也就是说,**这一步收集到的来源列表,天然就包含"刚拿到链接、还没抓正文"的半成品数据**,不会因为抓取没做完就被过滤掉。

**第二步:用一个独立的"是否已完成"状态,决定要不要清空这份列表,而不是决定要不要收集它。**

[WebSearch.tsx:179-184](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/WebSearch.tsx:179) 定义了 `streamingSources`:

```ts
const streamingSources = useMemo(() => {
  if (complete && !finalizing) {
    return [];
  }
  return allSources;
}, [allSources, complete, finalizing]);
```

这里的判断条件是 `complete`(整个搜索工具调用是否已经彻底结束)和 `finalizing`(是不是"最后一步,正在读结果生成回答"的过渡态)——**这两个状态都是跟"工具调用有没有结束"绑定的,不是跟"这个来源有没有抓取完成"绑定的**。所以只要搜索还在进行(`!complete`),`streamingSources` 就直接等于 `allSources`——**换句话说,不管来源有没有抓完,只要它已经出现在结果里,就立刻能展示**。

**第三步:流式加载态的 UI 直接消费这份"未完成也能展示"的列表。**

[WebSearch.tsx:398-411](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/WebSearch.tsx:398) 是搜索"进行中"这一整块 UI(还没进入 `complete` 分支时渲染这段)：

```tsx
<span className={ROW_GLYPH_SLOT} aria-hidden="true">
  {showSources && <StackedFavicons sources={streamingSources} start={-5} />}
  <Globe className="size-4 shrink-0 text-text-secondary" />
</span>
<span className="tool-status-text shimmer ...">
  {progressText}
</span>
```

`showSources`([WebSearch.tsx:186](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/WebSearch.tsx:186))就是简单的 `streamingSources.length > 0`。一旦第一批搜索结果(哪怕一个来源都还没抓完正文)到达,`showSources` 立刻变 `true`,`StackedFavicons` 组件就会拿着这批"半成品"来源开始渲染小圆图标——**图标本身只需要 `source.link` 去反查域名 favicon,完全不需要 `content`/`highlights` 这些要等抓取完才有的字段**,这正是为什么"提前显示"在技术上可行:favicon 展示所依赖的数据和"抓取是否完成"这件事本来就是两个独立的数据维度。

**第四步:文案随着"是否已经拿到搜索结果"这个信号动态切换,而不是等抓取完成。**

[WebSearch.tsx:190-200](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/WebSearch.tsx:190) 的 `genericProgressText`：

```ts
const genericProgressText = useMemo(() => {
  let text: ProgressKeys = ownTurn !== '0' ? 'com_ui_web_searching_again' : 'com_ui_web_searching';
  if (showSources) {
    text = 'com_ui_web_search_processing';
  }
  if (finalizing) {
    text = 'com_ui_web_search_reading';
  }
  return localize(text);
}, [ownTurn, localize, showSources, finalizing]);
```

这里可以看到状态机的完整节奏:一开始显示"正在搜索"(`com_ui_web_searching`);一旦 `showSources` 变 `true`(也就是第一批结果——即便还没抓完——已经到了),文案立刻切换成"正在处理"(`com_ui_web_search_processing`);等进入 `finalizing`(工具调用整体结束,模型正在读取结果准备作答)才切到"正在阅读"(`com_ui_web_search_reading`)。**这三个阶段的切换全部依赖"有没有收到数据"和"工具调用是否结束"这两个信号,唯独不依赖"每个来源是否都抓完正文"**——这正是绕开"最慢来源拖死加载动画"这个问题的核心手法。

## 一句话总结这套实施思路

它的关键工程决策是:**把"来源列表" 和 "抓取进度" 拆成两条独立的数据流**——`collectSources()` 只要有 `link` 就收进列表(不看 `processed`),而真正决定"要不要把列表清空"的开关只跟"工具调用有没有整体结束"挂钩,不跟"列表里每一项有没有抓完"挂钩。这样,慢来源可以在后台慢慢把 `content`/`highlights` 填进已经在界面上显示的那个 favicon 图标背后,用户完全感知不到某个来源在拖慢进度——UI 只关心"有没有新东西可以展示",不关心"这批东西是不是全部处理完了"。

需要我继续深挖 `complete`/`finalizing` 这两个状态本身是怎么从 `runStepStatus`、`isSubmitting`、`effectiveProgress` 这些输入推导出来的吗?那部分状态机本身也写得相当讲究([WebSearch.tsx:100-120](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/WebSearch.tsx:100))。


---
# AI解读
这段内容解释了 LibreChat 在进行“AI 联网搜索”时，为了让用户感觉**“网页加载得很快”**，在代码里耍的一个非常聪明的**“障眼法（前端优化）”**。

为了让你通俗易懂地理解，我们把 AI 联网搜索比作**“去多个餐厅点外卖”**。

### 背景问题：为什么原来会卡住？

当你让 AI 联网搜索时，数据的获取分为快慢两个阶段：
* **第一阶段（极快）**：系统去百度或谷歌一搜，瞬间拿到了 5 个网页的**标题和网址**（这就好比你瞬间拿到了 5 家餐厅的菜单和名字）。
* **第二阶段（很慢）**：系统派抓取工具（Firecrawl）去这 5 个网页里**一点点“抠”正文内容**（这相当于等这 5 家餐厅真正把菜做好送过来）。因为有的网站快、有的网站慢，系统必须等**最慢**的那家网页也抓取完，这批数据才算真正“处理完毕”（代码里叫 `processed === true`）。

**以前的笨办法**：前端非要等所有网页的正文都抓取完了，才在界面上显示东西。结果就是，哪怕有 4 个网页瞬间就抓完了，只要第 5 个网页卡了 3 秒钟，用户界面上就会一直傻傻地显示“正在搜索...”，让人感觉系统卡死了。

---

### 具体是怎么优化的？（四个拆解步骤）

为了解决这个问题，工程师做了一套“提前显示”的逻辑：

#### 第一步：拿到网址就直接登记，不问菜有没有做好
工程师改了规矩。现在系统一拿到搜索结果，只要看到里面有**网址（link）**，就立刻把它收录进展示名单里。系统**根本不去检查**这个网址里面的正文有没有抓取完（不看 `processed` 字段）。这就好比，只要知道了餐厅名字，就立刻把餐厅的牌子挂出来，不管它的菜做没做好。

#### 第二步：只要任务没结束，名单就一直亮着
这些还没抓完正文的“半成品”网址，会被存入一个专门的列表（`streamingSources`）。这个列表的显示规则是：**只要整个搜索任务没宣布彻底结束，这个列表就一直展示。** 它不管单个网页进度如何，只看大局。

#### 第三步：用半成品数据，提前画出网站小图标（Favicon）
这是最巧妙的一步。用户界面一旦拿到刚才那份“半成品名单”，就立刻开始在屏幕上画出那些**网站的小圆图标（Favicon）**。
为什么能提前画？因为**要显示一个网站的小图标，只需要知道它的“网址”就够了**，根本不需要知道它里面的“正文文字”是什么！所以小图标瞬间就能在界面上弹出来，给用户一种“秒出结果”的丝滑感。此时，慢吞吞的正文抓取还在后台偷偷进行，但用户根本察觉不到。

#### 第四步：根据图标的出现，机智地改变提示文字
为了配合演戏，界面上的提示文字也改得很机智。它不再傻等所有内容抓完，而是：
1. 刚开始搜索：显示 **“正在搜索网络...”**
2. 一旦拿到了网址（哪怕正文没抓完），小图标弹出来了：立马改口显示 **“正在处理...”**
3. 等后台确实把所有正文都抓完了，交给大模型去读了：改口显示 **“正在阅读...”**

---

### 一句话总结

这个优化的核心就是：**把“显示网站图标”和“下载网站正文”这两件事彻底拆开。**
只要拿到了网址，就立刻把图标显示出来安抚用户；至于又长又慢的网页正文，让它在图标背后慢慢下载就行了。这样既不会卡住界面，又能让整个搜索过程显得非常流畅丝滑。