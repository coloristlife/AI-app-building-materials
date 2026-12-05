## Postgres 数据库层 (Postgres Database Layer)

第二层是数据库，即存储层。每一个系统、每一个自动化程序都需要某种类型的存储。

对于这一点，**PostgreSQL 就是你所需要的一切**。毫不夸张地说，即使你的应用正在扩展，你也不需要去担心其他的数据库。对于大多数阅读这篇文章的人来说，你们的数据量可能都不会超过几百万条记录。那已经算是一个相当有规模的应用程序了，而你们中的大多数人可能永远都不会超过这个量级。Postgres 完全可以轻松应对。要记住，**Instagram 也是仅仅使用 Postgres 就扩展到了数亿用户。**

我个人非常喜欢使用的是 **Supabase**。它本质上就是对 Postgres 的一个封装，简化了许多操作，尤其是在身份验证 (Authentication) 方面，并且它开箱即用地为你提供了一个非常棒的管理仪表板（GUI面板）。即使你想存储向量 (Vectors)，你也可以在 Postgres 中进行存储。 https://github.com/supabase/supabase

要开始使用，我建议直接体验 Supabase 的云端版本。你可以去 supabase.com 注册一个账户，获取托管的 Supabase。在用户界面中，它看起来就是一个简单的 PostgreSQL 数据库，你可以创建所有的表，它们都会显示在里面。然后你可以用 Python 连接到它，这就足够了。