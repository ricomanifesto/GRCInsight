# GRC Intelligence Report - 2026-12-27
**Generated:** 2026-12-27T13:13:24.592855Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://sentrydigest.ricomanifesto.com/feed.xml)
**Source Issue:** [SentryDigest 2026-12-27](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 42
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of vendor products dominates this period for control owners: European cybersecurity agencies have warned that Trellix HX appliances are under active exploitation, and a U.S. agency added vulnerabilities affecting Quantum CatDV Server and Six Apart Movable Type to its Known Exploited Vulnerabilities catalog. Both events shift the review from patch scheduling to confirming exposed asset scope, emergency mitigations and whether pre-patch compromise has been checked. Evidence of active exploitation makes these the first review priority, with asset owners confirming remediation status. [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html); [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html)

Payment data exposure and detection quality continue to drive assurance questions. Two organizations disclosed card data compromises: an Italian payments group reported unauthorized access to payment transaction data including card details, and an Australian fashion retailer reported a skimmer on its checkout page affecting more than 32,000 customers. A Florida healthcare system confirmed an AI-powered attack forced IT systems offline, and a fix for an iOS certificate flaw arrived with an advisory that described only traffic interception risk. Taken together, these events test whether data inventories, detection coverage, incident ownership and advisory validation are evidenced rather than assumed. [Nexi Breach Exposes Card Data From About 42,000 Transactions, Including Some CVVs](https://thehackernews.com/2026/12/nexi-breach-exposes-card-data-from.html); [WebRTC Skimmer May Have Stolen 32,000+ Supré Customers’ Credit Card Data](https://thehackernews.com/2026/12/webrtc-skimmer-may-have-stolen-32000.html); [Orlando Health confirms disruption caused by AI-powered ARTEX cyberattack](https://www.bleepingcomputer.com/news/security/orlando-health-confirms-ai-powered-artex-cyberattack/); [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Trellix HX appliances face active exploitation flagged by European cybersecurity agencies

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of security appliances moves the question from scheduled patching to whether exposure was bounded and whether protected information was at risk before mitigation. The accountable owner should confirm exposed asset scope, emergency mitigation status, and whether a pre-patch compromise review has been completed.

**Source evidence:** “Multiple security vulnerabilities impacting Trellix HX appliances have come under active exploitation, European cybersecurity agencies have warned. The three critical-severity security flaws are listed below - CVE-2026-107101 &#40;CVSS score: 9.2&#41; - An authentication bypass via host header injection vulnerability that could allow an attacker to gain access to protected information.” [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Quantum CatDV Server enters the KEV catalog on evidence of active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** A Known Exploited Vulnerabilities listing gives vulnerability and asset owners a documented basis for reviewing remediation ahead of other backlog items, but only if the affected products are located in the estate. The accountable owner should confirm installed versions, emergency mitigation status, and whether an exception owner is recorded for any remaining exposure.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Wednesday added four vulnerabilities impacting Six Apart Movable Type and Quantum CatDV Server to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation.” [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Italian payments group Nexi reports unauthorized access to payment transaction data

**Review priority:** Medium · Data protection · Owner: Data and privacy owners

**Why it matters:** Unauthorized access to payment transaction data, including card details, shows that data protection assurance depends on detecting access to transaction systems rather than assuming boundary controls hold. The accountable owner should confirm the data inventory for transaction records, access restrictions, audit logging, and a documented exposure assessment covering affected customers.

**Source evidence:** “Italian payments group Nexi has disclosed that it detected unauthorized access to its systems, allowing the attackers to harvest sensitive payment transaction data from a "limited number" of customers. The incident, which it detected on December 10, 2026, allowed unknown attackers to steal certain payment transaction data, including card details.” [Nexi Breach Exposes Card Data From About 42,000 Transactions, Including Some CVVs](https://thehackernews.com/2026/12/nexi-breach-exposes-card-data-from.html)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### Australian fashion retailer Supré reports a checkout page skimmer affecting 32,000 customers

**Review priority:** Medium · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** A skimmer that stayed on a checkout page across an extended period shows that payment page integrity depends on detection coverage rather than periodic review alone. The accountable owner should confirm the telemetry that would reveal unexpected checkout page changes, alert routing, and the investigation record for the affected period.

**Source evidence:** “Australian fashion retailer Supré has disclosed that more than 32,000 customers may have had their credit card information stolen by threat actors as part of a skimming attack that recently came to light. According to ABC News, the skimmer was present on the retailer's checkout page from November 10 until December 24, 2026.” [WebRTC Skimmer May Have Stolen 32,000+ Supré Customers’ Credit Card Data](https://thehackernews.com/2026/12/webrtc-skimmer-may-have-stolen-32000.html)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

### Florida healthcare system Orlando Health confirms AI-powered ARTEX attack forced systems offline

**Review priority:** Medium · Incident response · Owner: Incident response lead

**Why it matters:** An incident that forces a healthcare organization to take IT systems offline tests whether containment, communications and evidence preservation hold end to end. The accountable owner should confirm containment responsibilities, retained logs, and the most recent response exercise.

**Source evidence:** “Florida healthcare system Orlando Health has confirmed that it's recent disruptions were caused by an ARTEX AI-powered cyberattack that forced the organization to take IT systems offline” [Orlando Health confirms disruption caused by AI-powered ARTEX cyberattack](https://www.bleepingcomputer.com/news/security/orlando-health-confirms-ai-powered-artex-cyberattack/)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### iOS 27.3.1 closes a certificate flaw an advisory described only as traffic interception risk

**Review priority:** Medium · Governance and accountability · Owner: Risk and control owners

**Why it matters:** Assurance that relies on vendor advisories to triage exposure can lag the reported impact, since the advisory accompanying the fix described only traffic interception while independent research described a file opening without a tap. The accountable owner should confirm how advisory severity is validated and whether affected mobile versions have been verified across the estate.

**Source evidence:** “A certificate flaw in iOS let a nearby attacker pose as an iPhone's owner via AirDrop and push a file that opened without a tap, even on phones set to receive only from contacts, security firm Calif reported yesterday. Apple fixed the flaw, tracked as CVE-2026-114015, on Monday in iOS 27.3.1. The advisory that accompanied the fix described only a risk of traffic interception.” [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html)

**Evidence to request:** The affected assumption, accountable owner and a recorded decision to act or accept risk.

**Decision trigger:** If an assumption no longer holds, record an accountable decision to change the control or accept the resulting uncertainty.

**Reference controls:** ISO/IEC 27001:2022 A.5.1 (policies for information security), A.5.2 (roles and responsibilities); NIST CSF 2.0 GV.RR (roles, responsibilities and authorities), GV.OV (oversight)

## Source Highlights

- [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-ce0a01345b9e)
- [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-345cdcb168dd)
- [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-959925edd58a)
- [Wireshark 5.0.1 Released, \(Sun, Dec 27th\)](https://isc.sans.edu/diary/rss/33656) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-a92b9aedac3d)
- [Orlando Health confirms disruption caused by AI-powered ARTEX cyberattack](https://www.bleepingcomputer.com/news/security/orlando-health-confirms-ai-powered-artex-cyberattack/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-d83bcec0872d)
- [Coinbase confirms Christmas Day exploit after $80 million in crypto withdrawals](https://www.bleepingcomputer.com/news/security/coinbase-confirms-christmas-day-exploit-after-80-million-in-crypto-withdrawals/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-a5074d175fa4)
- [Kali Linux 2026.4 released with 5 new tools, GNOME 51](https://www.bleepingcomputer.com/news/security/kali-linux-20264-released-with-5-new-tools-gnome-51/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-d2c15a6e4daa)
- [Nexi Breach Exposes Card Data From About 42,000 Transactions, Including Some CVVs](https://thehackernews.com/2026/12/nexi-breach-exposes-card-data-from.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-e2f7fc1710f0)
- [WebRTC Skimmer May Have Stolen 32,000+ Supré Customers’ Credit Card Data](https://thehackernews.com/2026/12/webrtc-skimmer-may-have-stolen-32000.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-ae7e46dbea82)
- [INTERPOL-Led Cyber Fraud Operation Seizes $142 Million, Identifies 5,760 Suspects](https://thehackernews.com/2026/12/interpol-led-cyber-fraud-operation.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-b1b86a7fbec9)
- [Attacker Abuses University’s Firewall in WordPress Campaign That Scanned Over 351,000 Sites](https://thehackernews.com/2026/12/attacker-abuses-universitys-firewall-in.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-b06e0d093626)
- [Hackers Exploit Coinbase Deposit Processing Bug to Steal Corporate Funds](https://thehackernews.com/2026/12/hackers-exploit-coinbase-deposit.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-27/#reporting-29356c40f4d4)
