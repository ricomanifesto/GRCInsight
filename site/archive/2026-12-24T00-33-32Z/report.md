# GRC Intelligence Report - 2026-12-24
**Generated:** 2026-12-24T00:33:32.012256Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/02142e1304042f111ac53aeff4e5a87f96885aa4/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-24](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation dominates the review order for control owners this period. Exploitation of a critical Mirth Connect vulnerability affecting Mirth Connect, BridgeLink and Open Integration Engine was reported less than 13 hours after public disclosure, with default administrator credentials used to execute commands on healthcare integration servers. Separately, CISA added four vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog based on evidence of active exploitation, describing them as a frequent attack vector and posing significant risks to the federal enterprise. Accountable owners should verify emergency remediation, service restart checks and pre-patch exposure review for the named products. [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited); [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/23/cisa-adds-four-known-exploited-vulnerabilities-catalog)

Identity and supplier dependencies also shifted this period. A critical MongoDB Ops Manager flaw lets an attacker without a login set the password of another local user account, including the Global Owner, in installations that let new users register themselves, which the company calls the default. Casio confirmed that a data breach at its third-party service provider Yotpo exposed information belonging to its customers, and third-party scripts used by companies including DigiCert and Barnes &#38; Noble were compromised to steal payment card data from DigiCert's checkout page. A critical Node.js flaw lets unauthenticated attackers crash applications and, under specific conditions, run code. Owners should confirm access scope, supplier assurance evidence and patch validation for the affected products. [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html); [Casio says Yotpo breach exposed 1.35 million customer records](https://www.bleepingcomputer.com/news/security/casio-says-yotpo-breach-exposed-135-million-customer-records/); [DigiCert, Barnes & Noble sites compromised to steal credit cards](https://www.bleepingcomputer.com/news/security/digicert-barnes-and-noble-sites-compromised-to-steal-credit-cards/); [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Mirth Connect faces reported exploitation less than 13 hours after public disclosure

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The reported exploitation affects healthcare integration servers and involves default administrator credentials, which makes emergency remediation and pre-patch compromise review a control priority. The accountable owner should confirm exposed-asset scope, emergency patch or mitigation status and service-restart verification.

**Source evidence:** “On December 22, 2026, reported exploitation of CVE-2026-128050, a critical vulnerability affecting Mirth Connect, BridgeLink, and Open Integration Engine. The first observed exploitation occurred less than 13 hours after public disclosure. Threat actors are exploiting default administrator credentials to execute commands on vulnerable healthcare integration servers. Observed activity includes system reconnaissance, credential discovery, and attempted connections to cryptocurrency mining infrastructure. Mirth Connect versions earlier than 4.7.0, BridgeLink versions earlier than 26.3.1, and Open Integration Engine versions 4.6.0 and earlier are affected.” [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog adds four vulnerabilities on active exploitation evidence

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The catalog addition gives control owners a named basis for reviewing emergency remediation and asset exposure, and the source describes the vulnerability types as a frequent attack vector and significant risks to the federal enterprise. The accountable owner should confirm affected-asset inventory, remediation status and exception ownership for the listed products.

**Source evidence:** “CISA has added four new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-125615 Six Apart Movable Type OS Command Injection Vulnerability CVE-2026-144980 Six Apart Movable Type Observable Discrepancy Vulnerability CVE-2026-156441 Quantum CatDV Server Missing Authentication for Critical Function Vulnerability CVE-2026-156442 Quantum CatDV Server Improper Neutralization of Special Elements used in an SQL Command Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise.” [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/23/cisa-adds-four-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### MongoDB Ops Manager lets attackers without a login set privileged account passwords

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** The flaw affects installations that let new users register themselves, a setting the company calls the default, and it can reach the Global Owner account. The accountable owner should confirm whether installations let new users register themselves, review privileged account password reset evidence and assess account revocation coverage.

**Source evidence:** “A critical flaw in MongoDB Ops Manager lets an attacker without a login set the password of another local user account, including the Global Owner, the management console's most privileged account. MongoDB disclosed the flaw, tracked as CVE-2026-155101, yesterday and says it affects installations that let new users register themselves, a setting the company calls the default.” [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Third-party service provider Yotpo exposes customer information in data breach

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** The breach sits with a third-party service provider and involves customer information, so supplier assurance and data handling evidence are the immediate control questions. The accountable owner should confirm the supplier's access scope, control responsibilities and evidence of remediation assurance.

**Source evidence:** “Casio confirmed that a data breach at its third-party service provider Yotpo exposed information belonging to its customers…” [Casio says Yotpo breach exposed 1.35 million customer records](https://www.bleepingcomputer.com/news/security/casio-says-yotpo-breach-exposed-135-million-customer-records/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Third-party scripts expose payment card data on DigiCert checkout page

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Malicious code in third-party scripts stole payment card data from a checkout page, which puts data protection and supplier script assurance in scope. The accountable owner should confirm script inventory, data access restrictions and audit log coverage for customer payment pages.

**Source evidence:** “Hackers compromised third-party scripts used by companies including DigiCert and Barnes &#38; Noble, planting malicious code that stole payment card data from DigiCert's checkout page…” [DigiCert, Barnes & Noble sites compromised to steal credit cards](https://www.bleepingcomputer.com/news/security/digicert-barnes-and-noble-sites-compromised-to-steal-credit-cards/)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Node.js flaw lets unauthenticated attackers crash apps and run code under specific conditions

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** The flaw lets unauthenticated attackers crash Node.js apps and, under specific conditions, run code, which makes patch validation and asset visibility the relevant control questions. The accountable owner should confirm affected-asset inventory, installed versions and remediation status for applications that use Node.js.

**Source evidence:** “CVE-2026-143945 lets unauthenticated attackers crash Node.js apps and, under specific conditions, run code. Learn how to find, patch, and protect affected apps.” [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

## Source Highlights

- [CVE-2026-145459: Apple MobileBackup Zero-Day Exploited](https://socradar.io/blog/cve-2026-145459-apple-mobilebackup-zero-day/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-416e796516aa)
- [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/23/cisa-adds-four-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-c231f62fa340)
- [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-a4d4fba3af4d)
- [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-91b1498e9375)
- [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-e1c6a0a38ef9)
- [2026 Wrapped: Unit 42 Insights Edition](https://unit42.paloaltonetworks.com/2026-insights-wrapped/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-244cc95ac6cd)
- [Casio says Yotpo breach exposed 1.35 million customer records](https://www.bleepingcomputer.com/news/security/casio-says-yotpo-breach-exposed-135-million-customer-records/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-8d6fb431b677)
- [Australian agencies pause online services over holidays to thwart hackers](https://www.bleepingcomputer.com/news/security/australian-agencies-pause-online-services-over-holidays-to-thwart-hackers/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-fbf40d3e5166)
- [Carnegie Mellon, Duke Face AI-Assisted Cyberattacks](https://www.darkreading.com/cyberattacks-data-breaches/carnegie-mellon-duke-ai-assisted-cyberattacks) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-9fad54396b72)
- [Anthropic Says Open-Source Maintainers Patched 21,337 Flaws Found by Its AI Scanner](https://thehackernews.com/2026/12/anthropic-says-open-source-maintainers.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-97dd3880847a)
- [W3C resets all account passwords after hackers breach its systems](https://www.bleepingcomputer.com/news/security/w3c-resets-all-account-passwords-after-hackers-breach-its-systems/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-fd56b5cbea44)
- [DigiCert, Barnes & Noble sites compromised to steal credit cards](https://www.bleepingcomputer.com/news/security/digicert-barnes-and-noble-sites-compromised-to-steal-credit-cards/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-24/#reporting-789d5377403f)
