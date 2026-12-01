# GRC Intelligence Report - 2026-12-01
**Generated:** 2026-12-01T09:24:13.90431Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/c1344f979a6bb1c1a44068172fc9a50a49a2bc96/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-01](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 30
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of critical vulnerabilities in widely used software components, including the WP Rocket WordPress plugin, Rejetto HTTP File Server, and the Linux kernel USB storage driver, alongside a suspected AI-enabled breach of Canada's military export permit system, elevates the urgency for vulnerability management and incident response programs to verify patch deployment, asset coverage, and containment evidence. [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html); [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html); [USB2Shell Linux Kernel Flaw Lets Malicious USB Devices Gain Root Access Without Login](https://thehackernews.com/2026/12/usb2shell-linux-kernel-flaw-lets.html); [Hackers Breach Canada's Military Export Permit System in Suspected AI-Assisted Attack](https://thehackernews.com/2026/12/hackers-breach-canadas-military-export.html)

Google's introduction of an AI training opt-out within Search Services History and confirmed student data exposure at Turnitin, combined with Xerox's QR code domain expiration incident, extend data protection and third-party risk obligations for consent management, breach notification, and supplier domain lifecycle controls. [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html); [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### WP Rocket caching plugin exposes unauthenticated remote code execution

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This finding matters because active exploitation of a critical plugin vulnerability undermines web application integrity and requires immediate patch verification. The accountable owner should confirm that all WordPress instances have been updated to version 3.24.2 or later and that compensating controls are in place for any unpatched systems.

**Source evidence:** “Threat actors are actively exploiting a newly patched critical security flaw in the WP Rocket caching plugin for WordPress. The vulnerability, tracked as CVE-2026-125812, is rated 9.8 on the CVSS scoring system. It affects all versions of the plugin prior to version 3.24.2, which was released on November 19, 2026. According to WP Rocket's website, the premium caching plugin is used by more…” [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Rejetto HTTP File Server &#40;HFS&#41; added to CISA Known Exploited Vulnerabilities catalog

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This finding matters because inclusion in the KEV catalog signals active exploitation requiring prioritized remediation across federal and critical infrastructure systems. The accountable owner should confirm that asset inventories include these products and that emergency patching procedures have been triggered.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Monday added two security flaws impacting Rejetto HTTP File Server &#40;HFS&#41; and TYPO3 to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation. The vulnerabilities are listed below - CVE-2026-61500 &#40;CVSS v4 score: 9.3&#41; - A use of cryptographically weak pseudo-random number generator…” [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Linux kernel USB storage driver allows root access via malicious USB device

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This finding matters because physical access vectors bypass traditional network defenses and require endpoint hardening and USB port controls. The accountable owner should confirm that kernel updates from September have been deployed and that USB port restrictions are enforced on sensitive systems.

**Source evidence:** “A crafted USB device can make an unpatched Linux machine run an attacker's command as root, without anyone logging in, mounting a drive, or clicking anything, researchers at Drivesec showed yesterday. The flaw, dubbed "USB2Shell," is in the Linux kernel, which scans a USB storage device the moment it is plugged in, before anyone signs in. It was fixed in the kernel in September and published as…” [USB2Shell Linux Kernel Flaw Lets Malicious USB Devices Gain Root Access Without Login](https://thehackernews.com/2026/12/usb2shell-linux-kernel-flaw-lets.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### New Export Controls Online &#40;NEXCOL&#41; system breached via suspected AI-enabled tools

**Review priority:** High · Incident response · Owner: Incident response lead

**Why it matters:** This finding matters because compromise of a government export control system risks sensitive military data and supply chain integrity. The accountable owner should confirm that incident response procedures contained the breach, that forensic evidence is preserved, and that system restoration included integrity verification.

**Source evidence:** “A breach of Canada's online system for military and strategic export permits was uncovered last Wednesday, during weeks of unauthorized activity on federal networks that the government suspects involved AI-enabled tools. Global Affairs Canada, the country's foreign ministry, took the system, New Export Controls Online &#40;NEXCOL&#41;, offline and restored it on Saturday, Foreign Affairs Minister…” [Hackers Breach Canada's Military Export Permit System in Suspected AI-Assisted Attack](https://thehackernews.com/2026/12/hackers-breach-canadas-military-export.html)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### Google Search Services History setting adds AI training opt-out without losing search history

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** This finding matters because the new granular privacy control changes data processing assumptions for AI model training and requires updates to consent records and data protection impact assessments. The accountable owner should confirm that privacy notices reflect the new opt-out mechanism and that data subject rights processes accommodate the change.

**Source evidence:** “Google on Monday said it's introducing a new granular setting that gives users more control of their data, allowing them to opt out of their data being used to train artificial intelligence &#40;AI&#41; models while keeping their search history enabled. "With this update, you can keep your Search Services History on and opt out of having your future activity in Search services &#40;including Google Search…” [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Turnitin education platform confirms student data exposure during October to November breach

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** This finding matters because unauthorized access to student data triggers regulatory notification obligations and requires verification of data scope and protection controls. The accountable owner should confirm that breach notification has been completed, that affected data categories are identified, and that third-party risk assessments for educational technology vendors are updated.

**Source evidence:** “Education technology company Turnitin has issued an update on last week's cyberattack, confirming that threat actors gained unauthorized access to certain systems between October 1 and November 23…” [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

## Source Highlights

- [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-403dd4f2ca74)
- [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-f8ae97dd429d)
- [USB2Shell Linux Kernel Flaw Lets Malicious USB Devices Gain Root Access Without Login](https://thehackernews.com/2026/12/usb2shell-linux-kernel-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-60f5397ddda8)
- [Xerox replacing UK printer QR labels after old domain serves porn](https://www.bleepingcomputer.com/news/security/xerox-replacing-uk-printer-qr-labels-after-old-domain-serves-porn/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-eb26be830a7f)
- [Hackers Breach Canada's Military Export Permit System in Suspected AI-Assisted Attack](https://thehackernews.com/2026/12/hackers-breach-canadas-military-export.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-32213a0307af)
- [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-667033c32740)
- [Claude AI Finds Quantum Attack on ML-KEM and ML-DSA Math, but It Is Far From Practical](https://thehackernews.com/2026/12/anthropics-ai-discovers-new-attack-on.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-5f77d822e913)
- [New Google Authenticator update locks iOS 27 users out of accounts](https://www.bleepingcomputer.com/news/security/google-authenticator-app-crashes-on-ios-blocks-access-to-2fa-codes/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-8cc2ffa5ee37)
- [Proofpoint's Varonis Bet Hinges on Taming AI Agents](https://www.darkreading.com/cloud-security/proofpoint-s-varonis-bet-hinges-on-taming-ai-agents) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-96dc8034a15d)
- [Android Fraud Toolkit Puts 182 Banks in Crosshairs](https://www.darkreading.com/mobile-security/android-fraud-toolkit-182-banks-crosshairs) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-9d7c7064bff8)
- [Turnitin confirms student data exposed in education platform breach](https://www.bleepingcomputer.com/news/security/turnitin-confirms-student-data-exposed-in-education-platform-breach/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-744d07f6ce5a)
- [The CISO's Evolving Role: From Risk to Resilience](https://www.darkreading.com/cybersecurity-operations/ciso-evolving-role-risk-resilience) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-9192aadbca72)
