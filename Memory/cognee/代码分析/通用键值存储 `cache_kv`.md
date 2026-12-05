

# 深度解析：通用键值存储 `cache_kv` ——这一格抽屉,现在其实是"空的"

> 这次往下挖了一层,发现一个比"杂物格"更精确的结论：**翻遍生产代码,这三个方法在当前代码库里只有唯一一个真实调用点,而且这个调用点自己的注释直接写明"这是给一个已经被删除的功能做收尾清理"**。换句话说——这格抽屉现在基本是空的,唯一还在用它的人,是在打扫**一个已经不存在的功能**留下的烂尾垃圾。

---

## 通俗比喻：一个曾经热闹过、现在只剩清洁工来扫尾的储物格

想象公司以前有个"图谱快照同步"部门,他们习惯把工作快照**随手塞进公共储物格**（`cache_kv` 表,键名统一用 `graph_knowledge:{用户}:{会话}` 这种格式）。后来这个部门**被整体裁撤**（代码里直指"removed graph-to-session sync feature"）——但他们以前塞进储物格的东西没人管了。

现在公司留了**一个清洁工**（`SessionManager.delete_session()`），他的工作描述里专门写了一句："每次有人注销账号（删除会话）,顺手检查一下储物格里有没有这个已故部门留下的旧快照,有就扔掉。"——**这是目前唯一还在"碰"这格抽屉的人,而且他只负责扔东西,从来不往里放新东西**。

---

## 专业解析

### 这张表和三个方法本身的机制（"工具"本身是完好的）

[tables.py:180-186]

```python
cache_kv = Table("cache_kv", cache_metadata,
    Column("key", StringKey(), primary_key=True),
    Column("value", Text, nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=True),
)
```

一张最朴素的**字符串key→字符串value**映射表,`key` 直接是主键（意味着**同一个 key 只能有一行**,不像 `cache_qa_entries` 那样允许一个会话下有很多行）。

**`set_value()` 用的是真正的 upsert 语义** [1154-1170]：

```python
if self._is_postgres:
    from sqlalchemy.dialects.postgresql import insert as upsert_insert
else:
    from sqlalchemy.dialects.sqlite import insert as upsert_insert

statement = upsert_insert(cache_kv).values(key=key, value=value, expires_at=expires_at)
statement = statement.on_conflict_do_update(
    index_elements=[cache_kv.c.key],
    set_={"value": statement.excluded.value, "expires_at": statement.excluded.expires_at},
)
```

**这里专门按 Postgres/SQLite 两种方言分别 import 不同的 `insert()` 构造器**——因为 `ON CONFLICT DO UPDATE` 这种"插入时若冲突则更新"的语法,两种数据库方言的 SQLAlchemy 实现路径不一样,这是适配器"同一套代码兼容两种数据库"这个设计原则在 KV 存储上的具体体现（和我们之前审过的 QA 表用 `.with_variant()` 兼容 JSON/JSONB 是同一种思路,只是这里换成了方言专属的 `insert` 函数）。写完之后还会触发 [1171]：

```python
await self._maybe_purge_expired()
```

——**每次写入都顺手检查一下是否到了该做一次全局过期清扫的时间**（节流间隔默认 900 秒），这是我们之前审过的那套"惰性清理"机制在 KV 表上的延伸。

**`prune()` 会把这张表也一并清空** [1195-1216]：

```python
async def prune(self) -> None:
    for table in (cache_qa_entries, cache_trace_entries, cache_session_context, cache_usage_logs, cache_kv):
        await session.execute(delete(table))
```

`cache_kv` 和其他四张表平级,属于"清空整个缓存"时会被一起清掉的范围。

### 关键发现：生产代码里唯一真实调用点，而且是在"打扫烂尾"

```
grep -rn "\.get_value(\|\.set_value(\|\.delete_value(" cognee/
```

结果里**除了测试文件,生产代码里只有一处**——[session_manager.py:906-922]，在 `delete_session()` 方法内部：

```python
# One-release cleanup for graph snapshots written by the removed
# graph-to-session sync feature.
graph_key = f"graph_knowledge:{user_id}:{session_id}"
try:
    await self._cache.delete_value(graph_key)
except (NotImplementedError, AttributeError, TypeError):
    # Adapter predates the KV interface (missing, non-async, or
    # different-signature delete_value), fall back to legacy duck-typing
    try:
        await self._cache.async_redis.delete(graph_key)
    except AttributeError:
        try:
            del self._cache._cache[graph_key]
        except Exception:
            pass
        except Exception:
            pass
except Exception:
    pass
```

这段代码本身就是一份"考古证据"，透露了三层信息：

1. **注释直接点名**："One-release cleanup for graph snapshots written by the **removed** graph-to-session sync feature"——翻译：曾经存在过一个"把图谱知识同步快照进会话"的功能,这个功能**已经被整体移除了**,但它运行期间往 `cache_kv`（键名格式 `graph_knowledge:{user_id}:{session_id}`）里写过数据。现在留下这段代码,**唯一目的是在删除会话时,顺手把这个已故功能可能留下的残留快照清掉**，这是一次性的"迁移期收尾"，不是一个正在被使用的常规功能。
    
2. **多层兜底的 duck-typing 暴露了这个 KV 接口本身的"年龄层次"**——`except (NotImplementedError, AttributeError, TypeError)` 这组异常捕获,说明 `delete_value()` 这个方法**不是所有缓存后端从诞生起就有的**，有些更老的适配器实现可能压根没有这个方法（`AttributeError`）、是同步而非异步的（`TypeError`）、或者故意没实现（`NotImplementedError`）。代码为了兼容这些"年代更久"的适配器,还准备了两层后备方案：直接摸 Redis 客户端的原生 `.delete()` 方法,或者直接动它私有的 `._cache` 字典——**这是典型的"历史包袱兼容代码"写法**,为了一个马上要被彻底清理掉的边缘场景,专门堆了三层 try/except。
    
3. **只有 `delete_value`，没有任何地方调用 `set_value`/`get_value`**——意味着**在当前这份代码里,不存在任何正在运行的功能会往 `cache_kv` 写新数据或读数据**。这张表上目前**只有删除动作**,没有写入动作,也没有读取动作——它事实上处于一种"等着被彻底清空,只是还没到最后一步"的状态。
    

### 测试文件里的使用，恰好印证了"通用、无业务含义"这个定性

测试文件里出现的 key 名字是 `"k1"`、`"checkpoint"`、`"session_note:u1:s1"`、`"snapshot-1"`——**这些都是测试代码随手编的示例,不对应任何真实业务功能**，纯粹是为了验证"这个通用 KV 接口本身的增删改查、TTL、跨后端一致性"能不能正常工作，和 `graph_knowledge:{user}:{session}` 这个唯一的真实历史用例没有任何关联。这进一步印证了——`cache_kv` **从设计意图上就是一个不绑定具体业务语义的通用存储原语**，它存在的理由是"给未来任何需要往会话缓存里存点杂项数据的功能一个现成的落脚点"，而不是为了服务某个specific 的当前功能。

---

## 小结：这一格抽屉的真实现状

|维度|现状|
|---|---|
|表结构/方法本身|完整、健壮（支持 TTL、跨方言 upsert、惰性全局清理），和其他几张表共享同一整套基础设施|
|当前生产代码里的写入者|**没有**——没有任何功能正在往这张表写新数据|
|当前生产代码里的读取者|**没有**|
|当前生产代码里唯一的调用|`delete_session()` 里的一次性 `delete_value()`,用来清理一个**已被移除的旧功能**（图谱-会话同步）留下的残留 key|
|测试覆盖|有完整的跨后端（SQL/FS/Redis）CRUD 测试,但测试用例全是通用占位符,不对应真实功能|

**所以更准确的描述应该是**：`cache_kv` 不是"正在被各种零散需求使用的杂物格"，而是**"基础设施完好、但当前生产代码里实际上没有活跃业务在用,唯一的一次调用是在给一个已经作古的旧功能收尾"**——它更像是一块**为未来需求预留的空地**，而不是一个正在被积极使用的功能模块。

需要我继续深挖哪一块？比如去确认那个"removed graph-to-session sync feature"当年具体是做什么的（通过 git 历史或其他残留注释线索），或者看看 `prune()` 清空 `cache_kv` 这张表时,会不会和 `delete_session()` 里那段遗留清理逻辑产生任何交叉影响？