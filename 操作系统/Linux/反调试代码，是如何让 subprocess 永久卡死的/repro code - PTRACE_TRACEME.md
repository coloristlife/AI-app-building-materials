repo_ptrace_hang.py
```
#!/usr/bin/env python3
"""
Minimal, Nuitka-free repro of the PTRACE_TRACEME / subprocess hang.

The anti-debug self-check calls PTRACE_TRACEME directly in the *live*
process (not in a short-lived forked child, which is how real debuggers
use it). Success (return 0, meaning "no debugger attached") has a side
effect: this process's real parent is now registered as its ptrace
tracer -- even though the parent (your shell) has no idea and will never
call PTRACE_CONT. The next signal this process receives gets intercepted
by the kernel for that tracer, and the process stops forever.

subprocess.run() triggers exactly that: when the child exits, SIGCHLD is
delivered to us, the kernel turns that delivery into a ptrace stop, and
we hang.

Linux only (PTRACE_TRACEME semantics differ on macOS). No compilation
needed -- just run:

    python3 repro_ptrace_hang.py

Expected: prints up through "calling subprocess.run(['true'])...", then
hangs. Your shell will report the job as Stopped once it regains control
(press Enter, or run `jobs`/`ps` from another pane). A plain `kill <pid>`
will NOT recover it -- only `kill -9 <pid>` (SIGKILL) works, because
SIGKILL is the one signal ptrace cannot intercept.
"""
import ctypes
import os
import subprocess

libc = ctypes.CDLL("libc.so.6", use_errno=True)
libc.ptrace.restype = ctypes.c_long
libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]

PTRACE_TRACEME = 0


def self_check_for_debugger() -> bool:
    ctypes.set_errno(0)
    ret = libc.ptrace(PTRACE_TRACEME, 0, None, None)
    if ret == -1:
        err = ctypes.get_errno()
        print(f"  ptrace(PTRACE_TRACEME) failed: errno={err} ({os.strerror(err)}) -> debugger attached")
        return True
    print("  ptrace(PTRACE_TRACEME) succeeded -> no debugger, but parent is now our tracer")
    return False


print(f"[{os.getpid()}] starting, parent pid = {os.getppid()}", flush=True)
debugged = self_check_for_debugger()
print(f"[{os.getpid()}] self_check_for_debugger() -> {debugged}", flush=True)

print(f"[{os.getpid()}] calling subprocess.run(['true'])...", flush=True)
subprocess.run(["true"])
print(f"[{os.getpid()}] subprocess finished -- if you see this line, it did NOT hang", flush=True)

```


repro_ptrace_fixed.py
```
#!/usr/bin/env python3
"""
Same scenario as repro_ptrace_hang.py, but the self-check reads
/proc/self/status's TracerPid field instead of calling PTRACE_TRACEME.
Pure file read, no ptrace side effect -- this one always reaches the
last print, debugger attached or not.

    python3 repro_ptrace_fixed.py
"""
import os
import subprocess


def self_check_for_debugger() -> bool:
    try:
        with open("/proc/self/status", encoding="utf-8") as f:
            for line in f:
                if line.startswith("TracerPid:"):
                    tracer_pid = int(line.split(":", 1)[1].strip())
                    return tracer_pid != 0
    except OSError:
        return False
    return False


print(f"[{os.getpid()}] starting", flush=True)
debugged = self_check_for_debugger()
print(f"[{os.getpid()}] self_check_for_debugger() -> {debugged}", flush=True)

print(f"[{os.getpid()}] calling subprocess.run(['true'])...", flush=True)
subprocess.run(["true"])
print(f"[{os.getpid()}] subprocess finished -- should always reach here", flush=True)

```