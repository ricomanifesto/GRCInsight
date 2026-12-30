# GRC Intelligence Report - 2026-12-30
**Generated:** 2026-12-30T12:18:59.389820Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/4d5eed0e7dc15e2306fb6be792aa91eacfd2d4b0/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-30](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 43
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Federal catalog additions and vendor response this period centre assurance on emergency remediation and post-exposure verification. The Known Exploited Vulnerabilities &#40;KEV&#41; Catalog additions record active exploitation across enterprise products; Citrix NetScaler endpoints granted valid sessions to a scanning operator even though Citrix had fixed the flaw four months earlier; and a breach of the cloud-hosted Citrix Endpoint Management &#40;CEM&#41; service exposed customer credentials, access tokens, certificates and keys. Owners should confirm exposed-asset scope, verification of emergency patches or compensating mitigations, and rotation coverage for credentials configured through the affected service. [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/29/cisa-adds-four-known-exploited-vulnerabilities-catalog); [CVE-2026-19490 Mass Exploitation Hits 94 NetScaler Endpoints](https://socradar.io/blog/cve-2026-19490-netscaler-mass-exploitation/); [Apache Axis flaw exploited in Citrix Endpoint Management](https://fieldeffect.com/blog/citrix-cloud-breach-exposes-customer-credentials)

AI and agentic tooling produced separate governance findings. ByteDance UI-TARS, an open-source artificial intelligence agent, has come under active exploitation in the wild after a maximum-severity flaw; an open-source Model Context Protocol server that lets AI assistants run security tools has been picked up by attackers; and an Ansible Galaxy breach left almost three weeks of downloads for users to review. AI systems and supplier risk owners should confirm agent tool permission scope, provenance records for models and package sources, and whether downloads from the affected window were assessed. [Hackers Exploit CVSS 10.0 ByteDance UI-TARS Flaw Still Unpatched in 3 npm Packages](https://thehackernews.com/2026/12/hackers-exploit-cvss-100-bytedance-ui.html); [HexStrike AI: From Pentest Tool to Attacker Toolkit](https://socradar.io/blog/hexstrike-ai-attacker-toolkit/); [Ansible Galaxy Breach Exposed Admin Credentials and GitHub Tokens](https://socradar.io/blog/ansible-galaxy-breach-collections-github-tokens/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog adds four actively exploited flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Catalog additions record confirmed exploitation and give owners a defined scope for emergency remediation and compromise review. Vulnerability and asset owners should confirm affected-asset inventory, installed versions and remediation status before recording an exception.

**Source evidence:** “CISA has added four new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2020-15175 Teclib GLPI Files or Directories Accessible to External Parties Vulnerability CVE-2026-52728 pluginsGLPI GenericObject Improper Control of Generation of Code Vulnerability CVE-2026-149358 CAREL boss Supervisors Use of Weak Credentials Vulnerability CVE-2026-161211 Validator Nu.Validator Improper Control of Generation of Code Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise.” [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/29/cisa-adds-four-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### Citrix NetScaler endpoints grant valid sessions to a scanning operator

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Remediation evidence on record does not confirm that internet-facing endpoints carry the fixed version, since this event shows endpoints still granting sessions. Vulnerability and asset owners should confirm installed versions across the estate and reconcile them against patch records.

**Source evidence:** “On the morning of December 24, 2026, an operator scanned 9,337 Citrix NetScaler endpoints in 69 countries for CVE-2026-19490, an authentication bypass that Citrix had fixed four months earlier. Less than four minutes after the scan began, 94 of those endpoints &#40;92 unique IP addresses&#41; had issued the operator a valid session without a login” [CVE-2026-19490 Mass Exploitation Hits 94 NetScaler Endpoints](https://socradar.io/blog/cve-2026-19490-netscaler-mass-exploitation/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### Citrix Endpoint Management &#40;CEM&#41; service exposes credentials, tokens and keys

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** Stolen access tokens, certificates and keys can sustain access beyond the platform that was secured. Identity and access owners should confirm rotation coverage for credentials configured through the service, including environments that received no breach notification.

**Source evidence:** “CVE-2026-90436, a vulnerability in Apache Axis, has been exploited in both the cloud-hosted Citrix Endpoint Management &#40;CEM&#41; service and self-hosted XenMobile Server deployments. On December 24, 2026, a threat actor breached the CEM cloud service and stole customer data, including credentials, access tokens, certificates, and keys. Citrix has secured the service. All CEM cloud customers are advised to rotate credentials configured through the service, including those who have not received a breach notification.” [Apache Axis flaw exploited in Citrix Endpoint Management](https://fieldeffect.com/blog/citrix-cloud-breach-exposes-customer-credentials)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### ByteDance UI-TARS exposes command execution through missing authentication

**Review priority:** High · AI and agentic governance · Owner: AI systems and security governance owner

**Why it matters:** An open-source AI agent running without authentication for a critical function places agent execution rights outside any access boundary. AI systems and security governance owners should confirm where such agents run, what permissions they hold and what provenance records exist for the agent software.

**Source evidence:** “A maximum-severity security flaw impacting ByteDance UI-TARS, an open-source artificial intelligence &#40;AI&#41; agent, has come under active exploitation in the wild. The vulnerability, tracked as CVE-2026-81735 &#40;CVSS score: 10.0&#41;, is a case of missing authentication for a critical function that could allow arbitrary command execution as the user running the server.” [Hackers Exploit CVSS 10.0 ByteDance UI-TARS Flaw Still Unpatched in 3 npm Packages](https://thehackernews.com/2026/12/hackers-exploit-cvss-100-bytedance-ui.html)

**Evidence to request:** Agent and tool permission scope, untrusted-context isolation checks, model or skill provenance records and pre-deployment evaluation results.

**Decision trigger:** If an unguarded tool path, unverified model dependency or evaluation gap applies, restrict permissions or hold deployment until remediated; otherwise retain the review evidence.

**Reference controls:** ISO/IEC 42001:2023 A.6 (AI system lifecycle), A.8 (information for interested parties), A.9 (use of AI systems); NIST AI RMF 1.0 GOVERN 1, MAP 3, MEASURE 2, MANAGE 2; OWASP Top 10 for LLM and Agentic Applications; MITRE ATLAS

### HexStrike AI converts AI assistants into attacker tooling

**Review priority:** Medium · AI and agentic governance · Owner: AI systems and security governance owner

**Why it matters:** A tool server that lets AI assistants run security tools from plain-language instructions removes the separation between an assistant and offensive capability. AI systems and security governance owners should confirm which MCP servers operate in their environments and whether tool-use permissions and provenance are recorded.

**Source evidence:** “HexStrike AI is an open-source Model Context Protocol &#40;MCP&#41; server that lets AI assistants run about 150 security tools, such as Nmap, Nuclei, and sqlmap, from plain-language instructions. Developer Muhammad Osama published it in July 2025 for penetration testers, bug bounty hunters, and Capture the Flag &#40;CTF&#41; players. Attackers have picked it up too.” [HexStrike AI: From Pentest Tool to Attacker Toolkit](https://socradar.io/blog/hexstrike-ai-attacker-toolkit/)

**Evidence to request:** Agent and tool permission scope, untrusted-context isolation checks, model or skill provenance records and pre-deployment evaluation results.

**Decision trigger:** If an unguarded tool path, unverified model dependency or evaluation gap applies, restrict permissions or hold deployment until remediated; otherwise retain the review evidence.

**Reference controls:** ISO/IEC 42001:2023 A.6 (AI system lifecycle), A.8 (information for interested parties), A.9 (use of AI systems); NIST AI RMF 1.0 GOVERN 1, MAP 3, MEASURE 2, MANAGE 2; OWASP Top 10 for LLM and Agentic Applications; MITRE ATLAS

### Ansible Galaxy leaves almost three weeks of downloads for review

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** A registry compromise leaves consuming teams unable to rely on the assurance they assumed for downloaded content, and the review burden falls on those teams. Supplier risk owners should confirm whether roles and collections were pulled during the affected window and what assurance the registry has since provided.

**Source evidence:** “Ansible Galaxy, the public registry where the Ansible community shares roles and collections, has been offline since December 26, 2026. An attacker had run code on its production servers on December 7, which leaves almost three weeks of downloads for users to review.” [Ansible Galaxy Breach Exposed Admin Credentials and GitHub Tokens](https://socradar.io/blog/ansible-galaxy-breach-collections-github-tokens/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

## Source Highlights

- [CISA Flags 4 Actively Exploited Flaws in GLPI, CAREL and Nu.Validator Behind W3C Breach](https://thehackernews.com/2026/12/cisa-flags-4-actively-exploited-flaws.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-08226f8f9e10)
- [CVE-2026-19490 Mass Exploitation Hits 94 NetScaler Endpoints](https://socradar.io/blog/cve-2026-19490-netscaler-mass-exploitation/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-8eb9afe2ab7f)
- [CISA Adds Four Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/29/cisa-adds-four-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-9a277e787e17)
- [Hackers Exploit CVSS 10.0 ByteDance UI-TARS Flaw Still Unpatched in 3 npm Packages](https://thehackernews.com/2026/12/hackers-exploit-cvss-100-bytedance-ui.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-342f77946780)
- [CVE-2026-152654: SonicWall SMA 1000 Flaw Exploited for Auth Bypass](https://socradar.io/blog/sonicwall-sma-1000-cve-2026-152654-exploited/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-e68fc42ec220)
- [Apache Axis flaw exploited in Citrix Endpoint Management](https://fieldeffect.com/blog/citrix-cloud-breach-exposes-customer-credentials) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-ad52328d8122)
- [New "BunkerBuster" Linux Kernel Flaw Lets Attackers Reach Services Blocked by IPv6 Firewall Rules](https://thehackernews.com/2026/12/new-bunkerbuster-linux-kernel-flaw-lets.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-de7af41a0586)
- [Elevation of Privilege Vulnerability in Azure Arc SQL Server \(CVE-2026-62895\)](https://embracethered.com/blog/posts/2026/hacking-azure-arc-sql-server-extension-with-claude/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-f6a304da3c6b)
- [New macOS RPG Stealer Poses as Chrome Update to Steal Passwords and Hijack Browser Sessions](https://thehackernews.com/2026/12/new-macos-rpg-stealer-poses-as-chrome.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-ffd98c4b9480)
- [Ansible Galaxy Breach Exposed Admin Credentials and GitHub Tokens](https://socradar.io/blog/ansible-galaxy-breach-collections-github-tokens/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-f22b9c861a61)
- [HexStrike AI: From Pentest Tool to Attacker Toolkit](https://socradar.io/blog/hexstrike-ai-attacker-toolkit/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-bc2c0b78f3c5)
- [Coinbase says Christmas Day hack didn't affect customer funds](https://www.bleepingcomputer.com/news/security/coinbase-says-december-crypto-theft-didnt-affect-customers/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-30/#reporting-e302be09ecac)
