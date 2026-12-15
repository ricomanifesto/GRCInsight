# GRC Intelligence Report - 2026-12-15
**Generated:** 2026-12-15T09:31:09.043024Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/1324a551ff59460a57ac0d516b7eed2bc4063d69/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-15](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation campaigns targeting Microsoft IIS and ASP.NET systems through self-spreading malware, alongside confirmed compromise of Ethereum blockchain infrastructure via the same vulnerabilities, and active exploitation of a patched Vite flaw targeting AI development tools, collectively weaken perimeter and software supply chain assurance. Control owners must verify emergency patching, exposed asset scope, and pre-patch compromise checks for internet-facing services while confirming remediation of Vite deployments in development pipelines. [Hackers automate NemesIIS exploitation with self-spreading malware](https://www.bleepingcomputer.com/news/security/hackers-automate-nemesiis-exploitation-with-self-spreading-malware/); [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html); [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

Third-party breaches at a major retailer, a WordPress plugin notification feed, and a legitimate email client installer demonstrate supply chain risk extending to customer data, website integrity, and endpoint access. Supplier risk owners should review service provider access scopes, change validation processes for plugin updates, and software dependency assurances with accountable owners. [Barnes & Noble discloses data breach exposing customer info](https://www.bleepingcomputer.com/news/security/barnes-and-noble-discloses-data-breach-exposing-customer-info/); [Hackers poison Popup Maker plugin feed to backdoor WordPress websites](https://www.bleepingcomputer.com/news/security/hackers-poison-popup-maker-plugin-feed-to-backdoor-wordpress-websites/); [Official Windows Mailbird installer compromised to push malware](https://www.bleepingcomputer.com/news/security/official-windows-mailbird-installer-compromised-to-push-malware/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Microsoft IIS and ASP.NET systems face active exploitation via self-spreading malware

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of internet-facing IIS and ASP.NET systems weakens perimeter assurance and demands emergency verification. Vulnerability and platform owners should confirm exposed asset scope, emergency patch status, and pre-patch compromise checks.

**Source evidence:** “New attacks are using self-spreading malware to scan for and exploit Microsoft IIS and ASP.NET systems vulnerable to the critical NemesIIS vulnerability tracked as CVE-2026-142748…” [Hackers automate NemesIIS exploitation with self-spreading malware](https://www.bleepingcomputer.com/news/security/hackers-automate-nemesiis-exploitation-with-self-spreading-malware/)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Ethereum blockchain explorer reveals supplier compromise through IIS vulnerability exploitation

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A blockchain infrastructure supplier compromise extends third-party risk to dependent services and data integrity. Supplier risk owners should review Etherscan dependency scope, control responsibilities, and remediation assurance evidence.

**Source evidence:** “Ethereum blockchain explorer and search engine Etherscan disclosed on Monday that some of its servers were compromised by exploiting two recently disclosed security flaws in Microsoft ASP.NET and Internet Information Services &#40;IIS&#41;, known as NemesIIS and IIS2Bleed, respectively.” [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Security flaw impacting Vite enables credential theft from AI coding tools

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Exploitation of a patched Vite flaw targeting AI development tools weakens software supply chain assurance. Vulnerability and asset owners should identify affected Vite deployments, verify remediation, and confirm exception ownership.

**Source evidence:** “Threat actors are exploiting a recently patched security flaw impacting Vite to deliver a new implant designed to steal credentials and tokens associated with artificial intelligence &#40;AI&#41; coding tools like Anthropic Claude Code, OpenAI Codex, Google Antigravity, and Gemini CLI.” [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Barnes &#38; Noble confirms customer data exposure via service provider breach

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A retailer's data exposure through a service provider breach extends third-party risk to customer data protection. Supplier risk owners should review the provider's access scope, control responsibilities, and remediation assurance evidence.

**Source evidence:** “US retail bookstore chain giant Barnes &#38; Noble has warned customers that their data was exposed after hackers breached one of its service providers…” [Barnes & Noble discloses data breach exposing customer info](https://www.bleepingcomputer.com/news/security/barnes-and-noble-discloses-data-breach-exposing-customer-info/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Popup Maker WordPress plugin suffers notification feed abuse distributing malicious JavaScript

**Review priority:** Medium · Change management · Owner: Change and service owners

**Why it matters:** A compromised plugin notification feed undermines change management integrity for WordPress deployments. Change and service owners should review change approval processes, validation evidence, and rollback ownership for plugin updates.

**Source evidence:** “Hackers abused the official notification feed for the Popup Maker WordPress plugin in a supply-chain attack to distribute malicious JavaScript…” [Hackers poison Popup Maker plugin feed to backdoor WordPress websites](https://www.bleepingcomputer.com/news/security/hackers-poison-popup-maker-plugin-feed-to-backdoor-wordpress-websites/)

**Evidence to request:** Change approval, rollout coverage, post-change validation and rollback ownership.

**Decision trigger:** If validation or recovery evidence is missing, resolve that gap before relying on the change.

**Reference controls:** ISO/IEC 27001:2022 A.8.32 (change management); NIST CSF 2.0 PR.PS (platform security)

### Mailbird email client suffers supply chain compromise via modified installer

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A compromised legitimate software installer extends third-party risk to endpoint integrity and access control. Supplier risk owners should review Mailbird dependency scope, control responsibilities, and remediation assurance evidence.

**Source evidence:** “An official installer and update packages for the Mailbird email client were modified in a supply-chain attack to deliver malware that provided attackers with access to Windows systems…” [Official Windows Mailbird installer compromised to push malware](https://www.bleepingcomputer.com/news/security/official-windows-mailbird-installer-compromised-to-push-malware/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [Hackers automate NemesIIS exploitation with self-spreading malware](https://www.bleepingcomputer.com/news/security/hackers-automate-nemesiis-exploitation-with-self-spreading-malware/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-83d46b96bd27)
- [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-891a414a1001)
- [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-7bb9572f2d6a)
- [Microsoft pushes emergency hotpatch for Windows startup issues](https://www.bleepingcomputer.com/news/microsoft/microsoft-releases-out-of-band-hotpatch-to-fix-windows-startup-issues/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-f2f5b571ce12)
- [Barnes & Noble discloses data breach exposing customer info](https://www.bleepingcomputer.com/news/security/barnes-and-noble-discloses-data-breach-exposing-customer-info/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-c21cd2555f32)
- [ISC Stormcast For Tuesday, December 15th, 2026 https://isc.sans.edu/podcastdetail/10218, \(Tue, Dec 15th\)](https://isc.sans.edu/diary/rss/33624) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-936640430b1c)
- [Booba Project: A New Extortion Group Targeting Healthcare](https://unit42.paloaltonetworks.com/booba-project-extortion/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-329284ea7df0)
- [US Government Agencies Hit by AI-Driven NemesIIS Attacks](https://www.darkreading.com/cyberattacks-data-breaches/us-government-agencies-hit-nemesiis-attacks) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-bee3b8a25342)
- [Hackers poison Popup Maker plugin feed to backdoor WordPress websites](https://www.bleepingcomputer.com/news/security/hackers-poison-popup-maker-plugin-feed-to-backdoor-wordpress-websites/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-b9b5ae5da7ae)
- [Official Windows Mailbird installer compromised to push malware](https://www.bleepingcomputer.com/news/security/official-windows-mailbird-installer-compromised-to-push-malware/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-898c6464c1b0)
- [StormBamboo Uses Nepali Disaster to Phish Tibetans](https://www.darkreading.com/cyberattacks-data-breaches/stormbamboo-nepali-disaster-phish-tibetans) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-2cb032b712ad)
- [Critical Python fastcore flaw unpatched 5 months after disclosure](https://www.bleepingcomputer.com/news/security/critical-python-fastcore-flaw-unpatched-5-months-after-disclosure/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-bf850b946892)
