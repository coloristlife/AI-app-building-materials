这个函数是"工具层的一层薄壳",真正干活的逻辑我们已经在前面拆解过了(`search_memory_rows`)。分两层讲清楚:**LLM 能调用的这个工具本身做了什么**,以及**它背后到底调的是谁**。

## 先看工具本体(`tools/builtin.py:861-909`)

```python
async def search_memories(
    query: str = '',
    count: int = 5,
    type: str = 'all',
    path: Optional[str] = None,
    memory_id: Optional[str] = None,
    __request__: Request = None,
    __user__: dict = None,
) -> str:
    if __request__ is None:
        return JSONCodec.dumps({'error': 'Request context not available'})

    try:
        user = UserModel(**__user__) if __user__ else None

        memories = await _search_memories(
            SearchMemoriesForm(
                query=query or None,
                type=type if type in {'user', 'context', 'all'} else 'all',
                path=path,
                memory_id=memory_id,
                limit=count,
            ),
            user,
        )

        if not memories:
            return JSONCodec.dumps([])

        return JSONCodec.dumps(
            [
                {
                    'id': memory.id,
                    'type': memory.type,
                    'path': memory.path,
                    'content': memory.content,
                    'created_at': time.strftime('%Y-%m-%d', time.localtime(memory.created_at)),
                    'updated_at': time.strftime('%Y-%m-%d', time.localtime(memory.updated_at)),
                }
                for memory in memories
            ],
            ensure_ascii=False,
        )
    except Exception as e:
        log.exception(f'search_memories error: {e}')
        return JSONCodec.dumps({'error': str(e)})
```

`[Ref: backend/open_webui/tools/builtin.py:861-909]`

拆解每一步:

1. **前置校验**:`__request__`(框架自动注入的请求上下文,不暴露给模型的隐藏参数)如果是空的,直接返回错误 JSON,不往下走——这种情况理论上不该发生,是个防御性检查。
    
2. **参数清洗/兜底**:
    
    - `query or None`——空字符串转成 `None`(虽然下游 `search_memory_rows` 对空字符串本来就会当成"不过滤"处理,这里再转一道属于双保险)。
    - `type if type in {'user', 'context', 'all'} else 'all'`——如果模型传了个不在这三个合法值里的怪字符串,直接兜底成 `'all'`,不会让非法值往下传导致报错。
    - `count`(模型能理解的"要几条")被映射成 `limit`(下游函数认的参数名)。
3. **直接函数调用,不走 HTTP**——这是最容易被忽略但很关键的一点:`_search_memories` 就是 `routers/memories.py` 里那个 `@router.post('/search')` 修饰的路由函数本尊,通过导入重命名过来的:
    
    ```python
    from open_webui.routers.memories import search_memories as _search_memories
    ```
    
    `[Ref: backend/open_webui/tools/builtin.py:57-58]`
    
    工具代码是**直接把它当一个普通的 Python 协程函数调用**(`await _search_memories(form, user)`),完全绕开了 FastAPI 的路由分发和 HTTP 请求/响应周期。原本这个函数签名里 `user=Depends(get_verified_user)` 是给 FastAPI 依赖注入用的,但这里工具代码直接把从 `__user__` 构造出来的 `UserModel` 对象当第二个参数传进去——Python 层面完全允许这么做(默认值只是"没传时用什么",显式传参会覆盖它),所以权限检查(`check_memories_permission`,在真正的函数体内部)依然会正常执行,只是跳过了 HTTP 这一层壳,同一个 Python 进程内直接函数调用,没有网络往返开销。
    
4. **真正的检索引擎在更下面**——`_search_memories`(也就是路由函数)内部做的事,我们前面已经详细拆过:先从 SQL 拉这个用户的全部记忆(`Memories.get_memories_by_user_id`),再交给 `search_memory_rows` 去做"按 id/类型过滤 → 按路径相关性打分(如果传了 path)→ 按关键词子串匹配(如果传了 query)→ 排序 → 截断"。工具这一层完全不重新实现这套逻辑,只是转发参数。
    
    **有个隐含的行为要注意**:如果模型调用这个工具时**没传 `path` 参数**(工具签名里 `path` 默认是 `None`),那 `search_memory_rows` 里 `lookup_path = clean_memory_path(path)` 就是 `None`,整个"六档路径打分"和"related 过滤"逻辑都不会触发(`if lookup_path:` 这个分支整个跳过),这个搜索就退化成**纯粹的"按 type/query 关键词子串过滤 + 按更新时间从新到旧排序"**,不带任何路径相关性判断——路径打分只在你显式给了 `path` 参数时才会启用。
    
5. **结果格式化,专门为了让 LLM 好读**:返回给模型的 JSON 里,`created_at`/`updated_at` 没有直接吐原始的 epoch 秒数,而是转成了 `YYYY-MM-DD` 这种日期字符串(`time.strftime('%Y-%m-%d', time.localtime(...))`)——把整数时间戳换算成本地时间的日历日期,只精确到"天"。这明显是特意为了让模型在推理"这条记忆是不是很久以前的、该不该更新"时,不用自己去解析 epoch 数字,直接读一个人类习惯的日期格式。
    
6. **统一的错误处理惯例**:和我们之前看过的 `update_memory`、`list_memory_paths` 一样,`try/except Exception` 把任何异常兜底转成 `{"error": str(e)}` 的 JSON 字符串返回给模型,不会让异常直接抛出中断整个对话流程。
    

## 一句话总结

**`search_memories` 这个 LLM 工具本身不包含任何检索算法,它只是把模型传来的参数(做了一层防御性清洗)直接转发给 `routers/memories.py` 里那个真正的 `/search` 路由函数——绕过 HTTP、直接在同一个进程里调用——然后把结果里的时间戳格式化成人类可读的日期字符串再吐回给模型。真正的检索逻辑(路径打分、关键词过滤、排序)完全复用的是我们前几轮已经讲过的 `search_memory_rows`,工具层和 HTTP `/memories/search` 接口用的是同一套引擎,唯一区别是调用方式(直接函数调用 vs HTTP)和返回格式(简化过的日期字符串 JSON vs 完整的 `MemoryModel` 列表)。**




**`_search_memories` 核心算法里确实没有任何语义搜索(embedding + 向量相似度),它是纯粹的"精确匹配 + 关键词子串匹配 + 路径关系打分",全程走 SQL/内存运算,不碰向量库、不调 embedding 接口。** 我刚才特意用 grep 验证了一遍,给你摆实锤证据。

## 证据:`tools/builtin.py` 整个"记忆工具"区块里,压根没引用语义搜索需要的两个东西

```bash
grep -n "EMBEDDING_FUNCTION\|ASYNC_VECTOR_DB_CLIENT\|query_memory" backend/open_webui/tools/builtin.py
```

结果里 `ASYNC_VECTOR_DB_CLIENT` 只出现在 `delete_memory` 工具里(用来删向量),`EMBEDDING_FUNCTION` **在整个文件里从未出现过**,`query_memory`(唯一做语义搜索的那个函数)**在 `tools/builtin.py` 里从未被导入、从未被调用过一次**。

## 8 个记忆工具里,能"查"记忆的其实只有两个,都是纯结构化匹配

|工具|数据来源|匹配方式|
|---|---|---|
|`search_memories`(`builtin.py:863-909`)|SQL 全量拉取 → `search_memory_rows` 过滤排序|精确 id 匹配 / type 分类过滤 / **路径六档打分**(`_path_rank`)/ **关键词子串匹配**(`_memory_matches_query`,纯 `in` 判断,大小写不敏感的子字符串包含)|
|`list_memories`(`builtin.py:1083-1117`,我刚读的)|SQL 全量拉取,**不经过 `search_memory_rows`**|没有任何过滤条件,把这个用户**全部**记忆原样倒出来,连参数都没有(函数签名里只有 `__request__`/`__user__` 这两个隐藏参数)|

两个都是"字面匹配"和"结构化过滤",**没有一个用到向量相似度**。也就是说,模型想找"意思相近但字面不一样"的记忆(比如记忆里存的是"不吃辣",模型想搜"忌口"这个概念),`search_memories` 这个工具是搜不到的——除非"忌口"这个词恰好也字面出现在某条记忆的 content 或 path 里。

## 那语义搜索去哪了?——只藏在一个模型完全调不到的地方

真正做语义搜索的 `query_memory` 函数(`routers/memories.py:331-387`,调 `EMBEDDING_FUNCTION` 生成向量、再 `ASYNC_VECTOR_DB_CLIENT.search` 查 `user-memory-{user_id}` 向量集合)**只被两个地方调用过**:

1. `utils/memory.py` 里的 `add_memory_context`(我们最开始讲的"三路查找"里第三路"语义召回"那一段)——**这是自动的、每次对话都会跑一次,模型没有主动权,系统在幕后帮它查**。
2. HTTP 接口 `/memories/query`,给前端或外部系统用的。

而 `utils/tools.py` 里注册给模型当"工具"用的那个白名单——`search_memories, list_memory_paths, read_memory_path, list_memories, update_memory, add_memory, replace_memory_content, delete_memory`——**里面根本没有 `query_memory`**。也就是说,**语义搜索这个能力,压根没有以"工具"的形式暴露给模型,模型自己没法主动发起一次语义搜索**,它只能:

- 用 `search_memories` 做关键词/路径/精确 id 检索;或
- 被动等待系统在下一轮对话开始前,自动帮它把语义相关的记忆(最多 8 条)塞进 `<memory_context>` 系统消息里。

## 一句话总结

**这套设计里,"语义理解能力"和"模型主动查询能力"是分离的:语义向量搜索只跑在系统自动触发的 `add_memory_context` 管道里,是模型看不见、也控制不了的"预加载"机制;而模型自己能主动调用的 `search_memories`/`list_memories` 工具,清一色是关键词字面匹配和路径结构化过滤,完全不具备语义相似度检索能力——如果模型想找一条"意思相关但用词完全不同"的旧记忆,唯一的办法是先用 `list_memory_paths` 摸清楚有哪些路径分类,再一层层用路径去缩小范围,或者干脆祈祷系统在对话开始前的自动语义召回已经帮它把相关记忆预先塞进了上下文里。**