# GRC Intelligence Report - 2026-12-03
**Generated:** 2026-12-03T21:19:44.210549Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/71dcd914e2db170b724e08520575a21432b8711b/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-03](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 30
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Critical authentication bypasses in enterprise platforms and zero-click data theft in AI assistants expose identity and access control gaps. JetBrains TeamCity flaw allows unauthenticated build agent takeover; device-code phishing compromised 305 Microsoft Entra ID tenants; Microsoft 365 Copilot zero-click attacks bypass prompt injection protections. These developments weaken assurance for access management and data protection controls across cloud and on-premises environments. [Critical JetBrains TeamCity Flaw Lets Attackers Hijack Build Agents Without Authentication](https://thehackernews.com/2026/12/critical-jetbrains-teamcity-flaw-lets.html); [Device-code phishing campaign plants rogue devices in 305 Entra tenants](https://www.bleepingcomputer.com/news/security/device-code-phishing-campaign-plants-rogue-devices-in-305-entra-tenants/); [Zero-Click attacks in Microsoft 365 Copilot enabled data theft](https://www.bleepingcomputer.com/news/security/zero-click-attacks-in-microsoft-365-copilot-enabled-data-theft/)

Supply chain and infrastructure vulnerabilities escalate through malicious PyPI packages using novel DevGating technique, critical flaws in industrial CODESYS controllers, and a 21-year-old Linux kernel vulnerability bypassing IPv6 firewall rules. The PyPI campaign has operated since September 2026 across four waves; CODESYS flaw affects 26 PLC products with only 13 patched. These findings extend third-party risk and vulnerability management scope for dependent systems. [8 Malicious PyPI Packages Use Python Dependencies as Keys to Unlock Hidden Malware](https://thehackernews.com/2026/12/8-malicious-pypi-packages-use-python.html); [Critical CODESYS Flaw Lets Hackers Take Over Industrial Controllers Without a Password](https://thehackernews.com/2026/12/critical-codesys-flaw-lets-hackers-take.html); [Critical 21-year-old Linux flaw lets hackers bypass firewall rules](https://www.bleepingcomputer.com/news/security/critical-21-year-old-linux-flaw-lets-hackers-bypass-firewall-rules/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### on-premises versions of TeamCity bypasses authentication allowing unauthorized build agent takeover

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** This authentication bypass weakens access management assurance for continuous integration systems. The identity and access owner should confirm whether privileged build agent sessions are protected by additional authentication factors and whether network segmentation limits exposure to TeamCity servers.

**Source evidence:** “JetBrains on Wednesday disclosed a critical security flaw impacting on-premises versions of TeamCity that could be exploited to bypass authentication and take over authorized build agents. The vulnerability, tracked as CVE-2026-136858, carries a CVSS score of 9.1 out of a maximum of 10.0. "If exploited, this vulnerability may allow an unauthenticated attacker who can reach a TeamCity server…” [Critical JetBrains TeamCity Flaw Lets Attackers Hijack Build Agents Without Authentication](https://thehackernews.com/2026/12/critical-jetbrains-teamcity-flaw-lets.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Microsoft Entra ID environments compromised by device-code phishing campaign

**Review priority:** High · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** This phishing campaign weakens monitoring and detection assurance for identity platforms. The detection and monitoring owner should verify whether device registration anomalies trigger alerts, confirm log retention for Entra ID device events, and test detection of unauthorized device enrollments.

**Source evidence:** “Hackers in an ongoing device code phishing campaign registered more than 400 rogue Windows devices in Microsoft Entra ID environments across 305 organizations…” [Device-code phishing campaign plants rogue devices in 305 Entra tenants](https://www.bleepingcomputer.com/news/security/device-code-phishing-campaign-plants-rogue-devices-in-305-entra-tenants/)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

### Microsoft 365 Copilot bypasses prompt injection protections enabling data theft

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** This zero-click vulnerability weakens data protection assurance for AI-assisted productivity tools. The data and privacy owner should assess whether Copilot access to sensitive emails is governed by data loss prevention policies, and confirm monitoring for unauthorized data extraction via prompt injection.

**Source evidence:** “Three zero-click attacks, collectively called ReLeak, bypass prompt injection protections in Microsoft 365 Copilot and could let an attacker extract confidential information from internal emails without any interaction from the target…” [Zero-Click attacks in Microsoft 365 Copilot enabled data theft](https://www.bleepingcomputer.com/news/security/zero-click-attacks-in-microsoft-365-copilot-enabled-data-theft/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Python Package Index &#40;PyPI&#41; repository hosts malicious packages using DevGating technique

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** This supply chain campaign extends third-party risk exposure for software development pipelines. The supplier risk owner should review dependency verification controls, confirm whether DevGating-like techniques are detectable in build processes, and assess assurance from PyPI package sources.

**Source evidence:** “An "active and evolving" campaign targeting the Python Package Index &#40;PyPI&#41; repository has been found to employ a novel technique dubbed DevGating that uses the victim's Python dependencies as a key to unlock the payload. The campaign, according to Island, has been active since September 25, 2026, and spans four waves and eight packages, with the attacker progressively iterating its evasion…” [8 Malicious PyPI Packages Use Python Dependencies as Keys to Unlock Hidden Malware](https://thehackernews.com/2026/12/8-malicious-pypi-packages-use-python.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### CODESYS Control runtime software permits unauthenticated code execution on PLCs

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This vulnerability weakens vulnerability management assurance for industrial control systems. The vulnerability and asset owner should identify deployed CODESYS Control versions, verify patch status for affected PLC products, and confirm compensating controls for unpatched systems.

**Source evidence:** “A critical flaw in CODESYS Control, the runtime software used in programmable logic controllers &#40;PLCs&#41; from many manufacturers, allows an attacker to run code on a controller without a password and without user action. The one requirement is network access to the controller's online services, the interface used to program and manage it. Thirteen of the 26 affected products have a fixed version…” [Critical CODESYS Flaw Lets Hackers Take Over Industrial Controllers Without a Password](https://thehackernews.com/2026/12/critical-codesys-flaw-lets-hackers-take.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Linux kernel vulnerability bypasses firewall rules via IPv6 packets

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This long-standing vulnerability weakens vulnerability management assurance for network perimeter controls. The vulnerability and asset owner should identify affected Linux kernel versions in the environment, verify IPv6 firewall rule effectiveness, and prioritize patching for internet-exposed systems.

**Source evidence:** “A critical Linux kernel vulnerability dating back nearly 21 years could let remote attackers bypass firewall rules using specially crafted IPv6 packets…” [Critical 21-year-old Linux flaw lets hackers bypass firewall rules](https://www.bleepingcomputer.com/news/security/critical-21-year-old-linux-flaw-lets-hackers-bypass-firewall-rules/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

## Source Highlights

- [Critical vBulletin Flaw Gets Public Exploit for Unauthenticated Remote Code Execution](https://thehackernews.com/2026/12/critical-vbulletin-flaw-gets-public.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-56f63d45e10c)
- [Critical JetBrains TeamCity Flaw Lets Attackers Hijack Build Agents Without Authentication](https://thehackernews.com/2026/12/critical-jetbrains-teamcity-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-8c9e07c24d82)
- [Critical vBulletin flaw lets attackers run commands without logging in](https://www.bleepingcomputer.com/news/security/critical-vbulletin-flaw-lets-attackers-run-commands-without-logging-in/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-f991532b4282)
- [What We Missed: 1Password Breached Via GitHub Account](https://www.darkreading.com/cyberattacks-data-breaches/what-we-missed-1password-breached-via-github-account) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-440e28fa7693)
- [Critical 21-year-old Linux flaw lets hackers bypass firewall rules](https://www.bleepingcomputer.com/news/security/critical-21-year-old-linux-flaw-lets-hackers-bypass-firewall-rules/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-bf09383e586b)
- [Critical CODESYS Flaw Lets Hackers Take Over Industrial Controllers Without a Password](https://thehackernews.com/2026/12/critical-codesys-flaw-lets-hackers-take.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-5aaea9ffd022)
- [8 Malicious PyPI Packages Use Python Dependencies as Keys to Unlock Hidden Malware](https://thehackernews.com/2026/12/8-malicious-pypi-packages-use-python.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-1d02f67ec82d)
- [Fake MCP Servers on GitHub Target Claude and Cursor Users with Crypto-Stealing Malware](https://thehackernews.com/2026/12/fake-mcp-servers-on-github-target.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-1ebd568fd76e)
- [How Attackers Are Adapting ClickFix Into Longer Attack Chains](https://www.bleepingcomputer.com/news/security/how-attackers-are-adapting-clickfix-into-longer-attack-chains/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-456662bd5057)
- [Device-code phishing campaign plants rogue devices in 305 Entra tenants](https://www.bleepingcomputer.com/news/security/device-code-phishing-campaign-plants-rogue-devices-in-305-entra-tenants/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-967ac4629daa)
- [Lunex Stealer Targets European Hospitality Firms With Fake Google Translate Extension](https://thehackernews.com/2026/12/lunex-stealer-targets-european.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-9065187bebf1)
- [Zero-Click attacks in Microsoft 365 Copilot enabled data theft](https://www.bleepingcomputer.com/news/security/zero-click-attacks-in-microsoft-365-copilot-enabled-data-theft/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-03/#reporting-466a4248edb0)
