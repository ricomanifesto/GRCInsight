# GRC Intelligence Report - 2026-12-13
**Generated:** 2026-12-13T15:27:12.572603Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/67d1e2f56e02dda83eebc1a829e20852e954ae9d/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-13](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of Microsoft IIS and ASP.NET vulnerabilities, including the NemesIIS campaign compromising over 500 internet-facing servers across 56 countries, coincides with CISA adding a new vulnerability to its Known Exploited Vulnerabilities Catalog. These developments elevate the urgency for vulnerability management and active exploitation response controls across internet-facing assets. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog); [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/)

AI-driven reverse engineering of financial services mobile applications, a cryptographic signing flaw in Ledger hardware wallets, and flood-themed spear-phishing campaigns delivering the Sliver implant demonstrate expanding threats to identity, data protection, and third-party risk controls. Owners should verify runtime application protections, firmware update compliance, and phishing detection efficacy. [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/); [Ledger Urges Affected Users to Move Funds as Signing Flaw Risks Private Keys in 8 Crypto Apps](https://thehackernews.com/2026/12/ledger-urges-affected-users-to-move.html); [China-Linked Hackers Use Nepal-Tibet Flood Lures in Sliver Phishing Campaign Targeting Over 200](https://thehackernews.com/2026/12/china-linked-hackers-use-nepal-tibet.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ASP.NET on .NET Framework exploited actively

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of internet-facing ASP.NET and IIS servers weakens vulnerability management assurance. The accountable owner should confirm emergency patching status and pre-patch compromise checks.

**Source evidence:** “Microsoft is tracking active exploitation of CVE-2026-142748 &#40;ASP.NET on .NET Framework&#41; and CVE-2026-105519 &#40;IIS&#41;. Learn how the attacks work and how to patch, investigate, and detect them with Microsoft Defender.” [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Known Exploited Vulnerabilities Catalog expands

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** The KEV Catalog addition signals active exploitation requiring prioritized remediation under BOD 26-04. The accountable owner should confirm affected asset inventory and remediation timeline.

**Source evidence:** “CISA has added one new vulnerability to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-140097 Vite Improper Encoding or Escaping of Output Vulnerability This type of vulnerability is a frequent attack vector for malicious cyber actors and poses significant risks to the federal enterprise.” [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Internet-facing IIS servers compromised globally

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Large-scale compromise of internet-facing IIS servers indicates monitoring gaps for in-memory loaders and lateral movement. The accountable owner should confirm detection coverage for such activity.

**Source evidence:** “A second operator exploiting NemesIIS &#40;CVE-2026-142748&#41; has left its working files exposed, and they show a larger and deeper operation than the first one SOCRadar documented. From a server in Singapore, the operator planted in-memory loaders on 532 internet-facing IIS servers in 56 countries, then moved into the internal networks of 23 organizations and took…” [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Financial services applications targeted by AI reverse-engineering

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** AI-driven reverse engineering of deployed mobile apps weakens application security assurance for financial services. The accountable owner should confirm runtime protection controls and credential exposure assessments.

**Source evidence:** “AI is helping cybercriminals reverse-engineer mobile apps at scale to uncover credentials, API endpoints, and opportunities for fraud. Digital.ai examines the growing threat to financial services applications and why security protections must extend beyond development and into deployed apps…” [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Ledger devices expose private keys

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Cryptographic signing flaw in hardware wallets undermines key management assurance for cryptocurrency assets. The accountable owner should confirm firmware update status and key rotation procedures.

**Source evidence:** “A flaw in Ledger devices can allow an attacker to derive a private key once that key has signed enough transactions, the hardware wallet maker said yesterday. It affects Taproot accounts that sent bitcoin using a Ledger Bitcoin app older than version 2.6.0, as well as 7 other apps that run on the devices.” [Ledger Urges Affected Users to Move Funds as Signing Flaw Risks Private Keys in 8 Crypto Apps](https://thehackernews.com/2026/12/ledger-urges-affected-users-to-move.html)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Targeted spear-phishing campaigns deliver Sliver implant

**Review priority:** Medium · Incident response · Owner: Incident response lead

**Why it matters:** Credential harvesting via flood-themed phishing indicates social engineering resilience gaps for targeted organizations. The accountable owner should confirm phishing detection rates and credential revocation procedures.

**Source evidence:** “A China-nexus threat actor has been observed leveraging lures related to the August 2026 Nepal-Tibet floods to target Tibetan organizations with an aim to deliver the Sliver implant. The targeted spear-phishing campaigns have been attributed to a cyber espionage group that Volexity tracks as StormBamboo &#40;formerly StormCloud&#41;, which overlaps with clusters known as Bronze Highland…” [China-Linked Hackers Use Nepal-Tibet Flood Lures in Sliver Phishing Campaign Targeting Over 200](https://thehackernews.com/2026/12/china-linked-hackers-use-nepal-tibet.html)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

## Source Highlights

- [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-2db0cc67e949)
- [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-2e140b33a217)
- [The Best Gift You Can Give This Holiday Season: A Secure Network, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33604) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-31f4553f1469)
- [CISA Adds One Known Exploited Vulnerability to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/11/cisa-adds-one-known-exploited-vulnerability-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-747319368ff0)
- [ArtexPot: Defensive Deception, \(Sun, Dec 13th\)](https://isc.sans.edu/diary/rss/33618) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-748a32a65f82)
- [China-Linked Hackers Use Nepal-Tibet Flood Lures in Sliver Phishing Campaign Targeting Over 200](https://thehackernews.com/2026/12/china-linked-hackers-use-nepal-tibet.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-69e168621df9)
- [EVE Online data breach exposes players' real-world identities](https://www.bleepingcomputer.com/news/security/eve-online-data-breach-exposes-players-real-world-identities/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-5c6824066ad9)
- [Global NemesIIS \(CVE-2026-142748\) Campaign: AI-Aided Operator Hits 532 IIS Servers in 56 Countries](https://socradar.io/blog/global-nemesiis-campaign-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-363bc954fdaf)
- [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-43711e9b8a94)
- [AI-powered cyberattacks can be disrupted by Tetris, Breakout](https://www.bleepingcomputer.com/news/security/ai-powered-cyberattacks-can-be-disrupted-by-tetris-breakout/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-ae974a2158d6)
- [Mobile Apps Are on the Front Line of Financial Cybercrime](https://www.bleepingcomputer.com/news/security/mobile-apps-are-on-the-front-line-of-financial-cybercrime/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-15777dabaecf)
- [Ledger Urges Affected Users to Move Funds as Signing Flaw Risks Private Keys in 8 Crypto Apps](https://thehackernews.com/2026/12/ledger-urges-affected-users-to-move.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-13/#reporting-33205b2c90cc)
