这个问题问到了架构上最容易被搞混的一点——它们是**流水线上两个独立的阶段,天然是配合使用的关系,不是"二选一"**。分开讲清楚区别,再讲清楚它们怎么配合。

## 核心区别:一个"找链接",一个"抓正文"

| |搜索Provider(31个)|抓取引擎(6个)|
|---|---|---|
|回答的问题|"这个关键词,搜出来哪些网页链接相关?"|"给我一个具体的URL,把这个页面的完整正文内容取出来"|
|配置项|`WEB_SEARCH_ENGINE`(单选一个)|`WEB_LOADER_ENGINE`(单选一个)|
|输入|一句搜索关键词|一批URL链接|
|输出|链接+标题+摘要(短短几行字)|完整网页正文(可能几千字)|
|分发函数|`search_web()`|`get_web_loader()`|
|代表实现|Bing/Brave/Tavily/SearXNG/DuckDuckGo...|`SafeWebBaseLoader`(默认)/`SafePlaywrightURLLoader`/...|

## 它们必须配合使用,是流水线的前后两站

```python
search_tasks = [search_web(request, config.WEB_SEARCH_ENGINE, query, user) for query in form_data.queries]
search_results = await asyncio.gather(*search_tasks)
for result in search_results:
    for item in result:
        if item and item.link:
            urls.append(item.link)          # ← 第一阶段(provider)产出的链接
...
loader = get_web_loader(urls, ...)          # ← 第二阶段(抓取引擎)拿第一阶段的产出当输入
docs = await loader.aload()
```

`[Ref: backend/open_webui/routers/retrieval.py:2841-2903]`

**流程是:先用配置好的那一个 provider 拿到一批链接,再用配置好的那一个抓取引擎去把这批链接的正文逐个抓下来**——两者是**前后接力**的关系,不是互相替代的关系。你不能只配置provider不配置抓取引擎(除非走下面说的"跳过"模式),也不能只配置抓取引擎不配置provider(抓取引擎压根不知道该抓哪些URL,它自己不会去"搜索")。

## 有一个例外:可以跳过抓取引擎这一步,只用provider自带的摘要

```python
if config.BYPASS_WEB_SEARCH_WEB_LOADER:
    docs = [
        Document(page_content=result.snippet, metadata={'source': result.link, ...})
        for result in search_results ...
    ]
else:
    loader = get_web_loader(urls, ...)
    ...
```

`[Ref: backend/open_webui/routers/retrieval.py:2876-2898]`

开启 `BYPASS_WEB_SEARCH_WEB_LOADER` 之后,系统**只用搜索引擎自己返回的那几行摘要文字**当作"网页内容",完全不会再触发抓取引擎去真正打开网页——**这是唯一能"只用provider、不用抓取引擎"的模式**,代价是内容非常简略(搜索引擎的摘要通常只有一两句话)。反过来,**抓取引擎永远无法脱离provider单独工作**——它没有"链接从哪来"这个信息源,必须先有provider搜出来的URL列表。

## 一个容易让人困惑的地方:两份列表里有4个名字是重复的

我核对了一下两份清单,`firecrawl`、`tavily`、`microsoft_web_iq`、`external` 这四个名字,**同时出现在31个provider名单和6个抓取引擎名单里**:

- provider清单里的 `elif engine == 'tavily':`(在 `search_web()` 里)——意思是"用Tavily的**搜索API**去找相关链接"。
- 抓取引擎清单里的 `'tavily'`(在 `get_web_loader()` 里,对应 `SafeTavilyLoader`)——意思是"用Tavily的**内容抓取/提取API**去把一个具体URL的正文取出来"。

这两个"tavily"**是两个完全独立的配置项(`WEB_SEARCH_ENGINE` vs `WEB_LOADER_ENGINE`),只是字符串名字撞了**——因为Tavily这家厂商本身同时提供"搜索"和"网页内容抓取"两种API,所以它的名字在两份互相独立的名单里都出现了,不代表这是同一段代码或同一次调用。`firecrawl`/`microsoft_web_iq`/`external` 同理——这几家服务/机制也是既能当"搜索provider"用,也能单独当"抓取引擎"用。

## 举几个具体的组合例子,帮助理解"两者独立可配"这件事

- **Provider=Bing + 抓取引擎=默认(safe_web)**:用Bing搜链接,然后用普通HTTP+BeautifulSoup去抓每个链接的正文——这是最常见、最"省钱"的组合。
- **Provider=SearXNG + 抓取引擎=Playwright**:用自建的SearXNG搜链接,但担心搜到的很多是SPA站点抓不到正文,所以专门把抓取引擎换成能渲染JS的Playwright——两个配置项各自独立调整,互不影响。
- **Provider=Tavily + 抓取引擎=Tavily**:两边都用同一家厂商,可能是因为Tavily自己的内容提取质量比通用的BeautifulSoup方案更好,但这依然是**两次独立的API调用**(一次搜索、一次抓取),不是"配一次Tavily两边都自动用上"。

## 一句话总结

**Provider(31个)负责"用关键词找出相关网页链接",抓取引擎(6个)负责"把这些链接的完整正文抓下来"——两者是流水线上两个独立配置、各自选型的阶段,天然是前后接力配合使用的关系(provider必须有,抓取引擎可以用`BYPASS_WEB_SEARCH_WEB_LOADER`跳过但反过来不行),而不是互斥的二选一;之所以两份清单里有几个名字重复,是因为个别厂商(Tavily/Firecrawl等)同时提供搜索和内容抓取两种独立的API能力,分别被这两个独立的配置轴(`WEB_SEARCH_ENGINE`/`WEB_LOADER_ENGINE`)各自收录了一次。**