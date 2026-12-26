# GRC Intelligence Report - 2026-12-26
**Generated:** 2026-12-26T15:20:25.473474Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/f238c706612c08d85129d30544f6b2843f4cee94/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-26](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 42
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation and incomplete remediation coverage set this period's review priority. Multiple vulnerabilities impacting Trellix HX appliances have come under active exploitation, European cybersecurity agencies have warned, and CISA added four vulnerabilities impacting Six Apart Movable Type and Quantum CatDV Server to its Known Exploited Vulnerabilities catalog, citing evidence of active exploitation. The official Adminer Docker image also still ships a version its maintainer identifies as affected. Vulnerability, platform and incident response owners should confirm exposed-asset scope, mitigation status and evidence that remediation reached deployed artifacts rather than releases alone. [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html); [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html); [Adminer Fixes Critical Pre-Auth RCE Flaw, But Official Docker Image Still Ships Vulnerable Version](https://thehackernews.com/2026/12/adminer-fixes-critical-pre-auth-rce.html)

Third-party and data assurance evidence is the second theme. Google security researchers discovered a backdoor planted a year ago in Debian's Anacron packages, and an Australian fashion retailer disclosed that more than 32,000 customers may have had their credit card information stolen through a skimmer on its checkout page. An iOS certificate flaw fixed by Apple showed a gap between reported behavior and the advisory that accompanied the fix, which described only a risk of traffic interception. Supplier, data and risk owners should confirm remediation assurance from suppliers and the exposure assessments recorded for the data involved. [Google finds year-old Anacron backdoor affecting Debian, Ubuntu, Kali Linux](https://www.bleepingcomputer.com/news/security/google-finds-year-old-anacron-backdoor-affecting-debian-ubuntu-kali-linux/); [WebRTC Skimmer May Have Stolen 32,000+ Supré Customers’ Credit Card Data](https://thehackernews.com/2026/12/webrtc-skimmer-may-have-stolen-32000.html); [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Trellix HX appliances face active exploitation of critical flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation turns the assurance question from patch availability to whether exposed appliances were identified and pre-patch exposure was checked. Vulnerability, platform and incident response owners should confirm exposed-asset scope, mitigation status and service-restart verification.

**Source evidence:** “Multiple security vulnerabilities impacting Trellix HX appliances have come under active exploitation, European cybersecurity agencies have warned. The three critical-severity security flaws are listed below - CVE-2026-107101 &#40;CVSS score: 9.2&#41; - An authentication bypass via host header injection vulnerability that could allow an attacker to gain access to protected information.” [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Quantum CatDV Server enters Known Exploited Vulnerabilities catalog over active exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** A catalog entry citing evidence of active exploitation moves the review question from whether a fix exists to whether affected deployments were located. Vulnerability and asset owners should confirm affected-asset inventory, installed versions and remediation status for the listed products.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Wednesday added four vulnerabilities impacting Six Apart Movable Type and Quantum CatDV Server to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation.” [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Adminer update leaves the official Docker image vulnerable as it ships

**Review priority:** Medium · Change management · Owner: Change and service owners

**Why it matters:** Remediation that stops at a new release does not cover deployments built from images that still carry the flaw, so change records can show a fix while exposure remains. Change and service owners should confirm change approval, rollout coverage, post-change validation and rollback ownership for images in use.

**Source evidence:** “Adminer has released version 6.3.4 to close a critical flaw that allowed a visitor without an account to run code on the web server via the login page. The attack goes through the database management tool's PostgreSQL connection code. Its maintainer rates the flaw 9.8 out of 10 in a security advisory published today and says the official Docker image is affected as it ships.” [Adminer Fixes Critical Pre-Auth RCE Flaw, But Official Docker Image Still Ships Vulnerable Version](https://thehackernews.com/2026/12/adminer-fixes-critical-pre-auth-rce.html)

**Evidence to request:** Change approval, rollout coverage, post-change validation and rollback ownership.

**Decision trigger:** If validation or recovery evidence is missing, resolve that gap before relying on the change.

**Reference controls:** ISO/IEC 27001:2022 A.8.32 (change management); NIST CSF 2.0 PR.PS (platform security)

### Debian's Anacron packages conceal a backdoor planted a year ago

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A backdoor that persisted for a year in distribution packages shows package and build integrity cannot be assumed from a trusted source name. Supplier risk owners should confirm supplier access scope, control responsibilities and evidence of remediation assurance for the packages in use.

**Source evidence:** “Google security researchers discovered a backdoor planted a year ago in Debian's Anacron packages that could let threat actors with limited access to a Linux system elevate their privileges to root…” [Google finds year-old Anacron backdoor affecting Debian, Ubuntu, Kali Linux](https://www.bleepingcomputer.com/news/security/google-finds-year-old-anacron-backdoor-affecting-debian-ubuntu-kali-linux/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Australian fashion retailer Supré discloses potential card data exposure for 32,000 customers

**Review priority:** High · Data protection · Owner: Data and privacy owners

**Why it matters:** A skimmer present on a checkout page from November 10 until December 24, 2026 shows payment data protection depends on monitoring web-facing code, not only controls inside payment systems. Data and privacy owners should confirm the data inventory, access restrictions and audit logs for checkout components and the documented exposure assessment.

**Source evidence:** “Australian fashion retailer Supré has disclosed that more than 32,000 customers may have had their credit card information stolen by threat actors as part of a skimming attack that recently came to light. According to ABC News, the skimmer was present on the retailer's checkout page from November 10 until December 24, 2026.” [WebRTC Skimmer May Have Stolen 32,000+ Supré Customers’ Credit Card Data](https://thehackernews.com/2026/12/webrtc-skimmer-may-have-stolen-32000.html)

**Evidence to request:** Data inventory, access restrictions, audit logs and a documented exposure assessment.

**Decision trigger:** If relevant data is exposed to the reported access path, decide which protection or access change is needed.

**Reference controls:** ISO/IEC 27001:2022 A.5.34 (privacy and protection of PII), A.8.12 (data leakage prevention), A.8.24 (use of cryptography); NIST CSF 2.0 PR.DS (data security)

### A certificate flaw in iOS weakens reliance on advisory descriptions of risk

**Review priority:** Medium · Governance and accountability · Owner: Risk and control owners

**Why it matters:** When an advisory describes a narrower risk than the reported behavior, prioritization based on advisory descriptions can leave the larger exposure unaddressed. Risk and control owners should confirm the affected assumption, accountable owner and a recorded decision to act or accept risk.

**Source evidence:** “A certificate flaw in iOS let a nearby attacker pose as an iPhone's owner via AirDrop and push a file that opened without a tap, even on phones set to receive only from contacts, security firm Calif reported yesterday. Apple fixed the flaw, tracked as CVE-2026-114015, on Monday in iOS 27.3.1. The advisory that accompanied the fix described only a risk of traffic interception.” [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html)

**Evidence to request:** The affected assumption, accountable owner and a recorded decision to act or accept risk.

**Decision trigger:** If an assumption no longer holds, record an accountable decision to change the control or accept the resulting uncertainty.

**Reference controls:** ISO/IEC 27001:2022 A.5.1 (policies for information security), A.5.2 (roles and responsibilities); NIST CSF 2.0 GV.RR (roles, responsibilities and authorities), GV.OV (oversight)

## Source Highlights

- [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-ce0a01345b9e)
- [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-345cdcb168dd)
- [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-959925edd58a)
- [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-a4d4fba3af4d)
- [Kali Linux 2026.4 released with 5 new tools, GNOME 51](https://www.bleepingcomputer.com/news/security/kali-linux-20264-released-with-5-new-tools-gnome-51/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-d2c15a6e4daa)
- [Nexi Breach Exposes Card Data From About 42,000 Transactions, Including Some CVVs](https://thehackernews.com/2026/12/nexi-breach-exposes-card-data-from.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-e2f7fc1710f0)
- [WebRTC Skimmer May Have Stolen 32,000+ Supré Customers’ Credit Card Data](https://thehackernews.com/2026/12/webrtc-skimmer-may-have-stolen-32000.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-ae7e46dbea82)
- [INTERPOL-Led Cyber Fraud Operation Seizes $142 Million, Identifies 5,760 Suspects](https://thehackernews.com/2026/12/interpol-led-cyber-fraud-operation.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-b1b86a7fbec9)
- [Attacker Abuses University’s Firewall in WordPress Campaign That Scanned Over 351,000 Sites](https://thehackernews.com/2026/12/attacker-abuses-universitys-firewall-in.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-b06e0d093626)
- [Hackers Exploit Coinbase Deposit Processing Bug to Steal Corporate Funds](https://thehackernews.com/2026/12/hackers-exploit-coinbase-deposit.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-29356c40f4d4)
- [Adminer Fixes Critical Pre-Auth RCE Flaw, But Official Docker Image Still Ships Vulnerable Version](https://thehackernews.com/2026/12/adminer-fixes-critical-pre-auth-rce.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-6db379bbc81e)
- [Google finds year-old Anacron backdoor affecting Debian, Ubuntu, Kali Linux](https://www.bleepingcomputer.com/news/security/google-finds-year-old-anacron-backdoor-affecting-debian-ubuntu-kali-linux/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-26/#reporting-e20a35b45bf7)
