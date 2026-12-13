# GRC Intelligence Report - 2026-12-13
**Generated:** 2026-12-13T18:24:54.315749Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/43c6b4fc53f96b44f1c159fb53e6a3d9155ebdf1/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-13](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of critical Microsoft IIS and ASP.NET vulnerabilities is ongoing across multiple threat campaigns, with Microsoft, Unit 42, SOCRadar, and Huntress reporting in-the-wild attacks on internet-facing servers, while CISA has added a Vite vulnerability to its Known Exploited Vulnerabilities catalog triggering federal remediation requirements. This cluster weakens patching assurance for web infrastructure and demands emergency remediation verification. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/); [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/); [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet); [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog)

Additional developments include AI-powered reverse engineering targeting financial services mobile applications, a data breach at a gaming platform exposing player identities, AI-orchestrated intrusion activity demonstrating adaptive automation, and a China-nexus phishing campaign using disaster lures. These findings extend risk to mobile application supply chains, identity data protection, detection of automated threats, and social engineering resilience. [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ASP.NET on .NET Framework faces active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of internet-facing web frameworks weakens patching assurance and requires emergency remediation verification. The accountable owner should confirm emergency patch deployment and pre-patch compromise checks across affected servers.

**Source evidence:** “Microsoft is tracking active exploitation of CVE-2026-142748 &#40;ASP.NET on .NET Framework&#41; and CVE-2026-105519 &#40;IIS&#41;. Learn how the attacks work and how to patch, investigate, and detect them with Microsoft Defender. The post Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance appeared first on Microsoft Security Blog.” [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft IIS flaws require patching guidance

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Multiple critical unauthenticated vulnerabilities in IIS demand asset identification and remediation verification. The accountable owner should identify affected IIS instances and confirm patching or compensating controls.

**Source evidence:** “Analysis of Microsoft IIS flaws CVE-2026-142748 &#40;NemesIIS&#41;, CVE-2026-145705 &#40;IIS2Bleed&#41; and CVE-2026-105519. Read the analysis and patching guidance. The post NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited &#40;Updated Dec 12&#41; appeared first on Unit 42.” [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Internet-facing IIS servers compromised in global campaign

**Review priority:** High · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** Large-scale compromise of internet-facing IIS servers indicates detection gaps and lateral movement risk. The accountable owner should review monitoring coverage for in-memory loader activity and internal network traversal.

**Source evidence:** “A second operator exploiting NemesIIS &#40;CVE-2026-142748&#41; has left its working files exposed, and they show a larger and deeper operation than the first one SOCRadar documented. From a server in Singapore, the operator planted in-memory loaders on 532 internet-facing IIS servers in 56 countries, then moved into the internal networks of 23 organizations and took…” [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

### IIS servers targeted by NemesIIS exploitation

**Review priority:** High · Incident response · Owner: Incident response lead

**Why it matters:** Observed exploitation of IIS servers requires containment readiness and hunting capability. The accountable owner should review incident response procedures for web server compromise and confirm hunting coverage.

**Source evidence:** “Huntress is seeing exploitation of NemesIIS &#40;CVE-2026-142748&#41; on IIS servers. Here is what we observed, how to hunt for it, and what to patch.” [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### Vite Improper Encoding or Escaping of Output Vulnerability added to KEV catalog

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** KEV catalog inclusion signals active exploitation risk for federal systems and triggers BOD 26-04 remediation requirements. The accountable owner should confirm federal asset exposure and prioritize rapid remediation.

**Source evidence:** “CISA has added one new vulnerability to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-140097 Vite Improper Encoding or Escaping of Output Vulnerability This type of vulnerability is a frequent attack vector for malicious cyber actors and poses significant risks to the federal enterprise. Binding Operational Directive &#40;BOD&#41; 26-04: Prioritizing Security Updates Based on Risk establishes vulnerability management requirements for Federal Civilian Executive Branch &#40;FCEB&#41; agencies. BOD 26-04 reinforces the importance of the KEV Catalog and requires federal agencies to prioritize rapid remediation of high-risk vulnerabilities, specifically” [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Financial services applications targeted by AI-powered reverse engineering

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** AI-enabled reverse engineering of deployed mobile apps increases supply chain risk to financial services. The accountable owner should review supplier assurance for mobile application protections and runtime security.

**Source evidence:** “AI is helping cybercriminals reverse-engineer mobile apps at scale to uncover credentials, API endpoints, and opportunities for fraud. Digital.ai examines the growing threat to financial services applications and why security protections must extend beyond development and into deployed apps…” [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-2db0cc67e949)
- [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-2e140b33a217)
- [The Best Gift You Can Give This Holiday Season: A Secure Network, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33604) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-31f4553f1469)
- [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-747319368ff0)
- [Cloudflare to stop its 1.1.1.1 DNS service in Belgium on January 2](https://www.bleepingcomputer.com/news/security/cloudflare-to-stop-its-1111-dns-service-in-belgium-on-january-2/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-e09c4e9a2870)
- [ArtexPot: Defensive Deception, \(Sun, Dec 13th\)](https://isc.sans.edu/diary/rss/33618) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-748a32a65f82)
- [China-Linked Hackers Use Nepal-Tibet Flood Lures in Sliver Phishing Campaign Targeting Over 200](https://thehackernews.com/2026/12/china-linked-hackers-use-nepal-tibet.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-69e168621df9)
- [EVE Online data breach exposes players' real-world identities](https://www.bleepingcomputer.com/news/security/eve-online-data-breach-exposes-players-real-world-identities/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-5c6824066ad9)
- [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-363bc954fdaf)
- [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-43711e9b8a94)
- [AI-powered cyberattacks can be disrupted by Tetris, Breakout](https://www.bleepingcomputer.com/news/security/ai-powered-cyberattacks-can-be-disrupted-by-tetris-breakout/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-ae974a2158d6)
- [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-15777dabaecf)
