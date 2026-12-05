这是个很好的"收口"问题,把前面聊的所有线索汇总到一张表里就清楚了。总共有 **5 种触发场景**,分成"内容真的变了"(4种)和"只是向量索引重建、内容没变"(1种)两类。

## 内容真的会新增/修改/删除的 4 种触发场景

### ① 用户在设置页手动操作(`Personalization.svelte`)

用户自己点"添加记忆""编辑""删除",走的是最简单的一条链路,**跟当前是不是在聊天、用的哪个模型完全无关**——随时可以在设置页操作。

对应接口:`/memories/add`、`/memories/{id}/update`、`/memories/{id}` DELETE、`/memories/delete/user`(清空全部)。

内部调用的是**单条 DAO 方法**(`insert_new_memory`/`update_memory_by_id_and_user_id`/`delete_memory_by_id_and_user_id`/`delete_memories_by_user_id`),**不经过** `apply_memory_operations`。

门槛:只需要 `check_memories_permission`(功能开关 `memories.enable` + 用户 `features.memories` 权限),不涉及"这个模型允不允许用记忆"这类聊天场景专属的检查。

### ② 模型在对话中主动调用"单动作"工具

模型自己判断"这句话该记下来/该改/该删",调用 `add_memory`、`replace_memory_content`、`delete_memory` 这三个工具之一。

每个工具各自调各自的单条 DAO 方法(`add_memory`→`insert_new_memory`,`replace_memory_content`→`update_memory_by_id_and_user_id`,`delete_memory`→`delete_memory_by_id_and_user_id`),同样**不经过** `apply_memory_operations`。

触发时机完全由模型自主决定,没有轮次限制,理论上每句话都可能触发一次(受限于模型自己对提示词里"别记一次性小事"这类规则的理解)。

### ③ 模型在对话中主动调用"批量操作"工具 `update_memory`

模型一次性生成一组 `add`/`replace`/`move`/`remove` 操作(比如同时清理好几条相关记忆),走 `update_memory` 工具 → `apply_memory_operations`,带我们详细讲过的原子性(全部成功或全部回滚)、精确匹配去重、按 id 归属检查这套逻辑。

②③ 共同的门槛(在 `utils/tools.py` 里统一判断,`[Ref: backend/open_webui/utils/tools.py:653-666]`):

- 这个模型的"内置工具类别"里 `memory` 这一类被管理员打开(`is_builtin_tool_enabled('memory')`,对应前端 `workspace/Models/BuiltinTools.svelte` 的开关)
- 当前这轮对话的 `features.memory` 标志为真(聊天界面上的功能开关,可能是每次对话可勾选/取消)
- 这个模型自己的能力声明允许用记忆(`model.info.meta.capabilities.memory`,默认允许)
- 用户有 `features.memories` 权限

### ④ 后台自动复盘(唯一一个"系统自己决定要不要触发",不是模型主动发起的)

不需要模型"想"去记东西,而是系统在**每隔 N 轮对话结束后**(默认 10 轮,`memories.review_interval_turns`),**主动**发起一次独立的 LLM 调用,让它审视最近的对话和现有记忆清单,自己判断该不该生成 `add`/`replace`/`move`/`remove` 操作,生成的结果同样走 `update_memories` → `apply_memory_operations`。

额外的门槛(比②③多一条):

- 全局配置 `memories.background_review.enable` 必须为真(**默认是 `False`,也就是说这个触发场景默认是关闭的**,需要管理员显式打开)
- 轮次计数到达 `review_interval_turns` 的整数倍才触发一次,不是每轮都跑
- 以异步任务方式在后台跑,不阻塞当前这轮的回复

## 只重建"检索索引"、不改内容的 1 种场景(容易被误当成"更新")

`/memories/reset`(用户自己触发,重建自己的向量集合)和 `/memories/reindex`(管理员触发,重建全站所有用户的向量集合)。这两个**不会新增、修改或删除任何一条记忆的 SQL 原文**——它们做的事情是我们前面讲过的"删掉向量集合 → 从 SQL 重新拉全量 → 重新生成向量 → 灌回去"。严格来说这不算"记忆内容的更新",而是"检索层的一次强制刷新",但因为也会重新调用一遍 embedding、重新写向量库,容易被误认为是第 6 种"更新"场景,这里特意拎出来区分清楚。

## 一张表总结

| 场景           | 谁发起      | 走哪个执行函数                           | 前置门槛                                     |
| ------------ | -------- | --------------------------------- | ---------------------------------------- |
| ① 手动设置页操作    | 用户       | 单条 DAO 方法                         | `memories.enable` + 权限                   |
| ② 模型调用单动作工具  | 模型       | 单条 DAO 方法                         | ②③共同门槛(见上)                               |
| ③ 模型调用批量操作工具 | 模型       | `apply_memory_operations`         | ②③共同门槛(见上)                               |
| ④ 后台自动复盘     | 系统(默认关闭) | `apply_memory_operations`         | ②③门槛 + `background_review.enable` + 轮次间隔 |
| (非内容变化)重建索引  | 用户/管理员   | `reindex_memory_vectors_for_user` | 无额外权限(reset需登录,reindex需管理员)              |

一句话总结:**真正"新增/修改/删除记忆内容"的触发口只有 4 个,其中 1 个是用户在设置页手动操作(几乎无门槛),3 个都发生在聊天过程中且共享同一套"功能开关+模型能力+用户权限"三重门槛,唯独"后台自动复盘"这一个场景是系统自己主动发起、而不是模型或用户主动请求的,而且默认是关闭状态。**