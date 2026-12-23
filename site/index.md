# GRC Intelligence Report - 2026-12-23
**Generated:** 2026-12-23T19:33:40.137926Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/57c131a4de0da3e1114dd40c12dc2c5e2877d52f/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-23](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation reported within hours of public disclosure, and advisories citing exploitation in the wild, set the review order for owners of internet-facing integration and security appliances this period. A catalog addition based on evidence of active exploitation extends that expectation to the named products, while default administrator credentials and default registration settings leave privileged access dependent on configuration choices. Accountable owners should confirm which affected systems remain unpatched and whether earlier exposure was investigated. [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited); [Trellix HX zero-day exploitation](https://fieldeffect.com/blog/trellix-hx-zero-day-exploitation); [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/23/cisa-adds-four-known-exploited-vulnerabilities-catalog); [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html)

Two further exposures sit outside patch urgency. Compromised third-party scripts on a checkout page show payment card data can be reached through supplier code running in the transaction path, and a flaw reachable by users who view dashboards but cannot edit them shows monitoring platforms are not insulated by limited permissions. Accountable owners should confirm the integrity assurance held for supplier scripts and the role assignments and patch state on monitoring platforms. [DigiCert, Barnes & Noble sites compromised to steal credit cards](https://www.bleepingcomputer.com/news/security/digicert-barnes-and-noble-sites-compromised-to-steal-credit-cards/); [Grafana Patches Critical SQL Expressions Flaw That Could Let Viewers Execute Arbitrary Code](https://thehackernews.com/2026/12/grafana-patches-critical-sql.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Mirth Connect exposes healthcare integration servers through default administrator credentials

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Exploitation reported within hours of public disclosure leaves a narrow window for emergency remediation, so assurance depends on whether affected integration servers were patched, isolated or checked for prior compromise. The accountable owner should confirm which exposed servers remain unpatched and whether earlier activity has been investigated.

**Source evidence:** “At a glance: On December 22, 2026, reported exploitation of CVE-2026-128050, a critical vulnerability affecting Mirth Connect, BridgeLink, and Open Integration Engine. The first observed exploitation occurred less than 13 hours after public disclosure. Threat actors are exploiting default administrator credentials to execute commands on vulnerable healthcare integration servers. Observed activity includes system reconnaissance, credential discovery, and attempted connections to cryptocurrency mining infrastructure.” [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Trellix HX appliances remain exposed after confirmed zero-day exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** An advisory citing exploitation in the wild, following confirmed zero-day exploitation, makes patch verification the deciding assurance question for internet-facing appliances. The accountable owner should confirm that affected HX Primary and HX-DMZ appliances have current patches and that earlier exposure has been investigated.

**Source evidence:** “At a glance: On December 22, 2026, the Canadian Centre for Cyber Security issued an advisory on vulnerabilities in Trellix HX appliances, citing exploitation in the wild. Trellix disclosed the three critical vulnerabilities on December 14, following confirmed zero-day exploitation on December 5. The vulnerabilities allow unauthenticated remote threat actors to execute commands, upload arbitrary files, or access protected information. Internet-facing HX appliances face the greatest exposure. Trellix began releasing patches on December 7 and automated updates on December 12. Organizations using HX Primary and HX-DMZ appliances need to verify patch installation” [Trellix HX zero-day exploitation](https://fieldeffect.com/blog/trellix-hx-zero-day-exploitation)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog expands with four flaws under active exploitation

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** A catalog addition based on evidence of active exploitation changes the review order for owners of the named products, because the entry no longer depends on disclosure alone. The accountable owner should confirm whether affected products are deployed and whether remediation or a documented exception is recorded.

**Source evidence:** “CISA has added four new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-125615 Six Apart Movable Type OS Command Injection Vulnerability CVE-2026-144980 Six Apart Movable Type Observable Discrepancy Vulnerability CVE-2026-156441 Quantum CatDV Server Missing Authentication for Critical Function Vulnerability CVE-2026-156442 Quantum CatDV Server Improper Neutralization of Special Elements used in an SQL Command Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise.” [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/23/cisa-adds-four-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### MongoDB Ops Manager allows unauthenticated attackers to reset privileged account passwords

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** A default registration setting that permits an unauthenticated reset of the most privileged console account undermines the assumption that administrative access is protected by login controls. The accountable owner should confirm which installations allow self-registration and whether authentication coverage for administrative accounts has been reviewed.

**Source evidence:** “A critical flaw in MongoDB Ops Manager lets an attacker without a login set the password of another local user account, including the Global Owner, the management console's most privileged account. MongoDB disclosed the flaw, tracked as CVE-2026-155101, yesterday and says it affects installations that let new users register themselves, a setting the company calls the default.” [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### DigiCert exposes payment card data through compromised third-party scripts

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Compromise of supplier-provided scripts on a checkout page shows that payment card data protection depends on assurance over third-party code running in the transaction path. The accountable owner should confirm which supplier scripts run on checkout pages and what assurance evidence supports their integrity.

**Source evidence:** “Hackers compromised third-party scripts used by companies including DigiCert and Barnes &#38; Noble, planting malicious code that stole payment card data from DigiCert's checkout page…” [DigiCert, Barnes & Noble sites compromised to steal credit cards](https://www.bleepingcomputer.com/news/security/digicert-barnes-and-noble-sites-compromised-to-steal-credit-cards/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Grafana permits code execution by users with the Viewer role

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** A flaw reachable by users who can only view dashboards challenges the assumption that viewing roles carry no server-level risk, which affects how viewing permissions on monitoring platforms are assigned. The accountable owner should confirm which accounts hold the Viewer role and whether the patched version is deployed.

**Source evidence:** “Grafana Labs has patched a critical vulnerability in Grafana, its monitoring and dashboard software, that could crash a server and "could be used to execute arbitrary code as the Grafana process," the company said in an advisory yesterday. The flaw is reachable by any user with the Viewer role, which lets someone view dashboards but not edit them” [Grafana Patches Critical SQL Expressions Flaw That Could Let Viewers Execute Arbitrary Code](https://thehackernews.com/2026/12/grafana-patches-critical-sql.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

## Source Highlights

- [CVE-2026-145459: Apple MobileBackup Zero-Day Exploited](https://socradar.io/blog/cve-2026-145459-apple-mobilebackup-zero-day/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-416e796516aa)
- [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/23/cisa-adds-four-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-c231f62fa340)
- [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a4d4fba3af4d)
- [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-91b1498e9375)
- [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e1c6a0a38ef9)
- [CVE-2026-113805, CVE-2026-113806, CVE-2026-113807: Cloud Inventory / ScanWorkX / Multiple CVEs](https://www.rapid7.com/blog/post/ve-cve-2026-113805-cve-2026-113806-cve-2026-113807-cloud-inventory-scanworkx) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e075e7e39ca8)
- [W3C resets all account passwords after hackers breach its systems](https://www.bleepingcomputer.com/news/security/w3c-resets-all-account-passwords-after-hackers-breach-its-systems/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-fd56b5cbea44)
- [DigiCert, Barnes & Noble sites compromised to steal credit cards](https://www.bleepingcomputer.com/news/security/digicert-barnes-and-noble-sites-compromised-to-steal-credit-cards/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-789d5377403f)
- ['SyncPress' Campaign Kicks Off WordPress Attackapalooza](https://www.darkreading.com/application-security/syncpress-campaign-wordpress-attackapalooza) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-f23dc8a2ef45)
- [New WA Sync Malware Steals WhatsApp Web Sessions, Browser Cookies, and Saved Passwords](https://thehackernews.com/2026/12/new-wa-sync-malware-steals-whatsapp-web.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-b3c8df720cee)
- [Trellix HX zero-day exploitation](https://fieldeffect.com/blog/trellix-hx-zero-day-exploitation) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-97e96ab0f76b)
- [Grafana Patches Critical SQL Expressions Flaw That Could Let Viewers Execute Arbitrary Code](https://thehackernews.com/2026/12/grafana-patches-critical-sql.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-4664bbacdfcd)
