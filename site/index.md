# GRC Intelligence Report - 2026-12-15
**Generated:** 2026-12-15T00:39:05.329016Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/8d3a28fdc188281da10c329607124e88972d992a/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-15](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of critical vulnerabilities in Microsoft IIS, the Vite build tool, and Microsoft 365 email authentication is compromising servers, AI development credentials, and brand trust at scale, requiring immediate emergency patching, pre-patch compromise checks, and email authentication validation. [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html); [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html); [Microsoft 365 Flaw Let Attackers Spoof Over 100 Brands and Bypass Email Authentication](https://thehackernews.com/2026/12/microsoft-365-flaw-let-attackers-spoof.html)

Supply chain compromises through a poisoned WordPress plugin feed and a critical Python library remaining unpatched for months extend risk to dependent applications, while healthcare-targeted extortion demonstrates the failure of reactive recovery, demanding enhanced third-party change validation, dependency monitoring, and sector-specific incident response readiness. [Booba Project: A New Extortion Group Targeting Healthcare](https://unit42.paloaltonetworks.com/booba-project-extortion/); [Hackers poison Popup Maker plugin feed to backdoor WordPress websites](https://www.bleepingcomputer.com/news/security/hackers-poison-popup-maker-plugin-feed-to-backdoor-wordpress-websites/); [Critical Python fastcore flaw unpatched 5 months after disclosure](https://www.bleepingcomputer.com/news/security/critical-python-fastcore-flaw-unpatched-5-months-after-disclosure/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Microsoft ASP.NET and Internet Information Services &#40;IIS&#41; exposes servers through exploited vulnerabilities

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Active exploitation of IIS flaws compromises server integrity and demands immediate verification of patch deployment and pre-patch compromise assessment. The accountable owner should confirm emergency patching status and whether pre-patch credential rotation occurred.

**Source evidence:** “Ethereum blockchain explorer and search engine Etherscan disclosed on Monday that some of its servers were compromised by exploiting two recently disclosed security flaws in Microsoft ASP.NET and Internet Information Services &#40;IIS&#41;, known as NemesIIS and IIS2Bleed, respectively. "In light of the recently disclosed NemesIIS vulnerability &#40;CVE-2026-142748&#41; and IIS2Bleed &#40;CVE-2026-145705&#41;…” [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Vite enables credential theft via exploited flaw

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Supply chain compromise of a widely used build tool threatens AI development credentials and requires supplier assurance verification. The accountable owner should confirm dependency inventory and whether compensating controls mitigate unpatched instances.

**Source evidence:** “Threat actors are exploiting a recently patched security flaw impacting Vite to deliver a new implant designed to steal credentials and tokens associated with artificial intelligence &#40;AI&#41; coding tools like Anthropic Claude Code, OpenAI Codex, Google Antigravity, and Gemini CLI. The activity has been found to weaponize CVE-2026-140097 &#40;CVSS score: 9.1&#41;, a critical improper escaping vulnerability…” [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Microsoft 365 enables brand spoofing through authentication bypass

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** Email authentication bypass at scale undermines identity trust and requires enhanced monitoring and access controls for email channels. The accountable owner should confirm email authentication configurations and whether spoofed messages were detected and blocked.

**Source evidence:** “Attackers impersonated over 100 trusted brands, including GitHub, Cisco, Accenture, Hilton, American Airlines, and UBS, in an active malicious campaign that abused Microsoft 365 to bypass email authentication checks and land on users' inboxes. The campaign, which started in October 2026, has been codenamed SoftSeal by Guardio. The activity is estimated to have sent tens of millions of fully…” [Microsoft 365 Flaw Let Attackers Spoof Over 100 Brands and Bypass Email Authentication](https://thehackernews.com/2026/12/microsoft-365-flaw-let-attackers-spoof.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Booba Project targets healthcare organizations

**Review priority:** High · Incident response · Owner: Incident response lead

**Why it matters:** Healthcare-focused extortion undermines patient data protection and incident recovery capabilities, requiring validated response procedures. The accountable owner should confirm incident response playbooks address extortion scenarios and that patient data encryption is verified.

**Source evidence:** “Unit 42 analyzes a rising extortion threat hitting medical groups. Discover why reactive recovery fails and how to protect patient data. The post Booba Project: A New Extortion Group Targeting Healthcare appeared first on Unit 42.” [Booba Project: A New Extortion Group Targeting Healthcare](https://unit42.paloaltonetworks.com/booba-project-extortion/)

**Evidence to request:** Containment responsibilities, retained logs and the most recent response exercise.

**Decision trigger:** If an exercise exposes an ownership or evidence gap, assign a response-plan correction and retest it.

**Reference controls:** ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), A.5.26 (response to information security incidents); NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)

### Popup Maker WordPress plugin distributes malicious JavaScript via poisoned feed

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Compromise of a legitimate plugin update channel bypasses traditional vendor verification and requires enhanced supplier change validation. The accountable owner should confirm plugin update verification processes and whether malicious code execution was detected.

**Source evidence:** “Hackers abused the official notification feed for the Popup Maker WordPress plugin in a supply-chain attack to distribute malicious JavaScript…” [Hackers poison Popup Maker plugin feed to backdoor WordPress websites](https://www.bleepingcomputer.com/news/security/hackers-poison-popup-maker-plugin-feed-to-backdoor-wordpress-websites/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Python library fastcore remains unpatched despite disclosed exploit

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Prolonged absence of a patch for a critical library exposes dependent applications to exploitation and demands compensating control deployment. The accountable owner should confirm asset inventory identifies fastcore usage and that mitigations are implemented.

**Source evidence:** “A critical vulnerability in the widely used Python library fastcore remains unpatched months after it was responsibly disclosed to the maintainer and proof-of-concept exploit code became available…” [Critical Python fastcore flaw unpatched 5 months after disclosure](https://www.bleepingcomputer.com/news/security/critical-python-fastcore-flaw-unpatched-5-months-after-disclosure/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

## Source Highlights

- [Etherscan Says Attackers Exploited ASP.NET and IIS Flaws to Breach Some Servers](https://thehackernews.com/2026/12/etherscan-says-attackers-exploited.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-891a414a1001)
- [Attackers Exploit Critical Vite Bug to Plant Backdoor Targeting Claude Code and Codex](https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-7bb9572f2d6a)
- [Booba Project: A New Extortion Group Targeting Healthcare](https://unit42.paloaltonetworks.com/booba-project-extortion/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-329284ea7df0)
- [US Government Agencies Hit by AI-Driven NemesIIS Attacks](https://www.darkreading.com/cyberattacks-data-breaches/us-government-agencies-hit-nemesiis-attacks) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-bee3b8a25342)
- [Hackers poison Popup Maker plugin feed to backdoor WordPress websites](https://www.bleepingcomputer.com/news/security/hackers-poison-popup-maker-plugin-feed-to-backdoor-wordpress-websites/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-b9b5ae5da7ae)
- [Official Windows Mailbird installer compromised to push malware](https://www.bleepingcomputer.com/news/security/official-windows-mailbird-installer-compromised-to-push-malware/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-898c6464c1b0)
- [StormBamboo Uses Nepali Disaster to Phish Tibetans](https://www.darkreading.com/cyberattacks-data-breaches/stormbamboo-nepali-disaster-phish-tibetans) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-2cb032b712ad)
- [Critical Python fastcore flaw unpatched 5 months after disclosure](https://www.bleepingcomputer.com/news/security/critical-python-fastcore-flaw-unpatched-5-months-after-disclosure/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-bf850b946892)
- [Agentic offensive framework used in software supply chain attack affecting hundreds](https://www.microsoft.com/en-us/security/blog/2026/12/14/agentic-offensive-framework-used-software-supply-chain-attack-affecting-hundreds/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-dbe3e58ab684)
- [ZeroDay.Cloud 2026 Results: $810,000 Awarded Across 12 Confirmed Zero-Days](https://www.wiz.io/blog/zeroday-cloud-2026-hacking-competition-results) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-427cc94303f8)
- [Building for the next era: Updates to Cloudflare’s Privacy Policy and Subscription Agreements](https://blog.cloudflare.com/terms-and-privacy-policy-update/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-44f76aa0187c)
- [Microsoft 365 Flaw Let Attackers Spoof Over 100 Brands and Bypass Email Authentication](https://thehackernews.com/2026/12/microsoft-365-flaw-let-attackers-spoof.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-15/#reporting-89f4fff0c56d)
