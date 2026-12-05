

# 深度解析：两次"开实弹演习"的行数比对——`_dry_run_update` vs `apply_write_proposal` 的精确比对逻辑

> 引用行号为 [write_proposals.py:85-91, 316-386] 的实际代码。这套机制比"估算 vs 实际"这个简单描述要精细得多——**它不是一次静态分析估算,而是两次真枪实弹地对数据库执行同一条 UPDATE,只是第一次打完立刻撤销子弹**。

---

## 通俗比喻：拆弹演习打两次，第二次必须和第一次的弹着点分毫不差

想象一个拆弹专家要处理一枚真正的炸弹（一条会改数据的 `UPDATE` 语句）。规矩是：

1. **第一次演习（起草提案时的"干跑"）**：专家先**真的按下了引爆按钮**（真实执行这条 UPDATE，让数据库老老实实报出"这一下会炸到多少个目标"），**但炸弹连的是一根"假引线"**——炸完立刻有人把现场恢复原样（事务 `rollback()`），**什么都没真的发生过**，只是记下了"刚才那一下,炸到了 N 个目标"这个数字,存进档案。
2. **时间过去了一段（人工审批期）**——档案存着,炸弹区域暂时没人动它,但**谁都不能保证这段时间里没有别人悄悄进去改了点什么**。
3. **第二次（真正 `apply` 的那一刻）**：专家**再按一次同样的引爆按钮**，这次是**真引线**——但在真正"焊死"（`commit()`）之前,专家会先核对一下："这次炸到的目标数,和档案里记的那次演习数字,**一模一样吗**？" **只要有一丝偏差,哪怕只多炸中或少炸中一个目标,立刻停手,把这次也当成没发生过（再回滚一次）**——因为这意味着"现场已经和当初演习时不一样了,原来的授权已经过期"。

---

## 专业解析：两次调用,分别发生在"起草"和"执行"两个完全不同的时间点

### 第一次：起草提案时的"干跑"——`_dry_run_update()` [85-91]

```python
async def _dry_run_update(engine, sql: str) -> int:
    """Execute the UPDATE in a transaction, capture rowcount, ALWAYS roll back."""
    async with engine.connect() as connection:
        result = await connection.execute(text(sql))
        affected = result.rowcount
        await connection.rollback()
    return affected
```

**关键点：这不是"预测"，是"真的在数据库上跑了一次"**——`connection.execute(text(sql))` 执行的就是这条真正的 `UPDATE` 语句,数据库引擎会**实际扫描并标记**所有匹配 `WHERE` 条件的行,`result.rowcount` 是**数据库自己汇报的真实受影响行数**（不是 cognee 自己用正则/静态分析猜出来的估算值）。**唯一的区别是最后一步 `rollback()`，让这次真实的修改永不落地**。这个数字被存进 `ToolWriteProposal.estimated_rows` 字段（[write_proposals.py:78]），作为"档案"记录下来。

调用这个函数时传入的是 `write_engine`——**也就是我们前面见过的那个专门给写路径用的、独立于只读引擎的 `AsyncEngine`**（因为 `UPDATE` 语句本身，走只读引擎会被数据库服务器端的 `default_transaction_read_only=on` 直接拒绝,压根跑不起来——必须用有写权限的连接,才能真正测出"如果真的执行,会影响多少行"这个数字）。

### 第二次：真正应用时——`apply_write_proposal()` [316-386] 里的三路分支比对

```python
async with write_engine.connect() as db_connection:
    result = await db_connection.execute(text(row.sql))
    affected = result.rowcount

    if affected > config.text_to_sql_max_affected_rows:
        await db_connection.rollback()
        error_message = f"Rolled back: {affected} row(s) affected, cap is {config.text_to_sql_max_affected_rows}."
    elif row.estimated_rows is not None and affected != row.estimated_rows:
        await db_connection.rollback()
        error_message = (
            f"Rolled back: {affected} row(s) affected but {row.estimated_rows} "
            "were estimated at proposal time — the data changed since review. "
            "Re-propose to get a fresh estimate."
        )
    else:
        await db_connection.commit()
```

**这里又真实执行了一次同一条 `row.sql`**——注意,这次执行的 SQL 语句文本和第一次干跑时完全相同（存在 `row.sql` 里,取出来原样再跑一次）。得到真实的 `affected` 行数之后,**依次**走两道判断：

**第一道判断——绝对上限检查,和"干跑估算值"无关**：

```python
if affected > config.text_to_sql_max_affected_rows:
```

**这一条判断压根不看 `estimated_rows` 是多少**——它是一道独立的、硬性的"熔断上限"：哪怕干跑时估算的和实际完全一致,**只要绝对数值超过配置的上限（`text_to_sql_max_affected_rows`），照样回滚**。这是为了防范"干跑时数据量不大,但审批流程拖了很久,这期间数据暴涨,现在一跑影响了几十万行"这种时间差场景——**哪怕第二道"一致性比对"会通过,第一道上限检查依然能单独拦住它**。

**第二道判断——精确相等比对,而不是容差范围**：

```python
elif row.estimated_rows is not None and affected != row.estimated_rows:
```

**用的是 `!=`，不是"差异超过多少百分比才算异常"这种模糊容差**——哪怫实际受影响行数和干跑估算值只差 1 行,这个判断就会成立,整条 UPDATE 被回滚。错误信息讲得很直白："**受影响行数和审批时估算的不一致,说明数据在审批期间发生了变化**，请重新起草提案,获取一份新的估算"——**这是把"数据已经和审批时不一样了"当作一个必须重新走一遍审批流程的硬性门槛**，不允许"反正数字差不多,就直接应用"这种模糊处理。

**兜底的 `else`——两道检查都通过才真正提交**：

```python
else:
    await db_connection.commit()
```

**这是整个 cognee 代码库里,目前我们审过的唯一一处真正会对外部用户数据库执行 `commit()` 的代码**——而且它前面叠了"绝对上限"+"精确一致性"两道独立检查。

### 执行异常的兜底——`try/except` 外层，隐式回滚

```python
try:
    async with write_engine.connect() as db_connection:
        ...
except Exception as error:
    error_message = f"Rolled back: execution failed: {error}"
```

**如果执行过程中直接抛异常**（比如连接断开、表被锁住）,**没有看到显式的 `rollback()` 调用**——但这是因为 `async with write_engine.connect() as db_connection:` 这个上下文管理器在**因异常退出**时,SQLAlchemy 的异步连接会在 `__aexit__` 里自动处理未提交的事务（既然代码从未走到 `commit()` 这一步,连接关闭时事务自然不会被持久化）。错误信息里统一写成"Rolled back: ..."，哪怕这条消息本身是在 `except` 块里拼出来的,语义上和前两道显式 `rollback()` 保持一致的措辞。

### 收尾——两笔账,记在两个不同的数据库里

```python
row.applied_rows = affected if error_message is None else None
row.error = error_message
row.status = STATUS_APPLIED if error_message is None else STATUS_FAILED
row.resolved_at = datetime.now(timezone.utc)
await session.commit()
```

**注意这最后的 `session.commit()`——它提交的是 cognee 自己内部关系型数据库里的那张 `ToolWriteProposal` 记账表**，和前面对**外部用户数据库**的 `commit()`/`rollback()` 是**两个完全独立的数据库、两次独立的事务**。无论外部那条 UPDATE 最终是成功应用还是被回滚,**cognee 自己的记账表永远会忠实地记录这次尝试的结果**（成功了记多少行,失败了记什么原因)——这保证了调用方通过 `list_write_proposals()` 永远能查到"这次 apply 到底发生了什么",不会因为外部数据库那边被回滚了,这边的记账也跟着凭空消失。

### 额外的一层——应用时重新检查权限门槛，不信任"起草时检查过了"

```python
connection = await get_tool_connection(user_id, row.connection_name)
_check_write_gates(connection)
```

docstring 原话（[319]）："Every gate is re-checked at apply time (they may have changed since the proposal was drafted)"——**哪怕这个提案起草时 `TOOL_WRITE_CALLS_ENABLED=true` 且连接的 `allow_writes=True`，如果审批期间有人把这两个开关关掉了,`apply_write_proposal()` 会在真正执行前重新检查一遍,一旦发现权限已经被收回,直接拒绝执行**——这是"权限状态随时可能变化,永远以当下状态为准,不信任过去检查过的结果"这一原则在这里的具体体现。

---

## 一句话总结这套比对逻辑

**"干跑"阶段用真实执行+立即回滚,测出一个"如果真做会影响多少行"的真实基准数字；"应用"阶段再真实执行一次同一条语句,拿到当下的真实受影响行数,依次过"绝对上限"和"与基准数字精确相等"两道关卡,只有两道都通过才真正提交——任何一道不过,连同这次真正的执行一起回滚,只留下一条记录在 cognee 自己的档案表里说明"这次为什么没成"。**

需要我继续深挖哪一块？比如 `_draft_update()` 里负责起草 UPDATE 语句的 `write_guard.validate_update()`（和我们之前审过的 `validate_select` 是姐妹函数,但需要强制校验"必须带 WHERE"）具体怎么做校验,或者 `propose_corrections_from_contradictions()` 怎么把一条图谱里的 `contradicts` 边自动翻译成一句给 LLM 起草 UPDATE 的"instruction"文本？