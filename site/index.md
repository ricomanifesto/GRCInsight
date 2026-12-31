# GRC Intelligence Report - 2026-12-31
**Generated:** 2026-12-31T18:17:05.642570Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/8920e573a53f09386d284ad911ba042eade9ffaa/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-31](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 43
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation dominates the period's evidence for control owners: the Known Exploited Vulnerabilities &#40;KEV&#41; Catalog added eight vulnerabilities covering Trellix HX Console, Broadcom VMware vCenter and PaperCut products on evidence of active exploitation, and a mass exploitation campaign scanned thousands of Citrix NetScaler endpoints through a now-patched authentication bypass. Emergency remediation and pre-patch exposure checks become the review priority for these products. Accountable owners should confirm affected asset scope, remediation or mitigation status and retained evidence, since the reported bypass was now-patched yet still under mass exploitation. [CISA Adds Eight Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/30/cisa-adds-eight-known-exploited-vulnerabilities-catalog); [Hacker Exploits Critical Citrix NetScaler Flaw to Obtain 94 Unauthorized Sessions in 8 Seconds](https://thehackernews.com/2026/12/hacker-exploits-critical-citrix.html)

Supplier and data exposure filled out the period. ZeroTier disclosed a breach involving a suspected zero-day in its Legacy Central platform that targeted internal network, databases and limited billing data. Zoho disclosed a data breach after work accounts of two employees were compromised through social engineering, and Vail Resorts' systems leaked nearly 9 million email addresses after the Inception extortion gang published stolen data. Anthropic also confirmed unsuccessful cyberattacks around the time hackers breached Google and stole code from two Gemini AI models. Supplier, access and data owners should confirm exposure assessments, revocation evidence and the assurance each provider supplies. [ZeroTier Discloses Breach Linked to Suspected Zero-Day, Urges Users to Recreate Networks](https://thehackernews.com/2026/12/zerotier-discloses-breach-linked-to.html); [Zoho confirms data breach after hackers compromise employee accounts](https://www.bleepingcomputer.com/news/security/zoho-confirms-data-breach-after-hackers-compromise-employee-accounts/); [Vail Resorts data breach exposed personal info of 8.9 million guests](https://www.bleepingcomputer.com/news/security/vail-resorts-data-breach-exposed-personal-info-of-89-million-guests/); [Anthropic confirms failed cyberattacks amid Google AI breach](https://www.bleepingcomputer.com/news/security/anthropic-confirms-failed-cyberattacks-amid-google-ai-breach/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog adds eight flaws on active exploitation evidence

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The listing moves these exposures into confirmed active exploitation, so vulnerability and platform owners should treat remediation as a priority rather than a backlog item. Accountable owners should confirm affected asset scope, emergency remediation or mitigation status and pre-patch exposure checks.

**Source evidence:** “CISA has added eight new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-13403 Trellix HX Console Server-Side Request Forgery Vulnerability CVE-2026-94182 PaperCut NG/MF Weak Authentication Vulnerability CVE-2026-107101 Trellix HX Console Authentication Bypass by Spoofing Vulnerability CVE-2026-107105 Trellix HX Console Authentication Bypass Using an Alternate Path or Channel Vulnerability CVE-2026-149566 Broadcom VMware vCenter OS Command Injection Vulnerability CVE-2026-160616 PaperCut NG/MF Insufficient Granularity of Access Control Vulnerability CVE-2026-160618 PaperCut MF External Control of File Name or Path” [CISA Adds Eight Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/30/cisa-adds-eight-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Citrix NetScaler endpoints face mass exploitation of now-patched authentication bypass

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** A patched flaw still scanned across thousands of endpoints in 69 countries means patch status alone does not evidence that an exposed endpoint was clean. Access and vulnerability owners should confirm installed versions, session revocation for exposed endpoints and evidence of pre-patch compromise review.

**Source evidence:** “A mass exploitation campaign has targeted thousands of Citrix NetScaler endpoints using a now-patched authentication bypass vulnerability, according to new findings from SOCRadar. The activity, which took place on December 24, 2026, scanned 9,337 Citrix NetScaler endpoints located in 69 countries for CVE-2026-19490 &#40;CVSS score: 9.3&#41;, an authentication bypass vulnerability that was patched by…” [Hacker Exploits Critical Citrix NetScaler Flaw to Obtain 94 Unauthorized Sessions in 8 Seconds](https://thehackernews.com/2026/12/hacker-exploits-critical-citrix.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Legacy Central platform breach reaches ZeroTier internal network and billing data

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A supplier compromise that touches network, database and billing data shifts assurance onto the provider's investigation and notification path. Supplier risk owners should confirm which customer data and code repositories were reachable, what assurance the provider will supply and the escalation contacts for the incident.

**Source evidence:** “ZeroTier has disclosed details of a breach that involved unauthorized access to its systems by leveraging a suspected zero-day vulnerability in its Legacy Central platform. According to the virtual networking solutions provider, the incident occurred between December 18 and 22, 2026, and targeted its internal network, databases and limited billing data, and potentially code repositories.” [ZeroTier Discloses Breach Linked to Suspected Zero-Day, Urges Users to Recreate Networks](https://thehackernews.com/2026/12/zerotier-discloses-breach-linked-to.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Zoho discloses data breach after social engineering compromises employee work accounts

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** Compromised employee work accounts show that verification and account recovery controls are the exposure path into a provider's internal systems. Access owners should confirm revocation of affected sessions, the verification steps used for account recovery and what access the compromised accounts held.

**Source evidence:** “Zoho has disclosed a data breach after hackers compromised the work accounts of two employees through a social engineering attack…” [Zoho confirms data breach after hackers compromise employee accounts](https://www.bleepingcomputer.com/news/security/zoho-confirms-data-breach-after-hackers-compromise-employee-accounts/)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Vail Resorts' systems leak nearly 9 million email addresses after gang publication

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Publication of stolen contact data turns an extortion event into a confirmed personal data exposure that accountability owners should be able to size and evidence. Data owners should confirm affected record counts, retained access logs and the assessment supporting any customer communication.

**Source evidence:** “Nearly 9 million email addresses from Vail Resorts' systems have been leaked after the Inception extortion gang published stolen data…” [Vail Resorts data breach exposed personal info of 8.9 million guests](https://www.bleepingcomputer.com/news/security/vail-resorts-data-breach-exposed-personal-info-of-89-million-guests/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Anthropic confirms unsuccessful cyberattacks alongside theft of Gemini AI model code

**Review priority:** Low · AI and agentic governance · Owner: AI systems and security governance owner

**Why it matters:** Attempts against one AI provider and reported code theft from another show that AI development assets attract direct adversary attention. AI governance owners should confirm access boundaries around model code, supplier assurance for AI platforms and evaluation evidence for deployed models.

**Source evidence:** “Anthropic has confirmed that it was targeted in unsuccessful cyberattacks around the same time hackers breached Google and stole code from two of its Gemini AI models…” [Anthropic confirms failed cyberattacks amid Google AI breach](https://www.bleepingcomputer.com/news/security/anthropic-confirms-failed-cyberattacks-amid-google-ai-breach/)

**Evidence to request:** Agent and tool permission scope, untrusted-context isolation checks, model or skill provenance records and pre-deployment evaluation results.

**Decision trigger:** If an unguarded tool path, unverified model dependency or evaluation gap applies, restrict permissions or hold deployment until remediated; otherwise retain the review evidence.

**Reference controls:** ISO/IEC 42001:2023 A.6 (AI system lifecycle), A.8 (information for interested parties), A.9 (use of AI systems); NIST AI RMF 1.0 GOVERN 1, MAP 3, MEASURE 2, MANAGE 2; OWASP Top 10 for LLM and Agentic Applications; MITRE ATLAS

## Source Highlights

- [CISA Flags 8 Actively Exploited Flaws in Trellix HX, VMware vCenter, and PaperCut](https://thehackernews.com/2026/12/cisa-flags-8-actively-exploited-flaws.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-31ef4a9a04c1)
- [Hacker Exploits Critical Citrix NetScaler Flaw to Obtain 94 Unauthorized Sessions in 8 Seconds](https://thehackernews.com/2026/12/hacker-exploits-critical-citrix.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-730228ec4da3)
- [CISA Adds Eight Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/30/cisa-adds-eight-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-7a6fc9134672)
- [CISA Flags 4 Actively Exploited Flaws in GLPI, CAREL and Nu.Validator Behind W3C Breach](https://thehackernews.com/2026/12/cisa-flags-4-actively-exploited-flaws.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-08226f8f9e10)
- [Anthropic confirms failed cyberattacks amid Google AI breach](https://www.bleepingcomputer.com/news/security/anthropic-confirms-failed-cyberattacks-amid-google-ai-breach/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-58c9aaacdb16)
- [Vail Resorts data breach exposed personal info of 8.9 million guests](https://www.bleepingcomputer.com/news/security/vail-resorts-data-breach-exposed-personal-info-of-89-million-guests/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-58bff2b70227)
- [ZeroTier Discloses Breach Linked to Suspected Zero-Day, Urges Users to Recreate Networks](https://thehackernews.com/2026/12/zerotier-discloses-breach-linked-to.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-dfc2bca2489a)
- [Smart Contracts, Smarter Malware: Unmasking On-Chain Command-and-Control Campaigns](https://unit42.paloaltonetworks.com/etherhiding-blockchain-c2-threat-hunting/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-80a4534e9dc7)
- [Zoho confirms data breach after hackers compromise employee accounts](https://www.bleepingcomputer.com/news/security/zoho-confirms-data-breach-after-hackers-compromise-employee-accounts/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-016367f8df8f)
- [Your Quote-to-Cash System Is the Worst Place to Learn Agentic AI Security](https://www.darkreading.com/cybersecurity-operations/quote-to-cash-system-worst-place-learn-agentic-ai-security) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-cf5d08209ee4)
- [The Good News: Cybersecurity's Bright Spots in 2026](https://www.darkreading.com/cybersecurity-operations/good-news-cybersecurity-bright-spots-2026) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-8efbc82d3bb2)
- [Trellix HX and VMware vCenter Flaws Are Under Active Exploitation](https://socradar.io/blog/trellix-hx-vmware-vcenter-exploited-flaws-cisa-kev/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-31/#reporting-6f5c0c9717a1)
