# GRC Intelligence Report - 2026-12-02
**Generated:** 2026-12-02T00:44:08.138658Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/6df2ad3b9bc4b62bb0750f5ae099bccca74755ef/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-02](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 30
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Critical vulnerabilities in UEFI firmware, the WP Rocket WordPress plugin, and Rejetto HTTP File Server are actively exploited or listed on the CISA Known Exploited Vulnerabilities catalog, demanding immediate asset identification and patching across the estate. [Google and Anthropic AI Found an 18-Year-Old UEFI Flaw That Can Bypass Secure Boot](https://thehackernews.com/2026/12/google-and-anthropic-ai-found-18-year.html); [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html); [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html)

Supply chain risk emerges from a Docker Sandboxes flaw that could leak AI API keys through malicious agent kit updates, while an AI-powered breach of the UK pensions department and Google's new granular opt-out for AI training signal expanded detection and data governance requirements. [Docker Sandboxes bug could leak AI API keys via malicious updates](https://www.bleepingcomputer.com/news/security/docker-sandboxes-bug-could-leak-ai-api-keys-via-malicious-updates/); [UK probes suspected AI-powered cyberattack on pensions department](https://www.bleepingcomputer.com/news/security/uk-probes-suspected-ai-powered-cyberattack-on-pensions-department/); [Google lets users opt out of AI training on Search activity without disabling Search history](https://www.bleepingcomputer.com/news/google/google-lets-users-opt-out-of-ai-training-on-search-activity-without-disabling-search-history/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### EDK II's network-boot code weakens pre-boot assurance

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** The discovery of an 18-year-old UEFI flaw by AI models indicates that long-dormant firmware vulnerabilities can evade traditional scanning. Vulnerability and asset owners should confirm whether their firmware inventory includes EDK II implementations and verify remediation status.

**Source evidence:** “AI models at Google and Anthropic independently found a critical flaw in EDK II's network-boot code months before its October disclosure, the two companies said in accounts published last week and on Monday. The 18-year-old bug, tracked as CVE-2026-97631, allows an attacker who can reach a machine over the network while it boots to run code on it before the operating system loads.” [Google and Anthropic AI Found an 18-Year-Old UEFI Flaw That Can Bypass Secure Boot](https://thehackernews.com/2026/12/google-and-anthropic-ai-found-18-year.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### WP Rocket caching plugin exposes unauthenticated remote execution

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Active exploitation of a critical WordPress plugin flaw requires immediate patching across all web assets. Vulnerability and asset owners should verify that all WP Rocket instances are updated to version 3.24.2 or later.

**Source evidence:** “Threat actors are actively exploiting a newly patched critical security flaw in the WP Rocket caching plugin for WordPress. The vulnerability, tracked as CVE-2026-125812, is rated 9.8 on the CVSS scoring system. It affects all versions of the plugin prior to version 3.24.2, which was released on November 19, 2026.” [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Rejetto HTTP File Server &#40;HFS&#41; weakens patching urgency

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** CISA KEV inclusion mandates urgent remediation for federal agencies and signals high risk for all users. Vulnerability and asset owners should confirm exposure to Rejetto HFS and TYPO3 and prioritize patching.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Monday added two security flaws impacting Rejetto HTTP File Server &#40;HFS&#41; and TYPO3 to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation. The vulnerabilities are listed below - CVE-2026-61500 &#40;CVSS v4 score: 9.3&#41; - A use of cryptographically weak pseudo-random number generator” [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Docker Sandboxes exposes AI API keys via supply chain

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A flaw in Docker Sandboxes could leak API keys through malicious third-party agent kit updates, expanding supply chain risk. Supplier risk owners should review dependencies on Docker Sandboxes and verify integrity of agent kit sources.

**Source evidence:** “A vulnerability in Docker Sandboxes, a tool for running AI coding agents in isolated environments, could leak developers' API keys to an attacker distributing malicious updates to third-party agent kits” [Docker Sandboxes bug could leak AI API keys via malicious updates](https://www.bleepingcomputer.com/news/security/docker-sandboxes-bug-could-leak-ai-api-keys-via-malicious-updates/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Department for Work and Pensions &#40;DWP&#41; suffers AI-powered compromise

**Review priority:** High · Incident response · Owner: Incident response lead

**Why it matters:** An AI-powered breach of a major government department demonstrates evolving threat capabilities against high-value targets. Incident response leads should assess whether current detection and containment procedures address AI-augmented attack vectors.

**Source evidence:** “The Department for Work and Pensions &#40;DWP&#41; in the UK was compromised last week in a cyberattack that likely relied on artificial intelligence tools” [UK probes suspected AI-powered cyberattack on pensions department](https://www.bleepingcomputer.com/news/security/uk-probes-suspected-ai-powered-cyberattack-on-pensions-department/)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### AI training on Search activity extends user opt-out control

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Google's new privacy control separates AI training consent from search history retention, affecting data processing governance. Data and privacy owners should evaluate whether similar granular controls are needed for internal AI systems processing user data.

**Source evidence:** “Google is rolling out a new privacy setting that lets you stop your Search activity from being used to train its generative AI models without having to turn off Search history entirely” [Google lets users opt out of AI training on Search activity without disabling Search history](https://www.bleepingcomputer.com/news/google/google-lets-users-opt-out-of-ai-training-on-search-activity-without-disabling-search-history/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

## Source Highlights

- [Google and Anthropic AI Found an 18-Year-Old UEFI Flaw That Can Bypass Secure Boot](https://thehackernews.com/2026/12/google-and-anthropic-ai-found-18-year.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-8fa00f315dca)
- [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-403dd4f2ca74)
- [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-f8ae97dd429d)
- [Docker Sandboxes bug could leak AI API keys via malicious updates](https://www.bleepingcomputer.com/news/security/docker-sandboxes-bug-could-leak-ai-api-keys-via-malicious-updates/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-312bdd98ad18)
- [Canada Spots AI Threats to Government Networks](https://www.darkreading.com/cyber-risk/canada-ai-threats-government-networks) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-3b27b0de8c14)
- [ArtexPot Looks to Turn Tables on AI Pen Testing Tool](https://www.darkreading.com/cybersecurity-operations/artexpot-turns-tables-ai-pen-testing-tool) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-f513367d418b)
- [Fake 2FA and AI apps on Microsoft Store hide backdoors](https://www.bleepingcomputer.com/news/security/fake-2fa-and-ai-apps-on-microsoft-store-hide-backdoors/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-897b564d6f16)
- [UK probes suspected AI-powered cyberattack on pensions department](https://www.bleepingcomputer.com/news/security/uk-probes-suspected-ai-powered-cyberattack-on-pensions-department/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-b5845dcfd106)
- [Canada says AI-driven attack breached its export permit system](https://www.bleepingcomputer.com/news/security/canada-says-ai-driven-attack-breached-its-export-permit-system/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-65ee5a5b0935)
- [Anthropic cryptography disclosure draws backlash after RSA panic](https://www.bleepingcomputer.com/news/security/anthropic-cryptography-disclosure-draws-backlash-after-rsa-panic/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-27900be5c06e)
- [WhatsApp to Force iPhone Users to Update iOS as Website-Based Malware Attacks Spread](https://thehackernews.com/2026/12/whatsapp-to-force-iphone-users-to.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-c703e7c4e607)
- [Google lets users opt out of AI training on Search activity without disabling Search history](https://www.bleepingcomputer.com/news/google/google-lets-users-opt-out-of-ai-training-on-search-activity-without-disabling-search-history/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-02/#reporting-0c8e0099839e)
