# GRC Intelligence Report - 2026-12-14
**Generated:** 2026-12-14T09:29:38.511050Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/98158a1d3a1bcf44bad69545244f73f98d96fecb/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-14](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of critical vulnerabilities in widely deployed platforms including Microsoft ASP.NET on .NET Framework, IIS, Vite build tool, and Mitel MiCollab demands immediate emergency response coordination. Microsoft confirms in-the-wild attacks against ASP.NET and IIS, while threat actors weaponize a Vite flaw to steal credentials from AI coding environments, and Mitel provides hardening scripts for actively exploited MiCollab flaws ahead of patches. These concurrent events require vulnerability and platform owners to verify emergency patching status, compensating mitigations, and pre-patch compromise assessments for internet-facing services. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/); [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html); [Mitel Issues Revised MiCollab Hardening Script for Actively Exploited Flaws Ahead of Patches](https://thehackernews.com/2026/12/mitel-issues-revised-micollab-hardening.html)

Underground marketplace claims of large-scale data exposures including Adobe support tickets, IHG employee directories, and Israeli defense data, alongside a China-nexus spear-phishing campaign delivering Sliver implants via flood-themed lures, indicate elevated credential theft and espionage risks. Data protection owners should assess potential third-party data compromise and verify supplier notification processes, while detection teams should enhance phishing simulation coverage and alert routing for socially engineered intrusion indicators. [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/); [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/); [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

Scope: 4 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ASP.NET on .NET Framework exposes organizations to active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of ASP.NET on .NET Framework undermines vulnerability management controls by confirming in-the-wild attacks before patch deployment. Vulnerability and asset owners should confirm whether deployed instances meet exposure conditions and verify emergency patching status with accountable owners.

**Source evidence:** “Microsoft is tracking active exploitation of CVE-2026-142748 &#40;ASP.NET on .NET Framework&#41; and CVE-2026-105519 &#40;IIS&#41;. Learn how the attacks work and how to patch, investigate, and detect them with Microsoft Defender.” [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft IIS flaws extend attack surface through multiple critical vulnerabilities

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Multiple critical vulnerabilities in Microsoft IIS expand the attack surface for internet-facing services and complicate remediation prioritization. Vulnerability and asset owners should identify affected IIS deployments and verify compensating controls with accountable owners.

**Source evidence:** “Analysis of Microsoft IIS flaws CVE-2026-142748 &#40;NemesIIS&#41;, CVE-2026-145705 &#40;IIS2Bleed&#41; and CVE-2026-105519. Read the analysis and patching guidance.” [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Vite enables credential theft through exploited improper escaping vulnerability

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Exploitation of a critical Vite vulnerability targeting AI coding tools demonstrates supply chain risk to development environments. Vulnerability and asset owners should confirm whether Vite is used in build pipelines and verify patch deployment with accountable owners.

**Source evidence:** “Threat actors are exploiting a recently patched security flaw impacting Vite to deliver a new implant designed to steal credentials and tokens associated with artificial intelligence &#40;AI&#41; coding tools like Anthropic Claude, OpenAI Codex, Google Antigravity, and Gemini CLI.” [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### MiCollab and MiVoice Business Solution Virtual Instance reduces exposure through updated hardening script

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Actively exploited flaws in MiCollab and MiVB SVI require immediate compensating controls while patches are developed. Vulnerability and platform owners should verify hardening script deployment and assess pre-patch compromise for internet-facing instances.

**Source evidence:** “Mitel has released an updated version of a hardening script to assist customers with reducing their exposure following the disclosure of security flaws in MiCollab and MiVoice Business Solution Virtual Instance &#40;MiVB SVI&#41; that it said are being actively exploited.” [Mitel Issues Revised MiCollab Hardening Script for Actively Exploited Flaws Ahead of Patches](https://thehackernews.com/2026/12/mitel-issues-revised-micollab-hardening.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

## Source Highlights

- [Critical ASP.NET and IIS vulnerabilities: Exploitation, mitigation, and Microsoft guidance](https://www.microsoft.com/en-us/security/blog/2026/12/11/critical-asp-net-iis-vulnerabilities-exploitation-mitigation-microsoft-defender-guidance/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-2db0cc67e949)
- [NemesIIS: Critical Unauthenticated Vulnerabilities in Microsoft IIS, ASP.NET Actively Exploited \(Updated Dec 12\)](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-2e140b33a217)
- [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-7bb9572f2d6a)
- [Microsoft releases emergency fix for Windows Bluetooth issues](https://www.bleepingcomputer.com/news/microsoft/microsoft-releases-emergency-fix-for-windows-bluetooth-issues/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-884bf4bb48cd)
- [Mitel Issues Revised MiCollab Hardening Script for Actively Exploited Flaws Ahead of Patches](https://thehackernews.com/2026/12/mitel-issues-revised-micollab-hardening.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-61c2d5348399)
- [Adobe, IHG, Israeli Air Defense, Vexy RaaS, Houston ISD, Taiwan SCADA, and Drone Spoofing Tool](https://socradar.io/blog/adobe-ihg-israeli-air-defense-vexy-raas/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-794c78a228c4)
- [Multiple Stages Phishing with Lure Stored in an HTML , \(Mon, Dec 14th\)](https://isc.sans.edu/diary/rss/33622) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-85142a94921e)
- [ISC Stormcast For Monday, December 14th, 2026 https://isc.sans.edu/podcastdetail/10216, \(Mon, Dec 14th\)](https://isc.sans.edu/diary/rss/33620) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-3f8f908243f5)
- [Cloudflare to stop its 1.1.1.1 DNS service in Belgium on January 2](https://www.bleepingcomputer.com/news/security/cloudflare-to-stop-its-1111-dns-service-in-belgium-on-january-2/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-e09c4e9a2870)
- [ArtexPot: Defensive Deception, \(Sun, Dec 13th\)](https://isc.sans.edu/diary/rss/33618) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-748a32a65f82)
- [China-Linked Hackers Use Nepal-Tibet Flood Lures in Sliver Phishing Campaign Targeting Over 200](https://thehackernews.com/2026/12/china-linked-hackers-use-nepal-tibet.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-69e168621df9)
- [EVE Online data breach exposes players' real-world identities](https://www.bleepingcomputer.com/news/security/eve-online-data-breach-exposes-players-real-world-identities/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-14/#reporting-5c6824066ad9)
