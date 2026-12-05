

# Role & Context
You are a Senior Cryptography Engineer and Python Security Expert. I am deploying a Python application on a STRICTLY AIR-GAPPED (100% Offline) Ubuntu environment. There is ZERO internet or intranet connectivity. 
I need to protect sensitive configuration files and core Python modules (.py) from reverse engineering, memory dumping, and unauthorized copying.

# The Offline Workflow
The solution must operate in two physically isolated phases:
1. Build Phase (On my secure machine): I will generate the obfuscated tables and encrypt the files based on the target machine's Hardware ID (HWID).
2. Run Phase (On the target air-gapped Ubuntu machine): The application runs, decrypts data in-memory using the hardware-bound tables, and executes.

# Task
Please implement an "Enterprise-Grade Table-Driven Cryptography (Pseudo-White-Box)" architecture. The system must decrypt files strictly IN-MEMORY at runtime, without EVER storing the plaintext key or plaintext files on disk. 

# Architectural Requirements
Please design and output the code for the following 4 components:

## 1. Hardware Fingerprint Module (C/Python)
- Write a function that securely extracts the Ubuntu machine's Hardware ID (e.g., `/sys/class/dmi/id/product_uuid` or MAC address).

## 2. The Offline Table Generator (Python script - Build Phase)
- Create an offline tool that takes a `MASTER_KEY` and the target machine's `HWID`.
- It must generate a C header file (`wbc_tables.h`) containing pre-calculated, obfuscated Lookup Tables.
- The logic must be: `Table_Value = Obfuscate(Plaintext_Byte ^ MASTER_KEY ^ HWID_Byte)`. 
- The `MASTER_KEY` MUST NOT exist anywhere in the generated C code. It must be dissolved into the arrays.

## 3. The Decryption Engine & Cython Binding (C & Cython - Run Phase)
- Write the runtime C code (`wbc_decrypt.c`) that reads `wbc_tables.h`.
- The decryption algorithm must ONLY use array lookups and bitwise operations. NO key variables are allowed.
- Write a `setup.py` and Cython wrapper (`wbc_core.pyx`) to compile this C engine into a `.so` extension.
- Provide a `secure_wipe` function to zero-out the memory buffer immediately after use using C's `memset`.

## 4. The Python In-Memory Loader (Python - Run Phase)
- **For Config Files:** Provide a function that reads an encrypted JSON/YAML file, passes the bytes to the Cython decryptor, loads it directly into a dictionary, and zeroes the bytes.
- **For Python Modules:** Implement a custom Python Import Hook (using `sys.meta_path`). When the app runs `import secret_module`, it should read `secret_module.enc`, decrypt it via Cython into memory, and execute it using `exec()` directly into a module object. The plaintext Python code must never touch the disk.

# 🚫 STRICT OFFLINE & SECURITY CONSTRAINTS 🚫
- NO NETWORK CALLS OF ANY KIND. Do not import `socket`, `requests`, `urllib`, or any network-related libraries.
- TIME INDEPENDENCE: Do not rely on system time for decryption logic (since offline clocks can be easily tampered with by attackers). Rely purely on HWID math.
- CRASH BY DESIGN: The C extension must verify the current HWID at runtime before performing table lookups. If the HWID mismatches, the math should naturally output garbage data, leading the Python app to crash gracefully or fail to load the module, rather than throwing a clear "License Invalid" exception which is easily bypassed.
- Keep the Cython interface minimal so attackers cannot easily lift the `.so` file.

Please output the code block by block with clear filenames, and provide a bash script to compile the Cython module on Ubuntu.




### 这次修改增加的 3 个核心防御点：

1. **The Offline Workflow（明确了离线工作流）：** 告诉 AI，生成器（Generator）和运行环境是**两台不同的机器**。生成器在你的开发机上跑，生成的表和加密后的文件通过 U 盘拷到目标 Ubuntu 上跑。这样 AI 就不会写出“在客户机上自己生成密码本”这种自欺欺人的代码了。
    
2. **NO NETWORK CALLS（断绝一切网络请求）：** 用全大写加 🚫 符号明确禁止任何 Socket 或 API 相关的标准库，防止 AI “自作聪明”加入联网遥测或在线授权验证。
    
3. **TIME INDEPENDENCE（屏蔽时间依赖）：** 在绝对离线的环境里，黑客最喜欢干的事情就是**“修改系统时间”**（比如把时间永远调回 2024 年以绕过过期限制）。我们在提示词里明确禁止 AI 使用时间戳作为加密逻辑的一部分，强迫它 100% 依赖机器的物理硬件码（HWID）作为唯一安全锚点。