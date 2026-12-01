# GRC Intelligence Report - 2026-12-01
**Generated:** 2026-12-01T06:34:05.043518Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/85d6f135c0567c8a9b87ee074efcdf8f4fca5302/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-01](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 29
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of critical vulnerabilities in widely used software, including Rejetto HFS, TYPO3, and the WP Rocket WordPress plugin, has been confirmed by CISA and security researchers, requiring immediate vulnerability management prioritization. [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html); [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/)

Operational disruptions to multi-factor authentication, data breaches at education and retail platforms via third-party suppliers, and new user controls for AI training data collectively challenge access management, data protection, and third-party risk assurance. [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html); [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/); [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/); [German drugstore dm discloses Bazaarvoice customer data breach](https://www.bleepingcomputer.com/news/security/german-drugstore-dm-discloses-bazaarvoice-customer-data-breach/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Rejetto HTTP File Server &#40;HFS&#41; and TYPO3 added to CISA Known Exploited Vulnerabilities catalog

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Active exploitation of these vulnerabilities requires immediate prioritization of patching and compensating controls. Vulnerability and asset owners should confirm affected asset inventory, installed versions, remediation status, and exception ownership.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Monday added two security flaws impacting Rejetto HTTP File Server &#40;HFS&#41; and TYPO3 to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation.” [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### WP Rocket caching plugin exploited for arbitrary PHP code execution

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Active exploitation of this WordPress plugin flaw exposes websites to remote code execution. Vulnerability and asset owners should verify plugin versions, apply patches, and review web application firewall rules.

**Source evidence:** “Hackers are actively exploiting a critical flaw, tracked as CVE-2026-125812, in the WP Rocket caching plugin that allows executing arbitrary PHP code on WordPress sites…” [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Search Services History updated with AI training opt-out control

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Google's new opt-out control changes data processing assumptions for AI training. Data and privacy owners should review data inventory, access restrictions, and audit logs to assess exposure and update privacy notices.

**Source evidence:** “Google on Monday said it's introducing a new granular setting that gives users more control of their data, allowing them to opt out of their data being used to train artificial intelligence &#40;AI&#41; models while keeping their search history enabled.” [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Google Authenticator update crashes on iOS 27 blocking 2FA access

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** A faulty authenticator update disrupts multi-factor authentication access for users. Identity and access owners should verify fallback authentication methods, monitor update rollout, and confirm account recovery procedures.

**Source evidence:** “A new Google Authenticator update released today is causing the app to crash immediately upon launch on iPhones running iOS 27, preventing users from accessing their two-factor authentication &#40;2FA&#41; codes and locking some out of their online accounts…” [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Turnitin education platform breach exposes student data

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** Unauthorized access to Turnitin systems risks exposure of student personal data. Data and privacy owners should request breach details, assess data inventory, and verify notification compliance.

**Source evidence:** “Education technology company Turnitin has issued an update on last week's cyberattack, confirming that threat actors gained unauthorized access to certain systems between October 1 and November 23…” [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Bazaarvoice third-party service breach exposes dm customer data

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A supplier breach at Bazaarvoice exposes retailer customer data. Supplier risk owners should review Bazaarvoice access scope, control responsibilities, and remediation assurance evidence.

**Source evidence:** “German drugstore retailer dm informed customers that their personal information were exposed in a data breach at Bazaarvoice, a third-party service it uses to collect and manage product reviews…” [German drugstore dm discloses Bazaarvoice customer data breach](https://www.bleepingcomputer.com/news/security/german-drugstore-dm-discloses-bazaarvoice-customer-data-breach/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-f8ae97dd429d)
- [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-06e868b9b248)
- [Critical Erlang/OTP TLS Flaw Could Let Attackers Impersonate Servers and Intercept Encrypted Traffic](https://thehackernews.com/2026/11/critical-erlangotp-tls-flaw-could-let.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-bb42441983ef)
- [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-667033c32740)
- [Claude AI Finds Quantum Attack on ML-KEM and ML-DSA Math, but It Is Far From Practical](https://thehackernews.com/2026/12/anthropics-ai-discovers-new-attack-on.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-5f77d822e913)
- [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-8cc2ffa5ee37)
- [Android Fraud Toolkit Puts 182 Banks in Crosshairs](https://www.darkreading.com/mobile-security/android-fraud-toolkit-182-banks-crosshairs) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-9d7c7064bff8)
- [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-744d07f6ce5a)
- [The CISO's Evolving Role: From Risk to Resilience](https://www.darkreading.com/cybersecurity-operations/ciso-evolving-role-risk-resilience) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-9192aadbca72)
- [German drugstore dm discloses Bazaarvoice customer data breach](https://www.bleepingcomputer.com/news/security/german-drugstore-dm-discloses-bazaarvoice-customer-data-breach/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-5eb128a773cc)
- ['React2Keys' Campaign Plunders Org Credentials via React2Shell](https://www.darkreading.com/application-security/react2keys-campaign-credentials-react2shell) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-8f83da2c206e)
- [The Importance of Open Source for Securing AI Workloads: KubeCon 2026 Highlights](https://www.darkreading.com/cloud-security/open-source-secure-ai-workloads-kubecon-2026) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-2bb5f95ead30)
