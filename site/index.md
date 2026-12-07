# GRC Intelligence Report - 2026-12-07
**Generated:** 2026-12-07T18:15:30.655608Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/5c8a10d0af09bd6550d473785328770b932935fc/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-07](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 43
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added three critical vulnerabilities to its Known Exploited Vulnerabilities catalog, requiring federal agencies to patch Ping Identity PingIDM and Microsoft Azure API Management flaws by December 7, 2026, while an unpatched Microsoft Exchange zero-day and actively exploited Veeam Service Provider Console flaws persist. This convergence of mandated deadlines and ongoing attacks elevates vulnerability management and third-party risk assurance priorities for control owners. [New Microsoft Exchange Zero-Day CVE-2026-145693 Under Active Attack with No Patch Available](https://thehackernews.com/2026/12/new-microsoft-exchange-zero-day-cve.html); [Hackers Exploit 10 Veeam and OpenEMR Vulnerabilities in Active Cyberattacks](https://thehackernews.com/2026/12/hackers-exploit-10-veeam-and-openemr.html); [CISA Warns of 3 Critical PingIDM and Azure API Management Flaws Under Active Exploitation](https://thehackernews.com/2026/12/cisa-warns-of-3-critical-pingidm-and.html)

Separately, TeamViewer released patches for a maximum-severity vulnerability chain, Apache Submarine disclosed a critical authentication bypass with no patch planned, and DoorDash suffered a breach exposing 274 million email addresses. These developments extend the scope of required compensating controls, supplier assurance reviews, and data protection validation across remote access, machine learning, and consumer data platforms. [TeamViewer Warns of Critical CVSS 10.0 Flaw That Could Allow Remote Code Execution](https://thehackernews.com/2026/12/teamviewer-warns-of-critical-cvss-100.html); [Apache Warns of Critical 9.8-Rated Submarine Vulnerability With No Patch Planned](https://thehackernews.com/2026/12/apache-warns-of-critical-98-rated.html); [DoorDash hack allegedly exposed 274 million email addresses](https://www.bleepingcomputer.com/news/security/doordash-hack-allegedly-exposed-274-million-email-addresses/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Microsoft Exchange Server zero-day under active attack with no patch

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** An unpatched Exchange zero-day allowing session hijacking via malicious email weakens email security controls and requires immediate compensating measures. The accountable owner should verify that mitigations such as blocking OWA access or implementing network controls are deployed and tested.

**Source evidence:** “Attackers are exploiting a previously unknown vulnerability in Outlook Web Access, the webmail interface of on-premises Microsoft Exchange Server, Microsoft said on Sunday. A specially crafted email can run malicious JavaScript in the reader's webmail session when it is opened and certain other interaction conditions are met. The flaw, tracked as CVE-2026-145693 &#40;CVSS score: 9.3&#41;, affects…” [New Microsoft Exchange Zero-Day CVE-2026-145693 Under Active Attack with No Patch Available](https://thehackernews.com/2026/12/new-microsoft-exchange-zero-day-cve.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Veeam Service Provider Console vulnerabilities actively exploited

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Active exploitation of patched Veeam Service Provider Console flaws indicates delayed remediation in managed service environments. The accountable owner should confirm that all Veeam consoles are updated to version 9.3.0.35057 and that third-party managed service providers have applied the patches.

**Source evidence:** “The Canadian Centre for Cyber Security has warned that two now-patched security flaws impacting the Service Provider Console have come under active exploitation in the wild. The vulnerabilities, which were patched by Veeam in August 2026 in version 9.3.0.35057, are listed below - CVE-2026-58072 &#40;CVSS score: 9.0&#41; - A vulnerability allowing arbitrary file write on the management server, which…” [Hackers Exploit 10 Veeam and OpenEMR Vulnerabilities in Active Cyberattacks](https://thehackernews.com/2026/12/hackers-exploit-10-veeam-and-openemr.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Ping Identity PingIDM flaws added to CISA KEV catalog with patch deadline

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** CISA's KEV addition for PingIDM and Azure API Management with a December 7 deadline mandates accelerated patching for federal agencies and signals elevated risk for all users. The accountable owner should verify that PingIDM and Azure API Management assets are patched within the required timeframe and that evidence is retained.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Friday added three flaws impacting Ping Identity PingIDM &#40;formerly ForgeRock Identity Management&#41; and Microsoft Azure API Management to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, giving federal agencies time till December 7, 2026, to patch them. The vulnerabilities are listed below - CVE-2026-80325 &#40;CVSS score: 9.3&#41;…” [CISA Warns of 3 Critical PingIDM and Azure API Management Flaws Under Active Exploitation](https://thehackernews.com/2026/12/cisa-warns-of-3-critical-pingidm-and.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### TeamViewer releases security updates for critical vulnerability chain

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** A maximum-severity vulnerability chain in TeamViewer remote access software could allow unauthenticated code execution, weakening endpoint and remote access controls. The accountable owner should confirm that all TeamViewer instances are updated to the latest patched version and that remote access policies are reviewed.

**Source evidence:** “TeamViewer on Monday released security updates for all supported platforms, including a fix for a critical vulnerability chain that could allow an attacker to execute code over a network. The vulnerability, tracked as CVE-2026-125690, carries a CVSS score of 10.0, indicating maximum severity. "Successful exploitation could allow an attacker to execute code on affected devices over a network.” [TeamViewer Warns of Critical CVSS 10.0 Flaw That Could Allow Remote Code Execution](https://thehackernews.com/2026/12/teamviewer-warns-of-critical-cvss-100.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Apache Submarine critical authentication bypass disclosed with no patch planned

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** A critical authentication bypass in Apache Submarine machine learning platform with no planned patch exposes API authorization controls to bypass. The accountable owner should assess whether Submarine is deployed, evaluate compensating controls, and document risk acceptance if patching is unavailable.

**Source evidence:** “Apache has disclosed details of a critical unpatched flaw in Submarine, an end-to-end machine learning platform, that could be exploited to sidestep API access restrictions. The vulnerability, tracked as CVE-2026-129817, carries a CVSS score of 9.8. It has been described as a case of improper authentication. At a high level, the issue allows authorization rules on the API to be bypassed…” [Apache Warns of Critical 9.8-Rated Submarine Vulnerability With No Patch Planned](https://thehackernews.com/2026/12/apache-warns-of-critical-98-rated.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### DoorDash hack exposes 274 million email addresses

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** The exposure of 274 million email addresses from a DoorDash breach expands the credential stuffing and phishing threat surface for consumer and corporate identities. The accountable owner should review email address exposure impact, update credential monitoring, and assess third-party data handling assurances.

**Source evidence:** “Breach notification service Have I Been Pwned &#40;HIBP&#41; received 274 million unique email addresses allegedly obtained from the DoorDash hack disclosed last week…” [DoorDash hack allegedly exposed 274 million email addresses](https://www.bleepingcomputer.com/news/security/doordash-hack-allegedly-exposed-274-million-email-addresses/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

## Source Highlights

- [TeamViewer Warns of Critical CVSS 10.0 Flaw That Could Allow Remote Code Execution](https://thehackernews.com/2026/12/teamviewer-warns-of-critical-cvss-100.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-38986ea40c4c)
- [CISA warns of actively exploited Microsoft Azure vulnerability](https://www.bleepingcomputer.com/news/security/cisa-warns-of-actively-exploited-microsoft-azure-vulnerability/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-9c2be9c0187f)
- [New Microsoft Exchange Zero-Day CVE-2026-145693 Under Active Attack with No Patch Available](https://thehackernews.com/2026/12/new-microsoft-exchange-zero-day-cve.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-7ba5cdccf5e3)
- [Apache Warns of Critical 9.8-Rated Submarine Vulnerability With No Patch Planned](https://thehackernews.com/2026/12/apache-warns-of-critical-98-rated.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-a41179952f24)
- [Hackers Exploit 10 Veeam and OpenEMR Vulnerabilities in Active Cyberattacks](https://thehackernews.com/2026/12/hackers-exploit-10-veeam-and-openemr.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-c73bbbf48813)
- [CISA Warns of 3 Critical PingIDM and Azure API Management Flaws Under Active Exploitation](https://thehackernews.com/2026/12/cisa-warns-of-3-critical-pingidm-and.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-161b9f91c0fe)
- [Exposing a Vulnerable Keycloak Server to the Internet, \(Fri, Dec 4th\)](https://isc.sans.edu/diary/rss/33576) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-d896f99dd4cb)
- [CISA Adds Three Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/04/cisa-adds-three-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-b9e90edbbeed)
- [⚡ Recap: Exchange 0-Day, iPhone Exploit Kits, AI-Powered Attacks, Fake MCP Servers and More](https://thehackernews.com/2026/12/weekly-recap-exchange-0-day-iphone.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-940dbabdc7e3)
- [Attackers Exploit Critical Microsoft Exchange Zero-Day Flaw](https://www.darkreading.com/vulnerabilities-threats/attackers-critical-microsoft-exchange-zero-day) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-7d1d0f431817)
- [Grand Theft Access: How GTA VI Became a Lure in a Cybercrime Ecosystem](https://www.bleepingcomputer.com/news/security/grand-theft-access-how-gta-vi-became-a-lure-in-a-cybercrime-ecosystem/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-26976d8653f2)
- [DoorDash hack allegedly exposed 274 million email addresses](https://www.bleepingcomputer.com/news/security/doordash-hack-allegedly-exposed-274-million-email-addresses/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-07/#reporting-ba472f60314b)
