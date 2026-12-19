# GRC Intelligence Report - 2026-12-19
**Generated:** 2026-12-19T09:20:12.834548Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/e35a56a11826d2628be4c51bd8df0f37814cbca4/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-19](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA added 10 vulnerabilities to its Known Exploited Vulnerabilities catalog based on active exploitation, including multiple Mitel MiCollab and Acronis Backup flaws, while Cisco and Barracuda edge device vulnerabilities and a SonicWall SMA 1000 authentication bypass also show confirmed or suspected in-the-wild exploitation. These developments require control owners to verify emergency patching, compensating mitigations, service-restart validation, and pre-patch compromise checks across affected internet-facing and remote-access appliances. [CISA Adds 10 Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/18/cisa-adds-10-known-exploited-vulnerabilities-catalog); [Max-Severity Cisco, Barracuda Edge Device Flaws Under Attack](https://www.darkreading.com/perimeter/max-severity-cisco-barracuda-edge-device-flaws-under-attack)

A Quest Diagnostics breach exposed personal and medical data of 2.45 million individuals, and a 1Password browser extension side-channel in default configuration leaks vault data to any visited site when unlocked. Separately, a Linux kernel TCP flaw reachable over ordinary connections has had a fix available since October. Data and privacy owners should assess exposure scope and configuration hardening, while vulnerability owners should confirm kernel patch deployment across affected assets. [Google Finds New Way to Trigger Critical Linux Kernel Flaw Without Multipath TCP](https://thehackernews.com/2026/12/google-finds-new-way-to-trigger.html)

Scope: 3 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities Catalog adds 10 actively exploited flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation across multiple vendor products requires immediate verification of emergency patching or compensating mitigations. Control owners should confirm exposed-asset scope, emergency patch status, service-restart verification, and pre-patch compromise checks for affected Mitel MiCollab, MiVoice, and Acronis Backup deployments.

**Source evidence:** “CISA has added 10 new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-146857 Mitel MiCollab SQL Injection Vulnerability CVE-2026-146859 Mitel MiCollab OS Command Injection Vulnerability CVE-2026-146868 Mitel MiCollab and MiVoice Unrestricted Upload of File with Dangerous Type Vulnerability CVE-2026-146879 Mitel MiCollab Use of Hard-coded Credentials Vulnerability CVE-2026-146888 Mitel MiCollab OS Command Injection Vulnerability CVE-2026-152070 Acronis Backup Improper Authorization Vulnerability CVE-2026-152079 Acronis Backup OS Command Injection Vulnerability CVE-2026-155111 Mitel MiCollab OS Command Injection” [CISA Adds 10 Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/18/cisa-adds-10-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Cisco Barracuda edge device flaws listed in KEV catalog under active attack

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Max-severity edge device vulnerabilities in the KEV catalog demand emergency remediation for internet-facing appliances. Control owners should verify emergency patching or WAF mitigation status, service-restart validation, and pre-patch credential rotation for affected Cisco and Barracuda devices.

**Source evidence:** “Organizations need to patch or replace their edge devices quickly to protect against exploitation of the bugs, now listed in CISA's Known Exploited Vulnerabilities catalog.” [Max-Severity Cisco, Barracuda Edge Device Flaws Under Attack](https://www.darkreading.com/perimeter/max-severity-cisco-barracuda-edge-device-flaws-under-attack)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Linux kernel TCP flaw reachable without Multipath TCP enabled

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** A critical kernel vulnerability affects standard TCP connections regardless of Multipath TCP settings, with a fix available since October. Vulnerability and asset owners should identify affected Linux kernel versions, verify patch deployment, and confirm compensating controls for systems where patching is delayed.

**Source evidence:** “A critical flaw in the Linux kernel's TCP code has been triggered over a single ordinary TCP connection, in a lab test that Google Project Zero researcher Jann Horn published yesterday. The result shows that a server is not out of the flaw's reach just because Multipath TCP is switched off. A kernel fix has been available since October.” [Google Finds New Way to Trigger Critical Linux Kernel Flaw Without Multipath TCP](https://thehackernews.com/2026/12/google-finds-new-way-to-trigger.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

## Source Highlights

- [CISA Adds 10 Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/18/cisa-adds-10-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-74d895ac5f35)
- [Google Finds New Way to Trigger Critical Linux Kernel Flaw Without Multipath TCP](https://thehackernews.com/2026/12/google-finds-new-way-to-trigger.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-237f9ceaedca)
- [Five Fake Meta Muse Apps on Apple's App Store Hijack Facebook Accounts Despite 2FA](https://thehackernews.com/2026/12/five-fake-meta-muse-apps-on-apples-app.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-492f9b46b46e)
- [Hackers Exploit Two Acronis Backup Plugin Flaws Threatening Linux Hosting Servers](https://thehackernews.com/2026/12/hackers-exploit-two-acronis-backup.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-712f9ddd456c)
- [Quest Diagnostics breach exposes health data of 2.45 million patients](https://www.bleepingcomputer.com/news/security/quest-diagnostics-breach-exposes-health-data-of-245-million-patients/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-d457d4f47937)
- [Hackers Hit 2 Polish Energy Companies, Cause Disruption](https://www.darkreading.com/cyberattacks-data-breaches/hackers-hit-2-polish-energy-companies-disruption) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-442463ddeaca)
- [FreshBooks takes accounting platform offline after security threat](https://www.bleepingcomputer.com/news/security/freshbooks-takes-accounting-platform-offline-after-security-threat/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-a9d9c2845c9f)
- [Polish energy giants hit by cyberattacks disrupting gas station sales](https://www.bleepingcomputer.com/news/security/polish-energy-giants-hit-by-cyberattacks-disrupting-gas-station-sales/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-a0648b0097d0)
- [Side-channel attack could leak 1Password vault data to any site](https://www.bleepingcomputer.com/news/security/side-channel-attack-could-leak-1password-vault-data-to-any-site/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-534a0c47b295)
- [SonicWall SMA 1000 flaw: Suspected exploitation](https://fieldeffect.com/blog/sonicwall-sma-1000-flaw-suspected-exploitation) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-00ca36226648)
- [Max-Severity Cisco, Barracuda Edge Device Flaws Under Attack](https://www.darkreading.com/perimeter/max-severity-cisco-barracuda-edge-device-flaws-under-attack) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-d7cddb018c40)
- [New Rust-Based SUOMIRAT Backdoor With Worming Capabilities Deployed via ClickFix Attacks](https://thehackernews.com/2026/12/new-rust-based-suomirat-backdoor-with.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-19/#reporting-0841f86686a7)
