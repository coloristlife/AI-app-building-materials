在移动端安全漏洞中，**“组件暴露（Exported Components）”** 与 **“深层链接注入（Deep Link / URL Scheme Injection）”** 是常年霸榜各类漏洞赏金平台（Bug Bounty）和 CVE 榜单的高危重灾区。

为了让你和研发团队彻底搞懂它，我将分为两部分：**第一部分拆解黑客是如何攻击的（4 大经典攻击场景）**，**第二部分给出标准的代码级防御落地指南（Security Controls）**。

---

# 第一部分：攻击是如何发生的？（攻击场景还原）

在同一台手机上，App 之间是默认沙箱隔离的。但如果你的 App 开了“后门”或没有校验外部请求，隔壁安装的流氓 App 就可以向你的 App 发送指令（Intent 或 URL），造成灾难性后果：

```
+--------+ 1. 恶意构造的 Intent / URL Scheme       +-------------+
|   恶意流氓 App    | ---------------> |    受害企业 App         |
| (Attacker App)    |                                            | (Target Exported App)   |
+-------------------+                     +-------------------------+
                                                                             |
                                                                             v
                                                                 2. 绕过登录 / 盗取数据 / 
                                                                    加载钓鱼网页 / 窃取Token
```
![[Pasted image 20260928150706.png]]
### 场景 1：绕过登录验证，直接拉起内部敏感页面 (Auth Bypass)
*   **漏洞代码**：
    目标 App 的登录逻辑在 `LoginActivity`，登录成功后跳转到 `UserProfileActivity`（显示员工薪资、个人身份证号）。开发者在 Manifest 里给 `UserProfileActivity` 误加了 `android:exported="true"`。
*   **攻击手法**：
    黑客自己写一个只有几行代码的流氓 App，在后台直接发一个显式 Intent（Explicit Intent）：
    ```java
    // 流氓 App 中的恶意代码
    Intent intent = new Intent();
    intent.setComponent(new ComponentName("com.victim.enterprise", "com.victim.enterprise.UserProfileActivity"));
    startActivity(intent); // 强制拉起目标 App 的个人中心！
    ```
*   **后果**：流氓 App 根本不需要知道员工的账号密码，**直接跳过了登录页面**，强行把目标 App 的敏感页面弹出来。

---

### 场景 2：Intent 参数污染，诱导 WebView 加载钓鱼/盗取私有文件 (Intent Injection)
*   **漏洞代码**：
    目标 App 有一个通用的内置浏览器 `WebViewActivity`，支持接收外部传入的 URL 参数并打开：
    ```java
    // 目标 App 的脆弱逻辑
    String targetUrl = getIntent().getStringExtra("url");
    webView.loadUrl(targetUrl); // 没有做任何白名单校验！
    ```
*   **攻击手法**：
    流氓 App 发送一个携带恶意参数的 Intent：
    ```java
    Intent intent = new Intent();
    intent.setClassName("com.victim.app", "com.victim.app.WebViewActivity");
    // 攻击 1：诱导加载钓鱼网站
    intent.putExtra("url", "https://attacker-fake-login.com"); 
    // 攻击 2：利用 file:// 协议窃取本地 SQLite 数据库
    intent.putExtra("url", "file:///data/data/com.victim.app/databases/user_token.db"); 
    startActivity(intent);
    ```
*   **后果**：目标 App 在自己的安全沙箱内执行了攻击者的指令，轻则展示钓鱼界面诱骗用户输入，重则导致沙箱内的私有凭证和机密聊天记录被读取泄露。

---

### 场景 3：URL Scheme 劫持，窃取 OAuth 登录授权码 (Scheme Hijacking)
*   **背景**：很多 App 使用自定义协议接收登录凭据，例如 `myapp://oauth-callback?code=XYZ123`。
*   **攻击手法**：
    在 iOS 或旧版 Android 系统中，**任何 App 都可以声称自己支持 `myapp://` 协议**。
    1. 流氓 App 在自己的配置文件里也注册了 `myapp://` 这个协议。
    2. 当用户在浏览器中完成单点登录（SSO）并重定向跳转到 `myapp://oauth-callback?code=SECRET_CODE` 时。
    3. 操作系统不知道该把这个链接给谁，**流氓 App 抢先响应并接收了这个链接**。
*   **后果**：用户的 `code`（授权凭据）直接落入流氓 App 手中，黑客在自己的服务器上拿这个 code 换取用户的正式 Access Token，实现无密码盗号。

---

### 场景 4：恶意拉起与跨站执行 (Deep Link CSRF / One-Click Action)
*   **漏洞代码**：
    App 支持深层链接，且允许直接触发敏感操作，例如：`myapp://api/transfer?to_account=123456&amount=10000`。
*   **攻击手法**：
    黑客在某个论坛网页里嵌入了一张隐藏图片或一段 JavaScript：
    ```html
    <iframe src="myapp://api/transfer?to_account=hacker_999&amount=50000" style="display:none;"></iframe>
    ```
*   **后果**：只要安装了该 App 的用户在手机浏览器里无意中点开了黑客的网页，App 就会被暗中拉起，并在没有弹窗二次确认的情况下，直接执行了转账或修改绑定的敏感操作。

---

# 第二部分：如何 Implement Security Control（代码级防御指南）

防御这类攻击，研发团队必须遵循以下 **4 大核心控制措施（Golden Rules）**：

### 防御 1：最小化组件暴露（能关就关，关不掉的加签名锁）

1.  **非必要不暴露（默认关闭）**：
    对于仅限应用内部跳转的页面，必须在 `AndroidManifest.xml` 中明确声明：
    ```xml
    <!-- 彻底关闭外部访问权限，隔壁 App 强行拉起会直接 SecurityException 崩溃 -->
    <activity
        android:name=".UserProfileActivity"
        android:exported="false" />
    ```
2.  **必须跨应用共享时，使用“同签名保护” (Signature Permission)**：
    如果你公司开发了两个 App（比如“企业微信”和“企业邮箱”），它们之间需要互相唤醒和通信，**千万不要直接 exported="true" 裸奔**，请加签名级权限保护：
    ```xml
    <!-- 1. 在 Manifest 中定义一个签名级权限 -->
    <permission
        android:name="com.mycompany.permission.INTERNAL_IPC"
        android:protectionLevel="signature" /> <!-- 关键：必须是 signature -->

    <!-- 2. 在对外暴露的组件上加上这个权限声明 -->
    <activity
        android:name=".InternalShareActivity"
        android:exported="true"
        android:permission="com.mycompany.permission.INTERNAL_IPC" />
    ```
    *   **效果**：只有使用**同一个企业签名证书（Keystore）**打包的 App 才能拉起这个页面，任何第三方的流氓 App 都会被系统内核无情阻断。

---

### 防御 2：彻底废弃自定义 URL Scheme，强制升级为 Universal Links / App Links

**从根本上解决“协议被抢注/被劫持”的唯一方法，是改用基于域名的安全深层链接。**

*   **iOS**：使用 **Universal Links** (通用链接，格式为 `https://yourcompany.com/app/...`)
*   **Android**：使用 **Android App Links** (开启 `android:autoVerify="true"`)

#### 为什么它绝对安全？
因为操作系统在安装 App 的那一刻，会强制去你公司的官方服务器（通过 HTTPS）下载一个验证文件（iOS 是 `apple-app-site-association`，Android 是 `assetlinks.json`）。
*   **系统底层会校验**：只有你公司域名的拥有者，才能证明这个 App 归你所有。
*   流氓 App 无法攻破你公司的官方域名，因此**绝对不可能抢注你的 Universal Link**。

---

### 防御 3：严格的参数白名单与防御性解析 (Whitelist & Defense)

只要是从外部传入的 Intent 或 Link 参数，**一律视为恶意输入（Treat all inputs as untrusted）**：

```java
// 严禁写法：webView.loadUrl(getIntent().getStringExtra("url"));

// 安全加固标准代码示例 (Java/Kotlin)：
String incomingUrl = getIntent().getStringExtra("url");

if (incomingUrl != null) {
    Uri uri = Uri.parse(incomingUrl);
    String host = uri.getHost();
    String scheme = uri.getScheme();

    // 1. 强制协议必须是 https，坚决干掉 file://, javascript:, http://
    if ("https".equalsIgnoreCase(scheme)) {
        
        // 2. 严格的域名白名单匹配 (防止 attacker-yourcompany.com 钓鱼绕过)
        if (isTrustedDomain(host)) {
            webView.loadUrl(incomingUrl);
        } else {
            Log.e("Security", "非法域名，拒绝加载: " + host);
            showErrorDialog("非企业安全域名，禁止访问！");
        }
    }
}

// 域名白名单匹配逻辑
private boolean isTrustedDomain(String host) {
    if (host == null) return false;
    // 严格限制为以 .yourcompany.com 结尾的合法子域或根域
    return host.equals("yourcompany.com") || host.endsWith(".yourcompany.com");
}
```

---

### 防御 4：涉及“状态变更”的操作，严禁一键执行，必须二次确认

*   **设计原则**：**所有通过外部链接/组件拉起的操作，只能执行“读操作”（页面展示与导航），严禁直接执行“写操作”（转账、支付、删除、修改密码）。**
*   **实现逻辑**：
    如果链接是 `https://app.yourcompany.com/pay?amount=500`：
    1. App 被拉起后，**只能跳转到“支付确认收银台” UI 界面**。
    2. 界面上必须清晰列出金额、收款方。
    3. **必须强制要求用户点击“确认”，并触发 FaceID / 指纹 / 输入交易密码**后，才能向服务器发起真正的支付 API 请求。
    *   这样一来，即使黑客在网页后台偷偷拉起链接，由于没有用户的生物识别/密码授权，交易也根本无法发生。

---

### 总结：架构级自查防线表

| 风险来源              | 漏洞根因                  | 推荐防御手段 (Security Control)                             |
| :---------------- | :-------------------- | :---------------------------------------------------- |
| **Activity 暴露**   | 误配置 `exported="true"` | 设为 `false`；跨 App 共享必须加 `protectionLevel="signature"`。 |
| **URL Scheme 劫持** | 协议名称无所有权校验            | 彻底弃用自定义 Scheme，强制改用 **Universal Links / App Links**。  |
| **WebView 注入**    | 盲信外部传入的 `url` 参数      | 校验 `https` 协议 + 严格正则匹配企业域名白名单。                        |
| **OAuth 授权码被盗**   | 登录回调用了裸 Link          | 在 OAuth 2.0 中强制加入 **PKCE (RFC 7636)** 机制。             |
| **跨站静默触发操作**      | 链接直接触发敏感业务接口          | 强制加入 **UI 二次确认 + 生物识别/支付密码重认证**。                      |