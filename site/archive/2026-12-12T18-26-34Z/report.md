# GRC Intelligence Report - 2026-12-12
**Generated:** 2026-12-12T18:26:34.492664Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/694d6f7a19802c09709daff4b35e8e2c5818754a/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-12](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of ASP.NET on .NET Framework and IIS, alongside confirmed FortiManager authentication bypass and PAN-OS flaws, coincides with CISA adding a Vite vulnerability to the KEV Catalog under Binding Operational Directive 26-04. This convergence demands emergency patching verification and pre-patch compromise checks for internet-facing web and management infrastructure. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog); [FortiManager CVE-2026-147577 and PAN-OS CVE-2026-0342 Under Attack](https://socradar.io/blog/fortimanager-cve-2026-147577-pan-os-cve-2026-0342-exploited/); [Global NemesIIS Pandemic Infects 532 Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-pandemic/)

The HashiCorp HCP Terraform service breach exposes infrastructure-as-code supply chain dependencies, while ARTEX AI framework automation accelerates post-exploitation credential harvesting on compromised ASP.NET servers. Owners should verify supplier breach notifications, assess infrastructure state exposure, and confirm secrets rotation and detection of automated enumeration. [HashiCorp Confirms HCP Terraform Breach Impacted Customers as Service Remains Offline](https://thehackernews.com/2026/12/hashicorp-confirms-hcp-terraform-breach.html); [NemesIIS Hackers Use ARTEX AI to Hunt for ASP.NET Keys That Could Preserve Post-Patch Access](https://thehackernews.com/2026/12/nemesiis-hackers-use-artex-ai-to-hunt.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ASP.NET on .NET Framework faces active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of internet-facing web frameworks weakens vulnerability management and monitoring controls. The accountable owner should confirm emergency patching status and pre-patch compromise checks for affected ASP.NET and IIS deployments.

**Source evidence:** “Microsoft is tracking active exploitation of CVE-2026-142748 &#40;ASP.NET on .NET Framework&#41; and CVE-2026-105519 &#40;IIS&#41;. Learn how the attacks work and how to patch, investigate, and detect them with Microsoft Defender. The post Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance appeared first on Microsoft Security Blog.” [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Binding Operational Directive 26-04 establishes vulnerability management requirements

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The directive mandates federal agencies to prioritize KEV remediation, changing vulnerability management accountability. Owners should confirm alignment with BOD 26-04 timelines and KEV tracking coverage for affected assets.

**Source evidence:** “CISA has added one new vulnerability to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-140097 Vite Improper Encoding or Escaping of Output Vulnerability This type of vulnerability is a frequent attack vector for malicious cyber actors and poses significant risks to the federal enterprise. Binding Operational Directive &#40;BOD&#41; 26-04: Prioritizing Security Updates Based on Risk establishes vulnerability management requirements for Federal Civilian Executive Branch &#40;FCEB&#41; agencies. BOD 26-04 reinforces the importance of the KEV Catalog and requires federal agencies to prioritize rapid remediation of high-risk vulnerabilities, specifically” [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### FortiManager suffers confirmed exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Vendor-confirmed exploitation of management plane authentication bypass exposes administrative control surfaces. Owners should verify emergency patching, IOC scanning, and credential rotation for affected FortiManager instances.

**Source evidence:** “Attackers are going after two flaws in Fortinet and Palo Alto Networks management and authentication layers: CVE-2026-147577 in FortiManager and CVE-2026-0342 in PAN-OS. Fortinet has confirmed exploitation of CVE-2026-147577, a critical authentication bypass that lets an unauthenticated attacker run code or commands, and has published indicators of compromise &#40;IOCs&#41; from the attacks. Palo Alto Networks…” [FortiManager CVE-2026-147577 and PAN-OS CVE-2026-0342 Under Attack](https://socradar.io/blog/fortimanager-cve-2026-147577-pan-os-cve-2026-0342-exploited/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Internet-facing IIS servers compromised in global campaign

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Large-scale compromise of internet-facing IIS servers demonstrates lateral movement risk to internal networks. Owners should confirm network segmentation monitoring and post-exploitation detection coverage for affected web servers.

**Source evidence:** “A second operator exploiting NemesIIS &#40;CVE-2026-142748&#41; has left its working files exposed, and they show a larger and deeper operation than the first one SOCRadar documented. From a server in Singapore, the operator planted in-memory loaders on 532 internet-facing IIS servers in 56 countries, then moved into the internal networks of 23 organizations and took…” [Global NemesIIS Pandemic Infects 532 Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-pandemic/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### HCP Terraform service suffers unauthorized access breach

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Compromise of hosted infrastructure-as-code platform threatens supply chain integrity and configuration control. Owners should verify supplier notification receipt, assess infrastructure state exposure, and review third-party risk assurance.

**Source evidence:** “A breach of HashiCorp's HCP Terraform service affected some customers, the IBM-owned company said yesterday. It called them a "small subset" and said it has told them directly. HCP Terraform is the company's hosted Terraform service. It has been offline since Wednesday, when the company reported unauthorized access to it. The incident page still listed a full outage today, with no date for…” [HashiCorp Confirms HCP Terraform Breach Impacted Customers as Service Remains Offline](https://thehackernews.com/2026/12/hashicorp-confirms-hcp-terraform-breach.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### ARTEX AI framework hunts credentials post-exploitation

**Review priority:** High · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** Automated post-exploitation credential harvesting accelerates lateral movement and persistence. Owners should confirm secrets rotation, machine key regeneration, and detection of automated enumeration activity on previously compromised hosts.

**Source evidence:** “Attackers using the ARTEX AI framework searched for machine keys, database credentials, and other secrets on servers they had broken into via the NemesIIS flaw in classic ASP.NET, Microsoft said on Friday. On one server, the first command came about a second after the server compiled the attackers' code, and the searching ran for the next 21 minutes. The company does not say whether any of the…” [NemesIIS Hackers Use ARTEX AI to Hunt for ASP.NET Keys That Could Preserve Post-Patch Access](https://thehackernews.com/2026/12/nemesiis-hackers-use-artex-ai-to-hunt.html)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

## Source Highlights

- [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-2db0cc67e949)
- [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 11\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-2e140b33a217)
- [The Best Gift You Can Give This Holiday Season: A Secure Network, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33604) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-31f4553f1469)
- [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-747319368ff0)
- [FortiManager CVE-2026-147577 and PAN-OS CVE-2026-0342 Under Attack](https://socradar.io/blog/fortimanager-cve-2026-147577-pan-os-cve-2026-0342-exploited/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-f5483d2441f5)
- [EVE Online data breach exposes players' real-world identities](https://www.bleepingcomputer.com/news/security/eve-online-data-breach-exposes-players-real-world-identities/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-5c6824066ad9)
- [Global NemesIIS Pandemic Infects 532 Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-pandemic/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-3161731cc3cb)
- [AI-powered cyberattacks can be disrupted by Tetris, Breakout](https://www.bleepingcomputer.com/news/security/ai-powered-cyberattacks-can-be-disrupted-by-tetris-breakout/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-ae974a2158d6)
- [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-15777dabaecf)
- [Ledger Urges Affected Users to Move Funds as Signing Flaw Risks Private Keys in 8 Crypto Apps](https://thehackernews.com/2026/12/ledger-urges-affected-users-to-move.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-33205b2c90cc)
- [HashiCorp Confirms HCP Terraform Breach Impacted Customers as Service Remains Offline](https://thehackernews.com/2026/12/hashicorp-confirms-hcp-terraform-breach.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-4e897eff3b0c)
- [NemesIIS Hackers Use ARTEX AI to Hunt for ASP.NET Keys That Could Preserve Post-Patch Access](https://thehackernews.com/2026/12/nemesiis-hackers-use-artex-ai-to-hunt.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-12/#reporting-483f937385b5)
