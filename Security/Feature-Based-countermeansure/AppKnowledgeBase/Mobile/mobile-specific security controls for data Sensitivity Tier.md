
# Data Classification & Access Control Matrix (For Product Owners & Developers)

**Q14: What is the highest data sensitivity level handled by this application, and are the corresponding mandatory security controls implemented?**

*   **Developer Action Required:** Please identify the highest sensitivity of the data processed by the app (Public, Internal/Confidential, or Highly Sensitive/Restricted) and confirm that the controls for that tier (and all lower tiers) are implemented.

#### **Tier 1: Public / Low Sensitivity**
*(Data that can be publicly available, e.g., marketing content, public product catalogs)*
*   **Data in Transit:** Standard TLS 1.2+ for all API communications.
*   **Data at Rest:** Standard OS-level sandboxing (default iOS/Android behavior).

#### **Tier 2: Internal / Confidential (Medium Sensitivity)**
*(Data like standard PII, email addresses, order history, internal employee directories)*
*   **Data at Rest:** 
    *   Databases and local files must be explicitly encrypted (e.g., SQLCipher).
    *   Sensitive data must be excluded from OS-level backups (iCloud/Google Drive backups).
*   **UI Privacy:** 
    *   Screen masking/blurring must be enabled when the app moves to the background (App Switcher).
    *   Disable keyboard caching/auto-correct for sensitive input fields.
*   **Authentication:** 
    *   Implement standard session timeouts.
    *   Tokens must be stored securely (not in `SharedPreferences` or `NSUserDefaults` without encryption).

#### **Tier 3: Highly Sensitive / Restricted (High/Critical Sensitivity)**
*(Data like Financial records, Payment details, PHI/Health Data, Authentication Tokens, Corporate IP, Biometric templates)*
*   **Data at Rest (Hardware Level):** 
    *   Encryption keys must be generated and stored exclusively in hardware-backed storage (iOS Secure Enclave / Android Keystore/StrongBox).
    *   Do not cache highly sensitive data on the device persistently; fetch on-demand and clear from memory when the user logs out.
*   **Data in Transit (Hardened):** 
    *   Implement **SSL/TLS Certificate Pinning** (HPKP/SPKI) to prevent MITM proxy attacks.
    *   Implement explicit Proxy/VPN detection and block/warn the user if an unauthorized proxy is intercepting traffic.
*   **Authentication & Access Control:**
    *   **Step-up Authentication:** Require the user to re-authenticate (biometrics or PIN) immediately before accessing highly sensitive screens or performing critical actions (e.g., transferring money, viewing a full medical record).
    *   **Biometric Integrity:** Biometric unlock must be bound to cryptographic keys (Crypto-based), not just UI-based boolean checks.
*   **Device Trust & Integrity:**
    *   Implement **Root / Jailbreak detection**. If the device OS is compromised, the app must wipe local data and block access.
    *   Implement Device Attestation (Apple App Attest / Google Play Integrity API) to ensure backend servers are talking to a legitimate, untampered app on a trusted device.

***

### Why this format works better for developers:
1.  **It acts as a checklist:** Developers can look at Tier 3, realize they are handling payment data, and immediately see they need Certificate Pinning and Root Detection.
2.  **It bridges the gap:** It translates the corporate security policy ("align with laptop security") into mobile-specific technical terms (Secure Enclave, Play Integrity, App Switcher masking). 
3.  **No ambiguity:** It removes the guesswork about what "strict access control" means in a mobile context.