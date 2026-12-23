# GRC Intelligence Report - 2026-12-23
**Generated:** 2026-12-23T17:09:42.912825Z
**Date of Issue:** December 2026
**Analysis Period:** December 2026
**Source:** [SentryDigest](https://sentrydigest.ricomanifesto.com/feed.xml)
**Source Issue:** [SentryDigest 2026-12-23](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/)
**Articles Analyzed:** 45
**GRC-Relevant Articles:** 45
**Authoring Model:** deepseek/deepseek-v4.1-flash-1214
**Requested Route:** openrouter/nvidia/nemotron-3.5-lightning:free
**Analysis Mode:** Model-backed

## Executive Summary

Active exploitation of default administrator credentials on healthcare integration servers and the addition of two vulnerabilities to the Known Exploited Vulnerabilities &#40;KEV&#41; Catalog lead this period's review priorities. A card skimmer reaching checkout through OneLink, confirmed use of exposed credentials from Redis's development systems, unauthenticated crashes in Node.js apps and a DNSSEC validation flaw each raise distinct assurance questions. Accountable owners should confirm affected asset scope, default credential removal, supplier script oversight, credential restrictions, patch coverage and resolver mitigation evidence. [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited); [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog); [DigiCert Breach: QuickFetch Card Skimmer Found on Shopping Cart via OneLink](https://socradar.io/blog/digicert-breach-quickfetch-card-skimmer/); [Redis Confirms Stolen Credentials Were Used to Gain Unauthorized Access After Breach](https://thehackernews.com/2026/12/redis-confirms-stolen-credentials-were.html); [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/); [DNSSEC Flaw Let Attackers Trick Major DNS Resolvers Into Authenticating Forged Answers](https://thehackernews.com/2026/12/dnssec-flaw-let-attackers-trick-major.html)

Scope: 6 findings and 0 sourced regulatory changes from 12 retained sources. Review priorities rank what to check first; confirm whether each finding applies to your organization before assigning work.

## Sourced Regulatory Changes

No sourced regulatory changes identified in the supplied evidence.

## Evidence and Decisions

Each finding is analysis of the quoted evidence: why it matters for control assurance, who owns the review and what evidence settles it. Reference controls are review aids, not a compliance determination.

### Default administrator credentials enable command execution on healthcare integration servers

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** Exploitation of default administrator credentials on healthcare integration servers makes privileged access review and credential hygiene a control assurance question. The accountable owner should confirm whether default credentials remain in use, the access restrictions applied and evidence of command execution.

**Source evidence:** “Threat actors are exploiting default administrator credentials to execute commands on vulnerable healthcare integration servers. Observed activity includes system reconnaissance, credential discovery, and attempted connections to cryptocurrency mining infrastructure.” [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Known Exploited Vulnerabilities &#40;KEV&#41; Catalog expands with two actively exploited flaws

**Review priority:** High · Active exploitation response · Owner: Vulnerability, platform and incident response owners

**Why it matters:** The catalog addition based on evidence of active exploitation raises the review priority for affected federal enterprise assets and for assurance over vulnerability management requirements. The accountable owner should confirm affected asset inventory, remediation status and exception ownership.

**Source evidence:** “CISA has added two new vulnerabilities to its Known Exploited Vulnerabilities &#40;KEV&#41; Catalog, based on evidence of active exploitation. CVE-2026-138442 ServiceNow AI Platform Unsafe Reflection Vulnerability CVE-2026-145459 Apple iOS and iPadOS SQL Injection Vulnerability These types of vulnerabilities are a frequent attack vector for malicious cyber actors and pose significant risks to the federal enterprise.” [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog)

**Evidence to request:** Exposed-asset scope, emergency patch or WAF mitigation status, service-restart verification and pre-patch compromise or credential-rotation review.

**Decision trigger:** If an exposed asset cannot be patched immediately, enforce a verified compensating control and check for pre-patch compromise before relying on normal remediation cycles.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities), A.5.24 (incident management planning and preparation), A.8.32 (change management); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security), DE.CM (continuous monitoring), RS.MI (incident mitigation)

### OneLink exposes checkout to card skimmer code

**Review priority:** High · Third-party risk · Owner: Supplier risk owner

**Why it matters:** The card skimmer reaching checkout through a translation service makes supplier assurance and script dependency review a control question. The accountable owner should confirm supplier access scope, evidence of script changes and monitoring for checkout modifications.

**Source evidence:** “On December 22, 2026, security researchers found a card skimmer on the shopping cart of DigiCert, which sells the certificates websites use for secure connections. The code reached the checkout through OneLink, a translation service from TransPerfect, and the researchers attribute it to a group they track as QuickFetch. The same group altered scripts that…” [DigiCert Breach: QuickFetch Card Skimmer Found on Shopping Cart via OneLink](https://socradar.io/blog/digicert-breach-quickfetch-card-skimmer/)

**Evidence to request:** Supplier access scope, control responsibilities and evidence of remediation assurance.

**Decision trigger:** If the supplier dependency exists and assurance is insufficient, request evidence or escalate the assurance gap to its owner.

**Reference controls:** ISO/IEC 27001:2022 A.5.19 (supplier relationships), A.5.21 (ICT supply chain), A.5.22 (monitoring and review of supplier services); NIST CSF 2.0 GV.SC (cybersecurity supply chain risk management)

### Redis's development systems expose credentials used for unauthorized access

**Review priority:** High · Access management · Owner: Identity and access owner

**Why it matters:** The confirmed use of exposed credentials for unauthorized access makes credential invalidation and access review evidence central to assurance. The accountable owner should confirm the access restrictions applied, whether exposed credentials remain valid and monitoring for continued attempts.

**Source evidence:** “Credentials exposed in last week's breach of Redis's development systems have been used to gain unauthorized access, the company said yesterday. It has restricted the access it found, is still seeing attempts to use the exposed credentials, and has identified no additional affected customers. Which systems the credentials unlocked, when the access began, and who was behind it remain…” [Redis Confirms Stolen Credentials Were Used to Gain Unauthorized Access After Breach](https://thehackernews.com/2026/12/redis-confirms-stolen-credentials-were.html)

**Evidence to request:** Access scope, authentication coverage, session revocation and a permission-test result.

**Decision trigger:** If a permission gap is reproduced, assign a control correction and verify it; otherwise retain the test evidence.

**Reference controls:** ISO/IEC 27001:2022 A.5.15 (access control), A.5.18 (access rights), A.8.2 (privileged access rights); NIST CSF 2.0 PR.AA (identity management, authentication and access control)

### Node.js apps face unauthenticated crashes and conditional code execution

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** The unauthenticated crash condition and conditional code execution create a patch verification and application inventory question for control assurance. The accountable owner should confirm affected application inventory, patch status and mitigating controls.

**Source evidence:** “CVE-2026-143945 lets unauthenticated attackers crash Node.js apps and, under specific conditions, run code. Learn how to find, patch, and protect affected apps.” [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

### DNSSEC validation allows forged answers to be marked authenticated

**Review priority:** Medium · Vulnerability management · Owner: Vulnerability and asset owners

**Why it matters:** A validation flaw that lets widely used DNS resolvers mark forged answers as authenticated weakens assurance over DNS integrity. The accountable owner should confirm resolver versions, patch or mitigation status and monitoring for anomalous answers.

**Source evidence:** “A flaw in DNSSEC validation allowed three widely used DNS resolvers, BIND, Knot Resolver, and PowerDNS Recursor, to return forged addresses for nonexistent names and mark the answers as authenticated.” [DNSSEC Flaw Let Attackers Trick Major DNS Resolvers Into Authenticating Forged Answers](https://thehackernews.com/2026/12/dnssec-flaw-let-attackers-trick-major.html)

**Evidence to request:** Affected-asset inventory, installed versions, remediation status and an exception owner.

**Decision trigger:** If applicability is confirmed, decide on remediation or a documented exception; otherwise record why the finding does not apply.

**Reference controls:** ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)

## Source Highlights

- [CVE-2026-145459: Apple MobileBackup Zero-Day Exploited](https://socradar.io/blog/cve-2026-145459-apple-mobilebackup-zero-day/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-416e796516aa)
- [CISA Adds Two Known Exploited Vulnerabilities to Catalog](https://www.cisa.gov/news-events/alerts/2026/12/22/cisa-adds-two-known-exploited-vulnerabilities-catalog) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a05aa314a345)
- [Defending against a critical JSON.parse vulnerability in Node.js](https://www.microsoft.com/en-us/security/blog/2026/12/22/defending-against-critical-json-parse-vulnerability-node-js/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-91b1498e9375)
- [Critical Mirth Connect vulnerability exploited](https://fieldeffect.com/blog/critical-mirth-connect-vulnerability-exploited) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e1c6a0a38ef9)
- [CVE-2026-113805, CVE-2026-113806, CVE-2026-113807: Cloud Inventory / ScanWorkX / Multiple CVEs](https://www.rapid7.com/blog/post/ve-cve-2026-113805-cve-2026-113806-cve-2026-113807-cloud-inventory-scanworkx) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-e075e7e39ca8)
- [InfraTrust warns of exploited network device flaws, AI-powered attacks](https://www.bleepingcomputer.com/news/security/infratrust-warns-of-exploited-network-device-flaws-ai-powered-attacks/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-4458228db716)
- [Game marketplace itch.io discloses data breach affecting early users](https://www.bleepingcomputer.com/news/security/game-marketplace-itchio-discloses-data-breach-affecting-early-users/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-a47d002bb0a2)
- [DigiCert Breach: QuickFetch Card Skimmer Found on Shopping Cart via OneLink](https://socradar.io/blog/digicert-breach-quickfetch-card-skimmer/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-4c5b0d61e6a9)
- [DNSSEC Flaw Let Attackers Trick Major DNS Resolvers Into Authenticating Forged Answers](https://thehackernews.com/2026/12/dnssec-flaw-let-attackers-trick-major.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-c15c7b001566)
- [LeaderboardCoup Floods skills.sh With 10,000 Malicious AI Skills](https://socradar.io/blog/leaderboardcoup-skills-sh-malicious-ai-agent-skills/) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-f053b55ca4ff)
- [548 Linux Kernel CVEs Land in One Day, Led by 14-Year-Old Local Kernel Memory Read Vulnerability](https://thehackernews.com/2026/12/548-linux-kernel-cves-land-in-one-day.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-48b1fa654dd5)
- [Redis Confirms Stolen Credentials Were Used to Gain Unauthorized Access After Breach](https://thehackernews.com/2026/12/redis-confirms-stolen-credentials-were.html) · [View in SentryDigest](https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-d8c3119d64c6)
