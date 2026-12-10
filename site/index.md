# GRC Intelligence Report - 2026-12-10
**Generated:** 2026-12-10T12:29:58.455822Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/2109aa33c992c2ad1919ccaff0f8426c7bbc24c2/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-10](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 44
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added six actively exploited vulnerabilities to its Known Exploited Vulnerabilities Catalog, including flaws in Cisco Secure Email Gateway, F5 BIG-IP APM and AI Guardrails, and Microsoft IIS, signaling immediate remediation pressure for control owners. Cisco disclosed active root exploitation via a crafted email, while F5 confirmed exploitation of both APM RCE and AI Guardrails SSRF flaws. Microsoft IIS faces a critical remote code execution flaw under active exploitation. Control owners should verify emergency patching status and pre-patch compromise checks for internet-facing instances. [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog); [Cisco Secure Email Gateway CVE-2026-131530 Exploited for Root](https://socradar.io/blog/cisco-secure-email-gateway-cve-2026-131530-exploited/); [F5 Warns of Two Actively Exploited Flaws, Including Critical BIG-IP RCE Vulnerability](https://thehackernews.com/2026/12/f5-warns-of-two-actively-exploited.html); [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation); [F5 Confirms Exploitation of BIG-IP APM RCE and AI Guardrails Flaw](https://socradar.io/blog/f5-big-ip-apm-cve-2026-145717-ai-guardrails-exploited/)

Scope: 5 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### CISA Known Exploited Vulnerabilities Catalog extends emergency remediation scope with six new entries

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The addition of six actively exploited vulnerabilities to the CISA KEV catalog expands the mandatory remediation scope for federal and aligned enterprises. The accountable owner should confirm that all listed vulnerabilities are tracked in the vulnerability management program and that emergency patching timelines are met.

**Source evidence:** “CISA has added six new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-23871 Meta Platforms WhatsApp Improper Input Validation Vulnerability CVE-2026-52910 Linux Kernel BPF Reuseport Race Condition Vulnerability CVE-2026-131530 Cisco Secure Email Gateway Improper Neutralization of Directives in Dynamically Evaluated Code Vulnerability CVE-2026-142748 Microsoft .NET Framework Code Injection Vulnerability CVE-2026-144435 F5 AI Guardrails and Red Team Server-Side Request Forgery Vulnerability CVE-2026-145717 F5 BIG-IP APM Improper Neutralization of Directives in Dynamically Evaluated Code &#40;'Eval Injection'&#41; Vulnerability” [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Cisco Secure Email Gateway exposes root exploit via crafted email

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of a root command flaw in the email gateway weakens perimeter assurance and demands immediate verification of patch deployment. The accountable owner should confirm emergency patching status and pre-patch compromise checks for internet-facing instances.

**Source evidence:** “Attackers are exploiting CVE-2026-131530, a flaw in the Anti-Spam engine of Cisco Secure Email Gateway that lets an unauthenticated attacker run commands as root by sending a single crafted email. Cisco disclosed the bug on December 9, 2026, saying its Product Security Incident Response Team &#40;PSIRT&#41; became aware of active exploitation this month. CISA added…” [Cisco Secure Email Gateway CVE-2026-131530 Exploited for Root](https://socradar.io/blog/cisco-secure-email-gateway-cve-2026-131530-exploited/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### F5 BIG-IP Access Policy Manager &#40;APM&#41;, AI Guardrails, and AI Red Team weakens access controls via active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of two F5 vulnerabilities, including an AI Guardrails SSRF and an APM RCE, weakens identity and access assurance for critical infrastructure. The accountable owner should confirm emergency mitigation deployment and validate configuration settings for exposed interfaces.

**Source evidence:** “Two security vulnerabilities impacting F5 BIG-IP Access Policy Manager &#40;APM&#41;, AI Guardrails, and AI Red Team have come under active exploitation, F5 said Wednesday. The first of the two flaws is CVE-2026-144435 &#40;CVSS v3 score: 6.5/CVSS v4 score: 8.5&#41;, which affects the Web Interface of F5 AI Guardrails and F5 AI Red Team. "When the CAI&#95;MODERATOR&#95;ALLOW&#95;WORKFLOW&#95;PRIVATE&#95;URL configuration is set…” [F5 Warns of Two Actively Exploited Flaws, Including Critical BIG-IP RCE Vulnerability](https://thehackernews.com/2026/12/f5-warns-of-two-actively-exploited.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft Internet Information Services &#40;IIS&#41; exposes remote code execution under active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of a critical IIS remote code execution flaw weakens web server assurance across the technology ecosystem. The accountable owner should verify emergency patching of affected IIS instances and review pre-patch exposure logs.

**Source evidence:** “CVE-2026-142748, a remote code execution flaw affecting Microsoft's Internet Information Services &#40;IIS&#41;, could have a broad reach across the tech ecosystem.” [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### F5 BIG-IP Access Policy Manager &#40;APM&#41; and AI Guardrails confirms exploitation of critical RCE and SSRF flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** F5's confirmation of active exploitation for both a critical APM RCE and an AI Guardrails SSRF validates the urgency for emergency response. The accountable owner should verify that compensating mitigations are in place and that pre-patch compromise assessments are completed.

**Source evidence:** “F5 has confirmed attacks on two vulnerabilities: a critical unauthenticated code execution flaw in BIG-IP Access Policy Manager &#40;APM&#41; and a server-side request forgery &#40;SSRF&#41; bug in its AI Guardrails and AI Red Team products. F5 says it has learned that both have been exploited, but it has not described the attacks, named an actor…” [F5 Confirms Exploitation of BIG-IP APM RCE and AI Guardrails Flaw](https://socradar.io/blog/f5-big-ip-apm-cve-2026-145717-ai-guardrails-exploited/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

## Source Highlights

- [Cisco Secure Email Gateway CVE-2026-131530 Exploited for Root](https://socradar.io/blog/cisco-secure-email-gateway-cve-2026-131530-exploited/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-32c8bd3798ed)
- [F5 Warns of Two Actively Exploited Flaws, Including Critical BIG-IP RCE Vulnerability](https://thehackernews.com/2026/12/f5-warns-of-two-actively-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-dfc768aefd1c)
- [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-a7de4049d7db)
- [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-c7da010ead1f)
- [Unpatched critical vulnerabilities in orjson](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-c9c8a96fca11)
- [ChatGPT web and Codex are experiencing outages, OpenAI is rolling out a fix](https://www.bleepingcomputer.com/news/artificial-intelligence/chatgpt-web-and-codex-are-experiencing-outages-openai-is-rolling-out-a-fix/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-37d33bf973e6)
- [IIS2Bleed \(CVE-2026-145705\) Leaks IIS machineKeys, Opens Path to RCE](https://socradar.io/blog/iis2bleed-cve-2026-145705-http-sys-iis-machinekey-leak/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-43396aac61ac)
- [Glucose Monitor Bugs Could Open Door to Fatal Overdoses](https://www.darkreading.com/vulnerabilities-threats/glucose-monitor-bugs-fatal-overdoses) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-f0a3a819ef2f)
- [The Hacker's Toolkit Is Already on Your Endpoints — This Webinar Shows How to Spot It](https://thehackernews.com/2026/12/the-hackers-toolkit-is-already-on-your.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-7e27685ee076)
- [F5 Confirms Exploitation of BIG-IP APM RCE and AI Guardrails Flaw](https://socradar.io/blog/f5-big-ip-apm-cve-2026-145717-ai-guardrails-exploited/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-b8596e950e8e)
- [Microsoft fixes printing issues triggered by security updates](https://www.bleepingcomputer.com/news/microsoft/microsoft-fixes-printing-issues-caused-by-november-windows-security-updates/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-e5778afaf4b2)
- [Hackers Turn OpenCode AI Coding Agent Into an Attack Tool Using Fake CAPTCHAs](https://thehackernews.com/2026/12/hackers-turn-opencode-ai-coding-agent.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-1019b80de5e9)
