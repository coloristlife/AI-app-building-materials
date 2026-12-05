# 深度解析：`_run_tools` 函数——唯一一条"连得上外部世界"的检索通道

> 引用行号为 [recall.py:804-863] 和它调用的 [cognee/modules/tools/text_to_sql/engine.py] 的实际代码。这条通道的"硬核"程度其实超出表面——`recall.py` 里那一层只是个薄壳,真正的技术深度藏在它调用的 `run_text_to_sql()` 引擎里,下面两层都拆开讲。

---

## 通俗比喻：唯一一个"能打电话给外部银行查账"的柜员,而且必须先验证身份

前面四个检索窗口（会话、轨迹、图谱、代码）**都只在"本公司自己的档案室里"翻找**。`_run_tools` 是唯一一个**能拨外线电话,直接问别的银行（外部 SQL 数据库）要数据**的柜员。正因为这是"打外线"，公司对他的管理格外严格：

1. **柜员上岗前先看公司总开关有没有打开**——没开,**不是悄悄不干活,而是当场拒绝受理并明确告诉你"这项服务没开"**。
2. **他一次只打一个电话,打完一家银行的电话,再打下一家**——不是同时拨十个电话。
3. **他不会自己editable直接改银行账本**——他随身带着一个"翻译官"（LLM），负责把你的中文问题翻译成银行听得懂的查账指令（SQL），**但这个翻译官被绑定了一个紧箍咒：只能问"查询"类的问题,绝对不能说出"修改"、"删除"这类指令**，而且**翻译官每次翻译失败,柜员都会把失败原因念给他听,让他换个说法再翻译一次,最多给 3 次机会**。

---

## 一、`recall.py` 层的 `_run_tools`——薄壳：开关检查 + 顺序遍历

### 第 1 步：唯一一处"显式要求的 scope 被禁用时直接报错"而非静默返回空 [812-823]

```python
tools_config = get_tools_config()
if not tools_config.tool_calls_enabled:
    raise CogneeValidationError(
        message=(
            "Recall scope 'tools' requested but tool calls are disabled. "
            "Set TOOL_CALLS_ENABLED=true and register a connection with "
            "cognee.tools.register_sql_connection(...) to enable it."
        ),
        name="ToolCallsDisabledError",
    )
```

注释解释了这个特殊待遇的原因（[813-816]）："`'tools'` scope 从来不会通过 `'auto'`/`'all'` 隐式带出来，意味着这是用户**明确要求**的——如果悄悄返回空结果,会被误读成'没有数据'，所以必须大声报错"。这是我们审过的五个 runner 里**唯一一处"失败就抛异常"而非"失败就返回空"**的设计,和其余四个的 fail-open 哲学正好相反——**因为只有这个 scope 永远不会被系统自动带入,一旦被要求,就代表用户意图非常明确,系统没有"猜测用户是不是真的想用"这个容错空间**。

### 第 2 步：连接名单解析 [825-834]

```python
caller_user_id = await _resolve_user_id(user)
user_uuid = _UUID(caller_user_id)
connection_names = tool_connections or [
    connection["name"] for connection in await list_tool_connections(user_uuid)
]
if not connection_names: return []
```

**`tool_connections` 参数优先**（调用方可以显式指定只查哪几个连接）；没指定就**查这个用户名下注册过的所有连接**。如果一个连接都没有,**这里是静默返回空**——和第 1 步那个"显式要求但功能被禁"不同,"功能开着但没注册任何连接"被当作正常的"没有可查的东西"，不触发报错。

### 第 3 步：**顺序**遍历每个连接，并精确区分两类失败 [838-862]

```python
entries: list[RecallResponse] = []
for connection_name in connection_names:
    # Authorization failures (unknown/non-owned name) raise;
    # generation/execution failures come back as success=False
    # entries so one dead database never aborts a multi-source recall.
    result = await run_text_to_sql(user_uuid, connection_name, query_text)
    ...
    entries.append(ResponseToolEntry(source="tools", tool_name=TOOL_NAME, question=query_text,
        text=result.render_text(), success=result.success, error=result.error, structured=result.structured()))
return entries
```

再次确认——**这是一个普通的 `for` 循环，`await` 在循环体内部**，和主循环一样是**逐个连接顺序查,不是同时查**。注释划出了一条精确的责任边界：**授权失败（连接名不存在/不属于这个用户）会直接抛异常中断整次 recall**；**生成失败或执行失败,不会抛异常,而是包装成 `success=False` 的正常条目**——"一个挂掉的数据库,不应该拖垮整次多数据源检索"。

---

## 二、底层引擎 `run_text_to_sql()`——真正的技术硬核都在这里

### 第 1 层防护：模式自省,拿不到表结构直接认输,不硬猜 [126-139]

```python
try:
    schema = await introspect_schema(engine, allowed_tables=connection.get("allowed_tables"), max_tables=config.text_to_sql_max_schema_tables)
except Exception as error:
    result.error = f"Could not read the database schema: {error}"
    return result
if not schema:
    result.error = "The database exposes no readable tables."
    return result
```

**`allowed_tables` 是连接级别的白名单**——哪怕这是一个授权连接,也可以进一步限定"只允许看这几张表"，`max_tables` 还限制了自省时最多读多少张表的结构（防止对一个超大数据库做模式自省时开销失控）。**拿不到表结构就直接放弃,不会让 LLM 凭空猜一个不存在的表名去生成 SQL**。

### 第 2 层防护（核心）：生成→校验→执行→失败反馈→重试,**和我们之前审过的 LLM 结构化输出自我修正重试是同一套设计哲学** [141-174]

```python
previous_attempts = ""
for attempt in range(1, config.text_to_sql_max_attempts + 1):
    result.attempts = attempt
    try:
        generated = await _generate_sql(question, schema, dialect, max_rows, previous_attempts)
        sql = ensure_limit(validate_select(generated), max_rows)
    except SqlGuardError as error:
        previous_attempts += f"Query: {generated!r} -> Rejected: {error}\n"
        result.error = str(error)
        continue
    except Exception as error:
        previous_attempts += f"Query: <not generated> -> Error: {error}\n"
        continue

    result.sql = sql
    try:
        rows, truncated = await execute_readonly(engine, sql, max_rows)
    except Exception as error:
        previous_attempts += f"Query: {sql} -> Executed with error: {error}\n"
        continue

    result.success = True
    ...
    return result
```

**`previous_attempts` 这个累积字符串就是"自我修正记忆"**——每一次失败（无论是 SQL 语法被安全护栏拒绝,还是生成失败,还是执行报错）都会被追加进这个字符串,下一次调用 `_generate_sql()` 时**把这份"失败史"原样喂给 LLM**（[74-90]）：

```python
system_prompt = render_prompt(_SYSTEM_PROMPT_PATH, context={..., "previous_attempts": previous_attempts or "No attempts yet"})
```

——这和我们很早之前深挖过的 `_acreate_json_fallback()` 里"把上次的校验错误反馈给模型,让它自我修正"是**完全相同的设计模式**，只是这次修正的对象是 SQL 语句而不是 JSON。文件开头的 docstring 自己点名了这个血缘关系（[3-4]）："Ports the generate → execute → feed-errors-back retry loop from `NaturalLanguageRetriever` (NL→Cypher) to SQL"——**这套"生成-执行-反馈-重试"的模式,原本是为自然语言转 Cypher 查询设计的,这里被移植过来复用在 SQL 场景**，说明这是系统里一个被反复验证、反复复用的通用模式，不是这里专门发明的。

### 第 3 层防护：SQL 安全护栏——只认 `SELECT`，强制加 `LIMIT`

```python
sql = ensure_limit(validate_select(generated), max_rows)
```

`sql_guard.py` 的文件头注释直接点明了防护的层次（[1-4]）："SELECT-only validation for LLM-generated SQL... 作为纵深防御的一层(和只读连接+仅回滚执行器+SELECT-only数据库角色一起)"——**这意味着"只准 SELECT"不是靠这一层文本校验单独兜底的**，而是**文本层校验 + 数据库连接层的只读角色 + 执行器层的只回滚事务,三层叠加的纵深防御**，哪怕这一层正则/解析校验被某种刁钻的 SQL 注入绕过了,下面还有数据库权限和事务回滚两道防线。`validate_select()` 的注释还专门提到一个细节（[18]）：要能分辨"一个叫 `updated_at` 的列名"（应该放行）和"`; UPDATE ...`"（必须拒绝,哪怕是藏在字符串里的隐藏 UPDATE 语句）——说明这个校验器做的不是简单的关键词黑名单匹配,而是真正解析 SQL 语句结构。

### 第 4 层设计决策——"空结果集算成功，不浪费重试次数" [168-169]

```python
# An empty result set is a valid answer — don't burn retries on it.
result.success = True
```

这是文件 docstring 里明确提到的"两个刻意的不同点"之一（[4-7]）：和它移植来源的 NL→Cypher 检索器相比,**这里特意把"SQL 跑成功了,但没查到任何行"当作成功,不会触发重试**——因为"数据库里确实没有符合条件的记录"是一个完全合理的真实答案,不应该被误判成"生成的 SQL 有问题"而浪费一次重试额度。

### 第 5 层设计决策——重试耗尽后,**返回一个带着详细 `error` 的失败结果,不是静默空列表** [176-181]

```python
logger.warning("text_to_sql exhausted %d attempts for connection '%s'", config.text_to_sql_max_attempts, connection_name)
return result   # result.success 仍是 False，result.error 带着最后一次失败的具体原因
```

文件 docstring 第二个"刻意不同点"（[5-7]）："耗尽重试次数后返回一个明确的错误结果,而不是静默的空列表"——这和我们之前见过的很多"失败就返回空列表"的 fail-open 模式形成对比：**这里选择让调用方（最终体现在 `ResponseToolEntry.error` 字段里）清楚地看到"这次没查到,是因为尝试了 N 次都没能生成一条能跑的 SQL"，而不是让它看起来像"这个数据源里压根没有相关数据"**——这个区分对于一个连接外部真实数据库的功能而言很重要：用户需要知道"没查到"和"查询失败"是两件不同的事。

---

## 小结：`_run_tools` 的纵深防护和自愈机制一览

|层级|机制|目的|
|---|---|---|
|功能总开关|`TOOL_CALLS_ENABLED`，显式要求但未开启 → 直接报错|外部数据库访问必须是刻意的,不能被意外触发|
|连接授权|`get_tool_connection` 失败即抛异常|不允许查未授权/不存在的连接|
|模式自省|读不到表结构直接认输,`allowed_tables` 白名单|不让 LLM 凭空编造表结构|
|SQL 生成|生成→校验→执行→失败反馈→最多 N 次重试|和 NL→Cypher 共享的自我修正模式|
|SQL 安全|只认 SELECT + 强制 LIMIT + 只读连接 + 仅回滚执行器|三层纵深防御,防止生成出破坏性语句|
|空结果语义|空结果集=成功,不浪费重试|避免把"确实没数据"误判成"查询失败"|
|耗尽后行为|返回带 `error` 的失败结果,不是静默空列表|让调用方能区分"没数据"和"没查成功"|
|多连接容错|单连接失败不中断整次多源 recall|一个外部数据库挂了不影响其他数据源|

需要我继续深挖哪一块？比如 `execute_readonly()` 具体怎么实现"只回滚事务"这层防护（是用数据库原生只读事务,还是应用层强制 `ROLLBACK`），或者 `text_to_sql_system.txt` 这个 prompt 模板具体怎么把 `schema`/`dialect`/`previous_attempts` 组织成给 LLM 的指令？[[`execute_readonly()` 的真实防护层数,和 prompt 模板怎么组装]]


----
# 通俗解释
这是一段极其精彩且充满“工业级安全考量”的代码！如果说前面的代码处理的是自己家的“档案室”，那么 `_run_tools` 就是在处理一件危险的事情：**允许大模型（LLM）通过自动写 SQL，直接去摸外部生产环境的数据库。**

为了防止 AI 一不小心写出 `DROP TABLE` 删库跑路，或者因为写错 SQL 把系统搞崩，Cognee 在这里堆砌了极其夸张的**纵深防御体系**。

我们按照老规矩：**先用通俗比喻讲透，再进行硬核的技术逐层拆解。**

---

### 👑 通俗比喻：唯一的“外线外呼专员”与他的“安全防爆服”

前面四个科室（会话、轨迹、图谱、代码）都只能在公司内网的档案室里翻资料。而 **`_run_tools` 是唯一一个能拨通外线，去问外部银行（外部 SQL 数据库）要数据的柜员。**

因为直接连着外部真金白银的数据库，公司对他的安保级别提到了最高：
1. **总闸门限制：** 上岗前先看公司大楼的“外线总开关”开没开。如果没开，他绝不偷摸干活，而是当场拍桌子拒绝：“对不起，外线功能没开！”（唯一一个报错拒绝而不是静默返回空的通道）。
2. **防爆隔离服（SQL 护栏）：** 柜员自己不懂 SQL，他带了一个外国翻译官（LLM）。但公司给翻译官穿上了几层防爆服：
   * 翻译官写出来的每一句话，必须被安全员（`sql_guard`）检查——**只准看（SELECT），绝对不准改（UPDATE/DELETE/DROP）**。
   * 如果翻译官写错了一句，安全员会把错误原因狠狠摔在他脸：“你这句语法错了，原因在这，重写！”（生成-报错-重试的自愈循环）。
3. **安全底线：** 就算翻译官失手，底层的数据库也是只读账号，而且执行完不管成功失败强制回滚（Transaction Rollback）。即便外线翻车，也绝不污染外面的账本。

---

### 🛠️ 专业解析：逐层拆解 `_run_tools` 的双层硬核架构

整条通道分为**上层薄壳（`recall.py`）**和**底层引擎（`run_text_to_sql`）**。

---

## 一、 上层薄壳层：`recall.py` 里的 `_run_tools`

### 第 1 步：全场唯一的“硬性报错”待遇 [recall.py:812-823]
```python
tools_config = get_tools_config()
if not tools_config.tool_calls_enabled:
    raise CogneeValidationError(
        message="Recall scope 'tools' requested but tool calls are disabled...",
        name="ToolCallsDisabledError",
    )
```
*   **专业解析：** 这是全系统 5 个 runner 中**唯一一个“失败直接抛异常”**的通道。为什么其他通道（图谱、会话）没数据就静默返回空，而这里不行？
*   因为正如源码注释所说：`tools` 这个 scope 永远不会被 `auto` 或 `all` 隐式带出来。**它必须由用户显式点名要求。**既然用户明确点了名，但管理员却把开关关了，这就不是“没数据”，而是“配置错误”。大声报错能立刻帮开发者排查问题，防止被误读为“数据库里刚好没数据”。

### 第 2 步：逐个串行拨号与风险隔离 [recall.py:838-862]
*   代码是一个标准的 `for connection_name in connection_names:` 循环。这意味着**如果有多个外部数据库连接，它是按顺序（Sequential）挨个去查的**。
*   **精妙的容错边界：**
    *   **授权失败（连接名根本不存在/不属于你）：** 直接抛异常，中断整次 Recall。
    *   **生成/执行失败（LLM 写错 SQL 或是数据库连不上）：** **绝不抛异常中断！** 而是把结果包装成 `success=False` 的错误条目塞进返回列表里。
    *   *哲学：* 一个外部第三方的垃圾数据库挂了，**绝对不能拖垮和污染 Cognee 其他核心知识图谱的正常召回**。

---

## 二、 底层引擎层：`run_text_to_sql()` 的五层纵深防御

这才是真正体现工业级安全的地方。它把大模型转 SQL 的风险压到了最低：

### 🛡️ 防御第 1 层：模式自省与白名单门槛 (`allowed_tables`)
*   引擎在动工前，先去目标数据库“照镜子”（`introspect_schema`），把有哪些表、有哪些字段摸清楚。
*   它支持 **`allowed_tables` 白名单**。哪怕你有这个数据库的密码，管理员也可以死死限定：“大模型这次只准看 `users` 和 `orders` 这两张表，其他敏感的 `salaries`（薪资表）看都不准看。” 摸不到表结构，直接认输，绝不让 LLM 盲猜。

### 🛡️ 防御第 2 层：生成 ⇄ 校验 ⇄ 报错反馈 ⇄ N次重试（自我修正闭环）
*   这是整个引擎最强大的地方（复用了 NL→Cypher 的经典自愈模式）。
*   `previous_attempts` 字符串充当了“错题本”。当 LLM 第一次生成的 SQL 带有非法字符被拒绝，或者拿到数据库去执行时报错了：
    *   **系统不会直接放弃，而是把报错信息追加到 `previous_attempts` 里，像训孩子一样再次甩给 LLM：** *“你刚才写的这句 SQL 报错了：[错误信息]。请根据错误修正，重新生成！”*
    *   通过这种微调循环（最多尝试 `text_to_sql_max_attempts` 次），LLM 通常能在第 2 或第 3 次修正好语法错误。

### 🛡️ 防御第 3 层：SQL 安全护栏（SELECT-only + 强制 LIMIT）
*   `sql_guard.py` 负责文本层面的终审。
*   它不是简单的用黑名单去搜关键词（比如搜有没有 `DROP`），而是**真正解析 SQL 语法树（AST）**。它能聪明的辨别出“一个名叫 `update_date` 的列名（合法）”和“真正的 `UPDATE table SET...`（非法）”。
*   它强制检查：**必须是纯 SELECT 语句，并且必须自动追加 `LIMIT max_rows`**，防止 LLM 一不小心写出 `SELECT * FROM big_table` 导致外部数据库直接被 SELECT 撑爆内存（OOM）。

### 🛡️ 防御第 4 层：空结果集等于成功（不浪费重试额度）
*   代码中有一句极其人性化的注释：*“An empty result set is a valid answer — don't burn retries on it.”*
*   如果 SQL 语法完全正确，也成功执行了，但由于库里真没有符合条件的数据，返回了 `0` 行记录：
*   **系统果断判定 `success = True`。** 它知道“确实没查到数据”是一个合法的真实业务结果，而不是 LLM 报错，绝不把宝贵的重试次数浪费在这种地方。

### 🛡️ 防御第 5 层：耗尽重试后的“诚实报错”
*   如果 LLM 把重试次数全耗光了，依然没能写出一句能跑通的 SQL：
*   它**不会**像其他弱鸡系统那样静默返回一个空列表。它会老老实实把 `success = False` 以及**最后一次报错的具体原因（`error` 字段）**带回给上层，最终体现在 `ResponseToolEntry.error` 里。让调用方清清楚楚地知道：“这次没数据，不是因为库里没有，而是因为我们的 AI 翻译官写不出正确的查询 SQL。”

---

### 💡 架构师点评

`_run_tools` 的实现堪称大模型应用开发（LLM Application Development）中处理不确定性风险的**教科书级范本**。

大模型天生具有幻觉和胡言乱语的倾向。Cognee 没有盲目地让大模型直接直连数据库，而是通过：
1. **模式白名单约束范围**
2. **AST 语义级语法安全守卫**
3. **基于错题本的 Self-Correction 闭环**
4. **失败结果的诚实上报**

将一个“极其危险的 SQL 盲写工具”，硬生生改造包装成了一个高容错、高安全的**企业级外部数据外呼通道**。

----

# 精确回答：两个问题分开看——"只能连用户提供的库"是对的；"有没有读写权限"要分两条完全独立的路径来看

## 一、确实只能连"用户明确注册过"的数据库——不是随便连

[tools.py:5-13] 的模块文档直接写明了整个工具连接的注册流程：

```python
await cognee.tools.register_sql_connection(name="analytics", connection_string="postgresql://ro_user:pw@host:5432/analytics")
await cognee.tools.list_sql_connections()
await cognee.tools.remove_sql_connection("analytics")
```

**`_run_tools` 只会遍历这个用户名下通过 `register_sql_connection()` 显式注册过的连接**（[recall.py:830-832] 的 `list_tool_connections(user_uuid)`）——没注册过的数据库,`_run_tools` 根本不知道它存在,碰不到。这一点你的理解是对的。

## 二、读写权限——`recall()` 这条路径（`_run_tools`）是**严格只读**，但 `cognee.tools` 这个更大的工具箱其实**另外藏着一条独立的写入通道**

这是需要纠正/补全的地方——不是"有或没有"这么简单，是**两条完全分开的路径，权限模型完全不同**。

### 路径 A：`recall()` → `_run_tools` → `run_text_to_sql()` ——**三层叠加，严格只读，无论如何都不能写**

[executor.py:1-6, 39-56] 文件头注释直接写明：

```python
"""Rollback-only execution of guarded SQL against an external database.
Never commits: the transaction is explicitly marked read-only on Postgres
and always rolled back, so even a statement that somehow passed the SQL
guard cannot persist a write."""

async def execute_readonly(engine, sql, max_rows):
    async with engine.connect() as connection:
        if connection.dialect.name == "postgresql":
            await connection.execute(text("SET TRANSACTION READ ONLY"))   # 第①层：事务级强制只读
        result = await connection.execute(text(sql))
        ...
        await connection.rollback()    # 第②层：无论跑了什么,最后一律回滚,永不提交
```

加上我们之前审过的第③层——`validate_select()`（SQL 文本层只认 `SELECT`）。**三层防御叠在一起**：

1. 文本解析层：只允许 `SELECT` 语句通过。
2. 事务层：Postgres 下强制 `SET TRANSACTION READ ONLY` + **最后永远 `rollback()`，从不 `commit()`**——哪怕前两层都被绕过,写操作也不可能真正持久化。
3. 数据库角色层（[tools.py:40-43]）："Use a database role that only has SELECT grants — cognee additionally enforces read-only execution, but **the role is the final safety layer**"——`register_sql_connection()` 的文档明确建议你给 cognee 的那个数据库账号**本身就该是一个只有 SELECT 权限的角色**，cognee 自己做的只读强制是**额外加的保险,不是唯一依靠**。

**结论：走 `recall(scope=["tools"])` 这条路,无论如何都不可能对数据库产生任何写入效果**。

### 路径 B：`cognee.tools.*` 这套 SDK 里，**另外存在一条完全独立、默认关闭、需要人工审批的写入通道**——但它**不经过 `recall()`，不是 `_run_tools` 的一部分**

[tools.py:27-49, 81-143]

```python
async def register_sql_connection(..., allow_writes: bool = False, ...):
    """Set allow_writes=True (with a role that has UPDATE grants) to opt this
    connection into approval-gated write-back: correction proposals drafted
    via propose_sql_write and applied only by an explicit apply_write_proposal call."""

async def propose_sql_write(connection, instruction, ...) -> dict:
    """Draft a correction UPDATE as a reviewable proposal — nothing executes."""

async def apply_write_proposal(proposal_id, ...) -> dict:
    """Execute a reviewed proposal against its source database.
    This is the ONLY path that commits a write."""
```

这条通道有一整套"提案→审批→执行"的流程，拆开看：

1. **默认关闭,且是连接级别的二次开关**：`allow_writes=False` 是默认值,必须注册连接时显式传 `allow_writes=True`，并且**这个连接本身要配一个真正有 `UPDATE` 权限的数据库角色**——否则即便 cognee 这边放行,数据库角色层也会拒绝。
2. **还有一个独立的全局功能开关**：`TOOL_WRITE_CALLS_ENABLED=true`，**和 `_run_tools` 用的 `TOOL_CALLS_ENABLED` 是两个不同的开关**——读是一个开关管,写是另一个开关管,互不影响。
3. **"提案"和"执行"被拆成两次独立调用,中间没有自动衔接**：`propose_sql_write()` 只是**起草**一条 UPDATE 语句和"预计会影响多少行"的**干跑估算**,**不会真正执行任何东西**；只有调用方另外再调一次 `apply_write_proposal(proposal_id)`，才会真正提交。[129-134] 的文档特别强调："**这是唯一会真正提交写入的路径**。如果实际受影响的行数超过配置上限,或者和干跑估算不一致,会回滚并把这个提案标记为失败"——多了一层"执行前再核对一次"的保险。
4. **还有一条"自动发现问题、起草修正方案"的联动功能**：`propose_corrections()`——扫描我们之前深挖过的 `contradicts` 边（contradiction detection 产生的矛盾事实标记）,自动对"能在这个数据库里修正的矛盾"起草一条 UPDATE 提案——但同样,**只是起草,不会自动执行**。

---

## 一句话总结

**`_run_tools`（也就是 `recall()` 走的那条路）本身是纯只读,三层防御,永远不可能写数据库**。但 cognee 的"工具"子系统**整体**而言,确实设计了一条**完全独立、默认关闭、需要连接级+全局级两道开关、并且必须"起草→人工/显式审批→单独执行"三步走**的写入通道——它**不属于 `recall()`/`_run_tools` 的调用范围**，是另一套需要调用方主动走 `cognee.tools.propose_sql_write()` + `apply_write_proposal()` 才会触碰到的独立功能。两者权限模型完全不共享,不会因为你开了写入功能,`recall()` 的检索路径就跟着变得能写。

需要我继续深挖哪一块？比如 `apply_write_proposal()` 内部那个"干跑估算行数 vs 实际行数不一致就回滚"的具体比对逻辑,或者 `propose_corrections_from_contradictions()` 怎么把一条 `contradicts` 边翻译成一条具体的 UPDATE 语句？[[干跑估算行数 vs 实际行数不一致就回滚]]