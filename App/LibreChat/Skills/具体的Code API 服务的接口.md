

基于这几轮我们一路追踪到的调用方代码(`api/server/services/Files/Code/crud.js` 和外部 `@librechat/agents` 包里的 `BashExecutor.ts`/`types/tools.ts`),可以把 Code API 这个外部服务**对外暴露的接口契约**完整还原出来。**需要先声明一个重要边界**:`codeapi` 这个服务本身的源码不在任何我们能访问的仓库里,下面的接口定义是**从调用方(LibreChat + `@librechat/agents`)实际构造的请求/解析的响应,反向还原出来的契约**,不是直接读到服务端源码得出的——如果服务端有任何没有体现在调用方代码里的内部行为(比如更详细的错误码),我们是看不到的。

## 接口一:`POST /upload/batch` ——批量上传文件,建立存储身份

**用途**:把一批文件(比如技能绑定的脚本)上传进去,建立/复用一个"存储会话",并给每个文件分配一个 `fileId`。

**请求**(已验证 [crud.js:272-313](https://claude.ai/epitaxy/LibreChat-main/api/server/services/Files/Code/crud.js:272)):

```
POST {baseURL}/upload/batch
Content-Type: multipart/form-data

Headers:
  User-Agent: LibreChat/1.0
  User-Id: <req.user.id>
  <认证头,来自 getCodeApiAuthHeaders(req, bridgeWorkerId)>
  <可选执行档位头,来自 codeExecutionHeaders({ executionProfile, bridgeWorkerId })>

Form 字段:
  kind: 'skill' | 'agent' | 'user'        // 资源身份类型
  id: string                              // 技能ID/智能体ID(user 类型下仅作展示用,不参与路由)
  version?: number                        // kind=skill 时必填,技能版本号
  read_only?: 'true'                      // 可选,标记这批文件为只读基础设施
  file: <文件流 × N>                      // appendCodeEnvFile 逐个追加的文件内容
```

**响应**:

```ts
{
  message: string,                        // 'error' 表示整批全部失败
  storage_session_id: string,
  succeeded: number,
  failed: number,
  files: Array<{
    status: 'success' | 'error',
    fileId?: string,                      // 成功时分配的"身份证号"
    filename: string,
    error?: string,
  }>
}
```

**约束条件**(已验证):整体超时 `120000ms`,单次请求体大小上限 `maxContentLength`/`maxBodyLength` = `150 * 1024 * 1024`(150MB,[crud.js:22](https://claude.ai/epitaxy/LibreChat-main/api/server/services/Files/Code/crud.js:22) `MAX_FILE_SIZE`)。

## 接口二:`POST /exec` ——真正执行代码

**用途**:把一段命令(目前看到的用法都是 `lang: 'bash'`)连同之前上传好的文件引用一起发过去,在沙盒里挂载文件并执行。

**请求**(已验证 [BashExecutor.ts:296-383](https://claude.ai/agents-main%202/src/tools/BashExecutor.ts:296)):

```
POST {baseURL}/exec
Content-Type: application/json

Headers:
  User-Agent: LibreChat/1.0
  <认证头,来自 resolveCodeApiAuthHeaders(authHeaders)>
  <可选执行档位头>

Body (JSON):
{
  "lang": "bash",
  "code": "<模型想执行的 bash 命令文本>",
  "args"?: string[],
  "files"?: [                             // CodeEnvFile[],要挂载进沙盒的文件引用
    {
      "id": string,                       // 存储层的文件 uuid
      "resource_id": string,               // 这份文件归属的资源ID(技能/智能体ID)
      "name": string,
      "storage_session_id": string,
      "kind": "skill",                     // 或 "agent" / "user"
      "version"?: number                   // kind=skill 时必填
    }
  ],
  "runtime_session_hint"?: string,         // 有状态会话场景下,复用同一台"热机器"的亲和性提示
  "workspace_instance_id"?: string
}
```

**响应**(从结果解析代码反推,[BashExecutor.ts:392-466](https://claude.ai/agents-main%202/src/tools/BashExecutor.ts:392)):

```ts
{
  stdout?: string,
  stderr?: string,
  session_id: string,
  files?: FileRef[],                      // 这次执行产生/涉及的文件(新产物 + 回传的 inherited 文件)
  deleted_files?: string[],
  runtime_session_id?: string,
  runtime_status?: string,
  artifact_delivery?: {...},              // 产物投递状态(成功/失败/截断等)
  artifact_truncation?: {...},
  status?: 'completed' | ...              // 仅 workspace(有状态项目)模式下出现
}
```

其中 `FileRef` 的结构(已验证 [types/tools.ts:455-469](https://claude.ai/agents-main%202/src/types/tools.ts:455))：

```ts
{
  id: string,            // 存储文件 uuid
  resource_id?: string,  // 响应里的产物可能不带这个字段(没有归属信息)
  name: string,
  path?: string,
}
```

## `kind` 这个字段怎么决定沙盒内部的缓存作用域(已验证的注释说明)

[types/tools.ts:406-409](https://claude.ai/agents-main%202/src/types/tools.ts:406) 这段注释直接给出了 `codeapi` 内部用来算缓存 key 的公式:

```
sessionKey = <tenant>:<kind>:<id>[:v:<version>]
```

比如一个技能 ID 是 `abc123`、版本号是 `3`,在租户 `acme` 下,它的 sessionKey 就是 `acme:skill:abc123:v:3`——这正是"同一个技能,不同用户触发,能复用同一份已上传文件"的底层依据:**sessionKey 里完全没有 `userId` 这个维度**,所以同一个 `kind:id:version` 组合,不管是谁触发,打到的是同一个缓存槛。

## 一张图总结这两个接口怎么配合完成"技能脚本被执行"这件事

```
① 技能被触发
   handleSkillToolCall()
       └─ primeSkillFiles()
             └─ batchUploadCodeEnvFiles()
                   └─ POST /upload/batch  { kind:'skill', id, version, read_only:'true', file×N }
                   ← { storage_session_id, files:[{fileId, filename}] }
             (fileId 存进数据库,挂在这份 skillFile 的 codeEnvRef 上)

② 模型决定要执行脚本
   model 调用 bash_tool({ command: "bash skills/技能名/scripts/parse.sh input.csv" })
       └─ ToolNode 把①里存下来的文件引用,悄悄塞进 config.toolCall._injected_files
       └─ BashExecutor 读取 _injected_files → postData.files
             └─ POST /exec  { lang:'bash', code: command, files: [...] }
             ← { stdout, stderr, session_id, files: [...] }
```

## 需要诚实标注的边界

这份接口文档**完全是从调用方代码反推出来的"外部契约"**,不是读到 `codeapi` 自己的服务端源码得出的。比如:服务端内部具体怎么把 `files` 字段里的引用,解析成磁盘上真实的文件路径、怎么做 `chmod 444`、怎么判断"要不要把某个文件回显为 `inherited: true`"——这些服务端内部实现,这次完全无法验证,只能基于调用方的注释("codeapi 会……")做转述,不能保证跟服务端真实代码逐行对应。如果你需要更精确的服务端行为细节,需要拿到 `codeapi` 本身的源码仓库(类似我们之前专门把 `rag_api` 拉下来深挖的做法)。