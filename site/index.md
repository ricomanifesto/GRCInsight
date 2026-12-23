# GRC Intelligence Report - 2026-12-23
**Generated:** 2026-12-23T09:30:27.643057Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://sentrydigest.ricomanifesto.com/feed.xml)
**Source Issue:** [SentryDigest 2026-12-23](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3.5-lightning:free
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added two vulnerabilities to its Known Exploited Vulnerabilities Catalog based on evidence of active exploitation, including ServiceNow AI Platform and Apple iOS iPadOS risks, reinforcing Binding Operational Directive 26-04 requirements for federal agencies. Simultaneously, critical Mirth Connect exploitation via default administrator credentials less than 13 hours after public disclosure targets healthcare integration servers, demanding immediate credential remediation and version updates. These active exploitation signals require urgent vulnerability management review and asset inventory verification across affected platforms. [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog); [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited)

Additional findings include a critical Node.js JSON.parse vulnerability allowing unauthenticated attackers to crash applications and execute code under specific conditions, a Sompo Japan Insurance breach exposing 27.57 million customer data records, and hackers breaching Microsoft Cloud Solution Provider management environments at Dicker Data accessing multiple tenancies. Storm-3429 used valid Ivanti-linked app secrets to sign in to Microsoft Entra tenants and search mailboxes. These developments require corresponding control assessments for vulnerability management, data protection and third-party risk oversight. [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/); [Storm-3429 uses AOFs and targets Ivanti integration credentials for Microsoft Graph reconnaissance and mailbox access](https://www.microsoft.com/en-us/security/blog/2026/12/22/storm-3429-aofs-targets-ivanti-integration-credentials-microsoft-graph-reconnaissance-mailbox-access/); [Insurance giant Sompo warns of breach exposing 27.6 million records](https://www.bleepingcomputer.com/news/security/insurance-giant-sompo-warns-of-breach-exposing-276-million-records/); [Hackers breach Microsoft Cloud Partner environments at Dicker Data](https://www.bleepingcomputer.com/news/security/hackers-breach-microsoft-cloud-partner-environments-at-dicker-data/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### ServiceNow AI Platform adds to KEV Catalog based on active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** KEV Catalog additions based on active exploitation evidence indicate urgent vulnerability management requirements for federal enterprise. Vulnerability and asset owners should confirm affected-asset inventory, installed versions, remediation status and an exception owner for ServiceNow AI Platform and Apple iOS and iPadOS systems.

**Source evidence:** “CISA has added two new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-138442 ServiceNow AI Platform Unsafe Reflection Vulnerability CVE-2026-145459 Apple iOS and iPadOS SQL Injection Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise.” [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Mirth Connect exploits default administrator credentials

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Default administrator credential exploitation on healthcare integration servers enables threat reconnaissance and credential discovery. Mirth Connect owners should confirm credential changes, version updates and access controls for integration servers.

**Source evidence:** “At a glance: On December 22, 2026, reported exploitation of CVE-2026-128050, a critical vulnerability affecting Mirth Connect, BridgeLink, and Open Integration Engine. The first observed exploitation occurred less than 13 hours after public disclosure. Threat actors are exploiting default administrator credentials to execute commands on vulnerable healthcare integration servers.” [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Node.js faces unauthenticated code execution risk

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Node.js JSON.parse vulnerability allows unauthenticated attackers to crash apps and execute code under specific conditions posing application integrity risk. Vulnerability and asset owners should identify affected Node.js deployments verify remediation status and confirm installed versions with patch availability.

**Source evidence:** “CVE-2026-143945 lets unauthenticated attackers crash Node.js apps and, under specific conditions, run code. Learn how to find, patch, and protect affected apps.” [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Ivanti-linked app secrets sign in to Microsoft Entra tenants

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Ivanti-linked app secrets abused to access Microsoft Entra tenants enables mailbox reconnaissance and potential data exfiltration. Supplier risk owner should verify app secret management, credential rotation and supplier access controls for Ivanti-linked integrations.

**Source evidence:** “Storm-3429 used valid Ivanti-linked app secrets to sign in to Microsoft Entra tenants and search mailboxes.” [Storm-3429 uses AOFs and targets Ivanti integration credentials for Microsoft Graph reconnaissance and mailbox access](https://www.microsoft.com/en-us/security/blog/2026/12/22/storm-3429-aofs-targets-ivanti-integration-credentials-microsoft-graph-reconnaissance-mailbox-access/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Sompo Japan Insurance exposes customer data records

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Breach exposing customer data records raises data protection accountability concerns requiring immediate assessment. Data and privacy owners should confirm data inventory, access restrictions, audit logs and documented exposure assessment for personal information held by Sompo Japan Insurance.

**Source evidence:** “Sompo Japan Insurance said a cybersecurity incident disclosed earlier this month may have exposed up to 27.57 million customer data records…” [Insurance giant Sompo warns of breach exposing 27.6 million records](https://www.bleepingcomputer.com/news/security/insurance-giant-sompo-warns-of-breach-exposing-276-million-records/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Microsoft Cloud Solution Provider breaches at Dicker Data

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Microsoft CSP management environment breach at Dicker Data exposes tenancy security implications for distributor supply chain. Supplier risk owner should review supplier access scope, control responsibilities and evidence of remediation assurance with Dicker Data.

**Source evidence:** “Dicker Data, one of the largest technology distributors in Australia, confirmed that hackers breached its Microsoft Cloud Solution Provider &#40;CSP&#41; management environments and accessed several tenancies…” [Hackers breach Microsoft Cloud Partner environments at Dicker Data](https://www.bleepingcomputer.com/news/security/hackers-breach-microsoft-cloud-partner-environments-at-dicker-data/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a05aa314a345)
- [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-91b1498e9375)
- [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e1c6a0a38ef9)
- [CVE-2026-113805, CVE-2026-113806, CVE-2026-113807: Cloud Inventory / ScanWorkX / Multiple CVEs](https://www.rapid7.com/blog/post/ve-cve-2026-113805-cve-2026-113806-cve-2026-113807-cloud-inventory-scanworkx) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e075e7e39ca8)
- [Storm-3429 uses AOFs and targets Ivanti integration credentials for Microsoft Graph reconnaissance and mailbox access](https://www.microsoft.com/en-us/security/blog/2026/12/22/storm-3429-aofs-targets-ivanti-integration-credentials-microsoft-graph-reconnaissance-mailbox-access/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-929ffc98f1f0)
- [ISC Stormcast For Wednesday, December 23rd, 2026 https://isc.sans.edu/podcastdetail/10230, \(Wed, Dec 23rd\)](https://isc.sans.edu/diary/rss/33652) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-8e485a1889e4)
- [A Valid Signature in the Wrong Zone: DNSSEC Insights From ACM CCS 2026, DNS-OARC 47 and IETF 127](https://unit42.paloaltonetworks.com/dnssec-insights-acm-ccs-2026/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a4f27b69839e)
- [Insurance giant Sompo warns of breach exposing 27.6 million records](https://www.bleepingcomputer.com/news/security/insurance-giant-sompo-warns-of-breach-exposing-276-million-records/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-f3449fcf073e)
- [Alleged ShinyHunters Members, BreachForums Founders Indicted](https://www.darkreading.com/cyberattacks-data-breaches/alleged-shinyhunters-hackers-breachforums-founders-indicted) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a9e7537bd023)
- [Hackers breach Microsoft Cloud Partner environments at Dicker Data](https://www.bleepingcomputer.com/news/security/hackers-breach-microsoft-cloud-partner-environments-at-dicker-data/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-f3f81b378d71)
- [Introducing Autonomous WAF: The attack is in the pattern](https://blog.cloudflare.com/autonomous-waf/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e12c09c1f45a)
- [Zero-Click RCE Chain Opens Devices to Takeover via Google Messages](https://www.darkreading.com/mobile-security/zero-click-rce-chain-devices-takeover-google-messages) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-320c4a6b64f2)
