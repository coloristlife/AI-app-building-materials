

> 分析对象：  　./LibreChat-code-interpreter-main`  
> 本报告所有结论均基于本仓库实际源码追踪得出，每条结论均标注文件出处；未能在本地代码中确认的内容会明确标注为"本地代码未发现/依赖外部实现"。

## 架构总览

本仓库实际是**两层架构**：

- **`service/`**：对外的无状态编排层——Express API + BullMQ + Redis 队列，可水平扩展 [service/src/api-server.ts](https://claude.ai/epitaxy/service/src/api-server.ts)
- **`api/`**：真正执行不受信任代码的**沙盒执行器**——基于 **NsJail**（Linux 命名空间 + seccomp）隔离子进程，可选叠加基于 `libkrun` 的 **KVM microVM**（见 [launcher/src/main.rs](https://claude.ai/epitaxy/launcher/src/main.rs)）

两层通过 HTTP 通信：`service` → `SANDBOX_ENDPOINT` → `api`。

---

## 1. 核心运行机制与请求链路

**接入与调度：**

- 请求入口是 `router.post('/exec', executionLimiter, ...)` [service/src/service/router.ts:154](https://claude.ai/epitaxy/service/src/service/router.ts:154)，先做鉴权（`getPrincipalOrReject`，[service/src/auth/principal.ts](https://claude.ai/epitaxy/service/src/auth/principal.ts)）和限流（`executionLimiter`，[service/src/middleware/limits.ts](https://claude.ai/epitaxy/service/src/middleware/limits.ts)）。
- 随后校验语言 (`resolveLanguage`)、超时 (`normalizeProgrammaticTimeoutMs`)、运行时会话 (`resolveRuntimeSessionIdForExecRequest`)、以及请求文件授权 (`authorizeRequestedFiles`，[service/src/service/file-authorization.ts](https://claude.ai/epitaxy/service/src/service/file-authorization.ts))。
- 生成 `session_id`/`execution_id`（`nanoid()`，router.ts:267-268），构造沙盒 payload（[service/src/payload.ts](https://claude.ai/epitaxy/service/src/payload.ts)）与安全上下文（`prepareSandboxJobSecurity`，[service/src/sandbox-egress.ts](https://claude.ai/epitaxy/service/src/sandbox-egress.ts)）。
- 请求被 `queue.add(Jobs.execute, {...})` 投入 **BullMQ**（router.ts:~315），按语言分流到 `pyQueue` 或 `otherQueue`，然后 HTTP 请求通过 `job.waitUntilFinished(queueEvents, JOB_COMPLETION_WAIT_TIMEOUT_MS)` 阻塞等待结果——即对外是同步 HTTP 语义，内部是队列异步处理。

**上下文准备（依赖/环境变量/输入文件注入）：**

- 输入文件在请求体中以 `files: TFile[]` 形式传入，既可以是内联 base64/hex/utf8 内容，也可以是指向对象存储的引用。
- `Job.primeInputFiles` 流程（[api/src/job.ts:955-1057](https://claude.ai/epitaxy/api/src/job.ts:955)）对每个文件分别走 `primeInputFile()`（按引用下载，经由 egress gateway/file-server，带 HTTP 输入缓存 [api/src/http-input-cache.ts](https://claude.ai/epitaxy/api/src/http-input-cache.ts)）或 `writeFile()`（直接内联写入，job.ts:1550-1595），全程用 `validateFilePath()` 校验路径，并用 `applySandboxFilePermissions` 把文件 chown 给该任务专属的 UID。
- 解释器/依赖库目录以**只读**方式通过 NsJail 的 `-R <pkgdir>:<pkgdir>` 参数挂入（[api/src/nsjail.ts:668,687](https://claude.ai/epitaxy/api/src/nsjail.ts:668)），与可写的用户数据目录隔离。

**进程与沙盒生命周期：**

- `Job.execute()`（[api/src/job.ts:1652](https://claude.ai/epitaxy/api/src/job.ts:1652)）依次调用 `safeCall('compile', ...)` 和 `safeCall('run', ...)`，底层通过 [api/src/nsjail.ts](https://claude.ai/epitaxy/api/src/nsjail.ts) 的 `execute()` 函数用 `child_process.spawn(config.nsjail_path, nsjailArgs, {...})`（nsjail.ts:385）拉起 NsJail 进程。
- 超时/死循环兜底：NsJail 自身的 `--time_limit`/`--rlimit_cpu`（nsjail.ts:657,698）在 jail 层强制墙钟/CPU 限制；同时编排层 `service/src/workers.ts` 额外用 `AbortController` + `setTimeout(() => controller.abort('deadline'), remainingBudgetMs)`（workers.ts:102-113）做第二层超时保护，与 jail 内限制互为冗余。
- 清理：`Job.cleanup()`（job.ts:2715-2770）对无状态任务调用 `cleanupSandboxWorkspace(lease)`，用 `fsp.rm(dir, { recursive: true, force: true })` 删除工作目录；失败时会 `quarantineWorkspace()`（chmod 000/0700）并交给定期重试的 `startWorkspaceReaper()`（每 300 秒跑一次）兜底清理。有状态的"会话"任务则保留工作目录，仅在显式 `/terminate` 时销毁。
- 临时文件（NsJail 的 cfg/log 文件 `/tmp/nsjail-<nanoid>.cfg/.log`）在 `finally` 块里始终 `unlinkSync`（nsjail.ts:429-585）。

**产物回收：**

- stdout/stderr 通过 `drainStream()`（nsjail.ts:277-350）流式捕获，实时统计大小：stdout 超限直接 `SIGKILL` 并标记状态 `OL`，stderr 超限则截断不杀进程。
- 新产生的文件由 `Job.handleSessionFiles()`（job.ts:1695-1780）遍历工作目录（`walkDir`），与输入文件哈希比对找出新增/变更文件，受 `max_output_files`（默认 50）限制，超出时记录 `artifact_truncation` 元数据。

---

## 2. 整体架构与隔离设计

**模块拆解：**  
网关/调度/Worker 三层分离清晰——

- 无状态 API 网关层：[service/src/api-server.ts](https://claude.ai/epitaxy/service/src/api-server.ts)（只接收请求、投递队列，不执行代码）
- 队列层：Redis + BullMQ，[service/src/queue.ts](https://claude.ai/epitaxy/service/src/queue.ts) 定义 `python`/`other` 两个独立队列（按 `queueNameForExecution`，[service/src/execution-profile.ts](https://claude.ai/epitaxy/service/src/execution-profile.ts) 分流）
- Worker 消费层：[service/src/worker-server.ts](https://claude.ai/epitaxy/service/src/worker-server.ts) 启动的 `pyWorker`/`otherWorker`（[service/src/workers.ts:473-489](https://claude.ai/epitaxy/service/src/workers.ts:473)），`processJob`→`processJobInner`（workers.ts:68-468）负责取消注册、deadline 控制、egress 授权签发，再把实际执行请求转发给沙盒执行器（`api/`）
- 真正执行层：[api/src/index.ts](https://claude.ai/epitaxy/api/src/index.ts) → [api/src/api/v2.ts](https://claude.ai/epitaxy/api/src/api/v2.ts) 的 `/execute` 路由，实例化 `Job`（[api/src/job.ts](https://claude.ai/epitaxy/api/src/job.ts)）跑 `primeInputFiles → execute → cleanup`

**底层隔离技术：**  
不是常规的"每任务一个 Docker 容器"方案,而是：

- 核心隔离层是 **NsJail**（Google 开源的轻量级进程隔离工具，基于 Linux namespaces + seccomp-bpf），每次执行作为子进程由 NsJail 包裹起来，而不是整个容器重启 [api/src/nsjail.ts](https://claude.ai/epitaxy/api/src/nsjail.ts)
- 基础 jail 配置 [api/config/sandbox.cfg](https://claude.ai/epitaxy/api/config/sandbox.cfg) 开启 `clone_newnet/newuser/newns/newpid/newipc/newuts/newcgroup: true`,`no_pivotroot: true`（用 chroot 而非 pivot_root,以兼容 RuntimeDefault seccomp 环境）
- 在此之上可选叠加**硬件级虚拟化**：[launcher/src/main.rs](https://claude.ai/epitaxy/launcher/src/main.rs) 用 Rust 调用 `libkrun` FFI（`krun_create_ctx`/`krun_set_vm_config`/`krun_start_enter` 等）启动一个轻量 KVM microVM,把沙盒执行器整体放进 VM 里运行,比纯容器/命名空间隔离多一层硬件虚拟化边界。是否启用由 `KVM_ENABLED` 环境变量控制（docker-compose.yaml）
- 另外文档中还提到一个 **AWS Lambda microVM** 执行后端（[docs/lambda-microvm/README.md](https://claude.ai/epitaxy/docs/lambda-microvm/README.md)、[service/src/sandbox-backend/lambda-microvm.ts](https://claude.ai/epitaxy/service/src/sandbox-backend/lambda-microvm.ts)）,作为与本地 NsJail 并列的另一种可插拔执行后端,利用 AWS Lambda 自身的 Firecracker microVM 隔离

**数据隔离策略（多租户）：**

- 每个任务分配**独立的宿主机 UID/GID**：`SandboxJobUidPool`（[api/src/workspace-isolation.ts:126-186](https://claude.ai/epitaxy/api/src/workspace-isolation.ts:126)）从一个池里按 `uid = job_uid_base + slot` 分配,NsJail 用 `--user 65534:<uid>:1` 把 jail 内的 UID 65534 映射到宿主机上这个专属 UID（nsjail.ts:663-664）——即便用户命名空间隔离被绕过,文件权限（chown 到专属 UID,mode 收紧）仍能阻止跨任务访问
- 每个任务分配**随机命名的独立工作目录**：`createSandboxWorkspace()`（workspace-isolation.ts:347-368）在 `/tmp/sandbox/` 下用 `crypto.randomBytes(16)` 生成目录名,chown 给该任务 UID,mode `0711`
- `clone_newpid/newipc/newuts/newcgroup/newns/newuser` 命名空间进一步在 OS 层隔离并发任务的进程树
- 硬化模式强制校验：`workspaceIsolationConfigErrors()`（workspace-isolation.ts:72-96）要求 `per_job_uids=true`、UID/GID 基址 ≥ 65536,并用 `assertNsJailConfigHasNoStaticUidMaps()` 禁止配置文件里出现静态 uidmap（否则会破坏逐任务映射）

---

## 3. 工程实现中的技术难点与对策

**资源耗尽防御：**  
所有限制集中在 [api/src/config.ts](https://claude.ai/epitaxy/api/src/config.ts),并转译为 NsJail 参数（[api/src/nsjail.ts](https://claude.ai/epitaxy/api/src/nsjail.ts)）：

- CPU/墙钟：`run_timeout`/`run_cpu_time` → `--time_limit`/`--rlimit_cpu`（nsjail.ts:657,691-698）
- 内存：`run_memory_limit` → `--cgroup_mem_max`（nsjail.ts:703-705,需 `use_cgroupv2`）,base 配置里还有兜底的 `cgroup_mem_max: 536870912`
- 进程数：`max_process_count`（默认 64）→ `--rlimit_nproc`
- 文件描述符：`max_open_files`（默认 2048）→ `--rlimit_nofile`
- 磁盘：`max_file_size`（10MB）/`rlimit_fsize`（100）
- 输出大小：`output_max_size` 在 `drainStream()` 里实时统计（nsjail.ts:277-350）
- 固定关闭 core dump（`--rlimit_core 0`）和内存锁定（`--rlimit_memlock 0`）
- K8s 层面还有 Pod 级 request/limit（[helm/codeapi/values.yaml](https://claude.ai/epitaxy/helm/codeapi/values.yaml) 各组件 92-428 行分别配置了 api/worker/worker-sandbox 的 CPU/内存配额）

**逃逸与网络管控：**

- 默认**完全无网络**：`clone_newnet: true` + `iface_no_lo: true`（sandbox.cfg）意味着 jail 内进程拿到一个空的网络命名空间,连 loopback 都没有,根本无 socket 可用
- seccomp 策略字符串 `SECCOMP_POLICY`（nsjail.ts:96-174）额外 KILL 掉危险系统调用：`ptrace`、`mount`、`umount2`、`pivot_root`、`init_module`、`kexec_*`、`unshare`/`setns`/`seccomp`、`process_vm_readv/writev`,以及原始 `AF_INET/AF_INET6/AF_NETLINK/AF_KEY/AF_RXRPC/AF_ALG/AF_VSOCK` socket 创建、KVM ioctl、向 jail 所在 PID 命名空间的 PID 1 发信号等
- 容器层另有一份更宽松的 OCI seccomp 白名单 [seccomp/nsjail.json](https://claude.ai/epitaxy/seccomp/nsjail.json)（放行约 280 个基础系统调用 + NsJail 自身需要的特权调用,但仍排除 `AF_ALG`/`AF_RXRPC`）
- [apparmor/sandbox-nsjail](https://claude.ai/epitaxy/apparmor/sandbox-nsjail) 是针对**容器本身**（非 jail 内进程）的 AppArmor MAC 策略：只放行 NsJail 需要的具体 capability,文件访问限制在 `/pkgs/**`、`/tmp/**`、`/mnt/**`,明确 `deny` 掉 `/etc/shadow`、`/root/**`、`/var/run/docker.sock`、`/lib/modules/**`。按 [apparmor/README.md](https://claude.ai/epitaxy/apparmor/README.md) 的说明,这是"若 NsJail 本身被绕过"时的纵深防御
- 受控出口：若需要工具调用,只能通过一条 Unix domain socket 桥接到沙盒外的代理进程（[api/src/tool-call-socket-process.ts](https://claude.ai/epitaxy/api/src/tool-call-socket-process.ts)）,再转发到 `SANDBOX_FORWARD_TARGET`。[api/src/secure-startup.ts](https://claude.ai/epitaxy/api/src/secure-startup.ts) 的 `validateHardenedSandboxStartup()` 在硬化模式下强制要求该转发目标必须精确等于 `EGRESS_GATEWAY_URL` 的 host:port——即沙盒唯一能触达的网络对端就是一个集中式 egress gateway,无法直连 Redis/对象存储/文件服务

**异常处理机制：**

- 日志正则匹配 `TIME_LIMIT_RE`/`OOM_RE`（nsjail.ts:32-33,564-597）在进程退出后解析 NsJail 日志,把超时/OOM 映射为状态码 `TO`/`SG` 及 `SIGKILL` 信号,供上层区分"用户代码死循环"与"其他失败"
- 僵尸/孤儿工作目录由后台 `reapStaleWorkspaces()`（workspace-isolation.ts:507-541）每 5 分钟扫描 `/tmp/sandbox`,清理超过 `workspace_reaper_max_age_seconds`（默认 3600 秒）仍残留的目录
- 清理失败的工作目录会被"隔离"（chmod 000/0700）而非直接放弃,交由 `startWorkspaceReaper()` 定期重试删除,避免因偶发文件锁导致磁盘泄漏

---

## 4. 系统的核心优势与亮点

- **双重超时保护**：jail 内层（NsJail `--time_limit`/`--rlimit_cpu`）与编排层（`workers.ts` 的 `AbortController` + BullMQ deadline）互为冗余,单一机制失效不会导致任务无限挂起 [service/src/workers.ts:102-113](https://claude.ai/epitaxy/service/src/workers.ts:102)
- **逐任务 UID 隔离做纵深防御**：即使命名空间隔离出现未知漏洞被绕过,文件权限这一独立防线仍能阻止跨租户读写([api/src/workspace-isolation.ts](https://claude.ai/epitaxy/api/src/workspace-isolation.ts))——这是典型的"假设上一层可能失效"的工程思路,而非单点依赖容器隔离
- **可插拔隔离强度**：同一套执行协议下,NsJail 直跑 / NsJail + KVM microVM / AWS Lambda microVM 三种后端可切换（`docker/sandbox-entrypoint.sh` 按 `KVM_ENABLED` 分发到 `launcher-entrypoint.sh` 或 `start-direct-sandbox.sh`;另有 `lambda-microvm.ts` 后端),兼顾了轻量化部署与高安全要求场景的不同取舍
- **出口网络白名单化为"单一出口+签名授权"**：沙盒默认完全断网,唯一出口是走集中式 egress gateway 并需要签名的 "egress grant"（`workers.ts:157-174,403-417`）和执行清单（`execution-manifest.ts`),把"能不能联网"收窄成"能不能拿到一次性授权凭证",便于审计和撤销
- **seccomp + AppArmor 双层 MAC**：一层限制 jail 内进程的系统调用（nsjail.ts 内嵌 BPF 策略）,另一层限制容器本身的能力和文件可见性（apparmor/sandbox-nsjail),文档中明确写出"假设 NsJail 被绕过"的假设前提,体现了纵深防御的设计意识
- **工程细节到位**：输入文件路径校验用 `O_NOFOLLOW` 逐级建目录防 symlink 攻击（`ensureDirNoFollow()`),输出产物有数量上限和截断元数据而不是静默丢弃

---

## 5. 潜在不足与优化空间

以下为基于已读代码的推测性评估,标注为分析判断而非代码直接证实的结论：

- **冷启动与排队延迟**：架构上每次执行都要走 BullMQ 入队 → Worker 拉取 → 构造签名请求 → HTTP 调用沙盒执行器 → NsJail spawn 子进程 的链路（[service/src/service/router.ts](https://claude.ai/epitaxy/service/src/service/router.ts) → [service/src/workers.ts](https://claude.ai/epitaxy/service/src/workers.ts) → [api/src/nsjail.ts](https://claude.ai/epitaxy/api/src/nsjail.ts)),比直接本地 spawn 多了至少两次网络跳转和一次队列调度;如果叠加 KVM microVM 路径（`launcher/src/main.rs`）,还要加上 VM 启动时间——本地代码中没有看到针对 microVM 路径的"预热池"或"warm pool"机制,高并发下这部分延迟可能被放大。此为**架构推断,本地代码未直接证实是否存在预热优化**。
- **阻塞式 HTTP 等待模型**：`/exec` 路由用 `job.waitUntilFinished(queueEvents, JOB_COMPLETION_WAIT_TIMEOUT_MS)` 阻塞等待任务完成（router.ts:~315),意味着网关进程要为每个长耗时任务维持一条等待中的 HTTP 连接;在 `JOB_COMPLETION_WAIT_TIMEOUT_MS` configured 较长、且并发量大时,可能对网关层连接数/内存造成压力。具体阈值及是否有降级策略未在已读范围内确认。
- **单点依赖**：Redis 既承载 BullMQ 队列,又承载会话归属（`recordSessionOwnership`)等状态,若 Redis 不可用会同时影响调度和鉴权链路——代码里看到了 Redis 连接重试/退避逻辑（queue.ts:39-57),但没有看到队列层面的多 Redis 实例/分片方案,存在单点故障风险（基于配置推断,未在代码中找到多活方案）。
- **AppArmor 文档与 compose 配置存在不一致**：`docker-compose.yaml` 中 `sandbox-runner` 服务显式设置 `privileged: false`,但 [apparmor/README.md](https://claude.ai/epitaxy/apparmor/README.md) 文档描述该容器"目前以 `privileged: true` 运行"——这说明文档可能针对的是另一种部署模式（例如 Helm/K8s 部署而非本地 compose),如果实际生产环境确实以 `privileged: true` 运行,则 AppArmor/seccomp 的"第二层防线"价值会被显著削弱,因为特权容器本身已能绕过大量命名空间限制。**这是需要向项目维护者确认的真实部署配置,而非可以从本仓库单一文件断定的结论。**
- **侧信道与内核漏洞面**：NsJail 隔离本质上仍共享宿主机内核(命名空间 + seccomp 是内核特性,不是硬件虚拟化边界),如果未开启 KVM microVM 选项(`KVM_ENABLED=false`),理论上仍存在"内核 0day 导致的沙盒逃逸"或"Spectre/Meltdown 类侧信道"风险,这类风险无法通过应用层代码消除。代码里把 KVM 隔离设计为**可选项**而非强制项,意味着部署方若图省事关闭它,实际安全等级会退化到纯命名空间隔离级别——**这是配置项层面的潜在安全隐患,具体是否默认开启取决于实际部署环境变量,本地代码未能确认生产默认值**。
- **清理失败的"隔离而非删除"策略**：`quarantineWorkspace()` 在清理失败时选择 chmod 000 而不是立即报错终止,虽然避免了任务阻塞,但如果底层磁盘空间持续被这类"隔离态"目录占用而清理重试又持续失败(例如 NFS 挂载异常场景),`startWorkspaceReaper()` 的重试机制是否有最大重试次数和告警并不在已读代码范围内确认,存在磁盘缓慢泄漏导致后续任务因磁盘满而失败的架构风险。

---

### 未在本地代码中确认 / 依赖外部实现的部分

- `api/src/spec-guard.c`（编译后的 `spec-guard` 二进制,是 jail 内实际执行的第一个进程）的具体防护逻辑未深入阅读,仅确认其被调用方式。
- `api/src/hosted-app.ts` 中对长期运行的"托管应用"预览模式使用的 `iptables`/`ip6tables` 防护细节未展开分析,该模式与一次性 `/exec` 执行路径是分开的子系统。
- NsJail、libkrun、BullMQ、Redis、AWS Lambda 本身的内部实现均为第三方/外部依赖,其自身安全保证不在本仓库代码范围内,依赖官方文档和既有安全记录。

如需对 `api/src/nsjail.ts` 的 seccomp 策略细节、`launcher/src/main.rs` 的 KVM 启动流程,或 `service/src/egress-gateway.ts` 的签名授权机制做更深入的逐行解读,请告知具体文件,我可以继续深挖。