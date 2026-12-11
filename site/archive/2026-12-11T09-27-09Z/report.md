# GRC Intelligence Report - 2026-12-11
**Generated:** 2026-12-11T09:27:09.664756Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/6d84188a4caf233c9f4c054e1f0ef230c545020b/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-11](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added four actively exploited vulnerabilities to its Known Exploited Vulnerabilities Catalog, including flaws in Microsoft IIS, Palo Alto PAN-OS, Fortinet FortiManager and FortiAnalyzer, and JetBrains TeamCity, triggering Binding Operational Directive 26-04 requirements for federal enterprises. This elevates accountability for emergency patching and pre-patch compromise verification across affected internet-facing services. [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/10/cisa-adds-four-known-exploited-vulnerabilities-catalog); [Microsoft Issues Emergency Patch for Another Actively Exploited IIS RCE Vulnerability](https://thehackernews.com/2026/12/microsoft-releases-emergency-patch-for.html); [Critical Fortinet Flaw Allowing Unauthenticated Code Execution Under Active Exploitation](https://thehackernews.com/2026/12/critical-fortinet-flaw-allowing.html); [Palo Alto Networks Warns of Exploited PAN-OS SAML Flaw That Can Disrupt Firewalls](https://thehackernews.com/2026/12/palo-alto-networks-warns-of-exploited.html)

Separately, Microsoft released emergency patches for two critical IIS RCE vulnerabilities &#40;NemesIIS and another&#41;, Fortinet and Palo Alto disclosed actively exploited authentication bypass and SAML flaws, and a 12-year-old Netgear router vulnerability remains exploited. Control owners should verify emergency remediation status and pre-patch exposure checks for all affected assets. [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

Scope: 5 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog adds four actively exploited vulnerabilities

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The KEV Catalog expansion triggers Binding Operational Directive 26-04 requirements for federal enterprises, elevating accountability for emergency remediation of affected internet-facing services. Control owners should verify emergency patching or compensating mitigations and pre-patch compromise checks for all listed vulnerabilities.

**Source evidence:** “CISA has added four new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-0342 Palo Alto PAN-OS Improper Verification of Cryptographic Signature Vulnerability CVE-2026-105519 Microsoft Windows Improper Resolution of Path Equivalence Vulnerability CVE-2026-136858 JetBrains TeamCity Authorization Bypass Through User-Controlled Key Vulnerability CVE-2026-147577 Fortinet FortiAnalyzer and FortiManager Improper Authentication Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise. Binding Operational Directive &#40;BOD&#41; 26-04:” [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/10/cisa-adds-four-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Internet Information Services &#40;IIS&#41; receives emergency patch for actively exploited RCE

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Microsoft issued an out-of-band update for an actively exploited IIS remote code execution flaw, requiring immediate verification of patch deployment and pre-patch exposure assessment. Control owners should confirm emergency patching status and review service restart validation for affected ASP.NET applications.

**Source evidence:** “Microsoft has released an out-of-band security update for a critical vulnerability affecting Internet Information Services &#40;IIS&#41; that has been exploited in the wild. The vulnerability, CVE-2026-105519 &#40;CVSS score: 8.1&#41;, is a case of remote code execution arising from improper resolution of path equivalence. "Successful exploitation requires an affected application to use ASP.NET Forms…” [Microsoft Issues Emergency Patch for Another Actively Exploited IIS RCE Vulnerability](https://thehackernews.com/2026/12/microsoft-releases-emergency-patch-for.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Fortinet FortiManager and FortiAnalyzer face active exploitation of authentication bypass

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** An authentication bypass in FortiManager and FortiAnalyzer administrative interfaces is under active exploitation, demanding urgent mitigation and verification of administrative access controls. Control owners should confirm emergency patching or isolation of affected management interfaces and review privileged session logs for unauthorized access.

**Source evidence:** “A critical vulnerability impacting Fortinet FortiManager and FortiAnalyzer has come under active exploitation in the wild, the company has disclosed. Tracked as CVE-2026-147577 &#40;CVSS score: 9.6&#41;, the flaw refers to a case of authentication bypass in the administrative interface. "An improper authentication &#91;CWE-287&#93; vulnerability in FortiManager and FortiAnalyzer may allow an unauthenticated…” [Critical Fortinet Flaw Allowing Unauthenticated Code Execution Under Active Exploitation](https://thehackernews.com/2026/12/critical-fortinet-flaw-allowing.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### PAN-OS software SAML flaw actively exploited allowing firewall disruption

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** An improper signature validation in PAN-OS SAML authentication is actively exploited, potentially disrupting firewall operations and requiring immediate SAML configuration review. Control owners should verify emergency patch deployment, validate SAML authentication integrity, and check for unauthorized administrative changes.

**Source evidence:** “Palo Alto Networks has disclosed details of a critical security flaw in PAN-OS software that has come under active exploitation in the wild. The vulnerability, tracked as CVE-2026-0342 &#40;CVSS score: 8.3&#41;, has been described as an improper signature validation flaw. "An improper validation vulnerability in the SAML authentication feature of Palo Alto Networks PAN-OS software allows an…” [Palo Alto Networks Warns of Exploited PAN-OS SAML Flaw That Can Disrupt Firewalls](https://thehackernews.com/2026/12/palo-alto-networks-warns-of-exploited.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft IIS .NET Framework critical unauthenticated RCE actively exploited

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** A second critical unauthenticated RCE in Microsoft IIS .NET Framework &#40;NemesIIS&#41; is actively exploited, compounding exposure for IIS deployments. Control owners should confirm patching for both IIS vulnerabilities, verify ASP.NET Forms usage scope, and assess pre-patch compromise indicators.

**Source evidence:** “Analysis of CVE-2026-142748 &#40;NemesIIS&#41;, a critical unauthenticated RCE flaw in Microsoft IIS .NET Framework. Read the analysis and patching guidance. The post NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited appeared first on Unit 42.” [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

## Source Highlights

- [Microsoft Issues Emergency Patch for Another Actively Exploited IIS RCE Vulnerability](https://thehackernews.com/2026/12/microsoft-releases-emergency-patch-for.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-95ba4e296d00)
- [The Best Gift You Can Give This Holiday Season: A Secure Network, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33604) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-31f4553f1469)
- [Critical Fortinet Flaw Allowing Unauthenticated Code Execution Under Active Exploitation](https://thehackernews.com/2026/12/critical-fortinet-flaw-allowing.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-9c4e2559dc96)
- [Palo Alto Networks Warns of Exploited PAN-OS SAML Flaw That Can Disrupt Firewalls](https://thehackernews.com/2026/12/palo-alto-networks-warns-of-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-7439ef6d511e)
- [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-2e140b33a217)
- [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/10/cisa-adds-four-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-dc2b27ca8fad)
- [Breaking the Document-Service Boundary: SSRF and Remote Code Execution in Zimbra \(Part 3\)](https://www.rapid7.com/blog/post/ve-zimbra-document-service-ssrf-and-rce-part-3) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-567c1d5e6b7c)
- [Microsoft confirms Windows Hello issues after December updates](https://www.bleepingcomputer.com/news/microsoft/microsoft-confirms-windows-hello-issues-after-december-updates/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-a828ae62b0d8)
- [GitLab Quietly Shipped Hidden Instructions for AI Agents, Pointing Them to a File It Controls](https://thehackernews.com/2026/12/gitlab-quietly-shipped-hidden.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-a7d28d7e83f4)
- [Thai Opposition Leader's iPhone Hacked With Spyware Built to Survive Reboots and iOS Updates](https://thehackernews.com/2026/12/thai-opposition-leaders-iphone-hacked.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-c01f44f4e613)
- [Citrix Patches Six Critical NetScaler Flaws That Could Allow RCE and Authentication Bypass](https://thehackernews.com/2026/12/citrix-patches-six-critical-netscaler.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-92816ec7acd8)
- [Hackers reportedly breach US Cyber Command, target Pentagon](https://www.bleepingcomputer.com/news/security/hackers-reportedly-breach-us-cyber-command-target-pentagon/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-70e95a10eac1)
