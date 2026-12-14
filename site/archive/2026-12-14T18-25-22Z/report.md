# GRC Intelligence Report - 2026-12-14
**Generated:** 2026-12-14T18:25:22.389797Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/0ccfcd6c0631ba7e2c2f93eb5db2fb418031b3e1/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-14](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 44
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of Microsoft ASP.NET and IIS vulnerabilities, with confirmed compromise of Etherscan servers and supply chain targeting of the Vite build tool, indicates elevated risk to internet-facing web applications and development pipelines. Control owners should prioritize emergency patching, pre-patch compromise verification, and supplier assurance for affected components. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html); [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

Concurrent campaigns include Microsoft 365 email authentication bypass enabling brand impersonation, Akira ransomware infrastructure disruption by law enforcement, and ShadowWraith .NET backdoor attributed to a Russian state actor. These events reinforce the need for robust identity monitoring, incident response readiness, and detection coverage for advanced threats. [Microsoft 365 Flaw Let Attackers Spoof Over 100 Brands and Bypass Email Authentication](https://thehackernews.com/2026/12/microsoft-365-flaw-let-attackers-spoof.html); [Police Seize Over 300 Servers and Domains, €3 Million in Akira Ransomware Takedown](https://thehackernews.com/2026/12/police-seize-over-300-servers-and.html); [ShadowWraith: Microsoft Unpacks Secret Blizzard’s .NET Backdoor](https://socradar.io/blog/shadowwraith-secret-blizzard-net-backdoor/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ASP.NET on .NET Framework exposes active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of internet-facing web servers requires emergency patching and pre-patch compromise checks. Vulnerability and platform owners should confirm exposed asset scope and emergency mitigation status.

**Source evidence:** “Microsoft is tracking active exploitation of CVE-2026-142748 &#40;ASP.NET on .NET Framework&#41; and CVE-2026-105519 &#40;IIS&#41;. Learn how the attacks work and how to patch, investigate, and detect them with Microsoft Defender. The post Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance appeared first on Microsoft Security Blog.” [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Ethereum blockchain explorer and search engine Etherscan discloses server compromise

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Supplier compromise of a blockchain service demonstrates third-party risk. Supplier risk owners should review supplier dependencies and assurance evidence for affected services.

**Source evidence:** “Ethereum blockchain explorer and search engine Etherscan disclosed on Monday that some of its servers were compromised by exploiting two recently disclosed security flaws in Microsoft ASP.NET and Internet Information Services &#40;IIS&#41;, known as NemesIIS and IIS2Bleed, respectively. "In light of the recently disclosed NemesIIS vulnerability &#40;CVE-2026-142748&#41; and IIS2Bleed &#40;CVE-2026-145705&#41;…” [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Security flaw impacting Vite enables credential theft

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Supply chain compromise of a build tool threatens development pipelines. Vulnerability and asset owners should verify asset inventory and remediation status for Vite deployments.

**Source evidence:** “Threat actors are exploiting a recently patched security flaw impacting Vite to deliver a new implant designed to steal credentials and tokens associated with artificial intelligence &#40;AI&#41; coding tools like Anthropic Claude Code, OpenAI Codex, Google Antigravity, and Gemini CLI. The activity has been found to weaponize CVE-2026-140097 &#40;CVSS score: 9.1&#41;, a critical improper escaping vulnerability…” [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Microsoft 365 bypasses email authentication checks

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** Email authentication bypass undermines identity assurance. Identity and access owners should review authentication coverage and monitoring for brand impersonation campaigns.

**Source evidence:** “Attackers impersonated over 100 trusted brands, including GitHub, Cisco, Accenture, Hilton, American Airlines, and UBS, in an active malicious campaign that abused Microsoft 365 to bypass email authentication checks and land on users' inboxes. The campaign, which started in October 2026, has been codenamed SoftSeal by Guardio. The activity is estimated to have sent tens of millions of fully…” [Microsoft 365 Flaw Let Attackers Spoof Over 100 Brands and Bypass Email Authentication](https://thehackernews.com/2026/12/microsoft-365-flaw-let-attackers-spoof.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Infrastructure operated by Akira disrupted by law enforcement

**Review priority:** Medium · Incident response · Owner: Incident response lead

**Why it matters:** Ransomware infrastructure takedown confirms persistent threat. Incident response leads should validate response readiness and backup recovery controls.

**Source evidence:** “An international law enforcement operation has announced the takedown of infrastructure operated by Akira, a notorious ransomware group responsible for hundreds of victims globally and hundreds of millions of dollars in extorted funds. The effort, carried out on December 9, 2026, also led to the arrest of an individual in Romania in connection with operating a bulletproof hosting provider for…” [Police Seize Over 300 Servers and Domains, €3 Million in Akira Ransomware Takedown](https://thehackernews.com/2026/12/police-seize-over-300-servers-and.html)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### ShadowWraith backdoor attributed to Russian state actor

**Review priority:** Medium · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** State-sponsored backdoor targeting .NET environments requires enhanced monitoring. Detection and monitoring owners should confirm detection coverage for ShadowWraith indicators.

**Source evidence:** “Microsoft has published a reverse-engineering breakdown of the ShadowWraith backdoor and two companion tools used by Secret Blizzard, a Russian state actor whose activity overlaps with the group widely known as Turla. The December 11, 2026 analysis covers ShadowWraith, a three-process framework called FrostyStash, and a shared obfuscation library named FrostyMorph. The common thread is…” [ShadowWraith: Microsoft Unpacks Secret Blizzard’s .NET Backdoor](https://socradar.io/blog/shadowwraith-secret-blizzard-net-backdoor/)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

## Source Highlights

- [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-2db0cc67e949)
- [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-891a414a1001)
- [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-7bb9572f2d6a)
- [Building for the next era: Updates to Cloudflare’s Privacy Policy and Subscription Agreements](https://blog.cloudflare.com/terms-and-privacy-policy-update/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-44f76aa0187c)
- [Microsoft 365 Flaw Let Attackers Spoof Over 100 Brands and Bypass Email Authentication](https://thehackernews.com/2026/12/microsoft-365-flaw-let-attackers-spoof.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-89f4fff0c56d)
- [NIC Inventory Model: Vulnerability Data that Keeps Pace with Changing Networks](https://www.rapid7.com/blog/post/pt-nic-inventory-model-vulnerability-data-keeps-pace-with-changing-networks) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-aff40d44b7df)
- [Police Seize Over 300 Servers and Domains, €3 Million in Akira Ransomware Takedown](https://thehackernews.com/2026/12/police-seize-over-300-servers-and.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-8c8f2f3fb2bf)
- [Akira ransomware disrupted in global takedown of 300 servers, domains](https://www.bleepingcomputer.com/news/security/akira-ransomware-disrupted-in-global-takedown-of-300-servers-domains/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-f78f25fc8e8c)
- [⚡ Recap: Microsoft IIS 0-Day, iPhone Spyware, Crypto Wallet Implants, Fake AI Tools and More](https://thehackernews.com/2026/12/recap-microsoft-iis-0-day-iphone.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-23ee196d7203)
- [Shai-Hulud Returns, This Time Targeting AI Agents](https://www.darkreading.com/cyberattacks-data-breaches/shai-hulud-returns-targeting-ai-agents) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-793f71b53c72)
- [Backup is now a security control: Building the 2027 MSP stack](https://www.bleepingcomputer.com/news/security/backup-is-now-a-security-control-building-the-2027-msp-stack/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-391332787282)
- [ShadowWraith: Microsoft Unpacks Secret Blizzard’s .NET Backdoor](https://socradar.io/blog/shadowwraith-secret-blizzard-net-backdoor/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-986f892c4f6b)
