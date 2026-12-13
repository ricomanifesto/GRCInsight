# GRC Intelligence Report - 2026-12-13
**Generated:** 2026-12-13T00:40:58.915410Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/01dfeec8ba7a8f21aab35fdd7d835460e02dc559/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-13](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Multiple critical vulnerabilities in Microsoft IIS, ASP.NET, FortiManager, and Vite are under active exploitation with CISA KEV listing and global campaigns hitting hundreds of servers across dozens of countries, demanding immediate active exploitation response across internet-facing and management infrastructure. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/); [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog); [FortiManager CVE-2026-147577 and PAN-OS CVE-2026-0342 Under Attack](https://socradar.io/blog/fortimanager-cve-2026-147577-pan-os-cve-2026-0342-exploited/); [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/)

A third-party breach of HashiCorp HCP Terraform and AI-driven post-exploitation credential hunting by NemesIIS operators extend risk to supply chain integrity and identity exposure, requiring supplier assurance verification and enhanced monitoring for credential misuse. [HashiCorp Confirms HCP Terraform Breach Impacted Customers as Service Remains Offline](https://thehackernews.com/2026/12/hashicorp-confirms-hcp-terraform-breach.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ASP.NET on .NET Framework exploits actively tracked by Microsoft

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of ASP.NET on .NET Framework requires emergency remediation and verification of pre-patch compromise. The accountable owner should confirm emergency patching status and credential rotation for affected internet-facing services.

**Source evidence:** “Microsoft is tracking active exploitation of CVE-2026-142748 &#40;ASP.NET on .NET Framework&#41; and CVE-2026-105519 &#40;IIS&#41;. Learn how the attacks work and how to patch, investigate, and detect them with Microsoft Defender. The post Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance appeared first on Microsoft Security Blog.” [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft IIS flaws actively exploited per Unit 42 analysis

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of Microsoft IIS flaws demands immediate patching and compromise assessment. The accountable owner should verify emergency patch deployment and check for post-exploitation activity on affected servers.

**Source evidence:** “Analysis of Microsoft IIS flaws CVE-2026-142748 &#40;NemesIIS&#41;, CVE-2026-145705 &#40;IIS2Bleed&#41; and CVE-2026-105519. Read the analysis and patching guidance. The post NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited &#40;Updated Dec 12&#41; appeared first on Unit 42.” [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Vite Improper Encoding or Escaping of Output Vulnerability added to CISA KEV Catalog

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** CISA KEV listing mandates prioritized remediation for federal agencies and signals active exploitation risk. The accountable owner should confirm asset exposure to Vite and apply emergency patches per BOD 26-04 timelines.

**Source evidence:** “CISA has added one new vulnerability to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-140097 Vite Improper Encoding or Escaping of Output Vulnerability This type of vulnerability is a frequent attack vector for malicious cyber actors and poses significant risks to the federal enterprise. Binding Operational Directive &#40;BOD&#41; 26-04: Prioritizing Security Updates Based on Risk establishes vulnerability management requirements for Federal Civilian Executive Branch &#40;FCEB&#41; agencies. BOD 26-04 reinforces the importance of the KEV Catalog and requires federal agencies to prioritize rapid remediation of high-risk vulnerabilities, specifically” [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### FortiManager authentication bypass confirmed exploited by Fortinet

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Confirmed exploitation of FortiManager authentication bypass requires immediate isolation or patching of management interfaces. The accountable owner should verify FortiManager patch status and review published IOCs for signs of compromise.

**Source evidence:** “Attackers are going after two flaws in Fortinet and Palo Alto Networks management and authentication layers: CVE-2026-147577 in FortiManager and CVE-2026-0342 in PAN-OS. Fortinet has confirmed exploitation of CVE-2026-147577, a critical authentication bypass that lets an unauthenticated attacker run code or commands, and has published indicators of compromise &#40;IOCs&#41; from the attacks. Palo Alto Networks…” [FortiManager CVE-2026-147577 and PAN-OS CVE-2026-0342 Under Attack](https://socradar.io/blog/fortimanager-cve-2026-147577-pan-os-cve-2026-0342-exploited/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Global NemesIIS &#40;CVE-2026-142748&#41; Campaign hits 532 IIS servers across 56 countries

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Global scale of NemesIIS campaign indicates widespread post-exploitation access to internal networks. The accountable owner should scan for in-memory loaders on internet-facing IIS servers and verify lateral movement detection coverage.

**Source evidence:** “A second operator exploiting NemesIIS &#40;CVE-2026-142748&#41; has left its working files exposed, and they show a larger and deeper operation than the first one SOCRadar documented. From a server in Singapore, the operator planted in-memory loaders on 532 internet-facing IIS servers in 56 countries, then moved into the internal networks of 23 organizations and took…” [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### HCP Terraform breach impacts customers per HashiCorp

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Third-party breach of infrastructure-as-code platform risks supply chain integrity and service availability. The accountable owner should confirm HashiCorp communication receipt and assess impact on automated deployment pipelines.

**Source evidence:** “A breach of HashiCorp's HCP Terraform service affected some customers, the IBM-owned company said yesterday. It called them a "small subset" and said it has told them directly. HCP Terraform is the company's hosted Terraform service. It has been offline since Wednesday, when the company reported unauthorized access to it. The incident page still listed a full outage today, with no date for…” [HashiCorp Confirms HCP Terraform Breach Impacted Customers as Service Remains Offline](https://thehackernews.com/2026/12/hashicorp-confirms-hcp-terraform-breach.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-2db0cc67e949)
- [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-2e140b33a217)
- [The Best Gift You Can Give This Holiday Season: A Secure Network, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33604) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-31f4553f1469)
- [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-747319368ff0)
- [FortiManager CVE-2026-147577 and PAN-OS CVE-2026-0342 Under Attack](https://socradar.io/blog/fortimanager-cve-2026-147577-pan-os-cve-2026-0342-exploited/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-f5483d2441f5)
- [EVE Online data breach exposes players' real-world identities](https://www.bleepingcomputer.com/news/security/eve-online-data-breach-exposes-players-real-world-identities/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-5c6824066ad9)
- [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-363bc954fdaf)
- [AI-powered cyberattacks can be disrupted by Tetris, Breakout](https://www.bleepingcomputer.com/news/security/ai-powered-cyberattacks-can-be-disrupted-by-tetris-breakout/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-ae974a2158d6)
- [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-15777dabaecf)
- [Ledger Urges Affected Users to Move Funds as Signing Flaw Risks Private Keys in 8 Crypto Apps](https://thehackernews.com/2026/12/ledger-urges-affected-users-to-move.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-33205b2c90cc)
- [HashiCorp Confirms HCP Terraform Breach Impacted Customers as Service Remains Offline](https://thehackernews.com/2026/12/hashicorp-confirms-hcp-terraform-breach.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-4e897eff3b0c)
- [NemesIIS Hackers Use ARTEX AI to Hunt for ASP.NET Keys That Could Preserve Post-Patch Access](https://thehackernews.com/2026/12/nemesiis-hackers-use-artex-ai-to-hunt.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-483f937385b5)
