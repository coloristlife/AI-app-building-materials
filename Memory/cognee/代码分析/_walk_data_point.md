`_walk_data_point` 是整个 `get_graph_from_model.py` 文件里真正干活的函数——给它一个 Python 对象(一个 `DataPoint`,比如一个 `Person` 实例),它就把这个对象以及它关联到的所有其他对象,转换成两个列表:一份"节点列表"和一份"边列表"。这两个列表就是后面真正要写进图数据库的东西。

我用一个具体例子贯穿着讲。假设有这样的数据:

```python
class Activity(DataPoint):
    name: str

class Person(DataPoint):
    name: str
    likes: List[Activity]

alice = Person(id=P1, name="Alice", likes=[Activity(id=A1, name="swimming")])
```

调用 `_walk_data_point(alice, state)` 时,内部按顺序发生这几件事:

### 第一步:先检查这是不是"透明容器"([第195-200行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:195))

```python
if is_transparent(data_point):
    for root in unwrap_transparent(data_point):
        root_nodes, root_edges = _walk_data_point(root, state)
        ...
    return nodes, edges
```

有些 DataPoint 类不代表真实的图节点,只是一个"打包用的壳子"(模型上标了 `metadata["transparent"]`)。遇到这种对象,函数不会把这个壳子本身存成一个节点,而是直接把壳子里装的每一个真正的子对象单独拿出来,各自当成一个新的起点再走一遍 `_walk_data_point`,最后把结果全部拼在一起返回。我们的 `alice` 不是这种壳子,所以这一步跳过。

在 Cognee 里，有些 DataPoint 模型只是用来当“外层列表包装”的（在它的 metadata 里设置了 transparent=True）。

比如，你定义了一个模型 PeopleList(items=[张三, 李四]) 并把 PeopleList 设为透明。

- 当真正往图数据库存数据时（add_data_points 会调用 _walk_data_point），程序看到 is_transparent(PeopleList) 为真，就会**跳过 PeopleList 本身，不给它建数据库节点**，而是直接拆开它，只把里面的 张三 和 李四 存成数据库节点。

### 第二步:看这个节点是不是已经处理过了([第202-204行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:202))

```python
data_point_id = str(data_point.id)
if data_point_id in state.added_nodes:
    return nodes, edges
```

`state.added_nodes` 是一个字典,专门记录"这个 id 的节点我已经加过了"。如果 `P1` 已经在里面,函数立刻返回空列表,什么都不做。这是防止无限循环的第一道关卡——后面会讲到为什么需要这个。

### 第三步:把这个对象的字段拆成"要存的属性"和"要继续往外连的关系"([第206行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:206),调用 `_split_fields`)

`_split_fields` 内部逐个字段遍历(`alice` 有两个字段:`name` 和 `likes`):

- `name="Alice"` 这种普通值字段,没有标 `Edge`/关系元数据,直接放进 `properties` 字典里——这就是要存到节点本身上的数据。
- `likes=[swimming]` 这种字段,因为指向的是另一个 `DataPoint`,会被判定为"关系字段":它的字段名被加进 `excluded`(意思是"节点存盘的时候不要把这个字段的原始值也存进去,因为那样会把整个 Activity 对象嵌进去"),同时记进 `relationships` 字典里,等着后面被遍历。

所以对 `alice` 这次调用,结果是:`properties = {"id": P1, "type": "Person", "name": "Alice"}`,`excluded = {"likes"}`,`relationships = {"likes": [(None, [swimming])]}`。

### 第四步:把"简化版"的节点存进结果列表([第210-212行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:210))

```python
SimpleDataPointModel = _simple_model_for(type(data_point), excluded)
nodes.append(SimpleDataPointModel(**properties))
state.added_nodes[data_point_id] = True
```

这里不是直接把原始的 `alice` 对象塞进 `nodes` 列表,而是现造一个"精简版"的类——跟 `Person` 长得一样,但没有 `likes` 这个字段(因为 `likes` 在 `excluded` 里)。`_simple_model_for` 这一步本身有个性能优化:这种"精简版类"是被缓存的([第34-52行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:34)),同一个 `Person` 类、同样排除 `likes` 字段的请求,只会真正生产一次这个类,不会每遇到一个 `Person` 实例就现造一个新类——文件开头的注释说明了原因:不缓存的话,每次都新造一个 pydantic 类会在 pydantic 内部留下垃圾,早期版本一次大批量的 cognify 曾因此多占了约 50MB 内存。

存完节点之后,马上把 `P1` 记进 `added_nodes`——注意这发生在"往下递归走它的子节点"**之前**,这个顺序很关键,后面讲循环引用时会用到。

### 第五步:遍历每一个"关系"字段指向的目标,生成边,并递归([第216-243行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:216))

```python
for target, field_name, edge_metadata in _iter_targets_to_walk(relationships):
    relationship_name = _get_relationship_key(field_name, edge_metadata)
    target_id = str(target.id)

    edge_key = f"{data_point_id}_{target_id}_{field_name}"
    if edge_key not in state.added_edges:
        edges.append((data_point.id, target.id, relationship_name, _create_edge_properties(...)))
        state.added_edges[edge_key] = True

    property_key = _generate_property_key(data_point_id, relationship_name, target_id)
    state.visited_properties[property_key] = True

    if target_id in state.added_nodes:
        continue

    child_nodes, child_edges = _walk_data_point(target, state)
    nodes.extend(child_nodes)
    edges.extend(child_edges)
```

对我们的例子,`relationships` 里只有一个目标:`swimming`(`A1`)。这段代码做的事情是:

1. 算出这条边该叫什么名字——如果字段上没有显式写 `Edge(relationship_type=...)` 元数据,就直接拿字段名 `"likes"` 当关系名([`_get_relationship_key`,第79-83行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:79))。
2. 用 `f"{P1}_{A1}_likes"` 当作这条边的去重 key,如果没加过,就往 `edges` 列表里追加一条 `(P1, A1, "likes", {边的属性字典})`,属性字典里包含 `updated_at` 时间戳、以及如果有 `Edge` 元数据对象(比如权重)就也塞进去([`_create_edge_properties`,第55-76行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:55))。
3. **不管这条边是不是新加的**,都会把 `(P1, "likes", A1)` 这个组合记进 `visited_properties`——这是第二层去重记录,专门给 `_split_fields` 里的 `_has_unvisited_target` 用,作用是:如果同一个节点上有两个不同名字的字段,但是通过 `Edge(relationship_type=...)` 都映射成了同一个关系名、又指向同一个目标,那第二个字段在被拆分时会发现这条边已经记录过了,就不会再把这个字段当成"还需要继续往外走的关系"处理一遍([第144-155行文档注释](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:144)写明了这个用途)。
4. 最后检查:如果目标节点(`A1`)已经在 `added_nodes` 里了,就直接跳过,不再递归;否则就对 `swimming` 这个 `Activity` 对象再调用一次 `_walk_data_point`,把它产生的节点和边累加进当前的结果里。

对我们这个简单例子,`swimming` 没有被处理过,所以会递归进去,把它自己也变成一个精简节点加进 `nodes`,它自己没有更多关系字段,所以这次递归直接返回 `([swimming节点], [])`。

最终 `_walk_data_point(alice, state)` 返回:

```
nodes = [Person节点(P1,Alice), Activity节点(A1,swimming)]
edges = [(P1, A1, "likes", {...})]
```

### 为什么能防死循环——用一个有环的例子说明

假设 `Person` 还有个字段 `best_friend: Person`,数据是 `alice.best_friend = bob`,`bob.best_friend = alice`——这是一个环。走 `alice` 时:

1. `alice` 先被标进 `added_nodes`(第四步发生在递归子节点之前)。
2. 遍历 `best_friend` 字段,目标是 `bob`,`bob` 不在 `added_nodes` 里,递归进 `bob`。
3. 走 `bob`:`bob` 被标进 `added_nodes`。遍历 `bob.best_friend`,目标是 `alice`——这时候"生成边"这一步**照样执行**(`bob -> best_friend -> alice` 这条边会被正常记录),但是走到最后一步 `if target_id in state.added_nodes: continue`,因为 `alice` 已经在 `added_nodes` 里了,直接 `continue`,不会再对 `alice` 发起一次新的 `_walk_data_point` 调用。

所以环不会导致无限递归——节点一旦被加过就不会被二次展开,但连向它的边依然会被老老实实记下来,图里两个方向的边都在,不会丢数据。

### 最后几行:记日志、返回

```python
logger.debug("Extracted graph for DataPoint", extra={...})
return nodes, edges
```

每次调用结束前打一条 debug 日志,记录这次从这个节点出发一共提取了多少节点多少边,纯粹是可观测性用的,不影响逻辑。

### 一个容易被忽略但代码里特意写了注释的细节

`get_graph_from_model`([第279-289行](https://claude.ai/epitaxy/cognee/modules/graph/utils/get_graph_from_model.py:279))在构造 `_WalkState` 时,`added_nodes`/`added_edges` 用的是 `{} if X is None else X`,而 `visited_properties` 用的是 `X or {}`。区别是:如果调用方传进来一个**空字典**,`added_nodes`/`added_edges` 会直接复用这个空字典对象(所以后续如果外部多次调用、传同一个字典进来,状态是累积共享的);但 `visited_properties` 碰到空字典会被判定为"假值",`or {}` 会造一个全新的字典——代码注释说明这是故意的:`add_data_points` 批量处理多个根节点时,会把同一个 `added_nodes`/`added_edges` 字典传给每个根节点的调用(所以不同根节点之间不会重复造同一个节点或边),但 `visited_properties` 这层去重状态**不会**跨根节点共享,每个根节点各自独立开始。