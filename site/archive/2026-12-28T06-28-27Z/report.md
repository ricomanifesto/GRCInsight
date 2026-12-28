# GRC Intelligence Report - 2026-12-28
**Generated:** 2026-12-28T06:28:27.979337Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/771247d78c629b75f2984f3e2631e20beadf767d/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-28](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 43
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Control owners face three supplier and exploitation events this period: Halo took its hosted PSA platform offline after a no-login exploit for HaloPSA went public, CISA added vulnerabilities to its KEV catalog citing active exploitation, and Rewst Classic instructed users to rotate passwords and API keys after unauthorized access. These events shift assurance toward supplier-hosted access, credential rotation and exposure checks. Accountable owners should confirm affected platform scope, containment evidence and the status of emergency remediation or rotation. [Halo Takes Its Entire Hosted PSA Platform Offline After a No-Login Exploit for HaloPSA Goes Public](https://thehackernews.com/2026/12/halo-takes-its-entire-hosted-psa.html); [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html); [Rewst Classic US security incident](https://fieldeffect.com/blog/rewst-classic-us-security-incident)

AI workspace and product configuration risks also need assurance: Vibe sandboxes may have held customer source code after an intruder accessed a limited number, while Apache ActiveMQ Classic and the Cacti network monitoring tool have flaws that depend on deployment conditions. Accountable owners should confirm sandbox permission boundaries, the relevant deployment conditions and remediation evidence. [Intruder Breached Mistral AI's Vibe Sandboxes, Exposure of Customer Code and Secrets Unresolved](https://thehackernews.com/2026/12/intruder-breached-mistral-ais-vibe.html); [Critical Apache ActiveMQ Flaw Allows Unauthenticated RCE on Brokers with WebSockets Enabled](https://thehackernews.com/2026/12/critical-apache-activemq-flaw-allows.html); [Critical Cacti Flaw Lets Attackers Create Admin Accounts Without Logging In on Some Nginx Setups](https://thehackernews.com/2026/12/critical-cacti-flaw-lets-attackers.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### HaloPSA takes hosted PSA platform offline after public exploit

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The offline withdrawal of a hosted platform makes supplier-side exploitation an availability and assurance event, not only a vulnerability event. The accountable owner should confirm the affected client work, the platform status and the evidence available from the offline period.

**Source evidence:** “Attackers can run code on HaloPSA servers without signing in by using an exploit chain published yesterday that includes working proof-of-concept code, according to the researcher who developed it and the security companies that reviewed his code. HaloPSA is a platform that managed service providers &#40;MSPs&#41; and IT teams use to manage support tickets, billing, and client work, and its servers can…” [Halo Takes Its Entire Hosted PSA Platform Offline After a No-Login Exploit for HaloPSA Goes Public](https://thehackernews.com/2026/12/halo-takes-its-entire-hosted-psa.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Quantum CatDV Server enters KEV catalog after active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The KEV listing gives control owners a clear exploitation signal for emergency remediation and exposure checks. The accountable owner should confirm whether Quantum CatDV Server is deployed, the emergency patch or mitigation status and any pre-patch compromise review.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Wednesday added four vulnerabilities impacting Six Apart Movable Type and Quantum CatDV Server to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation.” [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Rewst Classic triggers credential rotation across client integrations

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** The event places supplier-held integration credentials and client environment access under review even though credential theft or downstream customer compromise remains unconfirmed. The accountable owner should confirm the rotation scope, audit log review evidence and the supplier's assurance on client environment access.

**Source evidence:** “At a glance: On December 26, 2026, Rewst identified and blocked unauthorized access to the US instance of Rewst Classic, an automation platform used by managed service providers &#40;MSPs&#41; to run workflows across client environments. Rewst instructed Rewst Classic users to rotate all passwords and API keys associated with their integrations, including secrets stored in organization variables, and review audit logs from December 26 onward. Credentials stored in Rewst Classic may provide access to Microsoft 365 tenants, remote monitoring and management &#40;RMM&#41; platforms, and documentation tools. Rewst has not confirmed credential theft or downstream customer compromise.” [Rewst Classic US security incident](https://fieldeffect.com/blog/rewst-classic-us-security-incident)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Vibe sandboxes may expose customer source code after intrusion

**Review priority:** High · AI and agentic governance · Owner: AI systems and security governance owner

**Why it matters:** The event puts AI assistant workspace isolation and customer code handling in scope for assurance because affected sandboxes may have held source code from customer repositories. The accountable owner should confirm sandbox permission boundaries, the record of affected workspaces and the supplier's notification evidence.

**Source evidence:** “An unidentified intruder accessed a limited number of Vibe sandboxes in early November, the French company Mistral AI told affected customers in an email last week. The sandboxes are temporary cloud workspaces where its Vibe assistant runs coding and office tasks. Depending on the task, an affected sandbox may have held a customer's source code from GitHub repositories, files uploaded to Vibe…” [Intruder Breached Mistral AI's Vibe Sandboxes, Exposure of Customer Code and Secrets Unresolved](https://thehackernews.com/2026/12/intruder-breached-mistral-ais-vibe.html)

**Evidence to request:** Agent and tool permission scope, untrusted-context isolation checks, model or skill provenance records and pre-deployment evaluation results.

**Decision trigger:** If an unguarded tool path, unverified model dependency or evaluation gap applies, restrict permissions or hold deployment until remediated; otherwise retain the review evidence.

**Reference controls:** ISO/IEC 42001:2023 A.6 (AI system lifecycle), A.8 (information for interested parties), A.9 (use of AI systems); NIST AI RMF 1.0 GOVERN 1, MAP 3, MEASURE 2, MANAGE 2; OWASP Top 10 for LLM and Agentic Applications; MITRE ATLAS

### Apache ActiveMQ Classic allows code execution without login on reachable brokers

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** The flaw makes deployment configuration a key assurance condition because only installations with a WebSocket connector enabled and reachable are within the described exposure. The accountable owner should confirm connector exposure, installed versions against the fixed releases and remediation evidence.

**Source evidence:** “A critical flaw in the Apache ActiveMQ Classic message broker can allow an attacker to run code without logging in on any installation that keeps a WebSocket connector enabled and reachable. The fixed releases, 5.19.13 and 6.4.1, were already out when Apache disclosed the flaw over the weekend, alongside 11 advisories for Apache Airflow provider packages.” [Critical Apache ActiveMQ Flaw Allows Unauthenticated RCE on Brokers with WebSockets Enabled](https://thehackernews.com/2026/12/critical-apache-activemq-flaw-allows.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Cacti network monitoring tool allows permanent administrator account creation without login

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** The bypass turns a web server configuration detail into an account-integrity risk because an unauthenticated party can create a permanent administrator account where the described nginx condition exists. The accountable owner should confirm deployed versions, nginx handling of PHP-FPM requests and evidence of administrative account review.

**Source evidence:** “A critical flaw in the Cacti network monitoring tool lets someone with no login create a permanent administrator account, a researcher has found. The bypass works only where nginx hands requests to PHP-FPM without first checking that the requested file exists.” [Critical Cacti Flaw Lets Attackers Create Admin Accounts Without Logging In on Some Nginx Setups](https://thehackernews.com/2026/12/critical-cacti-flaw-lets-attackers.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

## Source Highlights

- [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-ce0a01345b9e)
- [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-345cdcb168dd)
- [Vim Flaw Can Run Commands When Users Open a Text File Despite Strict Modeline Checks](https://thehackernews.com/2026/12/vim-flaw-can-run-commands-when-users.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-a7016433e97b)
- [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-959925edd58a)
- [Critical Cacti Flaw Lets Attackers Create Admin Accounts Without Logging In on Some Nginx Setups](https://thehackernews.com/2026/12/critical-cacti-flaw-lets-attackers.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-fe5e5d7699d5)
- [Intruder Breached Mistral AI's Vibe Sandboxes, Exposure of Customer Code and Secrets Unresolved](https://thehackernews.com/2026/12/intruder-breached-mistral-ais-vibe.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-c9236509423e)
- [Critical Apache ActiveMQ Flaw Allows Unauthenticated RCE on Brokers with WebSockets Enabled](https://thehackernews.com/2026/12/critical-apache-activemq-flaw-allows.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-7554ecbe47e3)
- [Halo Takes Its Entire Hosted PSA Platform Offline After a No-Login Exploit for HaloPSA Goes Public](https://thehackernews.com/2026/12/halo-takes-its-entire-hosted-psa.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-6b6899539012)
- [Halo2Shell could compromise Windows servers](https://fieldeffect.com/blog/halo2shell-could-compromise-windows-servers) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-c8493ceb2b90)
- [Rewst Classic US security incident](https://fieldeffect.com/blog/rewst-classic-us-security-incident) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-18af89c29233)
- [Vodafone data breach exposes banking details of some UK customers](https://www.bleepingcomputer.com/news/security/vodafone-data-breach-exposes-banking-details-of-some-uk-customers/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-38569d1f2dc8)
- [Rogers warns of data breach impacting internet and TV customers](https://www.bleepingcomputer.com/news/security/rogers-warns-of-data-breach-impacting-internet-and-tv-customers/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-28/#reporting-f3a6a4f5a1c8)
