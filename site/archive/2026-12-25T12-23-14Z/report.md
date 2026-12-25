# GRC Intelligence Report - 2026-12-25
**Generated:** 2026-12-25T12:23:14.098893Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/92baf852788b5244c9fbc595276ab3c2be5be5a4/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-25](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 43
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of internet-facing products sets the review order for control owners this period. PaperCut NG/MF print management servers are reported under targeted attacks while the fix is still days away, and Quantum CatDV Server has been added to the CISA KEV catalog citing evidence of active exploitation. Trellix HX appliances are also reported under active exploitation following a warning from European cybersecurity agencies. These developments put emergency remediation, compensating controls and pre-patch exposure checks at the centre of assurance over exposed services. [PaperCut NG/MF Zero-Days Hit by AI-Generated Attacks](https://socradar.io/blog/papercut-ng-mf-ai-generated-attacks-zero-day/); [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html); [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html)

Identity, certificate and supplier assurance also warrant review. A critical flaw in MongoDB Ops Manager is reported to let an attacker without a login set another local user's password, including the Global Owner, in installations that allow new users to register by default. Eclipse Adoptium saw an altered marketplace download link carry signatures that verify against the project's marketplace signing key, and wolfSSL client certificate bypasses are reported in a TLS library used by servers and embedded devices. Accountable owners should confirm affected deployments, supplier assurance evidence and whether authentication and distribution controls remain effective. [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html); [Leaked Adoptium Key Used to Sign Temurin 17 Marketplace Listing with Altered Download URL](https://thehackernews.com/2026/12/leaked-adoptium-key-used-to-sign.html); [Researcher Finds 3 wolfSSL Client Certificate Bypasses, All Patched With No CVEs to Track](https://thehackernews.com/2026/12/researcher-finds-3-wolfssl-client.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Internet-facing PaperCut NG/MF print management servers face exploitation with fix days away

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The source reports the fix is still days away, so emergency mitigation and exposure checks carry the assurance weight while remediation is unavailable. The accountable owner should confirm exposed-asset scope, compensating controls and evidence of pre-patch verification.

**Source evidence:** “PaperCut is warning that attackers are exploiting internet-facing PaperCut NG/MF print management servers in targeted attacks, and the fix is still days away. In an advance notice published on December 24, 2026, the company said it had received confidential briefings that “complex AI generated multi-step attacks” are being developed and used against NG/MF.” [PaperCut NG/MF Zero-Days Hit by AI-Generated Attacks](https://socradar.io/blog/papercut-ng-mf-ai-generated-attacks-zero-day/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Quantum CatDV Server enters CISA KEV catalog citing exploitation evidence

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The listing cites evidence of active exploitation, so emergency remediation and pre-patch exposure checks are central to assurance over exposed servers. The accountable owner should confirm asset scope, patch or mitigation status and evidence of compromise review.

**Source evidence:** “The U.S. Cybersecurity and Infrastructure Security Agency &#40;CISA&#41; on Wednesday added four vulnerabilities impacting Six Apart Movable Type and Quantum CatDV Server to its Known Exploited Vulnerabilities &#40;KEV&#41; catalog, citing evidence of active exploitation.” [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Trellix HX appliances face active exploitation after European cybersecurity agencies warn

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** A warning from European cybersecurity agencies places active exploitation of these appliances in scope for emergency remediation and exposure review. The accountable owner should confirm affected appliance inventory, applied mitigations and evidence that protected information remains protected.

**Source evidence:** “Multiple security vulnerabilities impacting Trellix HX appliances have come under active exploitation, European cybersecurity agencies have warned.” [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### MongoDB Ops Manager exposes privileged password reset without authentication

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** The reported flaw allows an unauthenticated password reset for another local account, including the most privileged one, which undermines assurance over privileged account control. The accountable owner should confirm affected installations, the new-user registration setting and evidence that privileged resets are controlled.

**Source evidence:** “A critical flaw in MongoDB Ops Manager lets an attacker without a login set the password of another local user account, including the Global Owner, the management console's most privileged account. MongoDB disclosed the flaw, tracked as CVE-2026-155101, yesterday and says it affects installations that let new users register themselves, a setting the company calls the default.” [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Eclipse Adoptium exposes altered marketplace download link carrying verifying signatures

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** The altered listing carried signatures that verify against the project's signing key, which weakens assurance over supplier-controlled software distribution and download integrity. The accountable owner should confirm supplier notification, exposure assessment and evidence that downstream artifacts are verified.

**Source evidence:** “A bot account belonging to Eclipse Adoptium pointed the marketplace download link for a Linux build of Eclipse Temurin 17, the project's widely used free Java development kit, at an outside web host for just over four minutes yesterday.The altered listing carried fresh signatures that verify against the project's marketplace signing key” [Leaked Adoptium Key Used to Sign Temurin 17 Marketplace Listing with Altered Download URL](https://thehackernews.com/2026/12/leaked-adoptium-key-used-to-sign.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### wolfSSL client certificate bypasses weaken authentication assurance

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** The disclosure identifies three ways past client certificate authentication in a TLS library used by servers and embedded devices, which weakens assurance that certificate-based access boundaries hold. The accountable owner should confirm where wolfSSL is deployed and what evidence shows the authentication path has been reviewed.

**Source evidence:** “The result, disclosed this week by security researcher Abhinav Agarwal, is one of three ways he found to get past client certificate authentication in wolfSSL” [Researcher Finds 3 wolfSSL Client Certificate Bypasses, All Patched With No CVEs to Track](https://thehackernews.com/2026/12/researcher-finds-3-wolfssl-client.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

## Source Highlights

- [Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw](https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-ce0a01345b9e)
- [Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files](https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-345cdcb168dd)
- [CVE-2026-145459: Apple MobileBackup Zero-Day Exploited](https://socradar.io/blog/cve-2026-145459-apple-mobilebackup-zero-day/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-416e796516aa)
- [iOS Certificate Flaw Could Let Nearby Attackers Force iPhones to Open AirDrop PDFs Without a Tap](https://thehackernews.com/2026/12/researchers-exploit-ios-certificate.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-959925edd58a)
- [Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords](https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-a4d4fba3af4d)
- [PaperCut NG/MF Zero-Days Hit by AI-Generated Attacks](https://socradar.io/blog/papercut-ng-mf-ai-generated-attacks-zero-day/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-197b9bbae26d)
- [Wireshark's Distribution Feature, \(Fri, Dec 25th\)](https://isc.sans.edu/diary/rss/33654) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-4405d05f7496)
- [Lazarus Deploys Rewritten BLINDINGCAN With Tools to Decrypt Chrome and Edge Passwords](https://thehackernews.com/2026/12/lazarus-deploys-rewritten-blindingcan.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-1a034c3c76a4)
- [Top 10 AI Agents for Cybersecurity Operations](https://socradar.io/blog/top-ai-agents-cybersecurity-operations/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-002d0363d548)
- [Researcher Finds 3 wolfSSL Client Certificate Bypasses, All Patched With No CVEs to Track](https://thehackernews.com/2026/12/researcher-finds-3-wolfssl-client.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-b53c2986a4bf)
- [Leaked Adoptium Key Used to Sign Temurin 17 Marketplace Listing with Altered Download URL](https://thehackernews.com/2026/12/leaked-adoptium-key-used-to-sign.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-7817774d5d0a)
- [Google Uncovers Linux Backdoor Hidden in Anacron Package Shipped with Ubuntu and Debian](https://thehackernews.com/2026/12/google-uncovers-linux-backdoor-hidden.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-25/#reporting-b9ca2ca4fb5a)
