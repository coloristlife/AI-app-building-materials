```
from secure_loader import bootstrap, LicenseViolationError

  
  

def main():
	
	print("[TEST] 1/4 调用 bootstrap()，开始采集 HWID、重算密钥、解密全部资产...")
	
	try:
	
		assets = bootstrap()
		
		except LicenseViolationError as exc:
		
		# 这里失败说明：HWID 和打包时指定的不匹配、.enc 文件缺失或被篡改、
		
		# 或者 obfuscated_master_key_provider.py 里的 MASTER_KEY 片段不对——
		
		# 具体是哪一种，开 DRM_DEBUG=1 重跑一次能看到更细的原因。
		
		print(f"[TEST] ✗ bootstrap() 失败，加密资产没能正确解密: {exc}", file=sys.stderr)
		
		sys.exit(1)
	
	print(f"[TEST] ✓ bootstrap() 成功，拿到的资产清单: {list(assets.keys())}")
```


在这段代码中，`assets.keys()` 里的键（keys）是由你**在线下打包（加密）资产时，到底加密并打包了哪些文件或数据块**来决定的。

由于我看不到 `secure_loader` 内部的具体源码，但根据业界标准的 DRM（数字版权管理）和安全加载器架构，`assets.keys()` 的来源通常是由以下两种设计模式之一决定的：

### 模式一：基于文件名的映射（多文件模式）
如果你在打包前，有多个机密文件被单独加密成了 `.enc` 文件，比如：
*   `config.enc` （原本是 config.json）
*   `model_weights.enc` （原本是 AI 权重文件）
*   `secret_algo.enc` （原本是核心 Python 模块）

当 `bootstrap()` 运行并在对应的资源目录（即我们上一节讨论的 `__compiled__.containing_dir`）里扫描到这 3 个文件并成功解密后，它通常会把**去掉 `.enc` 后缀的文件名**作为字典的 key。
那么此时 `assets.keys()` 就会是：
`['config', 'model_weights', 'secret_algo']`

### 模式二：基于清单/归档的内部映射（单大文件模式）
这是更高级、更常见的做法。在发布前，你可能写了一个打包脚本，把所有的机密文件、配置字典组合成了一个**大的 Python 字典或类似 ZIP 的归档结构**，然后把这**整个大结构**加密成了一个单一的 `payload.enc` 文件。

打包时的结构可能是这样的：
```json
{
    "db_config": "{'host': '127.0.0.1', 'pwd': '...'}",
    "license_info": "{'expires': '2027-01-01'}",
    "core_logic": "<python bytecode>"
}
```
当 `bootstrap()` 解密这个 `payload.enc` 后，它直接还原出了这个大字典。
那么此时 `assets.keys()` 就会是：
`['db_config', 'license_info', 'core_logic']`

---

### 总结一下它的作用：

在这个测试脚本里，`list(assets.keys())` 的作用是做一次**“解密资产盘点”**。

它的潜台词是：“恭喜你，硬件指纹对上了，Master Key 算对了，文件也没被篡改，解密成功了！现在内存里已经躺着这些解密好的机密部件了，你可以通过 `assets['部件名称']` 来安全地提取并使用它们了。”

这就完美闭环了我们前面讨论的流程：
1. **密文躺在硬盘**（被 Nuitka 打包）。
2. **`bootstrap()` 被调用**（采集硬件指纹，拼装密钥，解密数据）。
3. **明文变成字典 `assets` 存在内存里**（准备驱动下一步的业务）。