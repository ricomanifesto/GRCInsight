# GRC Intelligence Report - 2026-12-11
**Generated:** 2026-12-11T03:27:07.272269Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/504ac3963ddcbdf045c2086d0ce49e702700c7c4/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-11](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 44
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA has added four actively exploited vulnerabilities to its Known Exploited Vulnerabilities Catalog under Binding Operational Directive 26-04, covering Fortinet FortiManager and FortiAnalyzer authentication bypass, Palo Alto PAN-OS SAML signature validation flaw, Microsoft Windows path equivalence issue, and JetBrains TeamCity authorization bypass. This federal directive signals urgency for emergency remediation across critical infrastructure and enterprise assets. Concurrent vendor disclosures confirm active exploitation of the Fortinet and Palo Alto flaws, while Microsoft has released emergency patches for the IIS remote code execution vulnerability. [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/10/cisa-adds-four-known-exploited-vulnerabilities-catalog); [Critical Fortinet Flaw Allowing Unauthenticated Code Execution Under Active Exploitation](https://thehackernews.com/2026/12/critical-fortinet-flaw-allowing.html); [Palo Alto Networks Warns of Exploited PAN-OS SAML Flaw That Can Disrupt Firewalls](https://thehackernews.com/2026/12/palo-alto-networks-warns-of-exploited.html); [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

An exposed ransomware staging server revealed compromise of 238 Fortinet FortiGate firewalls across 27 countries, demonstrating large-scale credential theft and network breach activity. Separately, threat actors rapidly evolved exploitation of the Microsoft IIS NemesIIS vulnerability within days of patch release, progressing from reconnaissance to credential harvesting and persistence deployment. These campaigns indicate that patching alone may not prevent post-exploitation activity. [Exposed ransomware server reveals 238 compromised FortiGate firewalls](https://www.bleepingcomputer.com/news/security/exposed-ransomware-server-reveals-238-compromised-fortigate-firewalls/); [NemesIIS: How the campaign evolved](https://fieldeffect.com/blog/nemesiis-how-the-campaign-evolved)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities Catalog adds four actively exploited vulnerabilities including Fortinet and Palo Alto flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** CISA KEV listing with Binding Operational Directive 26-04 extends federal emergency remediation requirements to four actively exploited vulnerabilities. The accountable owner should confirm alignment of internal remediation timelines with directive expectations and verify coverage for all affected assets.

**Source evidence:** “CISA has added four new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-0342 Palo Alto PAN-OS Improper Verification of Cryptographic Signature Vulnerability CVE-2026-105519 Microsoft Windows Improper Resolution of Path Equivalence Vulnerability CVE-2026-136858 JetBrains TeamCity Authorization Bypass Through User-Controlled Key Vulnerability CVE-2026-147577 Fortinet FortiAnalyzer and FortiManager Improper Authentication Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise. Binding Operational Directive &#40;BOD&#41; 26-04:” [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/10/cisa-adds-four-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Fortinet FortiManager and FortiAnalyzer exposes authentication bypass under active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of an authentication bypass in administrative interfaces weakens assurance of privileged access controls. The accountable owner should confirm emergency patching or compensating mitigations for all internet-facing FortiManager and FortiAnalyzer instances and verify pre-patch compromise checks.

**Source evidence:** “A critical vulnerability impacting Fortinet FortiManager and FortiAnalyzer has come under active exploitation in the wild, the company has disclosed. Tracked as CVE-2026-147577 &#40;CVSS score: 9.6&#41;, the flaw refers to a case of authentication bypass in the administrative interface. "An improper authentication &#91;CWE-287&#93; vulnerability in FortiManager and FortiAnalyzer may allow an unauthenticated…” [Critical Fortinet Flaw Allowing Unauthenticated Code Execution Under Active Exploitation](https://thehackernews.com/2026/12/critical-fortinet-flaw-allowing.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Palo Alto Networks PAN-OS software exposes improper signature validation under active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of a SAML signature validation flaw weakens assurance of single sign-on and federation controls. The accountable owner should confirm emergency patching or compensating mitigations for all PAN-OS firewalls and verify pre-patch compromise checks.

**Source evidence:** “Palo Alto Networks has disclosed details of a critical security flaw in PAN-OS software that has come under active exploitation in the wild. The vulnerability, tracked as CVE-2026-0342 &#40;CVSS score: 8.3&#41;, has been described as an improper signature validation flaw. "An improper validation vulnerability in the SAML authentication feature of Palo Alto Networks PAN-OS software allows an…” [Palo Alto Networks Warns of Exploited PAN-OS SAML Flaw That Can Disrupt Firewalls](https://thehackernews.com/2026/12/palo-alto-networks-warns-of-exploited.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft IIS .NET Framework exposes critical unauthenticated RCE flaw under active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of an unauthenticated remote code execution flaw in IIS weakens assurance of web server integrity. The accountable owner should confirm emergency patching or compensating mitigations for all affected IIS servers and verify pre-patch compromise checks.

**Source evidence:** “Analysis of CVE-2026-142748 &#40;NemesIIS&#41;, a critical unauthenticated RCE flaw in Microsoft IIS .NET Framework. Read the analysis and patching guidance.” [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Fortinet FortiGate firewalls reveals compromise of 238 devices in ransomware campaign

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Evidence of 238 compromised FortiGate firewalls in a ransomware campaign weakens assurance of network perimeter integrity. The accountable owner should confirm emergency credential rotation, compromise assessment, and containment for all FortiGate devices.

**Source evidence:** “An exposed ransomware staging server has revealed a threat actor's compromise of 238 Fortinet FortiGate firewalls across 27 countries as part of a campaign to steal credentials and breach corporate networks in ransomware attacks…” [Exposed ransomware server reveals 238 compromised FortiGate firewalls](https://www.bleepingcomputer.com/news/security/exposed-ransomware-server-reveals-238-compromised-fortigate-firewalls/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Microsoft IIS servers shows rapid exploitation progression after patch disclosure

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Rapid post-patch exploitation progression on IIS servers weakens assurance of patch deployment effectiveness. The accountable owner should confirm emergency patching completion, post-patch compromise checks, and monitoring for persistence mechanisms.

**Source evidence:** “At a glance: Following Microsoft's December 8 disclosure and patch, exploitation of NemesIIS &#40;CVE-2026-142748&#41; rapidly progressed from automated execution checks to server reconnaissance, credential searches, malware delivery, and attempts to establish persistence on Microsoft IIS servers. Field Effect observed code execution within IIS worker processes without child processes, automated WinSxS path enumeration, searches for application secrets, cloud credentials and ASP.NET machine keys, and multiple payload delivery methods, including Base64 reconstruction and TDGate remote access tooling. Threat actors also attempted to deploy web shells, interfere with security tools, and establish” [NemesIIS: How the campaign evolved](https://fieldeffect.com/blog/nemesiis-how-the-campaign-evolved)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

## Source Highlights

- [The Best Gift You Can Give This Holiday Season: A Secure Network, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33604) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-31f4553f1469)
- [Critical Fortinet Flaw Allowing Unauthenticated Code Execution Under Active Exploitation](https://thehackernews.com/2026/12/critical-fortinet-flaw-allowing.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-9c4e2559dc96)
- [Palo Alto Networks Warns of Exploited PAN-OS SAML Flaw That Can Disrupt Firewalls](https://thehackernews.com/2026/12/palo-alto-networks-warns-of-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-7439ef6d511e)
- [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-2e140b33a217)
- [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/10/cisa-adds-four-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-dc2b27ca8fad)
- [Breaking the Document-Service Boundary: SSRF and Remote Code Execution in Zimbra \(Part 3\)](https://www.rapid7.com/blog/post/ve-zimbra-document-service-ssrf-and-rce-part-3) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-567c1d5e6b7c)
- [ISC Stormcast For Friday, December 11th, 2026 https://isc.sans.edu/podcastdetail/10214, \(Fri, Dec 11th\)](https://isc.sans.edu/diary/rss/33606) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-9f343d9731d0)
- [NemesiIIS Malware Upload, \(Thu, Dec 10th\)](https://isc.sans.edu/diary/rss/33602) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-c0d91ec868b7)
- [Exposed ransomware server reveals 238 compromised FortiGate firewalls](https://www.bleepingcomputer.com/news/security/exposed-ransomware-server-reveals-238-compromised-fortigate-firewalls/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-3452fe20104f)
- [New Palo Alto Networks PAN-OS flaw actively targeted in attacks](https://www.bleepingcomputer.com/news/security/new-palo-alto-networks-pan-os-flaw-actively-targeted-in-attacks/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-d9c92f87278d)
- [NemesIIS: How the campaign evolved](https://fieldeffect.com/blog/nemesiis-how-the-campaign-evolved) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-cc78b31bda3d)
- [Researchers Trick Offensive AI Agents Into Playing Video Games](https://www.darkreading.com/cybersecurity-operations/researchers-trick-offensive-ai-agents-video-games) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-11/#reporting-058f590ad89f)
