# GRC Intelligence Report - 2026-12-10
**Generated:** 2026-12-10T09:24:47.179822Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/18b5575b69929db6eb4fb9a88ea9005f986f2be0/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-10](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 44
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added six vulnerabilities to its Known Exploited Vulnerabilities Catalog based on evidence of active exploitation, including flaws in F5 BIG-IP APM, Cisco Secure Email Gateway, Microsoft IIS, and Linux kernel components. This catalog update signals emergency remediation priority for control owners across multiple vendor ecosystems. Control owners should verify affected asset inventories and emergency patching status for each listed vulnerability. [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog); [F5 Warns of Two Actively Exploited Flaws, Including Critical BIG-IP RCE Vulnerability](https://thehackernews.com/2026/12/f5-warns-of-two-actively-exploited.html); [Hackers Exploit Cisco Secure Email Gateway Flaw That Can Grant Full Root Access](https://thehackernews.com/2026/12/hackers-exploit-cisco-secure-email.html); [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation)

Separately, a critical zero-click RCE chain in TeamViewer clients and immediate post-patch exploitation attempts against Ivanti IT Service Management demand urgent upgrade verification and pre-patch compromise assessment. Both vulnerabilities allow unauthenticated remote code execution with significant reachability. Control owners should confirm TeamViewer client version compliance and investigate Ivanti ITSM instances for signs of successful exploitation. [TeamViewer patches critical remote code execution vulnerability chain](https://fieldeffect.com/blog/teamviewer-critical-rce-vulnerability-chain); [Attackers Target Ivanti ITSM Just One Day After Patch Released for CVSS 10.0 RCE Flaw](https://thehackernews.com/2026/12/attackers-target-ivanti-itsm-just-one.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### CISA Known Exploited Vulnerabilities Catalog adds six actively exploited flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The catalog update confirms active exploitation across multiple vendor products, requiring emergency remediation verification. Control owners should confirm affected asset inventory and emergency patching status for each listed vulnerability.

**Source evidence:** “CISA has added six new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-23871 Meta Platforms WhatsApp Improper Input Validation Vulnerability CVE-2026-52910 Linux Kernel BPF Reuseport Race Condition Vulnerability CVE-2026-131530 Cisco Secure Email Gateway Improper Neutralization of Directives in Dynamically Evaluated Code Vulnerability CVE-2026-142748 Microsoft .NET Framework Code Injection Vulnerability CVE-2026-144435 F5 AI Guardrails and Red Team Server-Side Request Forgery Vulnerability CVE-2026-145717 F5 BIG-IP APM Improper Neutralization of Directives in Dynamically Evaluated Code &#40;'Eval Injection'&#41; Vulnerability” [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### F5 BIG-IP Access Policy Manager &#40;APM&#41;, AI Guardrails, and AI Red Team faces active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of F5 access policy and AI management components demands immediate exposure assessment. Control owners should verify emergency mitigations and check for pre-patch compromise on internet-facing instances.

**Source evidence:** “Two security vulnerabilities impacting F5 BIG-IP Access Policy Manager &#40;APM&#41;, AI Guardrails, and AI Red Team have come under active exploitation, F5 said Wednesday. The first of the two flaws is CVE-2026-144435 &#40;CVSS v3 score: 6.5/CVSS v4 score: 8.5&#41;, which affects the Web Interface of F5 AI Guardrails and F5 AI Red Team. "When the CAI&#95;MODERATOR&#95;ALLOW&#95;WORKFLOW&#95;PRIVATE&#95;URL configuration is set…” [F5 Warns of Two Actively Exploited Flaws, Including Critical BIG-IP RCE Vulnerability](https://thehackernews.com/2026/12/f5-warns-of-two-actively-exploited.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Cisco Secure Email Gateway flaw grants full root access under active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of a critical email gateway flaw allows unauthenticated root access. Control owners should confirm emergency patch deployment and validate email gateway integrity for signs of compromise.

**Source evidence:** “Cisco has released security updates for a Critical-severity security flaw impacting Secure Email Gateway that has come under active exploitation in the wild. The vulnerability, tracked as CVE-2026-131530 &#40;CVSS score: 6.5&#41;, is a case of code injection impacting the Anti-Spam engine of Cisco AsyncOS Software for Cisco Secure Email Gateway that could allow an unauthenticated, remote attacker to…” [Hackers Exploit Cisco Secure Email Gateway Flaw That Can Grant Full Root Access](https://thehackernews.com/2026/12/hackers-exploit-cisco-secure-email.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft Internet Information Services &#40;IIS&#41; NemesIIS flaw under active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** A remote code execution flaw in widely deployed IIS web servers is actively exploited. Control owners should prioritize patch verification and assess pre-patch exposure for internet-facing IIS instances.

**Source evidence:** “CVE-2026-142748, a remote code execution flaw affecting Microsoft's Internet Information Services &#40;IIS&#41;, could have a broad reach across the tech ecosystem.” [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### TeamViewer Remote, Tensor, or ONE clients receive critical RCE vulnerability chain patch

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** A critical zero-click RCE chain in TeamViewer clients requires immediate upgrade across all endpoints. Control owners should verify client version compliance and assess exposure given cloud-based reachability bypassing perimeter controls.

**Source evidence:** “TeamViewer disclosed and patched CVE-2026-125690 on December 7, 2026, a critical vulnerability chain that lets an unauthenticated threat actor execute code on devices running vulnerable TeamViewer Remote, Tensor, or ONE clients, with no user interaction. Successful exploitation can allow unauthenticated remote code execution over a network without user interaction. TeamViewer devices are reached through TeamViewer's cloud by ID, not through an inbound firewall port, so blocking inbound traffic does not reduce exposure. Upgrading the client removes the vulnerability. Removing the client, stopping its service, or blocking its outbound connections to TeamViewer's servers removes” [TeamViewer patches critical remote code execution vulnerability chain](https://fieldeffect.com/blog/teamviewer-critical-rce-vulnerability-chain)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Ivanti IT Service Management &#40;ITSM&#41; targeted one day after CVSS 10.0 RCE patch release

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Rapid exploitation attempts against Ivanti ITSM immediately following a maximum-severity patch indicate high attacker interest. Control owners should confirm patch deployment completeness and investigate for successful pre-patch compromise.

**Source evidence:** “Threat actors have been observed attempting to break into Ivanti IT Service Management &#40;ITSM&#41; and execute arbitrary code, according to telemetry data from Previdian. The threat intelligence firm said it observed an exploitation attempt targeting Ivanti ITSM through its global honeypot network. The activity took the form of a crafted HTTP POST request containing a JSON-based .NET…” [Attackers Target Ivanti ITSM Just One Day After Patch Released for CVSS 10.0 RCE Flaw](https://thehackernews.com/2026/12/attackers-target-ivanti-itsm-just-one.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

## Source Highlights

- [F5 Warns of Two Actively Exploited Flaws, Including Critical BIG-IP RCE Vulnerability](https://thehackernews.com/2026/12/f5-warns-of-two-actively-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-dfc768aefd1c)
- [Hackers Exploit Cisco Secure Email Gateway Flaw That Can Grant Full Root Access](https://thehackernews.com/2026/12/hackers-exploit-cisco-secure-email.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-35c3cef3576b)
- [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-a7de4049d7db)
- [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-c7da010ead1f)
- [TeamViewer patches critical remote code execution vulnerability chain](https://fieldeffect.com/blog/teamviewer-critical-rce-vulnerability-chain) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-2b84208d23f5)
- [Windows IIS2Bleed flaw lets hackers steal ASP.NET keys, gain RCE](https://www.bleepingcomputer.com/news/security/windows-iis2bleed-flaw-lets-hackers-steal-aspnet-keys-gain-rce/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-c9e11de9164c)
- [26-Year-Old glibc Flaw Could Let Local Attackers Escalate Privileges on Ubuntu and Debian](https://thehackernews.com/2026/12/26-year-old-glibc-flaw-could-let-local.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-180c455b0154)
- [Microsoft confirms Bluetooth issues after December Windows updates](https://www.bleepingcomputer.com/news/microsoft/microsoft-confirms-bluetooth-calling-issues-after-december-updates/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-60e890dcc80c)
- [Texas, Maryland confirm cyber incidents as unemployment sites go dark](https://www.bleepingcomputer.com/news/security/texas-maryland-confirm-cyber-incidents-as-unemployment-sites-go-dark/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-f956fb7669a3)
- [Critical NemesIIS Microsoft flaw now widely exploited in attacks](https://www.bleepingcomputer.com/news/security/critical-nemesiis-microsoft-flaw-now-widely-exploited-in-attacks/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-8e409a758871)
- [Apache Patches Critical HTTP/2 Flaw That Could Allow RCE on Servers Using Reverse DNS Lookups](https://thehackernews.com/2026/12/apache-patches-critical-http2-flaw-that.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-162952dfcef9)
- [Attackers Target Ivanti ITSM Just One Day After Patch Released for CVSS 10.0 RCE Flaw](https://thehackernews.com/2026/12/attackers-target-ivanti-itsm-just-one.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-37d2927d0d82)
