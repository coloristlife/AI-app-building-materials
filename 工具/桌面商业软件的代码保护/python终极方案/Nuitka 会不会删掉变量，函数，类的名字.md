

## 结论：会，Nuitka 不是混淆器，不隐藏名字

查到一篇专门讲这个的技术文章（标题就叫"Nuitka 会不会删掉变量/函数/类的名字？——不会，它把这些名字完整保留给逆向工程师看"）。关键技术解释：

> Nuitka 生成的 C++ 代码要频繁调用 libpython 和各种 Python 库，为了模拟出一个 Python 解释器的行为，**源码里定义的几乎所有符号/名字都会被保留下来**。

具体表现：Nuitka 把 `greeting_str`、`hello_name` 这些 Python 变量名，直接转成了这样的 C++ 符号：

```
extern PyObject *_python_str_plain_greeting_str;
extern PyObject *_python_str_plain_hello_name;
```

编译完之后用 `objdump` 看二进制，还能看到带着原始名字的符号，比如 `_mvar___main___hello_name`——原始的 Python 变量名 `hello_name` 原封不动嵌在里面。

## 为什么必须保留——不是 Nuitka 偷懒，是 Python 语义要求的

Python 是高度动态的语言，`obj.__class__.__name__`、`type(x).__qualname__`、`getattr`/属性查找、报错信息（"AttributeError: 'Foo' object has no attribute 'bar'"）这些行为，都要求对应的名字在**运行时**以真实字符串对象的形式存在。Nuitka 的目标是"编译出来的程序和解释执行的 Python 行为完全一致"，所以它没得选——只要你的代码里定义了一个叫 `calculate_price` 的函数，编译后的二进制里几乎肯定能用 `strings`/`objdump` 搜到 `calculate_price` 这个词，哪怕函数内部的逻辑已经变成了机器码。

## 这对咱们这套架构意味着什么

1. **证实了 `verify_no_plaintext_leak.py` 的思路是站得住的**，不是瞎猜的启发式——它搜函数名/类名能在编译产物里命中，是因为 Nuitka 确实会把这些名字原样保留下来，这是有技术依据的，不是侥幸。
2. **也提醒了一件事**：`secure_loader.py`、`main.py` 这些**没有加密、只是被 Nuitka 正常编译**的文件，它们自己的函数名、类名、字符串字面量（比如报错信息里的中文）一样会原样出现在最终二进制里，`strings` 一下就能看到。这些文件本来就不含业务机密，所以没关系；但这也正是为什么 `core/engine.py` 这类真正值钱的业务逻辑**绝对不能走 Nuitka 直接编译这条路**——哪怕编译之后看起来是"机器码"，函数名、关键字符串照样会泄露，必须走加密、运行时内存里 `exec()` 这条路，才能做到连名字都不出现在最终产物里。

Sources:

- [Does Nuitka Remove Names of Variables, Functions, Classes, Etc. From Your Python Code? (Nope! It Preserves Them For Reverse Engineers!)](http://bitboost.com/python-obfuscator/articles_and_resources/does_nuitka_remove_names_of_variables_functions_classes_etc/)


----
**默认情况下，类名（Class Name）、函数名（Function Name）以及变量名等元数据，依然会以明文形式出现在最终的执行程序中。**

虽然 Nuitka 把 Python 源码编译成了 C 语言和机器码，但为了保证 Python 原生的反射机制（例如 __name__ 属性、异常堆栈追踪、dir()、inspect 模块等）能够正常工作，它在编译时**必须保留**这些标识符的名字。

如果你用文本查看工具（如 Linux 的 strings 命令）去扫描 Nuitka 编译出来的二进制文件，你会发现所有的函数名和类名依然清晰可见。

---

### 如何隐藏或去除这些名字？

如果你希望进一步提高逆向门槛，抹去这些类名和函数名，可以通过以下几种方式处理：

#### 1. 使用 Nuitka 的优化参数（减少符号暴露）

Nuitka 提供了一些编译标志，可以移除部分不必要的调试信息和文档字符串（Docstring）：

- **--python-flag=no_docstrings**：移除所有的文档字符串（Docstrings）。这可以去掉类和函数里面写的大段说明文字，减少信息泄露。

- **使用 C 编译器的 Strip/LTO 优化**：在 Linux 下，GCC 编译生成的二进制文件默认会带有符号表（Symbol Table）。你可以通过在编译后手动执行 **strip** 命令来抹去大部分非全局符号和函数名：
  
~~~
strip --strip-all out/main.bin
~~~
  
   (注意：strip 会大幅减少文件体积，并抹掉绝大多数内部函数符号，但像 Python 内部强依赖的某些反射名称可能仍会通过常量字符串保留下来。)


  **但是函数内容（具体的业务逻辑和代码实现）在编译后会变得面目全非，无法直接清晰可见。**

Nuitka 采取的编译机制与普通的 Python 打包工具（如 PyInstaller）有本质区别：
* **PyInstaller：** 只是把 Python 源码变成 `.pyc` 字节码，然后和 Python 解释器打包在一起。只要拿到执行程序，黑客可以用现成的反编译工具（如 `uncompyle6`）**一键还原出 100% 完整的、带缩进的 Python 原始源码文件**。
* **Nuitka：** 会先把 Python 代码翻译（Transpile）成标准的 C/C++ 代码，再通过 GCC/MSVC 编译成**与平台相关的底层机器码（汇编指令）**。

---

### 当黑客试图用工具（如 IDA Pro、Ghidra、DeNuitkanizator）去查看函数内容时，会看到什么？

1. **没有源码和缩进：** 
   世界上没有任何工具能把 Nuitka 编译出来的机器码“反编译”回原本优美的 Python 脚本。黑客看到的不是 `if x > 10:` 这种逻辑，而是类似下面这种低级的汇编/伪 C 语言逻辑：
   ```assembly
   mov     rax, [rbp-0x38]
   mov     rsi, [rax+0x10]
   call    PyLong_AsLong
   cmp     eax, 0xa
   jle     loc_4012a0
   ```

2. **Python C-API 的汪洋大海：**
   因为 Nuitka 编译出的机器码在底层依然在调用 Python 的 C 运行库（比如 `PyDict_GetItem`、`PyObject_Call`），黑客在逆向时，看到的到处都是底层桥接函数的调用，很难从密密麻麻的底层胶水代码中理清你的核心业务逻辑。

---

### 总结

* **函数名字（如 `check_license`）**：在不使用商业混淆的情况下，可能通过字符串检索看到。
* **函数内容（具体的业务实现、算法、计算过程）**：**绝对不会清晰可见**。它们已经变成了硬核的 CPU 机器码，逆向的成本极高，需要专业的安全专家耗费大量时间和精力去手动做二进制逆向工程（Disassembly & Decompilation）才能勉强看懂一点局部逻辑。对于绝大多数普通应用和商业防扩散来说，Nuitka 的保护强度已经完全足够了。


----

### 但"难反编译"不等于"看不出逻辑"——这里有个重要的中间地带

- **做不到的**：一键把机器码还原回"大致长这样"的 Python 源码，不存在这种工具。
- **做得到的**：一个有经验的逆向工程师，拿着 IDA Pro / Ghidra 这类反汇编工具，花时间**手动分析机器码**，是能够搞清楚这段代码在干什么的——而且这个过程会被上一轮讲的"名字会保留"这件事**大幅加速**：如果反汇编出来的一段机器码旁边，刚好能看到一个叫 `calculate_shipping_discount` 的符号名，逆向工程师几乎不用费力分析就知道"这一段是算运费折扣的"，直接定位过去细读就行——这也是为什么上一轮要把 `obfuscated_master_key_provider.py` 里暴露意图的函数名改掉，道理是一样的：挡不住别人读懂逻辑，但至少不要主动告诉别人该去哪儿读。

### 这正好印证了这个项目一开始的设计选择

README 第 6 节一直说的是"提高逆向成本"，不是"不可能破解"——Nuitka 编译本身提供的就是这种"需要专业工具 + 时间去手动分析机器码"级别的保护，对于`secure_loader.py`这类不含业务机密的壳代码，这个强度足够了。但对于 core/engine.py 这类真正值钱的业务逻辑，这个强度是不够的——这正是为什么不能指望"让 Nuitka 编译一下就算保护好了"，而要走加密、运行时才 `exec()` 这条路：被加密的代码**根本不会出现在 Nuitka 能看到、能编译进二进制的范围内**，连"花时间反汇编分析"这个选项都不存在，而不是存在但很难分析。

- [How to look inside a .exe compiled with Nuitka? A new open-source tool](https://medium.com/@20.mihail.chernov.05/how-to-look-inside-a-exe-compiled-with-nuitka-a-new-open-source-tool-d7c720d2a58d)
- [Nuitka is less reliable than PyInstaller, but harder to reverse engineer](https://news.ycombinator.com/item?id=35309854)