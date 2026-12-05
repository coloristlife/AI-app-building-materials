在 OAuth 2.0 或 OIDC 中，PKCE（Proof Key for Code Exchange，发音类似 “pixy”）是一种用于保护授权码流程的安全扩展机制。

它主要解决一个问题：如果攻击者截获了 OAuth 授权码（Authorization Code），能不能拿着这个授权码去换取访问令牌（Access Token）？

PKCE 的目的就是让攻击者即使截获授权码，也不能仅凭授权码完成令牌交换。

它最初主要用于保护移动应用等无法安全保存客户端密钥的公共客户端，现在也广泛用于单页应用和其他 OAuth 客户端。

## 1. 先理解没有 PKCE 时的风险

假设你用手机 App 登录某个企业系统。

① 手机 App 发起登录

跳转到身份提供商，例如 Microsoft Entra ID

② 用户完成身份认证

身份提供商返回 Authorization Code

③ App 使用授权码换取 Token

授权服务器验证请求后发放令牌

问题出现在第二步和第三步之间：如果恶意应用、被劫持的回调 URI 或其他攻击途径让攻击者拿到了授权码，攻击者可能尝试使用它兑换令牌。

传统的客户端密钥（`client_secret`）可以为某些客户端提供额外保护，但移动 App 这种公共客户端无法可靠地把固定密钥保密，因为应用包可以被分析，客户端内部的秘密也可能被提取。

PKCE 就是为此提供额外的保护。

## 2. PKCE 是怎么工作的？

PKCE 的关键是两个值：`code_verifier` 和 `code_challenge`。

- `code_verifier`：客户端生成的高强度随机字符串，相当于一次性秘密。
    
- `code_challenge`：客户端根据 `code_verifier` 计算出来的值，发送给授权服务器。
    

标准推荐使用 `S256` 方法，即 SHA-256 哈希后再进行 Base64URL 编码。

https://www.rfc-editor.org/info/rfc7636/?utm_source=chatgpt.com

完整流程如下：

步骤 1 · 客户端

生成随机秘密

`code_verifier =` 一段高熵随机字符串

然后计算：

`code_challenge = BASE64URL(SHA256(code_verifier))`

步骤 2 · 授权请求

发送 code_challenge

客户端跳转到身份提供商，并携带 `code_challenge` 和 `code_challenge_method=S256`。

步骤 3 · 返回授权码

服务器签发 Authorization Code

授权服务器将这次授权请求与对应的 `code_challenge` 关联起来。

步骤 4 · Token 请求

客户端提交授权码和原始秘密

客户端向 Token Endpoint 发送 `authorization_code` 和 `code_verifier`。

步骤 5 · 服务器验证

重新计算并比较

服务器计算 `BASE64URL(SHA256(code_verifier))`，与之前记录的 `code_challenge` 比较。

一致才继续签发令牌；不一致则拒绝请求。

## 3. 为什么攻击者截获授权码也没用？

假设攻击者截获了授权码，但没有拿到客户端最初生成的 `code_verifier`。

攻击者尝试兑换令牌时：

|参与方|持有的信息|
|---|---|
|合法客户端|授权码 + 原始 `code_verifier`|
|攻击者|只有被截获的授权码|
|授权服务器|授权码关联的 `code_challenge`|

攻击者无法从正常设计的 SHA-256 哈希值中实际恢复高熵随机的 `code_verifier`。因此，即使拥有授权码，也无法通过 PKCE 验证。



注意，PKCE 保护的是授权码兑换过程。它不能防止攻击者直接窃取已经签发的 Access Token，也不能完全防御已控制客户端进程、能够读取 `code_verifier` 的攻击者。

## 4. PKCE 和 Client Secret 有什么区别？

|对比|PKCE|Client Secret|
|---|---|---|
|秘密的来源|每次授权请求动态生成|通常预先配置|
|使用范围|一次授权流程|通常由一个客户端或服务长期使用|
|主要用途|证明兑换授权码的一方持有对应的随机秘密|对支持客户端认证的客户端进行身份认证|
|能否放进公开的移动 App|可以使用，因为随机秘密是动态生成的|不能安全地将共享静态秘密保存在公开客户端中|

两者并不互相替代。PKCE 是授权码流程的保护机制，不是客户端身份认证的通用替代品。

https://oauth.net/2/pkce/?utm_source=chatgpt.com

## 5. OAuth 2.0 和 OIDC 中有什么不同？

PKCE 本身是 OAuth 2.0 的扩展，不是 OIDC 独有的机制。

- OAuth 2.0： 主要解决授权问题，例如允许应用访问用户的某些资源。
    
- OIDC： 在 OAuth 2.0 的基础上增加身份认证，例如登录后确认用户身份并获取 ID Token。
    
- PKCE： 可以保护两者使用的 Authorization Code Flow 中的授权码兑换过程。
    

在实际应用中，使用 Authorization Code Flow 时通常应启用 PKCE，并优先使用 `S256`。



官方标准：[RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636?utm_source=chatgpt.com)。

