

在支持数学公式的 Markdown 渲染器开发中，开发者常常会遇到一个经典痛点：**语法冲突**。LaTeX 公式中频繁使用的下划线 `_` 和星号 `*`，极易被 Markdown 解析器误识别为斜体或加粗标记，进而导致公式渲染崩溃。

很多类似项目的常见做法是使用“占位符替换”：先用正则把 `$$...$$` 抠出来存个占位符，等 Markdown 解析完再塞回来。**但这个项目的实际做法更精巧**：LaTeX 被实现成两个**自定义的 marked 扩展**（`inlineKatex`/`blockKatex`），通过 `marked.use(markedKatexExtension(options))` 注册进 marked 的扩展系统中。`[File: src/lib/utils/marked/katex-extension.ts]`

````
在 LaTeX 数学公式语法和 Markdown 的数学扩展中，$$...$$ 表示“块级数学公式”（Block Math）的定界符（即开头和结尾的标志）。
- $$...$$ 是**块级公式**（大公式，独占一行）。    
- $...$ 是前面提到过的**行内公式**（小公式，直接嵌在文字中间，比如 $a^2+b^2=c^2$）。
````

```typescript
const DELIMITER_LIST = [
  { left: '$$', right: '$$', display: true },
  { left: '$', right: '$', display: false },
  { left: '\\(', right: '\\)', display: false },
  { left: '\\[', right: '\\]', display: true },
  { left: '\\begin{equation}', right: '\\end{equation}', display: true },
  ...
];
```

---

## 一、 为什么公式内的 `_` 和 `*` 不会引发误判？

为什么 LaTeX 公式内的字符不会被误解析？这背后的核心机制是 **Tokenizer 执行优先级**。

marked 的行内词法分析器在扫描到某个位置时，会**先尝试所有注册的自定义 tokenizer**。LaTeX 扩展的 `tokenizer()` 函数会**贪婪地把整个 `$...$` 定界符之间的内容，一次性整体吞成一个原子 token**——包括里面所有的 `_`、`*` 字符——**在 marked 自己内置的斜体/加粗 tokenizer 轮到扫描这个位置之前,这段字符就已经被LaTeX扩展"抢先"消费掉了**。

这种效果在表现上等价于“提前把公式抠出来保护起来”，但它的底层实现手段是通过 **tokenizer 执行优先级** 来完成的，而不是字符串层面的“占位符替换再回填”。

---

## 二、 性能优化的突破口：正则的预编译

在这套机制的背后，隐藏着一段真实的性能踩坑与优化历史。

### 1. 历史教训：曾经的性能瓶颈
在项目的代码注释里，记录着一个很诚实的历史教训：这套正则一开始是每次调用都现场编译的，这直接导致了**“约 87% 的 markdown渲染时间都花在KaTeX的正则编译上”**。

### 2. 核心机制：利用 JS 模块“顶层代码只执行一次”的特性
后来，团队通过利用 JavaScript/TypeScript 模块系统的天然特性——**一个模块文件的“顶层代码”（不包在函数里的那部分），只会在这个模块第一次被 import 的时候执行一次**——成功解决了这个问题。不管这个模块之后被多少个地方引用，打包工具（如 Vite）内部都会缓存这个模块已经执行完的结果，不会重新跑一遍顶层代码。

代码中的具体体现正是：
```javascript
// 第16-20行: 这是“模块顶层代码”（直接写在文件最外层，不在任何函数里）
const ALLOWED_SURROUNDING_CHARS_REGEX = new RegExp(`[${ALLOWED_SURROUNDING_CHARS}]`, 'u');

// 第67行: 同样是模块顶层代码，直接调用函数拿到结果
const { inlineRule, blockRule } = generateRegexRules(DELIMITER_LIST);
```
`[Ref: src/lib/utils/marked/katex-extension.ts:16-20, 67]`

---

## 三、 正则预编译的三步走过程[[#^84aa2c]]

我们可以将这个编译优化过程拆解为三个步骤：

### 第一步：把配置清单变成“文本片段”
```javascript
function generateRegexRules(delimiters) {
    delimiters.forEach((delimiter) => {
        const { left, right, display } = delimiter;
        const escapedLeft = escapeRegex(left);
        const escapedRight = escapeRegex(right);
        if (!display) {
            inlinePatterns.push(`${escapedLeft}((?:\\\\[^]|[^\\\\])+?)${escapedRight}`);
        } else {
            ...
        }
    });
    ...
}
```
`[Ref: src/lib/utils/marked/katex-extension.ts:37-52]`
这一步遍历 `DELIMITER_LIST` 配置表，把每一种定界符翻译成一小段正则表达式的文本片段，分别存入数组中。

### 第二步：执行 `new RegExp(...)` 真正完成编译
```javascript
const inlineRule = new RegExp(`^(${inlinePatterns.join('|')})(?=[${ALLOWED_SURROUNDING_CHARS}]|$)`, 'u');
const blockRule = new RegExp(`^(${blockPatterns.join('|')})(?=[${ALLOWED_SURROUNDING_CHARS}]|$)`, 'u');
```
`[Ref: src/lib/utils/marked/katex-extension.ts:55-62]`
`new RegExp(字符串, 标志位)` 是真正发生“编译”的地方。因为其中用到了诸如 `\p{Script=Han}`（匹配汉字）等复杂的 Unicode 属性转义，JS 引擎需要构建庞大的底层查找表，这一步计算量极其巨大。

### 第三步：存入常量，后续永远只“借用”
```javascript
const { inlineRule, blockRule } = generateRegexRules(DELIMITER_LIST);   // 只在模块加载时跑这一次
...
// 第159行: 在真正解析每一段文字时被调用的函数里
const ruleReg = displayMode ? blockRule : inlineRule;   // 只是“拿现成的”，没有再 new RegExp 一次
```
`[Ref: src/lib/utils/marked/katex-extension.ts:67, 159]`
在真正解析文字的函数内部（如 `katexTokenizer`），每次 marked 词法分析器扫描到可能的位置时，都只是从外层作用域中**读取**现成的 `inlineRule` 或 `blockRule` 常量引用，绝不再触发昂贵的重新编译。

---

## 四、 区分 `blockRule` 与 `inlineRule`

在整个匹配体系中，区分了两种不同形态的规则：

1. **`blockRule`（块级公式）**：
   - 代表独占一行的公式。
   - 常见形式如前后由 `$$` 包裹，或使用 `\[ ... \]`、`\begin{equation} ... \end{equation}`。
2. **`inlineRule`（行内公式）**：
   - 代表镶嵌在普通文本段落中的公式。
   - 常见形式如由单个 `$` 包裹，或使用 `\( ... \)`。

将它们划分为两类正则，能够让解析器在处于不同上下文时，精准选择对应的规则去进行贪婪匹配。

---

## 五、 总结与客观局限性

团队通过“模块加载时预编译一次正则”的方案，成功修复了历史性能大坑，让高频的 Markdown 扫描实现了零编译开销的“借用”。

**但必须客观指出**：这套机制本质上依然是**基于正则表达式的定界符匹配**（只是通过 marked 扩展接口来调用，而不是单独一次预处理扫描），它并非真正意义上的“先用专门的数学表达式解析器识别出完整的 LaTeX 语法树”。

----
没问题，我们把**“第二步（编译）”**和**“第三步（存入常量并借用）”**这两个最容易让人迷糊的概念，用生活中的**“造模具”**和**“用模具压饼干”**来做个极致通俗的对比。

---
# 理解正则预编译的三步走过程

^84aa2c

### 第一步：理解“造模具”（即：`new RegExp(...)` 编译）

想象一下，你要开一家饼干厂，要造一种形状非常复杂的**“特殊饼干模具”**（这个模具就相当于代码里的 `new RegExp` 正则对象）。

*   **为什么要花大代价？**
    因为这个模具上要求有各种微雕、甚至还要能完美切出各种复杂的汉字形状（对应代码里用到的 `\p{Script=Han}` 这种复杂的 Unicode 规则）。
*   **这个过程叫什么？**
    工人师傅（JS 引擎）必须拿着设计图纸，精雕细琢，熔化金属，打造出这个复杂的模具。
*   **特点**：这个**“造模具”**的过程**极其耗时、费力、费机器性能**（也就是“计算量巨大”）。

---

### 第二步：理解“存入常量”（即：把模具放在工作台上）

模具终于千辛万苦造好了。工厂不可能用它做一块饼干，就把这个重工业级别的模具给砸了、回炉重造吧？

*   **怎么做？**
    工厂把这个造好的模具，端过来，**固定在流水线的工作台上**，并给它起了个名字叫**“模具A”**（这就对应代码里的把正则对象赋值给常量：`const inlineRule = new RegExp(...)`）。
*   **这叫“存入常量”**：
    从这一刻起，“模具A”就在那儿放着了，内存里永远记住了这个已经成型的复杂对象。

---

### 第三步：理解“借用”（即：后续零开销的使用）

工厂开工了，成千上万块面团（Markdown 文本）从流水线上流过来。

*   **没有优化的旧代码（每次都要重新造模具）**：
    每来一块面团，工人都要重新画图纸、重新熔化金属、重新造一个新模具，切完一小块面团，就把模具扔掉。结果一整天下来，全厂都在造模具，饼干根本没做几块（**导致 87% 的时间都在重复编译正则**）。
*   **现在的优化代码（存入常量后，反复借用）**：
    面团流过来时，工人**再也不造新模具了**。工人只是顺手把那个固定在工作台上的**“模具A”**拿过来（这就是所谓的“引用常量”），往面团上一压，咔哒，搞定！
*   **为什么是“零开销”？**
    因为模具早就造好了，每次拿过来直接“啪嗒”压一下，几乎不费吹灰之力。

---

### 回到代码里：

```javascript
// 【第二步 + 第三步】：在模块加载时，只做“造模具并固定在工作台上”这 1 次
const inlineRule = new RegExp(...); 
// 这一行执行完：
// 1. 引擎在底层完成了复杂的编译（造好模具）。
// 2. 把这个模具装进了名为 inlineRule 的箱子里（存入常量）。

// ==========================================

// 【后续的使用】：成千上万次解析时，只做“拿来用”
function katexTokenizer(src) {
    // 每次解析 Markdown 文本时，代码走到这里：
    // 它没有写 new RegExp(...)，也没有重新造模具。
    // 它只是写了 inlineRule（从箱子里把现成的模具拿出来），然后去匹配文本。
    const match = inlineRule.exec(src); 
}
```

这就是为什么第三步里，把编译好的正则对象“装进常量”之后，后续的无数次调用都只是**“借用”**——因为**那个极其昂贵的“编译（造模具）”动作，在整个程序生命周期里，从头到尾只被触发了那一次**。这部分内容被你扔掉了吧