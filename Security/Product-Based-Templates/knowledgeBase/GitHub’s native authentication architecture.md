

According to GitHub’s native authentication architecture, a user access token generated via a GitHub App operates strictly on the principle of an **intersection (or overlap)** of permissions:

$$\text{Effective Token Permissions} = \text{GitHub App Permission Cap} \cap \text{Individual User's Native Permissions}$$

This means:
1. **The GitHub App acts as the ceiling (the cap):** Even if a user has full administrative rights to every repository in the entire company, they cannot use Gemini to access a repository or perform an action unless the GitHub App was explicitly granted permission to do so during its installation.
2. **The User's identity acts as the floor (the filter):** Even if an administrator configured the GitHub App with "All Repositories" access, if a junior developer or a contractor logs into Gemini, their individual token will only allow them to query repositories and data that *they personally* have permission to view on GitHub.

### Why this architecture still presents a security risk (The "Blast Radius" Caveat)

While the permission cap works cleanly on paper, security architects still treat an over-privileged GitHub App installation (e.g., granting "All Repositories" + broad scopes) as a **High risk** because of the following edge cases:

* **The Privilege Inflation of Power Users:** If an administrator, lead developer, or tech lead (who *does* have access to all or most repositories) logs into Gemini, their user token combined with an "All Repositories" App cap gives Gemini a massive boundary. If that specific user session is compromised, manipulated via prompt injection, or tricked, the AI can legally interact with almost the entire corporate codebase.
* **The "Least Privilege" Principle Violation:** Security best practice dictates that a tool like Gemini should only ever have access to the specific repositories it needs for its designated task (e.g., just the documentation repo or a specific microservice). Leaving it wide open violates least privilege, meaning a compromise of the integration layer exposes everything that *any* high-level user could touch, rather than isolating the damage to a single project.

## references
https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app

https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-with-a-github-app-on-behalf-of-a-user

https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/differences-between-github-apps-and-oauth-apps


-----
To reconcile how this risk exists even though individual users have their own tokens, we have to look at the difference between **Application-Level Permissions (The GitHub App Installation)** and **User-Level Permissions (The OAuth Token)**. 

They serve two completely different security layers. If an administrator misconfigures the initial setup, it creates a loophole that bypasses user-level restrictions.

---

### 1. The Two-Tiered Permission Model in GitHub Apps
When a GitHub App connects to a platform like Gemini, access is controlled by two distinct gates:

1.  **The Gate of Scope (The GitHub App Installation Level):** 
    *   Set up once by the organization admin.
    *   Determines *which repositories* the application is structurally allowed to touch across the entire GitHub organization (e.g., *All Repositories* vs. *Only the `frontend-app` Repository*), and *what capabilities* it possesses (e.g., `repo`, `admin:org`, `repo_deployment`).
2.  **The Gate of Identity (The User OAuth Token Level):** 
    *   Authorized individually when each developer logs into Gemini.
    *   Determines what that specific developer is allowed to see or do.

### 2. How the Over-Privilege Risk Happens
Even though an individual user's token is used at runtime, **an individual user's token cannot grant permissions that the underlying GitHub App installation doesn't already have, but the App installation *can* cap or expand the boundary.** 

If an administrator configures the GitHub App with **"All Repositories"** and broad administrative scopes (like `admin:org` or `repo_deployment`):

*   **The "Blast Radius" Expansion:** The GitHub App acts as the master keyholder. If a malicious actor compromises the integration credentials, or if a prompt injection attack successfully tricks the AI into abusing its tool definitions, the app has organization-wide authority. 
*   **The Multi-Repo Risk for Power Users:** If a senior engineer or an administrator (who *does* have access to every repository in the company) logs into Gemini, their individual token combined with an "All Repositories" GitHub App installation gives Gemini the legal API pathway to search, read, or modify *every single repo in the corporate organization*. If that user's session is compromised or tricked, the AI can traverse outside the intended project boundary.
*   **Over-the-Top Capabilities (Scopes):** If scopes like `repo_deployment` or `admin:org` are granted to the app during setup, Gemini is presented with those actions as available tools. Even if a standard developer shouldn't manage deployments, if the app itself holds the deployment scope, a flaw in how the connector validates user boundaries could allow dangerous actions to be surfaced or triggered.

### 3. Why the Remediation Fixes It
*   **Binding to Specific Repositories:** By restricting the GitHub App installation to only the specific repositories needed for the Gemini workload (e.g., just `Project-Alpha`), you build a hard perimeter. Even if a company administrator logs in, and even if Gemini is fully tricked by a prompt injection, GitHub's API will structurally block any attempt to touch `Project-Beta` because the app itself is blind to it.
*   **Restricting Scopes:** Dropping unneeded scopes (like `admin:org` or `repo_deployment`) ensures that those dangerous tool definitions are never registered to Gemini in the first place, completely removing the capability for the AI to interact with those features regardless of user commands.

## references:
https://medium.com/@tiwari09abhi/github-app-token-authorization-a-complete-guide-169461f2953f

----
# GitHub App vs OAuth App: Key Differences (2026)
https://deviera.dev/blog/github-app-vs-oauth

When you're building automation that interacts with GitHub, you have two options: GitHub OAuth apps and GitHub Apps. They sound similar, but the differences matter for security, maintenance, and scalability. This guide breaks down both approaches so you can choose the right one.

The key difference between a GitHub App and an OAuth App is how they authenticate and scope access. A GitHub OAuth App acts on behalf of a user and inherits that user's permissions through a personal access token. A GitHub App is a first-class identity that installs onto an organization or repository with short-lived, fine-grained installation tokens — so access is org-scoped, auditable, and survives if the original installer leaves. For team automation, GitHub Apps are the recommended choice; OAuth Apps are simpler for quick, user-level scripts.

|                | GitHub App                                  | OAuth App                             |
| -------------- | ------------------------------------------- | ------------------------------------- |
| Token lifetime | Short-lived installation token (1-hour TTL) | Long-lived user token, no expiry      |
| Scope          | Organization-scoped                         | User-scoped (all the user can access) |
| Permissions    | Granular, per-repository                    | Inherits the user’s permissions       |
| Revocation     | Instant on uninstall                        | Manual token regeneration             |
| Webhooks       | Per-installation secrets; fires as the app  | Fires as the user                     |
| Rate limit     | 5,000 req/hr per installation (scales)      | Shares the user’s 5,000 req/hr        |
| Best for       | Production automation, teams                | Personal tools, one-off scripts       |

GitHub App vs OAuth App across the dimensions that matter for production automation. The token-lifetime row is the critical security distinction: a leaked OAuth token works until someone revokes it; a GitHub App token expires in an hour.GitHub Docs — Differences between GitHub Apps and OAuth Apps.

## What is GitHub OAuth?

GitHub OAuth 2.0 is the traditional way to integrate with GitHub. You authorize an application to act on your behalf using a `client_id` and a callback URL. GitHub issues an access token tied to your user account — the token acts _on behalf of the user_ who authorized it.

When authorizing OAuth, you grant a set of scopes (e.g., `repo`, `read:org`). The token carries your permissions across all repositories you have access to. If you're a repo admin, the OAuth token can admin the repo. If you leave the company and the long lived token is still in use, the integration keeps running with your credentials — until someone remembers to revoke it.

## What is a GitHub App?

A GitHub App is a first-class entity in GitHub. It's an independent actor with its own identity, permissions, and webhooks — it doesn't belong to any user, it belongs to the organization or github app installation it's installed on.

When you install a GitHub App, you grant it specific permissions (read issues, write to pull requests, etc.) scoped to the repositories you choose. The app authenticates using a JWT and exchanges it for a short lived installation access token (valid for 1 hour). It acts as itself, not as any particular user.

Recommended for you

### Connect GitHub the scoped way


## Key differences

### 1. Token lifetime

- **OAuth App:** Issues long lived tokens. They don't expire unless explicitly revoked.
- **GitHub App:** Issues short lived installation access tokens (1-hour TTL). The app re-authenticates via JWT each time, minimizing exposure if a token leaks.

### 2. Scope

- **OAuth:** User-scoped. Token has your permissions across every repo you can access.
- **GitHub App:** Organization-scoped. App has its own permissions, limited to the repositories you explicitly grant during github app installation.

### 3. Revocability

- **OAuth:** Revoking access requires regenerating the token manually.
- **GitHub App:** Uninstall the app, access is instantly revoked across all repos.

### 4. Granularity

- **OAuth:** All-or-nothing. You get all the user's permissions for the requested scopes.
- **GitHub App:** Granular. Install per-repository with specific read/write permissions per resource type.

### 5. Webhooks and pull requests

- **OAuth:** Webhooks fire as the user. Pull request events are tied to the authorizing user's membership.
- **GitHub App:** Receives webhooks as the app itself, with per-installation webhook secrets. More reliable for pull requests and CI event routing at scale.

### 6. Rate limits

- **OAuth:** Shares the user's rate limit (5,000 requests/hour).
- **GitHub App:** Has its own rate limit (5,000 requests/hour per installation, scalable with GitHub Enterprise).

## What the permissions actually look like

The comparison above is easier to judge with concrete permissions in front of you. The two models don't just differ in degree — they ask a fundamentally different question at the consent screen.

An **OAuth app** requests coarse scopes. To read pull requests and commit statuses on private repositories, the practical scope is `repo` — and `repo` is not "read pull requests." It grants full read _and write_ access to code, issues, pull requests, wikis, settings, and deploy keys, on _every_ repository the authorising user can reach. There is no narrower scope that gets you private pull request data. An integration that only ever needed to observe CI results ends up holding push access to every repository that person can touch, including ones in other organisations entirely.

A **GitHub App** declares fine-grained permissions per resource, each at a chosen level:

- **Pull requests:** read-only — enough to see PR state, reviewers, and timing
- **Checks:** read-only — CI results without any ability to modify them
- **Contents:** read-only, or omitted entirely if you never need file contents
- **Metadata:** read-only — mandatory, and the least privileged permission GitHub offers
- **Issues:** read and write, only if you actually create issues

The installing admin then chooses _which repositories_ the app can see — all of them, or a hand-picked list. The result is an integration that can read pull request timing on three repositories and do nothing else anywhere. Expressing that with an OAuth token is simply not possible.

This is also why the token mechanics differ. A GitHub App authenticates as an _installation_: it signs a JWT with its private key, exchanges that for an installation access token, and that token expires after one hour. Short-lived tokens minted on demand mean a leaked token has a one-hour blast radius. An OAuth token, by contrast, is valid until someone explicitly revokes it — and nobody notices an unused token sitting in a log file.

## When to use GitHub OAuth

GitHub OAuth is simpler to set up for personal projects or one-off integrations. Use it when:

- You need access to a single user's repositories
- You're building a tool for personal use or internal scripts
- You don't need fine-grained permission control
- You're prototyping before committing to a full GitHub App setup

GitHub OAuth is also the only option for certain GitHub Enterprise Cloud features that require acting on behalf of the user identity explicitly.

## When to use GitHub Apps

GitHub Apps are the right choice for any production automation. Use them when:

- You're building a tool for a team or organization
- You need fine-grained, per-repository permissions
- You want short lived tokens instead of long lived credentials
- You need reliable webhook delivery with installation-scoped secrets
- You want to avoid "zombie integrations" when people leave

## Security implications

The token lifetime difference is the most critical security distinction. OAuth apps issue long lived tokens — if a token leaks, it's valid until someone explicitly revokes it. GitHub App installation access tokens expire in 1 hour. Even if a short lived token is intercepted, its attack window is narrow.

The biggest operational risk is what happens when someone leaves:

- **OAuth integration:** The token still works after the user leaves. You have to remember to revoke it — and in practice, many teams don't.
- **GitHub App:** Uninstalling removes all access instantly. No orphaned credentials, no "authorizing oauth" tokens floating across the organization.

For any automation that touches pull requests, CI status, or repository content in production, GitHub Apps are the safer choice.

## Migration path

If you're currently using GitHub OAuth and want to migrate to a GitHub App:

1. **Create a GitHub App:** In org settings → Developer settings → GitHub Apps. Set your callback URL and webhook endpoint.
2. **Define permissions:** Choose exactly what the app can access — read issues, write pull requests, receive CI check events.
3. **Install the app:** Grant access to specific repositories via the github app installation flow.
4. **Update your code:** Use the app's JWT for authentication and exchange it for a short lived installation access token on each request.
5. **Test thoroughly:** Verify webhook delivery, pull request events, and API access with the new token type.
6. **Revoke OAuth access:** Once the app is working, remove the long lived OAuth tokens from your organization's authorized applications.

## The bottom line

For production automation, GitHub Apps are the clear winner. Short lived installation access tokens, granular permissions, instant revocation, and org-scoped identity make them the secure default for any team-facing integration. GitHub OAuth remains useful for personal tools and scripts where the simplicity tradeoff is worth it.

Deviera uses a GitHub App (not OAuth) for exactly this reason — per-installation webhook secrets, org-scoped permissions, and short lived tokens with automatic rotation. See how the [GitHub integration](https://deviera.dev/features/integrations) works, or explore the [automation templates](https://deviera.dev/features/automations) that run on top of it.

