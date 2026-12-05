```
import sys
from secure_loader import bootstrap, LicenseViolationError

def main():
    try:
        assets = bootstrap()
    except LicenseViolationError:
        print("授权校验失败，程序无法启动。", file=sys.stderr)
        sys.exit(1)

    # ↓↓↓ 这里面才是"取决于你原来代码"的部分，见下面 ↓↓↓

if __name__ == "__main__":
    main()

```
`try` 块里面、`bootstrap()` 成功之后那一段，需要你**照着原来的逻辑改写**，规则很简单：

- 原来是 `import xxx`、而 `xxx` 这个模块**被你加密了**的 → 改成从 `assets["对应的 asset_id"]` 里取。
- 原来是 `import yyy`、而 `yyy`**没有被加密**的（第三方库、标准库，或者你决定不保护的其他本地文件）→ **原样保留**，不用动，正常 `import` 照样能用。
- 原来 `main()` 里真正的业务逻辑（先做什么、后做什么、传什么参数、要不要解析命令行参数、要不要配置日志）→ **完全照搬你原来的顺序和逻辑**，只是把"拿到那个加密过的模块"这一步换成从 `assets` 字典里取。

## Import xxx出现在别的python文件里呢


## 情况一：`import xxx` 出现在**另一个也被加密的文件**里 —— 不用改，已经证明过

比如 `core/engine.py` 里的 `from .utils import helper`——`core/utils.py` 也是加密资产之一。这种情况**完全不用改写成 `assets[...]`**，从一开始到现在的所有测试里这行代码都没动过，一直正常工作。

原理：`bootstrap()` 按依赖顺序（`core` → `core.utils` → `core.engine`）逐个把解密出来的模块塞进 `sys.modules`。等轮到 `core.engine` 被 `exec()` 执行的时候，`core.utils` 已经提前在 `sys.modules` 里了——Python 的 `import`/`from...import` 语句本来就是先查 `sys.modules` 缓存，查到了就直接用，根本不会去碰硬盘。所以**只要两个文件都在你加密的范围内，互相之间写普通的 import/相对导入就行，这套机制会让它们看起来就像正常摆在硬盘上一样**。

## 情况二：`import xxx` 出现在**没有被加密的文件**里 —— 能不能用，取决于这行代码执行的时间点

这个我专门写了两个场景实际跑了一遍验证：

**场景 A：这个未加密文件是在 `bootstrap()` 跑完之后才被 import 的**

```python
assets = secure_loader.bootstrap()
import reporting          # reporting.py 没加密，但它自己内部写了 import core.engine
result = reporting.describe(assets['config'])
```

结果：✅ 正常工作。因为 `reporting.py` 里那行 `import core.engine` 执行的时候，`core.engine` 已经被 `bootstrap()` 塞进 `sys.modules` 了，同样是查缓存命中，不需要特殊处理。

**场景 B：这个未加密文件在 `bootstrap()` 跑之前就被 import 了**

```python
import reporting          # 这时候 bootstrap() 还没调用过
```

结果：❌ 直接报错 `ModuleNotFoundError: No module named 'core'`——因为这时候硬盘上根本没有真实的 `core/` 目录（已经被加密成 `.enc` 了），`sys.modules` 里也还没有人把它放进去。

## 给你的判断规则

**能不能用普通 `import xxx`，不取决于"这个文件加不加密"，而是取决于"这行 import 语句执行的时候，`bootstrap()` 跑完了没有"**：

- 加密文件之间互相 import：天然没问题，因为它们本来就只会在 `bootstrap()` 执行过程中才被 `exec()`，顺序由拓扑排序保证。
- 未加密文件 import 一个加密模块：只要保证这个未加密文件是在 `bootstrap()` 调用**之后**才被用到（比如在某个函数内部才 `import`，或者被某个加密模块自己 `import`），就没问题，不用改写。
- 如果这个未加密文件会在 `bootstrap()` 之前就被 import（比如写在 `main.py` 最顶上）——这正是 `main.py` 本身必须把 `import core.engine` 改成 `assets["core.engine"]` 的根本原因：`main.py` 天生就是"`bootstrap()` 跑之前就存在"的那个文件，没有特殊写法就只能走到场景 B 的失败分支。～～～