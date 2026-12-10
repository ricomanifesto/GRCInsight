# GRC Intelligence Report - 2026-12-10
**Generated:** 2026-12-10T00:47:54.715562Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://raw.githubusercontent.com/ricomanifesto/SentryDigest/a53a0fea4c8c5e05e0afe73c1f6f07d2e1045d0e/site/feed.xml)
**Source Issue:** [SentryDigest 2026-12-10](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** nvidia/nemotron-3-ultra-550b-a55b:free
**Requested Route:** openrouter/nvidia/nemotron-3-ultra-550b-a55b:free
**Analysis Mode:** Model-backed

## Executive Summary

CISA's addition of six vulnerabilities to the Known Exploited Vulnerabilities Catalog confirms active exploitation across Microsoft, Cisco, F5, and Linux kernel components. Huntress reports observed NemesIIS exploitation targeting IIS servers, while TeamViewer disclosed a critical unauthenticated remote code execution chain in its remote access clients. These developments elevate review priority for emergency remediation and pre-patch compromise verification across internet-facing and widely deployed services. [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog); [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet); [TeamViewer patches critical remote code execution vulnerability chain](https://fieldeffect.com/blog/teamviewer-critical-rce-vulnerability-chain)

HashiCorp suspended HCP Terraform cloud services after detecting unauthorized access to its environment, and Latitude.sh suffered a cyberattack disrupting customer virtual machines. Meanwhile, the IIS2Bleed vulnerability in Microsoft Windows allows unauthenticated memory reads and ASP.NET key theft on IIS servers. Owners should verify supplier assurance evidence, assess infrastructure-as-code control alternatives, and identify affected Windows IIS configurations for remediation. [HashiCorp confirms Terraform cloud breach, suspends services](https://www.bleepingcomputer.com/news/security/hashicorp-confirms-terraform-cloud-breach-suspends-services/); [Bare metal host Latitude.sh breach led to customer server hacks](https://www.bleepingcomputer.com/news/security/bare-metal-host-latitudesh-breach-led-to-customer-server-hacks/); [Windows IIS2Bleed flaw lets hackers steal ASP.NET keys, gain RCE](https://www.bleepingcomputer.com/news/security/windows-iis2bleed-flaw-lets-hackers-steal-aspnet-keys-gain-rce/)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog adds six actively exploited vulnerabilities

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The catalog expansion confirms active exploitation across multiple vendor platforms, weakening patch prioritization assumptions. Vulnerability and platform owners should verify emergency remediation status for listed components and confirm pre-patch compromise checks are complete.

**Source evidence:** “CISA has added six new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-23871 Meta Platforms WhatsApp Improper Input Validation Vulnerability CVE-2026-52910 Linux Kernel BPF Reuseport Race Condition Vulnerability CVE-2026-131530 Cisco Secure Email Gateway Improper Neutralization of Directives in Dynamically Evaluated Code Vulnerability CVE-2026-142748 Microsoft .NET Framework Code Injection Vulnerability CVE-2026-144435 F5 AI Guardrails and Red Team Server-Side Request Forgery Vulnerability CVE-2026-145717 F5 BIG-IP APM Improper Neutralization of Directives in Dynamically Evaluated Code &#40;'Eval Injection'&#41; Vulnerability” [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### IIS servers face active NemesIIS exploitation

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** Observed in-the-wild exploitation of NemesIIS on IIS servers extends the exposure window for internet-facing web applications. Vulnerability and platform owners should confirm emergency patch deployment and validate whether pre-patch compromise occurred.

**Source evidence:** “Huntress is seeing exploitation of NemesIIS &#40;CVE-2026-142748&#41; on IIS servers. Here is what we observed, how to hunt for it, and what to patch.” [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### TeamViewer Remote, Tensor, or ONE clients receive critical RCE patch

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Critical unauthenticated RCE in widely deployed remote access clients removes network perimeter assumptions for exposure. Vulnerability and asset owners should verify client upgrade completion across all endpoints and validate service restart requirements.

**Source evidence:** “At a glance: TeamViewer disclosed and patched CVE-2026-125690 on December 7, 2026, a critical vulnerability chain that lets an unauthenticated threat actor execute code on devices running vulnerable TeamViewer Remote, Tensor, or ONE clients, with no user interaction. Successful exploitation can allow unauthenticated remote code execution over a network without user interaction. TeamViewer devices are reached through TeamViewer's cloud by ID, not through an inbound firewall port, so blocking inbound traffic does not reduce exposure. Upgrading the client removes the vulnerability. Removing the client, stopping its service, or blocking its outbound connections to TeamViewer's servers removes” [TeamViewer patches critical remote code execution vulnerability chain](https://fieldeffect.com/blog/teamviewer-critical-rce-vulnerability-chain)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### HCP Terraform cloud services suffer unauthorized access breach

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Unauthorized access to Terraform cloud infrastructure suspends service availability and risks customer environment integrity. Supplier risk owners should review HashiCorp access scope, request breach impact evidence, and assess alternative infrastructure-as-code controls.

**Source evidence:** “IBM subsidiary HashiCorp has suspended its HCP Terraform cloud services after discovering that attackers gained unauthorized access to the environment, as the company continues to investigate a security breach disclosed earlier this week…” [HashiCorp confirms Terraform cloud breach, suspends services](https://www.bleepingcomputer.com/news/security/hashicorp-confirms-terraform-cloud-breach-suspends-services/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Cloud infrastructure provider Latitude.sh breach affects customer servers

**Review priority:** Medium · Third-party risk · Owner: Supplier risk owner

**Why it matters:** Bare metal host compromise leading to customer server hacks demonstrates infrastructure provider risk propagation. Supplier risk owners should confirm Latitude.sh exposure scope, evaluate customer system impact, and verify containment measures.

**Source evidence:** “Cloud infrastructure provider Latitude.sh was hit by a cyberattack that caused service disruption to the management platform and virtual machines…” [Bare metal host Latitude.sh breach led to customer server hacks](https://www.bleepingcomputer.com/news/security/bare-metal-host-latitudesh-breach-led-to-customer-server-hacks/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Microsoft Windows exposes ASP.NET keys via IIS2Bleed flaw

**Review priority:** High · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** Unauthenticated memory read and ASP.NET key theft via IIS2Bleed undermines server confidentiality and enables potential remote code execution. Vulnerability and asset owners should identify affected Windows IIS configurations and apply mitigations or patches.

**Source evidence:** “A new vulnerability dubbed IIS2Bleed &#40;CVE-2026-145705&#41; in Microsoft Windows allows unauthenticated remote attackers to read server memory and steal sensitive data, potentially leading to remote code execution &#40;RCE&#41; under certain IIS/ASP.NET configurations…” [Windows IIS2Bleed flaw lets hackers steal ASP.NET keys, gain RCE](https://www.bleepingcomputer.com/news/security/windows-iis2bleed-flaw-lets-hackers-steal-aspnet-keys-gain-rce/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

## Source Highlights

- [Critical Microsoft 'NemesIIS' Flaw Under Active Exploitation](https://www.darkreading.com/vulnerabilities-threats/critical-microsoft-nemesiis-flaw-active-exploitation) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-a7de4049d7db)
- [CISA Adds Six Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/09/cisa-adds-six-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-c7da010ead1f)
- [TeamViewer patches critical remote code execution vulnerability chain](https://fieldeffect.com/blog/teamviewer-critical-rce-vulnerability-chain) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-2b84208d23f5)
- [Windows IIS2Bleed flaw lets hackers steal ASP.NET keys, gain RCE](https://www.bleepingcomputer.com/news/security/windows-iis2bleed-flaw-lets-hackers-steal-aspnet-keys-gain-rce/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-c9e11de9164c)
- [26-Year-Old glibc Flaw Could Let Local Attackers Escalate Privileges on Ubuntu and Debian](https://thehackernews.com/2026/12/26-year-old-glibc-flaw-could-let-local.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-180c455b0154)
- [HashiCorp confirms Terraform cloud breach, suspends services](https://www.bleepingcomputer.com/news/security/hashicorp-confirms-terraform-cloud-breach-suspends-services/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-3fc67faed671)
- [NemesIIS: Critical Unauthenticated Vulnerability in Microsoft IIS ASP.NET Actively Exploited](https://unit42.paloaltonetworks.com/nemesiis-cve-2026-142748/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-2e140b33a217)
- [Fortra Confirms Cobalt Strike Disruption Was a Cyberattack](https://www.darkreading.com/cyberattacks-data-breaches/fortra-confirms-cobalt-strike-disruption-cyberattack) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-ea8321b9a202)
- [Exploitation of NemesIIS \(CVE-2026-142748\) Targets IIS Servers Running ASP.NET](https://www.huntress.com/blog/nemesiis-exploitation-iis-aspnet) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-43711e9b8a94)
- [Bare metal host Latitude.sh breach led to customer server hacks](https://www.bleepingcomputer.com/news/security/bare-metal-host-latitudesh-breach-led-to-customer-server-hacks/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-e796232c43d6)
- [Open-sourcing the new security-audit skill: Built from the bugs we found and the ones we missed](https://blog.cloudflare.com/new-security-audit-skill/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-a09bb12f9ff0)
- [ClickFix attacks install OpenCode AI agent to steal victim’s data](https://www.bleepingcomputer.com/news/security/clickfix-attacks-install-opencode-ai-agent-to-steal-victims-data/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-10/#reporting-671702f3fca8)
