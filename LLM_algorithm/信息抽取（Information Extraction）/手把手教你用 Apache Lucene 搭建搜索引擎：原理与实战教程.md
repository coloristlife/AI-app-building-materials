https://datawarrior.medium.com/building-a-search-engine-lucene-tutorial-a515e3bfb44b

> **作者**：Nikola Milosevic (Data Warrior)  
> **发布日期**：2020年11月13日  

自从 Google 彻底融入我们的日常生活，甚至让“Googling”成了“搜索”的代名词之后，自己动手做一个搜索引擎就被视为一件非常酷的事情。在我的职业生涯中，我已经和搜索引擎打过好几次交道。我甚至还曾在一家“看似”在研发搜索引擎的公司工作过——不过我在那里只待了一个月，因为很快就发现他们对这件事其实并不算认真。

我拥有文本挖掘方面的背景，后来在研究过程中，我也走到了必须自己搭建一个搜索引擎的阶段。由于目前市面上已经有不少成熟的搜索引擎库，从零开始造轮子并不常见，而其中最著名的开源库之一就是 Apache Lucene。在本文中，我将演示如何使用 Lucene 搭建一个简单的搜索引擎。我希望能采取一种平衡的讲述方式：既把核心原理解释清楚，又不至于陷入过于晦涩的技术细节。

---

## 一、搜索引擎的基础概念

从本质上讲，搜索引擎是一套软件系统，它能够以简单且高效的方式，帮助用户从庞大的文档集合（即“数据存储”）中找出最相关的文档。这种从数据存储中寻找正确信息的过程，在专业术语上称为**信息检索**。

这里所说的“数据存储”，指的是存放着各类含信息文档的载体。它可以是一块存有 PDF、TXT 和 Word 文档的硬盘，也可以是关系型或非关系型数据库，或者是包含海量网页的网络。

需要注意的是，**信息检索**与**信息抽取**并不相同：
* **信息检索** Information retrieval：核心目标是帮用户找到“正确的文档”，之后用户需要自己去阅读该文档，从中寻找感兴趣的内容。
* **信息抽取** Information extraction：核心目标是直接把信息提取出来，精准定位用户正在寻找的那一段具体内容，这样用户无需阅读整篇文档，甚至不用打开文档就能找到答案。

不过，我们其实有一种方法可以借助信息检索技术来实现“信息抽取式”的搜索，本文后面也会展示我是如何在一定程度上做到这一点的。

---

## 二、信息检索 Information retrieval的核心算法基础

为了在文档集合中找出最相关的文档，搜索引擎（或信息检索系统）会用到一些非常巧妙的数据结构与算法。让我们先从直觉出发，探讨一下搜索引擎可能是如何工作的：究竟是什么区分了“相关文档”与“不相关文档”？

按照直觉，判断标准首先在于文档**是否提及**以及**提及了多少次**用户搜索的词项。这正是信息检索领域最早使用的算法之一，称为**词频算法**（简称 TF 算法）。

### 1. 词频算法（TF）

在词频算法中，系统会为每篇文档建立一张词频表。在词频表里，文档中出现的每一个词都会对应一个数字，用来记录它在该文档中出现的次数。例如，如果“example”这个词在某篇文档中出现了 3 次，那么它的词频就是 3。

除此之外，词频计算还有一些常用的调整变体：
* **布尔频率**：如果词项 `t` 出现在文档 `d` 中，则 `tf(t,d) = 1`，否则为 `0`。
* **对数缩放频率**：`tf(t,d) = log(f(t,d) + 1)`。
* **增强频率**：用于防止评分偏向较长的文档，例如用原始词频除以该文档中任意词项的最大原始词频。
	$$\mathrm{tf}(t, d) = 0.5 + \frac{0.5 \times \mathrm{f}(t, d)}{\max\{\mathrm{f}(w, d) : w \in d\}}$$

然而，虽然这套方法在某些情况下能给出相当不错的结果，但在另一些场景下却会失效。举例来说，如果用户的搜索查询中包含了一个极其常见的词，几乎所有文档都会包含它，这就意味着系统会认为所有文档都“相关”。而且当一个查询包含多个词时，其中不常出现的词往往比常见词更重要；但因为常见词本身的出现频率远高于罕见词，单纯按词频计算就会让常见词占据过大的权重。

### 2. 词频-逆文档频率（TF-IDF）

为了解决上述问题，人们引入了一种新算法，称为**词频-逆文档频率**（简称 TF-IDF frequency-inverse document frequency ）。该算法会为查询中出现频率较低的词赋予更高的权重，并综合考虑词在单篇文档中的频率以及该词在所有文档中的普遍程度来对文档进行排序。


我们已经知道词频是如何计算的了。而**逆文档频率**（简称 IDF）则用于衡量一个词项在整个文档集合中究竟是常见还是稀有。它的计算方式是：用文档总数除以包含该词项的文档数量，然后对所得的商取对数。随后便可据此计算出对应的 TF-IDF 值。
$$\mathrm{tfidf}(t, d, D) = \mathrm{tf}(t, d) \times \mathrm{idf}(t, D)$$

TF-IDF 衡量的是单个文档内的情况，即某个词项相对于某篇文档以及整个文档库而言的权重。但我们该如何衡量哪些文档与搜索查询最相关呢？你可以分别为查询中的每个词以及文档库中的每篇文档计算这些权重，这样虽然能得到还不错的结果，但仍存在一些小问题。而这些问题，可以通过**余弦相似度**度量来解决。

### 3. 余弦相似度

余弦相似度用于衡量内积空间中两个向量之间的相似程度，它计算的是两个向量夹角的余弦值。由于 0° 角的余弦值等于 1，因此如果两个向量的方向一致，它们就是最佳匹配。
$$\mathbf{a} \cdot \mathbf{b} = \|\mathbf{a}\| \|\mathbf{b}\| \cos\theta$$

通过欧几里得点积公式可以推导出两个向量的余弦值。对于两个属性向量 A 和 B，余弦相似度 `cos(θ)` 可以通过它们的点积与向量模长来表示。
$$\mathrm{similarity} = \cos(\theta) = \frac{A \cdot B}{\|A\|\|B\|} = \frac{\sum\limits_{i=1}^{n} A_i \times B_i}{\sqrt{\sum\limits_{i=1}^{n} (A_i)^2} \times \sqrt{\sum\limits_{i=1}^{n} (B_i)^2}}$$

在实际应用中，系统会将用户的查询也看作一篇文档，然后计算“查询的 TF-IDF 值向量”与“数据集中某篇文档的 TF-IDF 值向量”之间的点积。这是目前评估文本相关性最先进的技术之一。

### 4. 进阶微调：索引加权

如果文档的各个部分应该具有相同的权重，那么余弦相似度是一个非常棒的衡量标准。但在现实中，情况并非总是如此。有时候，如果一篇文档的标题与查询更加相似，即便它正文中包含精确搜索词的次数不如另一篇标题不含搜索词的文档多，前者往往也更具相关性。或者在另一些场景下，搜索词出现在摘要、表格等特定位置显得尤为重要。

为了解决这个问题，我们可以把一篇文档的各个部分分别看作独立的文档，然后分别为它们计算 TF-IDF 和余弦相似度。接着，我们可以为每个部分的结果乘以一个系数，从而在搜索结果中提升（Boost）或降低其排名权重。对于每篇完整文档，系统会计算其各个部分余弦相似度的最大值，并将其作为该文档在最终结果中的整体相似度。这个过程被称为**索引加权** index boosting 。

听起来是不是有点复杂？确实有一点。尤其是这些系统还需要运行得非常快且高度优化，底层往往会用到一些特殊的文件结构和数据结构来优化索引。幸运的是，现在已经有一些现成的框架把这些复杂工作全都实现好了，程序员只需要专注于真正重要的业务逻辑即可。在这些框架中，最受欢迎的大概就是由 Apache 基金会支持的 Apache Lucene 了。

---

## 三、基于 Lucene 框架的实战代码解析

算法背景知识就讲到这里——了解这些非常重要，因为你不可能在完全不知道原理的情况下写出一个搜索引擎。接下来，让我们聊聊代码实现。

Apache Lucene 是一个自由、开源的信息检索软件库，最初由 Doug Cutting 使用 Java 语言创建，目前由 Apache 软件基金会提供支持，并在 Apache 软件许可证下发布。下面我将讲解一段我为自己的研究项目所编写的代码，该研究旨在从 PMC（PubMedCentral）的表格中进行信息抽取。在此之前，我已经写了另一个软件，用来从 PubMedCentral 的临床生物医学文献中提取表格，并将原本简单的表格拆分成“每份文档只包含一个单元格”的独立文档。

我这个搜索引擎的完整项目代码可以在 GitHub 上找到（`https://github.com/nikolamilosevic86/LuceneCellSearch`）。不过需要说明的是，本文所写的内容反映的是截至 2014 年 4 月 24 日的项目状态；由于这是一个持续推进中的项目，GitHub 上的代码后续可能会有所变动。

### 1. 数据准备：XML 文档结构示例

在我的数据存储中，一个典型的文档是一个如下所示的 XML 文件：

```xml
<?xml version=”1.0″ encoding=”UTF-8″ standalone=”no”?>

<information>

<attribute>Gas mixture;PaO2/FiO2;50%/50% Heliox</attribute>

<value>267 ± 95</value>

<tableName>Statistical analysis of the changes in ventilation and oxygenation with changes in gas mixture in 10 infants with bronchiolitis who were on mechanical ventilation</tableName>

<tableFooter>Values are expressed as mean ± standard deviation. Two-factor, repeated-measures analysis of variance found no statistically significant difference between the mean values for PaCO2, PaO2/FiO2, and PaO2/PAO2 for the different gas mixtures (P = 0.93, P = 0.98, and P = 0.96, respectively).</tableFooter>

<DocumentTitle>Helium-oxygen mixture does not improve gas exchange in mechanically ventilated children with bronchiolitis</DocumentTitle>

<PMC>29042</PMC>

</information>
```

可以看到，每份文档都包含多个不同的字段部分，它们在后续将会被用于索引加权。

### 2. 构建索引：`performIndexing` 与 `indexDocs` 方法

文档的索引构建是通过 `performIndexing` 方法完成的：

```java
public static void performIndexing(String docsPath, String indexPath,
			boolean create) {
		final File docDir = new File(docsPath);
		if (!docDir.exists() || !docDir.canRead()) {
			System.out
					.println("Document directory '"
							+ docDir.getAbsolutePath()
							+ "' does not exist or is not readable, please check the path");
			System.exit(1);
		}
		Date start = new Date();
		try {
			System.out.println("Indexing to directory '" + indexPath + "'...");
			Directory dir = FSDirectory.open(new File(indexPath));
			Analyzer analyzer = new StandardAnalyzer(Version.LUCENE_47);
			IndexWriterConfig iwc = new IndexWriterConfig(Version.LUCENE_47,
					analyzer);
			if (create) {
				// Create a new index in the directory, removing any
				// previously indexed documents:
				iwc.setOpenMode(OpenMode.CREATE);
			} else {
				// Add new documents to an existing index:
				iwc.setOpenMode(OpenMode.CREATE_OR_APPEND);
			}
			IndexWriter writer = new IndexWriter(dir, iwc);
			Indexer.indexDocs(writer, docDir);
			writer.close();
			Date end = new Date();
			System.out.println(end.getTime() - start.getTime()
					+ " total milliseconds");
		} catch (IOException e) {
			System.out.println(" caught a " + e.getClass()
					+ "\n with message: " + e.getMessage());
		}
	}
```

在这段代码中，最核心的类是 `IndexWriter`。在当前示例中，它在指定路径的文件目录下创建索引；不过索引也可以创建在数据库等其他数据源之上。真正执行单篇文档索引工作的，是下面提到的 `IndexDoc`（代码中对应 `indexDocs`）方法，这里暂未展开。此外，`Analyzer analyzer = new StandardAnalyzer(Version.LUCENE_47);` 这一行初始化了一个分析器，由它来负责执行标准文本分析动作，并生成所需的 TF-IDF 与余弦相似度计算基础。

接下来我们看实际负责解析和写入文档的 `indexDocs` 方法：

```java
static void indexDocs(IndexWriter writer, File file) throws IOException {
		// do not try to index files that cannot be read
		if (file.canRead()) {
			if (file.isDirectory()) {
				String[] files = file.list();
				// an IO error could occur
				if (files != null) {
					for (int i = 0; i < files.length; i++) {
						indexDocs(writer, new File(file, files[i]));
					}
				}
			} else {
				try {
					// make a new, empty document
					Document doc = new Document();
					// Add the path of the file as a field named "path". Use a
					// field that is indexed (i.e. searchable), but don't
					// tokenize
					// the field into separate words and don't index term
					// frequency
					// or positional information:
					Field pathField = new StringField("path", file.getPath(),
							Field.Store.YES);
					doc.add(pathField);
					// Add the last modified date of the file a field named
					// "modified".
					// Use a LongField that is indexed (i.e. efficiently
					// filterable with
					// NumericRangeFilter). This indexes to milli-second
					// resolution, which
					// is often too fine. You could instead create a number
					// based on
					// year/month/day/hour/minutes/seconds, down the resolution
					// you require.
					// For example the long value 2011021714 would mean
					// February 17, 2011, 2-3 PM.
					doc.add(new LongField("modified", file.lastModified(),
							Field.Store.NO));
					@SuppressWarnings("resource")
					BufferedReader reader = new BufferedReader(new FileReader(
							file.getPath()));
					String line = null;
					String xml = "";
					while ((line = reader.readLine()) != null) {
						if (line.contains("JATS-archivearticle1.dtd")
								|| line.contains("archivearticle.dtd"))
							continue;
						xml += line + '\n';
					}
					String attribute = "";
					String value = "";
					String documentTitle = "";
					String tableTitle = "";
					String tableFooter = "";
					String PMC = "";
					String tableOrder = "";
					try {
						DocumentBuilderFactory factory = DocumentBuilderFactory
								.newInstance();
						factory.setNamespaceAware(true);
						factory.setValidating(false);
						DocumentBuilder builder = factory.newDocumentBuilder();
						InputSource is = new InputSource(new StringReader(xml));
						org.w3c.dom.Document parse = builder.parse(is);
						attribute = parse.getElementsByTagName("attribute")
								.item(0).getTextContent();
						value = parse.getElementsByTagName("value").item(0)
								.getTextContent();
						tableTitle = parse.getElementsByTagName("tableName")
								.item(0).getTextContent();
						tableFooter = parse.getElementsByTagName("tableFooter")
								.item(0).getTextContent();
						documentTitle = parse
								.getElementsByTagName("DocumentTitle").item(0)
								.getTextContent();
						PMC = parse.getElementsByTagName("PMC").item(0)
								.getTextContent();
						tableOrder = parse.getElementsByTagName("tableOrder").item(0)
								.getTextContent();
					} catch (Exception ex) {
						ex.printStackTrace();
					}
					// Add the contents of the file to a field named "contents".
					// Specify a Reader,
					// so that the text of the file is tokenized and indexed,
					// but not stored.
					// Note that FileReader expects the file to be in UTF-8
					// encoding.
					// If that's not the case searching for special characters
					// will fail.
					TextField att = new TextField("attribute", attribute,
							Field.Store.YES);
					att.setBoost(1.1f);
					TextField val = new TextField("value", value,
							Field.Store.YES);
					val.setBoost(1.1f);
					TextField tabname = new TextField("tableName", tableTitle,
							Field.Store.YES);
					tabname.setBoost(1.5f);
					TextField tabfoot = new TextField("tableFooter",
							tableFooter, Field.Store.YES);
					tabfoot.setBoost(1.2f);
					TextField tableOrd = new TextField("tableOrder",
							tableOrder, Field.Store.YES);
					TextField doctitle = new TextField("DocumentTitle",
							documentTitle, Field.Store.YES);
					doctitle.setBoost(1.0f);
					TextField pmc = new TextField("PMC", PMC, Field.Store.YES);
					pmc.setBoost(1.0f);
					doc.add(att);
					doc.add(val);
					doc.add(tabname);
					doc.add(tabfoot);
					doc.add(doctitle);
					doc.add(pmc);
					doc.add(tableOrd);
					if (writer.getConfig().getOpenMode() == OpenMode.CREATE) {
						// New index, so we just add the document (no old
						// document can be there):
						System.out.println("adding " + file);
						writer.addDocument(doc);
					} else {
						// Existing index (an old copy of this document may have
						// been indexed) so
						// we use updateDocument instead to replace the old one
						// matching the exact
						// path, if present:
						System.out.println("updating " + file);
						writer.updateDocument(new Term("path", file.getPath()),
								doc);
					}
			}
		}
	}
```

这一部分代码实际上初始化了索引所需的类，读取了文件并按需计算权重。其中最关键的逻辑在于读取文档内容并为其分配 `Boost`（加权）参数——我们正是在这里决定文档的哪些部分比其他部分拥有更高的权重。

对于希望被当作普通文本进行解析的字段（包括词干提取、停用词过滤等处理），我们将其放入 `TextField` 中；而对于 `path` 路径字段，我们将其放入 `StringField`，这样它就不会经过文本处理算法的分词与分析。同时，这里也使用了默认的英文停用词表。

### 3. 执行搜索：`PerformSearch` 方法

进行搜索时，我们使用另一个名为 `PerformSearch` 的方法：

```java
public static void PerformSearch(String queries, String index,
			String queryString, int repeat, int hitsPerPage, boolean raw,
			String field) throws IOException, ParseException {
		IndexReader reader = DirectoryReader.open(FSDirectory.open(new File(
				index)));
		IndexSearcher searcher = new IndexSearcher(reader);
		// :Post-Release-Update-Version.LUCENE_XY:
		Analyzer analyzer = new StandardAnalyzer(Version.LUCENE_47);
		BufferedReader in = null;
		if (queries != null) {
			in = new BufferedReader(new InputStreamReader(new FileInputStream(
					queries), "UTF-16"));
		} else {
			in = new BufferedReader(new InputStreamReader(System.in, "UTF-16"));
		}
		// :Post-Release-Update-Version.LUCENE_XY:
		MultiFieldQueryParser parser = new MultiFieldQueryParser(
				Version.LUCENE_47, new String[] { "attribute", "value",
						"tableName", "tableFooter", "DocumentTitle" }, analyzer);
		while (true) {
			if (queries == null && queryString == null) { // prompt the user
				System.out.println("Enter query: ");
			}
			String line = queryString != null ? queryString : in.readLine();
			if (line == null || line.length() == -1) {
				break;
			}
			line = line.trim();
			if (line.length() == 0) {
				break;
			}
			Query query = parser.parse(line);
			System.out.println("Searching for: " + query.toString(field));
			if (repeat > 0) { // repeat & time as benchmark
				Date start = new Date();
				for (int i = 0; i < repeat; i++) {
					searcher.search(query, null, 100);
				}
				Date end = new Date();
				System.out.println("Time: " + (end.getTime() - start.getTime())
						+ "ms");
			}
			Searcher.doPagingSearch(in, searcher, query, hitsPerPage, raw,
					queries == null && queryString == null);
			if (queryString != null) {
				break;
			}
		}
		reader.close();
	}
```

在这里，我们传入查询内容以及索引文件所在的位置。因此，索引构建器和搜索接口既可以运行在同一个进程或应用程序中，也可以部署在不同的进程或应用里。同时，我们还可以设置每页显示多少条命中结果等参数。

执行检索的是 `IndexSearcher` 类。我们还需要一个查询解析器；由于我们的文档中包含多个字段，因此这里使用了多字段查询解析器 `MultiQueryParser`（代码中为 `MultiFieldQueryParser`）。不过，真正的检索与结果处理逻辑是在 `doPagingSearch` 方法中完成的。

我对原始的搜索逻辑做了一些修改：在原始实现中，你得到的是“逐篇文档”的结果；但我的搜索逻辑会把指向**同一篇 PMC 文献**且属于**同一张表格**的所有文档（即单元格）汇总在一起。同时，如果有多个文档指向同一篇文献/表格，系统还会给予一定程度的额外加权。最终输出时，只显示文献编号和表格序号等信息。

### 4. 自定义分页与聚合排序：`doPagingSearch` 方法

下面是 `doPagingSearch` 方法的完整代码：

```java
public static void doPagingSearch(BufferedReader in,
			IndexSearcher searcher, Query query, int hitsPerPage, boolean raw,
			boolean interactive) throws IOException {
		// Collect enough docs to show 5000 pages
		TopDocs results = searcher.search(query, 5000 * hitsPerPage);
		ScoreDoc[] hits = results.scoreDocs;
		int numTotalHits = results.totalHits;
		//System.out.println(numTotalHits + " total matching documents");
		int start = 0;
		int end = Math.min(numTotalHits, hitsPerPage);
		while (true) {
			if (end > hits.length) {
				System.out
						.println("Only results 1 - " + hits.length + " of "
								+ numTotalHits
								+ " total matching documents collected.");
				System.out.println("Collect more (y/n) ?");
				String line = in.readLine();
				if (line.length() == 0 || line.charAt(0) == 'n') {
					break;
				}
				hits = searcher.search(query, numTotalHits).scoreDocs;
			}
			HashMap<String,Document> res = new HashMap<String,Document>();
			HashMap<String,ScoreDoc2> scoreres = new HashMap<String,ScoreDoc2>();
			for(ScoreDoc hit : hits)
			{
				Document doc = searcher.doc(hit.doc);
				String pmc = doc.get("PMC");
				String tableOrder = doc.get("tableOrder");
				
				if(res.get(pmc+tableOrder)==null)
				{
					res.put(pmc+tableOrder, doc);
					scoreres.put(pmc+tableOrder, new ScoreDoc2(hit));
				}
				else
				{
					ScoreDoc2 score = (ScoreDoc2) scoreres.get(pmc+tableOrder);
					score.score+=hit.score;
					score.numOfDocs++;
				}
			}
			int k= 0;
			hits = new ScoreDoc[scoreres.size()];
			for (Entry<String, ScoreDoc2> mapEntry : scoreres.entrySet()) {
				hits[k] = mapEntry.getValue();
				hits[k].score = (float) (hits[k].score / (mapEntry.getValue().numOfDocs*0.9));
			    k++;
			}
			System.out.println(k + " total matching documents");
			k = 0;
			List arr =  Arrays.asList(hits);
			Collections.sort(arr, new Comparator() {
				   public int compare(ScoreDoc b1, ScoreDoc b2) {
					   if(b1.score>b2.score) return -1;
					   else return 1;
				   }
				});
			k=0;
			hits = new ScoreDoc[arr.size()];
			for(ScoreDoc ar :arr)
			{
				hits[k] = ar;
				k++;
			}
			end = Math.min(hits.length, start + hitsPerPage);
			for (int i = start; i < end; i++) {
				if (raw) { // output raw format
					System.out.println("doc=" + hits[i].doc + " score="
							+ hits[i].score);
					continue;
				}
				Document doc = searcher.doc(hits[i].doc);
				String path = doc.get("path");
				if (path != null) {
					System.out.println((i + 1) + ". " + path);
					String pmc = doc.get("PMC");
					if(pmc!=null)
					{
						System.out.println("	PMC:"+doc.get("PMC"));
					}
					String tableNo = doc.get("tableOrder");
					if(tableNo!=null)
					{
						System.out.println("	Table:"+doc.get("tableOrder"));
					}
					String title = doc.get("tableName");
					if (title != null) {
						System.out.println("   tableName: " + doc.get("tableName"));
					}
				} else {
					System.out.println((i + 1) + ". "
							+ "No path for this document");
				}
			}
			if (!interactive || end == 0) {
				break;
			}
			if (numTotalHits >= end) {
				boolean quit = false;
				while (true) {
					System.out.print("Press ");
					if (start - hitsPerPage >= 0) {
						System.out.print("(p)revious page, ");
					}
					if (start + hitsPerPage < numTotalHits) {
						System.out.print("(n)ext page, ");
					}
					System.out
							.println("(q)uit or enter number to jump to a page.");
					String line = in.readLine();
					if (line.length() == 0 || line.charAt(0) == 'q') {
						quit = true;
						break;
					}
					if (line.charAt(0) == 'p') {
						start = Math.max(0, start - hitsPerPage);
						break;
					} else if (line.charAt(0) == 'n') {
						if (start + hitsPerPage < numTotalHits) {
							start += hitsPerPage;
						}
						break;
					} else {
						int page = Integer.parseInt(line);
						if ((page - 1) * hitsPerPage < numTotalHits) {
							start = (page - 1) * hitsPerPage;
							break;
						} else {
							System.out.println("No such page");
						}
					}
				}
				if (quit)
					break;
				end = Math.min(numTotalHits, start + hitsPerPage);
			}
		}
	}
```

正如我前面所说，这个方法实现了我基于 TF-IDF 的自定义排序，并统计了有多少个文档指向同一张表格。

在第一版实现中，我只是简单地把同一表格命中的结果得分直接相加，但很快发现这并不是个好主意——因为表格的标题和脚注在每个单元格文档中都是重复出现的。为此，我实现了自己的 `ScoreDoc2` 类，它继承自 `ScoreDoc`，并新增了一个字段用来记录指向同一张表格的文档数量。而在用总分除以文档数量计算最终得分时，我将文档数量乘以了 `0.9`，以此为那些在多个文档（即多个单元格）中都命中了结果的表格提供一点额外的权重加成。

此外，这个函数还会负责把结果打印出来。虽然我演示的这是一个命令行应用程序，但你完全可以把 Lucene 集成到基于 Web 的应用程序中。我编写的这个程序基于当时的最新版本 Lucene 4.7.1 构建。

---

## 四、总结与拓展建议

希望读完本文后，你已经能体会到搭建一个搜索引擎其实可以相对容易。当然，在微调检索结果的排序效果以及开发客户端应用（好吧，其实主要就是一个输入框和一张结果展示表）方面，依然有很多工作可以打磨，这也开启了非常广阔的可能性。说起来，我也正考虑在人生的某个阶段创办一家专注于搜索引擎、信息抽取以及自然语言处理领域的咨询公司。

最后给你一点选型建议：如果你更倾向于直接使用一个开箱即用的成品搜索引擎，那么可以选择 **Solr**，它本身就是基于 Lucene 构建的；而如果你想亲自动手写代码、对搜索进行深度定制，或者哪怕只是像我在这里所做的这样进行局部逻辑改造，**Lucene** 无疑是绝佳的选择。