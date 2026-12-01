# GRC Intelligence Report - 2026-12-01
**Generated:** 2026-12-01T00:47:45.615222Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/739a1160c3a6d5bf72e9e56523e38524d68e5b5a/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-01](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 30
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of critical vulnerabilities in the WordPress WP Rocket plugin and the Next.js React2Shell flaw enables arbitrary code execution and mass credential harvesting across hundreds of organizations, while third-party breaches at Bazaarvoice and easyDNS expose customer personal data and cloud credentials. These events challenge vulnerability management, third-party risk, and access management controls. [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/); ['React2Keys' Campaign Plunders Org Credentials via React2Shell](https://www.darkreading.com/application-security/react2keys-campaign-credentials-react2shell); [German drugstore dm discloses Bazaarvoice customer data breach](https://www.bleepingcomputer.com/news/security/german-drugstore-dm-discloses-bazaarvoice-customer-data-breach/); [easyDNS Breach Exposes Customer AWS Keys and Mail Password Hashes, with Key Misuse Reported](https://thehackernews.com/2026/11/easydns-breach-exposes-customer-aws.html)

A Google Authenticator update failure on iOS 27 blocks two-factor authentication access, and Turnitin confirms student data exposure from an education platform breach. These incidents test authentication resilience and data protection controls. [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/); [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### WP Rocket caching plugin allows arbitrary PHP code execution

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Active exploitation of a widely used WordPress plugin enables unauthorized code execution on websites. Vulnerability and asset owners should identify affected WordPress instances and verify patching or compensating controls.

**Source evidence:** “Hackers are actively exploiting a critical flaw, tracked as CVE-2026-125812, in the WP Rocket caching plugin that allows executing arbitrary PHP code on WordPress sites…” [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### React2Shell Next.js flaw enables mass credential harvesting

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Automated exploitation of a Next.js vulnerability harvests credentials from cloud and CI/CD systems across hundreds of organizations. Vulnerability and asset owners should identify affected Next.js deployments and verify remediation.

**Source evidence:** “An attacker automated the exploitation of the critical 'React2Shell' Next.js flaw, harvesting tens of thousands of credentials from cloud, AI, and CI/CD systems across 400-plus organizations.” ['React2Keys' Campaign Plunders Org Credentials via React2Shell](https://www.darkreading.com/application-security/react2keys-campaign-credentials-react2shell)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Bazaarvoice third-party service exposes customer personal information

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A third-party service breach exposes retailer customer personal information. Supplier risk owners should review supplier assurance evidence and confirm data protection responsibilities.

**Source evidence:** “German drugstore retailer dm informed customers that their personal information were exposed in a data breach at Bazaarvoice, a third-party service it uses to collect and manage product reviews…” [German drugstore dm discloses Bazaarvoice customer data breach](https://www.bleepingcomputer.com/news/security/german-drugstore-dm-discloses-bazaarvoice-customer-data-breach/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### easyDNS breach exposes customer AWS keys and password hashes

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** Compromised domain registrar exposes stored cloud credentials and password hashes with reported key misuse. Identity and access owners should rotate exposed AWS keys and assess credential storage practices.

**Source evidence:** “A breach at easyDNS has exposed the AWS keys customers stored with the Canadian domain registrar and DNS provider, along with customer contact data and password hashes from its easyMail service. The company said it found an unauthorized login to its own AWS account last Wednesday morning, the same morning customers reported unauthorized use of their stored keys.” [easyDNS Breach Exposes Customer AWS Keys and Mail Password Hashes, with Key Misuse Reported](https://thehackernews.com/2026/11/easydns-breach-exposes-customer-aws.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Google Authenticator update blocks two-factor authentication access

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** An authentication application failure disrupts user access to two-factor codes and locks accounts. Identity and access owners should verify fallback authentication methods and test update validation procedures.

**Source evidence:** “A new Google Authenticator update released today is causing the app to crash immediately upon launch on iPhones running iOS 27, preventing users from accessing their two-factor authentication &#40;2FA&#41; codes and locking some out of their online accounts…” [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Turnitin education platform exposes student data in breach

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** Unauthorized access to education platform systems risks student personal data exposure. Data and privacy owners should assess data exposure scope and verify breach notification compliance.

**Source evidence:** “Education technology company Turnitin has issued an update on last week's cyberattack, confirming that threat actors gained unauthorized access to certain systems between October 1 and November 23…” [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

## Source Highlights

- [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-06e868b9b248)
- [Critical Erlang/OTP TLS Flaw Could Let Attackers Impersonate Servers and Intercept Encrypted Traffic](https://thehackernews.com/2026/11/critical-erlangotp-tls-flaw-could-let.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-bb42441983ef)
- [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-8cc2ffa5ee37)
- [Android Fraud Toolkit Puts 182 Banks in Crosshairs](https://www.darkreading.com/mobile-security/android-fraud-toolkit-182-banks-crosshairs) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-9d7c7064bff8)
- [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-744d07f6ce5a)
- [The CISO's Evolving Role: From Risk to Resilience](https://www.darkreading.com/cybersecurity-operations/ciso-evolving-role-risk-resilience) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-9192aadbca72)
- [German drugstore dm discloses Bazaarvoice customer data breach](https://www.bleepingcomputer.com/news/security/german-drugstore-dm-discloses-bazaarvoice-customer-data-breach/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-5eb128a773cc)
- ['React2Keys' Campaign Plunders Org Credentials via React2Shell](https://www.darkreading.com/application-security/react2keys-campaign-credentials-react2shell) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-8f83da2c206e)
- [The Importance of Open Source for Securing AI Workloads: KubeCon 2026 Highlights](https://www.darkreading.com/cloud-security/open-source-secure-ai-workloads-kubecon-2026) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-2bb5f95ead30)
- [New Weight2Shell Attack Hides AI Backdoors That Activate on Specific Hardware](https://thehackernews.com/2026/11/new-weight2shell-attack-hides-ai.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-98a346af275e)
- [GreedyRat Botnet Turns Hijacked Android TV Boxes Into Cash via Legitimate Bandwidth-Sharing Apps](https://thehackernews.com/2026/11/greedyrat-botnet-turns-hijacked-android.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-b6dcf4536bc0)
- [easyDNS Breach Exposes Customer AWS Keys and Mail Password Hashes, with Key Misuse Reported](https://thehackernews.com/2026/11/easydns-breach-exposes-customer-aws.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-d786a04e5e92)
