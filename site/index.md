# GRC Intelligence Report - 2026-12-23
**Generated:** 2026-12-23T03:29:15.120314Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/d0d34da2fb7b56061c909710f41b6724255fb3ea/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-23](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3.5-lightning:free
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

The CISA Known Exploited Vulnerabilities catalog expansion based on active exploitation evidence, combined with critical Mirth Connect exploitation targeting healthcare integration servers via default credentials and a large-scale Sompo Japan Insurance breach exposing 27.57 million customer records, demonstrates elevated risk across vulnerability management, access controls and data protection. These developments require updated asset inventories, remediation verification and supplier assurance reviews. [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog); [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited); [Insurance giant Sompo warns of breach exposing 27.6 million records](https://www.bleepingcomputer.com/news/security/insurance-giant-sompo-warns-of-breach-exposing-276-million-records/)

Scope: 4 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Vulnerability management, exposes, federal enterprise risks

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** This finding matters for control assurance because the CISA KEV catalog addition indicates active exploitation of vulnerabilities, necessitating updated risk assessments. Vulnerability and asset owners should confirm deployed products and configurations meet the reported exposure conditions with installed versions, remediation status and an exception owner.

**Source evidence:** “CISA has added two new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-138442 ServiceNow AI Platform Unsafe Reflection Vulnerability CVE-2026-145459 Apple iOS and iPadOS SQL Injection Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise. Binding Operational Directive &#40;BOD&#41; 26-04: Prioritizing Security Updates Based on Risk establishes vulnerability management requirements” [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Mirth Connect, exposes, healthcare integration servers

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** This finding matters for control assurance because the critical Mirth Connect vulnerability was exploited less than 13 hours after public disclosure, exposing healthcare integration servers to unauthorized command execution. Access management owners should confirm default administrator credentials are disabled, account policies enforce strong authentication and session revocation controls for integration server deployments.

**Source evidence:** “On December 22, 2026, reported exploitation of CVE-2026-128050, a critical vulnerability affecting Mirth Connect, BridgeLink, and Open Integration Engine. The first observed exploitation occurred less than 13 hours after public disclosure. Threat actors are exploiting default administrator credentials to execute commands on vulnerable healthcare integration servers. Observed activity includes system reconnaissance, credential discovery, and attempted connections to cryptocurrency mining infrastructure. Mirth Connect versions earlier than 4.7.0, BridgeLink versions earlier than 26.3.1, and Open Integration Engine versions 4.6.0 and earlier are affected.” [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### 27.57 million customer data records, exposes, Sompo Japan Insurance

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** This finding matters for control assurance because the Sompo Japan Insurance breach potentially exposed 27.57 million customer data records, representing a significant personal information exposure event. Data and privacy owners should confirm data inventory classifications, access restrictions, audit logs and a documented exposure assessment for affected customer records.

**Source evidence:** “Sompo Japan Insurance said a cybersecurity incident disclosed earlier this month may have exposed up to 27.57 million customer data records…” [Insurance giant Sompo warns of breach exposing 27.6 million records](https://www.bleepingcomputer.com/news/security/insurance-giant-sompo-warns-of-breach-exposing-276-million-records/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Microsoft Cloud Solution Provider, breaches, Dicker Data tenancies

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** This finding matters for control assurance because the Dicker Data Microsoft Cloud Solution Provider environments were breached, allowing access to multiple customer tenancies. Supplier risk owners should confirm CSP management environment access controls, tenancy isolation measures and supplier assurance evidence with Dicker Data.

**Source evidence:** “Dicker Data, one of the largest technology distributors in Australia, confirmed that hackers breached its Microsoft Cloud Solution Provider &#40;CSP&#41; management environments and accessed several tenancies…” [Hackers breach Microsoft Cloud Partner environments at Dicker Data](https://www.bleepingcomputer.com/news/security/hackers-breach-microsoft-cloud-partner-environments-at-dicker-data/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a05aa314a345)
- [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e1c6a0a38ef9)
- [CVE-2026-113805, CVE-2026-113806, CVE-2026-113807: Cloud Inventory / ScanWorkX / Multiple CVEs](https://www.rapid7.com/blog/post/ve-cve-2026-113805-cve-2026-113806-cve-2026-113807-cloud-inventory-scanworkx) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e075e7e39ca8)
- [ISC Stormcast For Wednesday, December 23rd, 2026 https://isc.sans.edu/podcastdetail/10230, \(Wed, Dec 23rd\)](https://isc.sans.edu/diary/rss/33652) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-8e485a1889e4)
- [A Valid Signature in the Wrong Zone: DNSSEC Insights From ACM CCS 2026, DNS-OARC 47 and IETF 127](https://unit42.paloaltonetworks.com/dnssec-insights-acm-ccs-2026/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a4f27b69839e)
- [Insurance giant Sompo warns of breach exposing 27.6 million records](https://www.bleepingcomputer.com/news/security/insurance-giant-sompo-warns-of-breach-exposing-276-million-records/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-f3449fcf073e)
- [Alleged ShinyHunters Members, BreachForums Founders Indicted](https://www.darkreading.com/cyberattacks-data-breaches/alleged-shinyhunters-hackers-breachforums-founders-indicted) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a9e7537bd023)
- [Hackers breach Microsoft Cloud Partner environments at Dicker Data](https://www.bleepingcomputer.com/news/security/hackers-breach-microsoft-cloud-partner-environments-at-dicker-data/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-f3f81b378d71)
- [Introducing Autonomous WAF: The attack is in the pattern](https://blog.cloudflare.com/autonomous-waf/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e12c09c1f45a)
- [Zero-Click RCE Chain Opens Devices to Takeover via Google Messages](https://www.darkreading.com/mobile-security/zero-click-rce-chain-devices-takeover-google-messages) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-320c4a6b64f2)
- [German police investigate teen behind AI-built Prime Market drug platform](https://www.bleepingcomputer.com/news/legal/german-police-investigate-teen-behind-ai-built-prime-market-drug-platform/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-93602a7abf7a)
- [Hacker Breaches W3C via Critical HTML Validator Flaw, Steals Account Password Hashes](https://thehackernews.com/2026/12/hacker-breaches-w3c-via-critical-html.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-103d800d193f)
