# GRC Intelligence Report - 2026-12-01
**Generated:** 2026-12-01T12:33:16.441736Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/f86fd46dd676770faaf3de3c8b57fd570b366f35/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-01](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 30
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added two actively exploited vulnerabilities to its Known Exploited Vulnerabilities catalog, signaling confirmed exploitation that demands immediate patch verification. Microsoft concurrently rolled out Entra ID anti-bot defenses for telephony-based multifactor authentication, and Google deployed a granular user control to opt out of AI model training without losing search history. [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html); [Microsoft rolls out Entra ID MFA checks to block automated fraud](https://www.bleepingcomputer.com/news/microsoft/microsoft-entra-id-gets-mfa-anti-bot-checks-to-block-automated-fraud/); [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html)

CISA warned that attackers are using AI tools to target federal agency networks, while a suspected AI-assisted breach took Canada's military export permit system offline for days. Independent lab tests also revealed that an autonomous AI penetration-testing tool used by criminals can be compromised by its target systems, underscoring supply chain risks from offensive tooling. [CISA warns of hackers using AI tools to target federal agencies](https://www.bleepingcomputer.com/news/security/cisa-warns-of-hackers-using-ai-tools-to-target-federal-agencies/); [Hackers Breach Canada's Military Export Permit System in Suspected AI-Assisted Attack](https://thehackernews.com/2026/12/hackers-breach-canadas-military-export.html); [ARTEX AI Hacking Tool Used by Cybercriminals Can Be Hacked by Its Own Targets](https://thehackernews.com/2026/12/artex-ai-hacking-tool-used-by.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities &#40;KEV&#41; catalog adds two actively exploited flaws

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** The KEV catalog additions signal confirmed active exploitation requiring immediate remediation verification. Vulnerability and asset owners should confirm affected asset inventory and patch deployment status for Rejetto HFS and TYPO3 installations.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Monday added two security flaws impacting Rejetto HTTP File Server &#40;HFS&#41; and TYPO3 to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation. The vulnerabilities are listed below - CVE-2026-61500 &#40;CVSS v4 score: 9.3&#41; - A use of cryptographically weak pseudo-random number generator…” [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Entra ID defenses block automated fraud targeting telephony MFA

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** The new anti-bot controls reduce risk of automated MFA fatigue attacks on telephony authentication. Identity and access owners should verify rollout coverage and test that the defenses activate for telephony-based MFA flows.

**Source evidence:** “Microsoft is rolling out new Entra ID defenses to block automated fraud targeting accounts that use telephony-based multifactor authentication &#40;MFA&#41;…” [Microsoft rolls out Entra ID MFA checks to block automated fraud](https://www.bleepingcomputer.com/news/microsoft/microsoft-entra-id-gets-mfa-anti-bot-checks-to-block-automated-fraud/)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### granular setting enables AI training opt-out without losing search history

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** The control enhances user data governance by separating AI training consent from service history. Data and privacy owners should assess whether similar granular consent mechanisms are needed for their data processing activities and update privacy notices accordingly.

**Source evidence:** “Google on Monday said it's introducing a new granular setting that gives users more control of their data, allowing them to opt out of their data being used to train artificial intelligence &#40;AI&#41; models while keeping their search history enabled. "With this update, you can keep your Search Services History on and opt out of having your future activity in Search services &#40;including Google Search…” [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### AI tools targeting federal agencies prompt CISA warning

**Review priority:** High · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** The warning indicates evolving attack tradecraft that may evade current detection signatures. Detection and monitoring owners should review telemetry coverage for AI-enabled intrusion patterns and update alerting rules accordingly.

**Source evidence:** “The US Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; warned on Monday that attackers are using AI tools to target federal agencies' networks…” [CISA warns of hackers using AI tools to target federal agencies](https://www.bleepingcomputer.com/news/security/cisa-warns-of-hackers-using-ai-tools-to-target-federal-agencies/)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

### New Export Controls Online system breached in suspected AI-assisted attack

**Review priority:** High · Incident response · Owner: Incident response lead

**Why it matters:** The breach of a sensitive government permit system demonstrates the impact of prolonged undetected access. Incident response leads should confirm containment procedures for AI-assisted intrusions and validate evidence retention for forensic analysis.

**Source evidence:** “A breach of Canada's online system for military and strategic export permits was uncovered last Wednesday, during weeks of unauthorized activity on federal networks that the government suspects involved AI-enabled tools. Global Affairs Canada, the country's foreign ministry, took the system, New Export Controls Online &#40;NEXCOL&#41;, offline and restored it on Saturday, Foreign Affairs Minister…” [Hackers Breach Canada's Military Export Permit System in Suspected AI-Assisted Attack](https://thehackernews.com/2026/12/hackers-breach-canadas-military-export.html)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### autonomous AI penetration-testing tool compromised by target systems in lab tests

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** The vulnerability in an offensive tool used by threat actors highlights supply chain risks from malicious software. Supplier risk owners should evaluate dependencies on third-party security tools and verify integrity assurance processes for any automated assessment platforms.

**Source evidence:** “ARTEX, the autonomous AI penetration-testing tool that criminals have used this year to break into banks and other organizations worldwide, can be compromised by the systems it is sent to attack. In controlled lab tests published late last week, two security teams separately got it to run code they planted on the systems it was told to scan. In the tested setup, that code ran as root inside…” [ARTEX AI Hacking Tool Used by Cybercriminals Can Be Hacked by Its Own Targets](https://thehackernews.com/2026/12/artex-ai-hacking-tool-used-by.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [Hackers Target Critical WP Rocket Flaw Allowing Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/hackers-target-critical-wp-rocket-flaw.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-403dd4f2ca74)
- [Hackers Exploit Rejetto HFS to Target Check Point Servers as CISA Flags Two Flaws](https://thehackernews.com/2026/12/hackers-exploit-rejetto-hfs-to-target.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-f8ae97dd429d)
- [Microsoft rolls out Entra ID MFA checks to block automated fraud](https://www.bleepingcomputer.com/news/microsoft/microsoft-entra-id-gets-mfa-anti-bot-checks-to-block-automated-fraud/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-7e47f8e33ee4)
- [3 Winning Moves to Grow MSSP Profits and Keep SOC Costs Under Control](https://thehackernews.com/2026/12/3-winning-moves-to-grow-mssp-profits.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-df5b3d4ba44f)
- [CISA warns of hackers using AI tools to target federal agencies](https://www.bleepingcomputer.com/news/security/cisa-warns-of-hackers-using-ai-tools-to-target-federal-agencies/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-33ee4ab8eb0b)
- [ARTEX AI Hacking Tool Used by Cybercriminals Can Be Hacked by Its Own Targets](https://thehackernews.com/2026/12/artex-ai-hacking-tool-used-by.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-956b0d2e2aec)
- [New Protopterus Windows Spyware Found Targeting Families of Azerbaijani Political Prisoners](https://thehackernews.com/2026/12/new-protopterus-windows-spyware-found.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-cab8c362c90d)
- [USB2Shell Linux Kernel Flaw Lets Malicious USB Devices Gain Root Access Without Login](https://thehackernews.com/2026/12/usb2shell-linux-kernel-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-60f5397ddda8)
- [Xerox replacing UK printer QR labels after old domain serves porn](https://www.bleepingcomputer.com/news/security/xerox-replacing-uk-printer-qr-labels-after-old-domain-serves-porn/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-eb26be830a7f)
- [Hackers Breach Canada's Military Export Permit System in Suspected AI-Assisted Attack](https://thehackernews.com/2026/12/hackers-breach-canadas-military-export.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-32213a0307af)
- [Google to Let Users Stop AI Training on Their Data Without Losing Search History](https://thehackernews.com/2026/12/google-to-let-users-stop-ai-training-on.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-667033c32740)
- [Claude AI Finds Quantum Attack on ML-KEM and ML-DSA Math, but It Is Far From Practical](https://thehackernews.com/2026/12/anthropics-ai-discovers-new-attack-on.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-01/#reporting-5f77d822e913)
