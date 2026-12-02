# GRC Intelligence Report - 2026-12-02
**Generated:** 2026-12-02T09:24:44.574249Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/6db39145118c4ff71c16a1e68f1b43174347f096/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-02](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 30
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

AI-enabled attacks have compromised government systems in the UK and Canada, while an AI-native testing platform facilitated a 13-minute intrusion at an ISP, demonstrating accelerated threat actor capabilities. Control owners should verify incident response readiness for high-speed adaptive intrusions and confirm governance assumptions for public sector resilience. [UK probes suspected AI-powered cyberattack on pensions department](https://www.bleepingcomputer.com/news/security/uk-probes-suspected-ai-powered-cyberattack-on-pensions-department/)

Active exploitation of a WordPress plugin, CISA KEV listing for Rejetto HFS, an 18-year UEFI firmware flaw, and API security weaknesses enabling welfare fraud indicate persistent vulnerability exposure across software supply chains, boot infrastructure, and citizen-facing services. Vulnerability and asset owners must prioritize remediation of actively exploited components and verify compensating controls for legacy firmware. [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html); [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html); [Google and Anthropic AI Found an 18-Year-Old UEFI Flaw That Can Bypass Secure Boot](https://thehackernews.com/2026/12/google-and-anthropic-ai-found-18-year.html); [API Security Weaknesses Trigger Massive Welfare Fraud in South Africa](https://www.darkreading.com/cyberattacks-data-breaches/api-security-weaknesses-massive-welfare-fraud-south-africa)

Scope: 5 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Department for Work and Pensions compromised by AI-powered cyberattack

**Review priority:** High · Governance and accountability · Owner: Risk and control owners

**Why it matters:** Government pension system breach via AI tools raises accountability for public sector cyber resilience. Risk and control owners should confirm control ownership and collect evidence for risk decisions regarding AI-enabled threat assumptions.

**Source evidence:** “The Department for Work and Pensions &#40;DWP&#41; in the UK was compromised last week in a cyberattack that likely relied on artificial intelligence tools…” [UK probes suspected AI-powered cyberattack on pensions department](https://www.bleepingcomputer.com/news/security/uk-probes-suspected-ai-powered-cyberattack-on-pensions-department/)

**Evidence to request:** The affected assumption, accountable owner and a recorded decision to act or accept risk.

**Decision trigger:** If an assumption no longer holds, record an accountable decision to change the control or accept the resulting uncertainty.

**Reference controls:** ISO/IEC 27001:2022 A.5.1 (policies for information security), A.5.2 (roles and responsibilities); NIST CSF 2.0 GV.RR (roles, responsibilities and authorities), GV.OV (oversight)

### WP Rocket caching plugin enables unauthenticated remote code execution

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Active exploitation of this WordPress plugin creates supply chain risk for web assets. Supplier risk owners should review dependencies on WP Rocket, verify patch deployment to version 3.24.2, and confirm supplier remediation assurance.

**Source evidence:** “Threat actors are actively exploiting a newly patched critical security flaw in the WP Rocket caching plugin for WordPress. The vulnerability, tracked as CVE-2026-125812, is rated 9.8 on the CVSS scoring system. It affects all versions of the plugin prior to version 3.24.2, which was released on November 19, 2026. According to WP Rocket's website, the premium caching plugin is used by more…” [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Rejetto HTTP File Server added to CISA exploited vulnerabilities catalog

**Review priority:** High · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** CISA KEV inclusion signals confirmed active exploitation requiring prioritized detection. Detection and monitoring owners should verify telemetry covers Rejetto HFS activity and confirm alert routing for KEV-matched indicators.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Monday added two security flaws impacting Rejetto HTTP File Server &#40;HFS&#41; and TYPO3 to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation. The vulnerabilities are listed below - CVE-2026-61500 &#40;CVSS v4 score: 9.3&#41; - A use of cryptographically weak pseudo-random number generator…” [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

### EDK II network-boot code exposes pre-OS code execution

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This firmware-level vulnerability bypasses Secure Boot protections, undermining boot integrity assurances. Vulnerability and asset owners should confirm whether deployed systems use affected EDK II versions and verify remediation or compensating controls.

**Source evidence:** “AI models at Google and Anthropic independently found a critical flaw in EDK II's network-boot code months before its October disclosure, the two companies said in accounts published last week and on Monday. The 18-year-old bug, tracked as CVE-2026-97631, allows an attacker who can reach a machine over the network while it boots to run code on it before the operating system loads. In lab…” [Google and Anthropic AI Found an 18-Year-Old UEFI Flaw That Can Bypass Secure Boot](https://thehackernews.com/2026/12/google-and-anthropic-ai-found-18-year.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### insecure application process enables massive welfare fraud

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** API security weaknesses allowed large-scale identity fraud in a government benefits system. Data and privacy owners should assess whether similar application interfaces expose personal data and confirm access restrictions and audit logs.

**Source evidence:** “Fraudsters used an insecure application process to claim nearly half of all accounts for young adults on one Social Security program.” [API Security Weaknesses Trigger Massive Welfare Fraud in South Africa](https://www.darkreading.com/cyberattacks-data-breaches/api-security-weaknesses-massive-welfare-fraud-south-africa)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

## Source Highlights

- [Google and Anthropic AI Found an 18-Year-Old UEFI Flaw That Can Bypass Secure Boot](https://thehackernews.com/2026/12/google-and-anthropic-ai-found-18-year.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-8fa00f315dca)
- [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-403dd4f2ca74)
- [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-f8ae97dd429d)
- [Google upgrades Android security and scam protection features](https://www.bleepingcomputer.com/news/google/google-upgrades-android-security-and-scam-protection-features/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-1f18dd6526a4)
- [API Security Weaknesses Trigger Massive Welfare Fraud in South Africa](https://www.darkreading.com/cyberattacks-data-breaches/api-security-weaknesses-massive-welfare-fraud-south-africa) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-7e8d5eab797f)
- [Microsoft Details AI-Assisted ISP Attack That Compromised Three Peer Servers in 13 Minutes](https://thehackernews.com/2026/12/microsoft-details-ai-assisted-isp.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-3821056ce961)
- [Docker Sandboxes bug could leak AI API keys via malicious updates](https://www.bleepingcomputer.com/news/security/docker-sandboxes-bug-could-leak-ai-api-keys-via-malicious-updates/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-312bdd98ad18)
- [Canada Spots AI Threats to Government Networks](https://www.darkreading.com/cyber-risk/canada-ai-threats-government-networks) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-3b27b0de8c14)
- [ArtexPot Looks to Turn Tables on AI Pen Testing Tool](https://www.darkreading.com/cybersecurity-operations/artexpot-turns-tables-ai-pen-testing-tool) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-f513367d418b)
- [Fake 2FA and AI apps on Microsoft Store hide backdoors](https://www.bleepingcomputer.com/news/security/fake-2fa-and-ai-apps-on-microsoft-store-hide-backdoors/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-897b564d6f16)
- [UK probes suspected AI-powered cyberattack on pensions department](https://www.bleepingcomputer.com/news/security/uk-probes-suspected-ai-powered-cyberattack-on-pensions-department/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-b5845dcfd106)
- [Canada says AI-driven attack breached its export permit system](https://www.bleepingcomputer.com/news/security/canada-says-ai-driven-attack-breached-its-export-permit-system/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-65ee5a5b0935)
