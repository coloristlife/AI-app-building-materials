

## 1. 背景与痛点
在支持数学公式的 Markdown 渲染器中，经常会遇到一个棘手的问题：**语法冲突**。LaTeX 公式中大量使用的下划线 `_`（下标）和星号 `*`（乘法等），很容易被 Markdown 解析器误认作斜体或加粗的标记，从而导致公式渲染破坏。

业界常见的粗暴解法是**“占位符替换”**：在 Markdown 解析前，先用正则表达式把 `$$...$$` 包裹的公式抠出来，替换成毫无意义的占位符；等 Markdown 解析完成后，再把公式塞回去。

但本项目采用了一种更精巧、更原生的实现方式：**利用解析器的 Tokenizer（词法分析器）优先级来解决冲突。**

## 2. 核心方案：Marked 自定义扩展
本项目没有在字符串层面做“替换-回填”的补丁操作，而是直接深入到 Markdown 解析器（`marked` 库）的底层。

具体做法是：将 LaTeX 语法实现为两个**自定义的 marked 扩展**（`inlineKatex` 和 `blockKatex`）。通过 `marked.use(markedKatexExtension(options))` 将其注册进 marked 的扩展系统中。

在代码中 `[文件: src/lib/utils/marked/katex-extension.ts]`，定义了公式的定界符（即公式的开头和结尾标志）：

```typescript
// 支持的 LaTeX 定界符列表
const DELIMITER_LIST = [
  { left: '$$', right: '$$', display: true },           // 块级公式
  { left: '$', right: '$', display: false },            // 行内公式
  { left: '\\(', right: '\\)', display: false },        // 行内公式 (括号)
  { left: '\\[', right: '\\]', display: true },         // 块级公式 (方括号)
  { left: '\\begin{equation}', right: '\\end{equation}', display: true }, // 标准环境
  ...
];
```

## 3. 运行机制：为什么公式内的 `_` 和 `*` 不会被误判？
本方案能成功保护公式的秘诀在于：**Tokenizer 的执行优先级**。

1. **抢先拦截**：当 marked 的行内词法分析器（lexer）扫描文本时，它会**优先**尝试所有注册的“自定义 tokenizer”。
2. **整体吞并（贪婪匹配）**：当扫描到上述列表中的定界符（例如 `$`）时，LaTeX 扩展的 `tokenizer()` 函数会触发。它会**贪婪地**将整个定界符之间的内容（包含里面所有的 `_` 和 `*`）一次性、整体地“吞”下去，打包成一个不可分割的“原子 Token”。
3. **完美避开内置解析**：因为这段文本已经被 LaTeX 扩展“抢先消费”掉了，等轮到 marked 内置的斜体/加粗 tokenizer 工作时，它们根本看不到公式内部的字符。

**总结**：在最终效果上，这等价于“提前把公式保护起来了”，但它的实现手段是优雅的**词法分析优先级控制**，而非丑陋的字符串查找替换。

## 4. 性能优化：一个真实的踩坑记录
在 `src/lib/utils/marked/katex-extension.ts` (第16-20, 67行) 的注释中，记录了一次关键的性能优化：

*   **过去的性能瓶颈**：早期版本中，这套匹配公式的正则表达式是“每次调用、现场编译”的。这导致了一个严重的性能问题——整个 Markdown 渲染过程里，**约 87% 的时间都浪费在了 KaTeX 的正则编译上**。
*   **现在的优化方案**：团队发现了这个坑，将正则编译的动作提前，改为**在模块加载时“预编译”一次**。后续解析直接复用已编译的正则，大幅提升了渲染效率。[[#^7b881d]]

## 5. 方案的客观局限性
虽然这种实现方式比占位符替换高级很多，但我们需要客观看待其技术本质：

这套机制的底层，**依然是基于正则表达式的定界符匹配**（只是将其包装进了 marked 的扩展接口中，免去了额外的预处理扫描步骤）。它并没有真正引入一个“数学表达式解析器”去构建出完整的 LaTeX 语法树（AST）。这意味着它在处理极度复杂的嵌套公式或非常规语法时，可能仍受限于正则表达式的表达能力。



---
现在有了完整的代码,可以逐行讲清楚"只翻译编译一次"具体是怎么做到的。 ^7b881d

## 核心机制:利用 JS 模块系统"模块顶层代码只执行一次"这个特性

```javascript
// 第16-20行:这是"模块顶层代码"(不在任何函数里面,直接写在文件最外层)
const ALLOWED_SURROUNDING_CHARS_REGEX = new RegExp(`[${ALLOWED_SURROUNDING_CHARS}]`, 'u');

// 第67行:同样是模块顶层代码,直接调用函数拿到结果
const { inlineRule, blockRule } = generateRegexRules(DELIMITER_LIST);
```

`[Ref: src/lib/utils/marked/katex-extension.ts:16-20, 67]`

**关键点在于:这两行代码不在任何函数体内部,而是直接写在`.ts`文件的最外层。** 这是JavaScript/TypeScript模块系统的一条基本规则:**一个模块文件的"顶层代码"(不包在函数里的那部分),只会在这个模块第一次被import的时候执行一次**——不管这个模块之后被多少个地方、多少次引用,浏览器/打包工具(Vite)内部都会**缓存这个模块已经执行完的结果**,后续的import只是拿到同一份已经算好的东西,**不会重新跑一遍顶层代码**。

## 具体翻译过程分三步

**第一步:把"简单好读的配置"翻译成"正则表达式片段字符串"**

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

这一步遍历 `DELIMITER_LIST`(那份`$$`/`$`/`\[...\]`这种定界符配置表),把每一种定界符"翻译"成一小段正则表达式的**文本片段**(还只是字符串,不是正则对象),分别塞进 `inlinePatterns`/`blockPatterns` 这两个数组里。

**第二步:把所有片段拼接起来,`new RegExp(...)` 真正"编译"成正则对象——这是最耗性能的一步**

```javascript
const inlineRule = new RegExp(`^(${inlinePatterns.join('|')})(?=[${ALLOWED_SURROUNDING_CHARS}]|$)`, 'u');
const blockRule = new RegExp(`^(${blockPatterns.join('|')})(?=[${ALLOWED_SURROUNDING_CHARS}]|$)`, 'u');
```

`[Ref: src/lib/utils/marked/katex-extension.ts:55-62]`

`new RegExp(字符串, 标志位)` 这个操作,才是真正"编译"发生的地方——JS引擎要把这一大段正则字符串解析成内部可以高效匹配的数据结构。**代码注释里明确说了这一步特别贵**,原因是用了 `\p{Script=Han}`(匹配汉字)、`\p{Script=Hiragana}`(平假名)这类**Unicode属性转义**——引擎要为这些字符范围构建庞大的查找表,这个编译开销远超普通正则。

**第三步:结果存进模块级常量,后面永远只是"引用"这个已经编译好的对象,不再重新编译**

```javascript
const { inlineRule, blockRule } = generateRegexRules(DELIMITER_LIST);   // 只在模块加载时跑这一次
...
// 159行,在真正解析每一段文字时被调用的函数里
const ruleReg = displayMode ? blockRule : inlineRule;   // 只是"拿现成的",没有再 new RegExp 一次
```

`[Ref: src/lib/utils/marked/katex-extension.ts:67, 159]`

第159行这句代码,在**`katexTokenizer`这个真正解析文字的函数内部**,每次marked的词法分析器扫描到一个可能的公式位置,都会跑到这一行——但它做的事情只是"从外层作用域里读出`inlineRule`或`blockRule`这两个变量的值",**这两个变量本身早在模块加载时(第67行)就已经被`new RegExp()`编译好、存起来了**,这里只是**引用**这个已经存在的正则对象去调用`.exec()`/`.test()`做匹配,不会再触发一次昂贵的编译。

## 用一个类比理解这个机制

这就像**把一本很难查、需要花很长时间做索引的字典,只在图书馆开门的那一刻做一次索引**,之后不管一天里有多少人来查这本字典,都是直接用这份现成的索引去翻,不会每来一个人就重新给整本字典做一遍索引。

- **"图书馆开门"** = 这个`.ts`文件第一次被浏览器/应用加载(通常就是应用启动、用户第一次进入聊天页面的时候)。
- **"做索引"这个昂贵操作** = `new RegExp(...)` 编译正则表达式,尤其是里面那堆Unicode属性转义。
- **"之后每个人来查字典"** = 每次用户发消息、AI流式返回内容,`marked.lexer()`要重新扫描一遍全部文字,内部会无数次调用`katexTokenizer`函数去判断"这里是不是公式的开始"——每一次判断都要用到`inlineRule`/`blockRule`,但**用的永远是开门那一刻做好的同一份索引**,不会每次判断都重新编译一遍正则。

## 一句话总结

**"只编译一次"靠的完全是JavaScript模块系统本身的天然特性——把`new RegExp(...)`这行代码直接写在文件的最外层(不包在函数里),JS引擎/打包工具就会保证这行代码只在模块第一次被加载时执行一次,产出的正则对象被存进模块作用域的常量里;之后不管这个正则被用来匹配多少次文字(哪怕流式生成时每个动画帧都要重新扫描全部内容),函数内部拿到的都是同一个已经编译好的正则对象引用,只是反复调用它的匹配方法,不会重新触发那次昂贵的Unicode正则编译过程。**