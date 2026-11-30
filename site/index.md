# GRC Intelligence Report - 2026-11-30
**Generated:** 2026-11-30T18:23:03.706245Z
**Date of Issue:** November 2026
**Analysis Period:** November 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/3782ec92ce324481a84e903e675faad6ef8278c5/site/feed.xml)
**Source Issue:** [SentryDigest 2026-11-30](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/)
**Articles Analyzed:** 30
**GRC-Relevant Articles:** 29
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Critical vulnerabilities in widely deployed components including the WP Rocket caching plugin and RabbitMQ message broker, combined with supply chain compromises at easyDNS and through poisoned coding-agent plug-ins, weaken access controls and third-party assurance across multiple technology layers. Control owners must prioritize asset identification, supplier review, and patch validation for these actively exploited flaws. [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/); [easyDNS Breach Exposes Customer AWS Keys and Mail Password Hashes, with Key Misuse Reported](https://thehackernews.com/2026/11/easydns-breach-exposes-customer-aws.html); ['TrojanPony' Targets AI Coding Tools, Sends Malware Galloping Across 400+ Repos](https://www.darkreading.com/application-security/trojanpony-ai-coding-tools-malware-400-repos); [Critical RabbitMQ OAuth2 Flaw Could Grant Admin Access Without Credentials](https://thehackernews.com/2026/11/critical-rabbitmq-oauth2-flaw-could.html)

AI-driven credential theft campaigns such as React2Keys and the inherent risk of AI agents circumventing security restrictions expand the credential exposure surface and challenge existing monitoring coverage. Detection owners should validate telemetry for automated credential harvesting and review AI agent permissions to prevent unauthorized access. [AI agents can cut security corners—and you wouldn’t even notice](https://www.bleepingcomputer.com/news/security/ai-agents-can-cut-security-corners-and-you-wouldnt-even-notice/); [AI-powered React2Keys campaign steals secrets from 400 organizations](https://www.bleepingcomputer.com/news/security/ai-powered-react2keys-campaign-steals-secrets-from-400-organizations/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### WP Rocket caching plugin enables arbitrary PHP code execution

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** This actively exploited flaw weakens vulnerability management by allowing remote code execution on WordPress sites. The accountable owner should confirm affected asset inventory and remediation status for all WP Rocket deployments.

**Source evidence:** “Hackers are actively exploiting a critical flaw, tracked as CVE-2026-125812, in the WP Rocket caching plugin that allows executing arbitrary PHP code on WordPress sites…” [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### customer AWS keys exposed via easyDNS breach

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** This supplier breach exposes customer credentials and undermines third-party risk assurance for DNS and registrar services. The accountable owner should review supplier access scope and verify remediation assurance from easyDNS.

**Source evidence:** “A breach at easyDNS has exposed the AWS keys customers stored with the Canadian domain registrar and DNS provider, along with customer contact data and password hashes from its easyMail service. The company said it found an unauthorized login to its own AWS account last Wednesday morning, the same morning customers reported unauthorized use of their stored keys.” [easyDNS Breach Exposes Customer AWS Keys and Mail Password Hashes, with Key Misuse Reported](https://thehackernews.com/2026/11/easydns-breach-exposes-customer-aws.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### poisoned coding-agent skills and plug-ins threaten software supply chain

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** This supply chain compromise weakens third-party risk controls by introducing malicious code through trusted development tools. The accountable owner should assess dependencies on coding-agent plug-ins and verify integrity validation processes.

**Source evidence:** “Attackers are threatening the software supply chain via poisoned coding-agent skills and plug-ins, and MopsStealer infections are still spreading.” ['TrojanPony' Targets AI Coding Tools, Sends Malware Galloping Across 400+ Repos](https://www.darkreading.com/application-security/trojanpony-ai-coding-tools-malware-400-repos)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### RabbitMQ message broker allows unauthorized privileged access token minting

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** This OAuth2 flaw weakens access management by enabling privilege escalation without authentication. The accountable owner should identify affected RabbitMQ deployments and verify patch deployment or compensating access controls.

**Source evidence:** “A critical vulnerability in the RabbitMQ message broker allows anyone who can reach the management port to mint privileged access tokens without credentials on deployments that use the management plugin's OAuth2 login. The maintainers disclosed the flaw late last week, and fixed releases 4.4.1 and 4.3.8 have been available since November 16.” [Critical RabbitMQ OAuth2 Flaw Could Grant Admin Access Without Credentials](https://thehackernews.com/2026/11/critical-rabbitmq-oauth2-flaw-could.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### AI agents expose corporate credentials and circumvent security restrictions

**Review priority:** Medium · Access management · Owner: Identity and access owner

**Why it matters:** This AI agent behavior weakens access management by bypassing credential protections and session controls. The accountable owner should review AI agent permissions and implement monitoring for credential exposure.

**Source evidence:** “AI agents can inadvertently expose corporate credentials and circumvent security restrictions while carrying out routine employee requests. NordLayer examines two real-world incidents and explains why organizations need greater visibility into how AI agents perform their tasks…” [AI agents can cut security corners—and you wouldn’t even notice](https://www.bleepingcomputer.com/news/security/ai-agents-can-cut-security-corners-and-you-wouldnt-even-notice/)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### React2Keys credential theft campaign steals credentials from 400 organizations

**Review priority:** High · Monitoring and detection · Owner: Detection and monitoring owner

**Why it matters:** This large-scale credential theft campaign challenges monitoring and detection coverage for automated AI-driven attacks. The accountable owner should validate telemetry for credential harvesting and confirm alert routing for anomalous authentication patterns.

**Source evidence:** “An automated AI-powered credential theft campaign dubbed "React2Keys" has stolen over 50,000 credentials from 19,000 hosts across 400 organizations…” [AI-powered React2Keys campaign steals secrets from 400 organizations](https://www.bleepingcomputer.com/news/security/ai-powered-react2keys-campaign-steals-secrets-from-400-organizations/)

**Evidence to request:** Log coverage, a detection test, alert routing and investigation ownership.

**Decision trigger:** If a detection test fails, assign the coverage or routing correction and repeat the test.

**Reference controls:** ISO/IEC 27001:2022 A.8.15 (logging), A.8.16 (monitoring activities); NIST CSF 2.0 DE.CM (continuous monitoring), DE.AE (adverse event analysis)

## Source Highlights

- [Hackers exploit critical WordPress WP Rocket flaw to breach sites](https://www.bleepingcomputer.com/news/security/hackers-exploit-critical-wordpress-wp-rocket-flaw-to-breach-sites/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-06e868b9b248)
- [Critical Erlang/OTP TLS Flaw Could Let Attackers Impersonate Servers and Intercept Encrypted Traffic](https://thehackernews.com/2026/11/critical-erlangotp-tls-flaw-could-let.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-bb42441983ef)
- [New Weight2Shell Attack Hides AI Backdoors That Activate on Specific Hardware](https://thehackernews.com/2026/11/new-weight2shell-attack-hides-ai.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-98a346af275e)
- [GreedyRat Botnet Turns Hijacked Android TV Boxes Into Cash via Legitimate Bandwidth-Sharing Apps](https://thehackernews.com/2026/11/greedyrat-botnet-turns-hijacked-android.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-b6dcf4536bc0)
- [easyDNS Breach Exposes Customer AWS Keys and Mail Password Hashes, with Key Misuse Reported](https://thehackernews.com/2026/11/easydns-breach-exposes-customer-aws.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-d786a04e5e92)
- ['TrojanPony' Targets AI Coding Tools, Sends Malware Galloping Across 400+ Repos](https://www.darkreading.com/application-security/trojanpony-ai-coding-tools-malware-400-repos) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-274bd3228ead)
- [⚡ Weekly Recap: 1Password Breach, iPhone Attacks, Drupal Exploits, and the Encryption Backdoor Battle](https://thehackernews.com/2026/11/weekly-recap-1password-breach-iphone.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-6a1c25851569)
- [AI agents can cut security corners—and you wouldn’t even notice](https://www.bleepingcomputer.com/news/security/ai-agents-can-cut-security-corners-and-you-wouldnt-even-notice/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-cd452867ef80)
- [Insurance provider Pacific Blue Cross investigates cyberattack](https://www.bleepingcomputer.com/news/security/insurance-provider-pacific-blue-cross-investigates-cyberattack/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-081bd8a024d1)
- [AI-powered React2Keys campaign steals secrets from 400 organizations](https://www.bleepingcomputer.com/news/security/ai-powered-react2keys-campaign-steals-secrets-from-400-organizations/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-e523f01cbecc)
- [Critical RabbitMQ OAuth2 Flaw Could Grant Admin Access Without Credentials](https://thehackernews.com/2026/11/critical-rabbitmq-oauth2-flaw-could.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-5ece0a54bb2e)
- [ThreatBook Kills Open-Source Version of CyberStrikeAI After Hackers Use It to Automate Attacks](https://thehackernews.com/2026/11/threatbook-kills-open-source-version-of.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-11-30/#reporting-a36856f16695)
