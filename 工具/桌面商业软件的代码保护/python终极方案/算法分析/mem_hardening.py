"""
mem_hardening.py — 一组独立、可选的内存加固小工具,用来缩短密钥/明文在内存里的
暴露窗口、减少它们被动"留痕"到磁盘的机会。

明确说明这一层能做到什么、做不到什么(呼应 README 里的讨论):
  - 能做到:降低密钥/明文被换页到 swap 分区、被 core dump 写到磁盘、被同机器
    上其他非 root 用户进程读取的概率。这些是真实、具体的风险,这里的工具是
    针对性的常规加固手段,不是噱头。
  - 做不到:阻止这台机器上的 root(或拥有 CAP_SYS_PTRACE / CAP_IPC_LOCK 的
    进程)读取本进程内存。root 可以无视这里几乎所有的保护(mlock 限制可以用
    CAP_IPC_LOCK 绕开,dumpable 标志可以被 root 无视,ptrace 检测可以被
    LD_PRELOAD 或直接读 /proc/<pid>/mem 绕开)。这一点在 README 里已经讨论过,
    这里的工具只是"抬高门槛",用来配合 TPM sealing(见 tpm_seal.py)做纵深
    防御,不是单独就能解决 root 问题的方案。

本模块只用标准库(ctypes + mmap + resource),目标平台是 Linux(Ubuntu);
在非 Linux 平台上,Linux 专属的调用会被跳过并返回"未生效",不会抛异常中断
程序,方便在开发机(比如 macOS)上跑单元测试。
"""

from __future__ import annotations

import ctypes
import ctypes.util
import mmap
import sys
import warnings

_IS_LINUX = sys.platform.startswith("linux")


def _load_libc() -> ctypes.CDLL | None:
    name = ctypes.util.find_library("c")
    if not name:
        return None
    try:
        return ctypes.CDLL(name, use_errno=True)
    except OSError:
        return None


_libc = _load_libc()


# ---------------------------------------------------------------------------
# 1. 防止密钥/明文被换页到 swap
# ---------------------------------------------------------------------------


class LockedBuffer:
    """基于匿名 mmap 的可写缓冲区,创建时尝试 mlock 锁定物理内存页。

    用法:
        buf = LockedBuffer(32)
        buf.write(derived_key)        # 写入,data 长度不能超过 size
        ...                           # 用 buf.read() 取出使用
        buf.wipe()                    # 清零 + munlock + 释放

    mlock 失败(常见于非 root 进程、`ulimit -l` 太小)时只记一条警告,不阻断
    程序运行——这里是 best-effort 加固,不应该成为功能性的硬依赖。
    """

    def __init__(self, size: int) -> None:
        self._size = size
        length = ((size // mmap.PAGESIZE) + 1) * mmap.PAGESIZE
        self._mm = mmap.mmap(-1, length)
        self._addr = ctypes.addressof(ctypes.c_char.from_buffer(self._mm))
        self._length = length
        self._locked = self._try_mlock()

    def _try_mlock(self) -> bool:
        if _libc is None:
            return False
        rc = _libc.mlock(ctypes.c_void_p(self._addr), ctypes.c_size_t(self._length))
        if rc != 0:
            err = ctypes.get_errno()
            warnings.warn(
                f"mlock 失败(errno={err}),密钥/明文这次没能锁进物理内存,"
                "可能被换页到 swap。常见原因是 `ulimit -l` 太小或进程缺少 "
                "CAP_IPC_LOCK;可以在部署文档里要求调大 memlock 限制。",
                RuntimeWarning,
                stacklevel=2,
            )
            return False
        return True

    def write(self, data: bytes) -> None:
        """把 data 写进缓冲区开头。data 长度不能超过构造时声明的 size——
        不支持自由切片赋值,是为了避免"切片范围和底层 mmap 实际长度(按页
        对齐、通常比 size 大)不一致"这类容易写错的边界问题。
        """
        if len(data) > self._size:
            raise ValueError(f"data 长度 {len(data)} 超过缓冲区 size {self._size}")
        self._mm[0 : len(data)] = data

    def read(self) -> bytes:
        """读出前 size 个字节(拷贝一份 bytes 返回——这份拷贝不受 mlock/清零
        保护,用完尽快丢掉引用)。"""
        return bytes(self._mm[0 : self._size])

    def __len__(self) -> int:
        return self._size

    def wipe(self) -> None:
        """清零 + 解锁 + 释放底层内存。调用后这个对象不能再用。"""
        for i in range(self._length):
            self._mm[i] = 0
        if self._locked and _libc is not None:
            _libc.munlock(ctypes.c_void_p(self._addr), ctypes.c_size_t(self._length))
        self._mm.close()

    def __enter__(self) -> "LockedBuffer":
        return self

    def __exit__(self, *exc_info) -> None:
        self.wipe()


# ---------------------------------------------------------------------------
# 2. 禁止 core dump —— 进程崩溃时不要把内存(可能含明文密钥)写成文件落盘
# ---------------------------------------------------------------------------


def disable_core_dumps() -> None:
    """把 RLIMIT_CORE 设为 0。标准做法,处理密码/密钥的服务进程通常都会做。"""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ImportError, ValueError, OSError):
        # resource 模块在非 POSIX 平台不存在;某些受限容器环境里 setrlimit
        # 可能被拒绝——两种情况都不应该阻断程序启动。
        pass


# ---------------------------------------------------------------------------
# 3. 降低被同机器其他用户 ptrace / 读 /proc/<pid>/mem 的概率(Linux-only,
#    且 root 不受影响——见模块开头的说明)
# ---------------------------------------------------------------------------

_PR_SET_DUMPABLE = 4


def make_non_dumpable() -> bool:
    """调用 prctl(PR_SET_DUMPABLE, 0)。

    效果:同机器上其他非 root 用户、且没有 CAP_SYS_PTRACE 的进程,无法
    ptrace 本进程或读取 /proc/<pid>/mem。对本机 root 无效——root 本来就不受
    这个标志约束。仅 Linux 有效,其它平台直接返回 False。
    """
    if not _IS_LINUX or _libc is None:
        return False
    rc = _libc.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0)
    return rc == 0


# ---------------------------------------------------------------------------
# 4. 调试器自检(弱,仅供可选使用——见下方大段说明,默认不建议直接拿来做
#    "检测到调试器就拒绝启动"的硬性判断)
# ---------------------------------------------------------------------------

_PTRACE_TRACEME = 0


def looks_debugger_attached() -> bool:
    """经典的 PTRACE_TRACEME 自检:进程对自己调用 PTRACE_TRACEME,如果已经
    有调试器附加(比如 gdb attach),这个调用会失败(Linux 同一时间只允许
    一个 tracer)。返回 True 表示"看起来已经被附加"。

    诚实地列一下这个检测有多弱,用之前务必读完:
      - 只是"这一瞬间"的快照。攻击者完全可以等这个检查跑完之后再 attach,
        这个函数就形同虚设——它不是持续性的保护。
      - 繞过成本很低:LD_PRELOAD 一个假的 ptrace 实现、用不走 PTRACE 接口
        的方式读内存(比如某些硬件调试探针)、或者干脆对着 Nuitka 编译出的
        二进制把这几行判断逻辑打的补丁跳过,都能绕开,对有经验的逆向者来说
        是几分钟的工作量。
      - 会有误报场景:如果客户环境里有正常的 APM/监控/strace 调试会话,
        这个检测可能把合法场景也拦下来,增加你自己的支持成本。
    建议:如果要用,只把它当作"抬高一点点自动化批量分析脚本的成本"的手段,
    不要让它成为唯一或主要的防线,更不要在检测到之后设计成"崩溃而不报错"
    (那是另一回事,我们在这次对话一开始就排除了那种设计)。
    """
    if not _IS_LINUX or _libc is None:
        return False
    ctypes.set_errno(0)
    rc = _libc.ptrace(_PTRACE_TRACEME, 0, 0, 0)
    err = ctypes.get_errno()
    return rc == -1 and err != 0


if __name__ == "__main__":
    # 开发机自测(在 macOS 上跑,Linux-only 的部分会被跳过并打印出来,方便确认)。
    with LockedBuffer(32) as buf:
        buf.write(b"0" * 32)
        assert buf.read() == b"0" * 32
        print("LockedBuffer 写入/读取/清零流程 OK")

    disable_core_dumps()
    print("disable_core_dumps() 调用完成(不同平台效果不同,不报错即为正常)")

    print("make_non_dumpable():", make_non_dumpable(), "(非 Linux 平台应为 False)")
    print("looks_debugger_attached():", looks_debugger_attached(), "(非 Linux 平台应为 False)")
