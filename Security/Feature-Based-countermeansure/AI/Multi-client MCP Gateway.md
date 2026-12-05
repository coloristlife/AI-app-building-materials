
### Component 1: MCP Clients (Public Internet)
**Features:** Various front-end clients (Copilot Studio, Claude Desktop, GitHub Copilot, custom apps), each with their own Entra App Registration and login flow over the public internet.

*   **Question:** How does the architecture prevent malicious or unauthorized client applications from registering and attempting to interact with the Gateway?
    *   **Associated Risk:** **Rogue Client Access & Phishing.** If any arbitrary client can register and obtain a token, attackers could build spoofed interfaces to harvest user interactions, or flood the gateway with unauthorized traffic.
    *   **Recommended Control:** Enforce a strict programmatic whitelist of allowed Client IDs (App Registrations) within the Gateway's token validation logic. Ensure that client application registration in Entra ID is restricted to administrators and requires security review.
    
- **Question:** Who controls the Entra ID App Registration manifest, and how are unauthorized changes to the App Roles prevented?
    
    - **Associated Risk:** **Identity Provider Tampering.** A compromised Entra ID administrator or App Owner could modify the manifest to inject custom roles for themselves, silently granting access to internal tools without triggering normal security group alerts.
        
    - **Recommended Control:** Restrict ownership of the AgentCore App Registration. Monitor Entra ID Audit Logs specifically for Update application or Add app role assignment events and alert the SOC immediately upon modification.
### Component 2: Microsoft Entra ID (Azure Tenant)
**Features:** User sign-in, Token Endpoint (STS), On-Behalf-Of (OBO) token exchange, App Roles (manifest) tied to security groups to generate the `roles[]` claim, Sign-in/Audit logs.

*   **Question:** How is membership to the security groups (which map to critical App Roles like `mcp.tanium.admin`) managed and monitored?
    *   **Associated Risk:** **Privilege Escalation via Identity Provider.** If an attacker compromises the Entra ID directory or a Helpdesk account, they could add themselves to the Tanium Admin security group. Because the downstream MCP servers implicitly trust the `roles[]` claim, this grants immediate, silent administrative access to private internal tools.
    *   **Recommended Control:** Implement **Privileged Identity Management (PIM)** for all critical security groups. Require Just-In-Time (JIT) access, mandatory MFA for activation, and enforce regular Access Reviews by business owners.

*   **Question:** What is the lifespan of the exchanged OBO user token, and is there a mechanism for immediate revocation?
    *   **Associated Risk:** **Token Theft & Time-of-Check to Time-of-Use (TOCTOU).** If an exchanged token lives for an hour, and a user is terminated or their machine is compromised, the token remains valid at the downstream MCP servers because they only perform local validation without calling back to Entra ID.
    *   **Recommended Control:** Configure the OBO token lifetime to be extremely short (e.g., 5-10 minutes). Implement Continuous Access Evaluation (CAE) if supported by the client/gateway, or implement an internal token blocklist (Redis cache) that the MCP servers check before fulfilling requests.

-   **Question:** How does the MCP Gateway validate and enforce granular authorization for incoming requests to ensure users and autonomous agents can only access the specific downstream MCP servers and functions they are entitled to?

	- **Associated Risk:** **High.** If the gateway only checks for _authentication_ (who you are) but has weak _authorization_ (what you are allowed to do) and , an attacker or compromised agent could authenticate with a basic read-only token but successfully execute administrative commands (like mcp.tanium.admin functions) if the backend servers might also blindly trust the gateway and execute the command. This leads to unauthorized data access and system compromise.

	- **Recommended Control:** The Gateway must validate specific claims, scopes, and App Roles embedded in the Entra ID OBO token on _every single API call_. Implement a strict Role-Based Access Control (RBAC) model at the gateway routing layer, dropping any requests where the token's authorized scopes do not match the requested endpoint's required permissions.

- **Question:** Are memberships to the underlying Entra ID security groups that map to critical MCP Gateway App Roles subject to automated entitlement recertification at least every 180 days?

	- **Associated Risk:** **Medium.** Without regular recertification, environments suffer from "privilege creep." Employees change projects or departments (Movers) but retain their old administrative access because no one remembered to remove them. If that employee's account is later compromised, the attacker gains access to systems the employee no longer even works on.

	- **Recommended Control:** Utilize Microsoft Entra ID Access Reviews (often bundled with Privileged Identity Management / PIM). Configure an automated recertification campaign to run every 180 days (or more frequently for highly privileged roles like mcp.tanium.admin). The workflow should require the designated business owner to explicitly approve continued access, and be configured to **auto-revoke** access if the reviewer fails to respond by the deadline.

### Component 3: Amazon Bedrock AgentCore Gateway
**Features:** Public endpoint, validates inbound token (issuer, audience, signature, expiry), authenticates caller, OBO exchange using AgentCore App Reg client ID + secret/cert, path-based routing, forwards token unchanged.

*   **Question:** The Gateway uses "AgentCore App Registration client ID + secret/cert" to perform the OBO exchange. How are these credentials secured and rotated?
    *   **Associated Risk:** **Mass Impersonation.** If the Gateway's credentials are leaked (e.g., via a compromised developer machine or source code repo), an attacker can forge OBO requests, generating perfectly valid downstream tokens for *any* user in the directory, bypassing the actual users entirely.
    *   **Recommended Control:** Strictly enforce the use of **Certificates (Asymmetric Cryptography)** rather than static client secrets (passwords). Store the private key in AWS Key Management Service (KMS) or AWS Secrets Manager. Enforce automated, zero-touch certificate rotation.

or better option for the above question:
For static client secrets or certificates, store the credentials securely in **AWS Secrets Manager**, encrypted at rest using a customer-managed **AWS Key Management Service (AWS KMS)** key. Enforce automated, zero-touch rotation using Secrets Manager rotation lambdas.
### Question
need to clarity from requestor:
The diagram mentions "the Gateway’s own app credentials" for the OBO exchange, but it **does not** explicitly specify whether those credentials are a client secret, a certificate, or Workload Identity Federation.

The diagram indicates that the Gateway uses an **AgentCore App Registration client ID with a client secret or certificate** to authenticate to Microsoft Entra ID for the OBO exchange. Given the privileged nature of this component, why are long-lived application credentials being used instead of a workload identity federation model?

**Associated Risk: Credential Compromise, Unauthorized Application Impersonation, and Credential Rotation Dependency**

Long-lived client secrets or private-key credentials introduce additional credential-management and compromise risk. If the credential is exposed through a compromised workload, improper secret handling, memory extraction, configuration leakage, or accidental source-code exposure, an attacker may be able to authenticate as the Gateway application and obtain Entra ID tokens within the application's configured permissions. The resulting impact depends on the application's granted permissions and OBO configuration and could include unauthorized access to downstream APIs or resources.

Long-lived certificate-based authentication also introduces an operational dependency on certificate lifecycle management, including issuance, deployment, renewal, and expiration monitoring. A failed or delayed renewal could cause authentication failures and potentially disrupt dependent clients.

**Recommended Control: Workload Identity Federation**

Where supported by the AgentCore architecture, eliminate the dependency on long-lived Entra client secrets or private-key credentials by implementing **Microsoft Entra Workload Identity Federation using OIDC**.

- Assign a dedicated, least-privileged AWS IAM role to the Gateway workload (for example, an EKS workload using IRSA or an appropriate EC2 workload identity mechanism).
    
- Configure an **Entra Federated Identity Credential** to trust the expected OIDC issuer and constrain the federation to the specific workload identity, audience, and relevant claims.
    
- Grant the resulting Entra application only the minimum permissions required for the OBO and downstream API scenarios.
    
- Use short-lived workload identity tokens rather than storing a long-lived Entra client secret or private key.
    

**Expected Security Benefit:** This provides a secretless authentication model with respect to long-lived Entra application credentials. Static client secrets/private keys do not need to be stored or manually rotated, while authentication relies on short-lived, automatically renewed workload identity tokens with constrained lifetime and scope.

  

**Architectural Note:** Entra ID issues tokens, the Gateway authenticates them, and performs an On-Behalf-Of (OBO) token exchange.

  

*   **Question:** How strict is the validation of the inbound OAuth bearer token at the Gateway? Specifically, how is the `aud` (audience) and `iss` (issuer) validated against the multiple allowed MCP clients?

    *   **Associated Risk:** **Token Replay or Cross-Client Spoofing.** If audience validation is loose, a token generated for a completely different application in the Entra ID tenant could be reused to access the Gateway.

    *   **Recommended Control:** Ensure the Gateway has a strict whitelist of allowed `iss` (Issuers) and strictly verifies that the `aud` (Audience) precisely matches the AgentCore app. Implement JWT `jti` (JWT ID) checking or rely on short-lived tokens to mitigate token replay attacks.

*   **Question:** How robust is the Gateway's path-based routing logic against manipulation?
    *   **Associated Risk:** **Path Traversal & Routing Bypass.** If an attacker submits a crafted URL (e.g., `https://gateway.../dx-dwam/../mcpdev/`), flawed routing logic might send them to a cluster they shouldn't reach, potentially bypassing network segregation.
    *   **Recommended Control:** Implement strict URI normalization and strict regex matching on the API Gateway before routing. Deny any requests containing path traversal sequences (`../`, `%2e%2e%2f`).

*   **Question:** What protections exist against volumetric attacks on this single, public-facing entry point?
    *   **Associated Risk:** **Denial of Service (DoS).** A flood of requests could exhaust the Gateway's compute resources or trigger rate limits on the Entra ID OBO endpoint, taking down the entire multi-client ecosystem.
    *   **Recommended Control:** Deploy AWS WAF and AWS Shield Advanced in front of the Gateway. Implement strict IP rate-limiting, and specifically rate-limit the authentication/OBO exchange endpoints to prevent abuse.

*   **Question:** Does the Gateway perform any input validation or sanitization before blindly forwarding the HTTP request and token to the PrivateLink endpoints?

    *   **Associated Risk:** **Injection Attacks & Protocol Smuggling.** If the Gateway acts as a pure dumb pipe after token exchange, malicious payloads could be passed directly to the internal MCP servers.

    *   **Recommended Control:** The Bedrock AgentCore Gateway should enforce strict API schema validation, restrict allowed HTTP methods, and implement basic WAF (Web Application Firewall) capabilities to sanitize inputs before routing via PrivateLink.
### Component 4: Network Transport (AWS PrivateLink & Internal ALBs)
**Features:** VPC Endpoint service, Internal ALBs, No API Gateway hop inside the VPC, Transport only (no auth/authz), VPC isolation for Cluster 3.

*   **Question:** The diagram notes "PrivateLink and the ALB are transport only... No authentication and no authorization happen at these hops." Is the data payload encrypted in transit between the ALB and the EKS pods?
    *   **Associated Risk:** **Data Interception / Sniffing.** If TLS is terminated at the Internal ALB and traffic flows to the EKS pods in plaintext, an attacker who achieves lateral movement into the VPC (e.g., by compromising a low-level pod) could sniff the network, capturing the raw OAuth tokens and sensitive tool payloads (like Tanium health data).
    *   **Recommended Control:** Enforce end-to-end encryption. Re-encrypt traffic at the Internal ALB before sending it to the pods, or implement a Kubernetes Service Mesh (e.g., Istio, Linkerd) to enforce Mutual TLS (mTLS) between the ingress controller and all internal pods.
*   **Question:** For the "cim-non-prod-shared-cluster", how is cross-tenant/cross-tool network isolation enforced?
    *   **Associated Risk:** **Lateral Movement.** If a non-prod development tool is compromised (due to weaker security standards), the attacker could use that pod's network access to probe or attack the ALBs or other pods within the same VPC.
    *   **Recommended Control:** Implement strict Kubernetes Network Policies. Ensure that pods can only accept inbound traffic from the internal ALB's specific security group, and by default, deny all cross-pod communication unless explicitly required.

  



*   **Question:** What network-level protections are in place at the public-facing Amazon Bedrock AgentCore Gateway to protect against volumetric and application-layer attacks?

    *   **Associated Risk:** **Denial of Service (DoS) & Resource Exhaustion.** Since the Gateway accepts traffic from the public internet (for Copilot Studio, GitHub Copilot, etc.), it is vulnerable to DDoS attacks which could cascade into exhausting the OBO exchange limits with Entra ID.

    *   **Recommended Control:** Deploy AWS Shield Advanced and AWS WAF at the edge in front of the Gateway. Implement strict rate-limiting per client IP and per tenant to prevent noisy-neighbor scenarios or brute-force attempts on the authentication endpoint.
### Component 5: MCP Targets (Amazon EKS Clusters & Pods)
**Features:** Shared and isolated clusters, running distinct pods (pod1a, pod2a, etc.) which contain the MCP server logic and RBAC matrix.

*   **Question:** What compute-level and container-level security boundaries are placed on the EKS pods running the MCP tools?
    *   **Associated Risk:** **Container Escape & Cloud Account Compromise.** If an attacker exploits an RCE (Remote Code Execution) vulnerability in an MCP tool (e.g., via a prompt injection or unsafe dependency), they could escape the container to access the underlying EC2 node, or query the AWS metadata service to steal IAM credentials.
    *   **Recommended Control:** Enforce Kubernetes Pod Security Standards at the "Restricted" level. Run containers as non-root. Block access to IMDSv1 and require IMDSv2. Use IAM Roles for Service Accounts (IRSA) to ensure each pod only has the exact AWS permissions required for its specific tool, enforcing least privilege at the infrastructure level.
*   **Question:** How are the container images for these disparate MCP tools secured against supply chain attacks?
    *   **Associated Risk:** **Malicious Code Execution.** If a developer inadvertently pulls a compromised base image or a vulnerable library for their custom MCP server, the entire cluster's integrity is at risk.
    *   **Recommended Control:** Integrate Software Composition Analysis (SCA) and container vulnerability scanning into the CI/CD pipeline. Enforce image signing (e.g., using AWS Signer or Sigstore) and configure EKS admission controllers to only allow execution of cryptographically signed, scanned images.

### Component 6: Decentralized RBAC Enforcement (Inside MCP Servers)
**Features:** Each MCP server independently validates the token, reads the `roles[]` claim, filters `tools/list` based on roles, returns 403 on deny. Implementations differ per server.

*   **Question:** Given that "Implementations differ per server," how does the security team ensure that every team correctly implements cryptographic token validation and role parsing without introducing bypass vulnerabilities?
    *   **Associated Risk:** **Authorization Bypass / Privilege Escalation.** Decentralized, custom-coded security logic is notoriously error-prone. If Team A fails to properly validate the JWT signature, or misconfigures the audience check, attackers can forge tokens specifically for Team A's MCP server.
    *   **Recommended Control:** Do not allow application developers to write bespoke token validation logic. Mandate the deployment of a **Sidecar Proxy (e.g., Open Policy Agent - OPA, or Envoy)** within the pod. The sidecar intercepts the request, validates the token, evaluates a centrally managed RBAC policy, and only forwards the request to the local MCP server if authorized. Alternatively, provide a mandatory, heavily audited internal SDK that abstracts this complexity.
*   **Question:** When answering the `tools/list` request, does the server inadvertently leak metadata about tools the user is *not* authorized to see?
    *   **Associated Risk:** **Information Disclosure & Attack Surface Enumeration.** If the API returns a list of all tools but greys them out, or returns verbose error messages containing tool names, attackers can map out the internal capabilities and focus their attacks on high-value targets (like Tanium/ServiceNow).
    *   **Recommended Control:** Strictly ensure the `tools/list` response is filtered server-side. Users should have zero visibility into the existence of tools for which they do not possess the corresponding Entra ID role.

### Component 7: Auditing (Global Feature)
**Features:** Entra ID logs (sign-in, OBO issuance), CloudWatch logs (Gateway routing/validation), MCP Server logs (Allow/deny decisions).

*   **Question:** How are logs correlated across Azure (Entra ID), AWS Gateway (CloudWatch), and distributed EKS Pods to trace a security incident end-to-end?
    *   **Associated Risk:** **Incident Response Failure.** If an alert fires for an unauthorized action on an MCP server, but the logs cannot be easily tied back to the initial Entra ID login and Gateway routing, security analysts will be unable to investigate or remediate the breach effectively.
    *   **Recommended Control:** Implement a standardized **Global Traceability ID (Correlation ID)**. The Gateway must generate a unique ID, log it to CloudWatch, and inject it as an HTTP header to the downstream PrivateLink target. The EKS pods must extract this header and include it, along with the user's Principal ID (`sub` or `upn`), in every allow/deny log. All logs across Azure and AWS must be shipped to a centralized SIEM (Security Information and Event Management) platform.
*   **Question:** How are the decentralized MCP server logs protected against tampering by a compromised container?
    *   **Associated Risk:** **Covering Tracks.** If an attacker compromises a pod, they could modify local log files to erase evidence of their activities before the security team notices.
    *   **Recommended Control:** Ensure pods are configured for append-only logging (writing to `stdout`/`stderr`). Use a Kubernetes DaemonSet (like FluentBit) to immediately scrape these logs and forward them to immutable, WORM (Write Once, Read Many) storage outside of the cluster's trust boundary.




