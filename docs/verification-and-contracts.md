# Verification and Contracts

This document holds the detailed verification contracts, offline replay protocols, and admission rules referenced by the [project README](../README.md).

## Jev Relevance Selection and Offline Replay

Article analysis can use `typesafe/jev-1.13` through OpenRouter's Decisions API. The pilot is runtime-configured. Production report generation enables it by default (`off` remains the application default when no mode is set); set the `GRC_RELEVANCE_MODE` repository variable to `off` (or `shadow`) to roll back. In shadow or enabled mode, `scripts/generate_report.py` stores bounded relevance diagnostics (counts, labels, probabilities, and cost, never article text) in the generated report metadata and names the report handle it belongs to. `scripts/relevance_diagnostics.py` reads `report-data.json` for that run's report handle only and writes at most 8,000 bytes into the workflow job summary without affecting publication. It uses the existing `OPENROUTER_API_KEY`; shadow and enabled modes can incur paid inference charges, even when the report model uses a free route.

- `GRC_RELEVANCE_MODE=off`: the existing generative analysis, with no decision calls.
- `GRC_RELEVANCE_MODE=shadow`: run both analyses and retain the original result. Log aggregate decision timing, resolved models, usage, and uncertainty counts, plus per-article selection records. Shadow does not run the enrichment call, so when decisions are usable its records are a conditional counterfactual (`selection_basis: conditional_on_enrichment`): what enabled mode would select for the same decisions if enrichment succeeded. Report generation skips enrichment in enabled mode, so its selection does not depend on that condition. The records do not show completion, the output after a failed call, or timing. Records for a full fallback come from the legacy result shadow returned (`selection_basis: observed`).
- `GRC_RELEVANCE_MODE=enabled`: apply selection policy `keep-uncertain-v2`.
  - A relevant or irrelevant decision whose selected-label probability meets `GRC_RELEVANCE_MIN_PROBABILITY` (default `0.95`) is accepted.
  - When the decisions are complete and valid, every uncertain or insufficient-evidence article stays selected, including when every article is uncertain.
  - Report generation makes no generative analysis call for those articles. It takes report aggregates from local entity and risk signals, plus GDPR, SOX, PCI DSS, ISO 27001, NIST or CCPA when the title or first 500 characters of one of those articles names it, and records `fallback_status: not_needed`.
  - The analysis API still sends them to one generative call, the whole batch when all are uncertain, which only enriches the aggregates it returns; its prose selections never change article selection. A failed call remains an analysis error for the existing caller to handle, and its selections stay unknown.
  - All articles accepted as irrelevant is a valid zero selection, with no generative call.
  - Unavailable or invalid decisions fall back to the existing analysis for the entire batch.
  - The threshold is a starting value, not a measured guarantee.
  - `keep-uncertain-v1` sent an all-uncertain batch to the existing analysis, whose prose selections could drop every article. Version 2 corrects that.

Each enabled or shadow call records one entry per article position, with no article text. An entry holds:

- the SHA256 of the URL, the raw label, probabilities, and confidence;
- the route, its disposition, and the reason for any full fallback;
- the model selection, with the entity and risk-category overrides kept separate;
- the effective selections of the report workflow (entity OR risk category OR model) and of `/analyze` (entity OR model).

An unknown model selection is never recorded as a drop. Cost unavailable from the provider stays null. Each call also checks the keep contract against the raw labels and probabilities, so an uncertain result cannot pass by being relabeled a full fallback; the count of violating positions is logged as `keep_violations`.

The decision rubric includes concrete security and operational events, control or audit findings, enforcement, and regulatory obligations. Abstract commentary, promotions, and fictional events alone do not qualify; missing or ambiguous evidence remains uncertain. A named regulation is not required for relevance.

The decision path handles up to 64 articles in batches of at most 12, with at most three requests in flight. Each request is capped at 24,000 UTF-8 bytes and each response at 128 KiB. It sees at most 200 title characters and the first 500 characters of content, or summary when content is empty. Its total timeout is `GRC_RELEVANCE_TIMEOUT_SECONDS` (default four, maximum ten), further bounded by the caller deadline with one second reserved for fallback. Failed or uncertain decisions add overhead; the existing fallback is not guaranteed to finish within the remaining caller budget. No decision requests remain running after fallback.

Article positions preserve identity even when titles repeat. Existing local entity signals remain positive, except where a term only occurs inside an unrelated word such as keyboard or directory; the workflow also retains its existing local risk signals. Counts reflect the effective selection. Relevance probabilities are not relevance scores, legal applicability, or incident severity. Report authoring, retained evidence, and publication validation stay on their existing paths, and no source is dropped from report evidence by this pilot.

### Offline Replay and Sample-Size Design

Use independently reviewed cases to compare quality and speed before activation:

```bash
# Each record has an ArticleInput object and an expected label:
# relevant, irrelevant, or insufficient_evidence. Labels never enter model inputs.
cd agent
uv run python ../scripts/benchmark_relevance.py cases.json
# Explicitly make paid calls, without generating or publishing a report:
uv run python ../scripts/benchmark_relevance.py cases.json --run-paid --repeats 3
```

The first command validates a JSON array of `{"article": {...}, "expected": "relevant"}` without network calls. The second reports per-batch p50/p95 times, recall, false positives, and missing results for the current model, the enabled path of the analysis API including its enrichment call, and a local entity baseline. It alternates paired execution order with a fresh service and time budget for each measured path, and reports the fraction of batches and articles requiring fallback. Raw three-label quality and decision usage come from those same enabled calls; final selections are binary. Report generation skips the enrichment call, so these times do not describe it. Measurements also exclude workflow risk overrides and publication, and small replay samples do not establish production p95. Cost unavailable from a provider/client is reported as null. Failed partial batches can still be billed. Logs contain aggregate diagnostics, never article bodies or credentials. Live benchmark results and deployment configuration are required before claiming production speed or quality improvements.

Paid replays also report an `uncertainty` block: completed pairs, pairs with errors, the fraction of completed pairs where the enabled path was faster, and its distribution-free 95% half-width, which is restated in `limits`. Choose sample sizes before collecting cases with `core/evaluation_design.py` or its offline CLI:

```bash
# Hoeffding size for a +/-0.10 one-sided bound at 95%, and label budgets:
python3 scripts/evaluation_design.py --epsilon 0.10 --delta 0.05 --sided one \
  --population 71 --counts 20 50 150
```

Outcomes are scaled to [0, 1]. When cases are archived feed issues sampled without replacement, pass `--population` to apply Serfling's finite-population factor; the helper recommends a census when the required sample reaches the pool size, and a census has no sampling error. These bounds pre-register sample sizes; Wilson or exact intervals remain the reported estimator for observed rates, especially near zero.

## Report Plan v7 and Grounding Verification

### Regulatory Sources and Effective-Date Receipts

New reports separate **Sourced Regulatory Changes** from **Evidence and Decisions**. Regulatory rows require a supported primary publisher, a matching source excerpt, a complete change phrase with exact source casing, and jurisdiction text matching a complete phrase with exact source casing or `Unknown`. The bounded publisher policy and row contract live in `agent/core/report_evidence.py`; source mentions and security news alone cannot establish a regulatory change. Source excerpts are retained in the evidence manifest for publication validation.

**Document effective date** is copied from publisher metadata, never inferred from prose. For selected FederalRegister.gov Rule documents, ingestion reads the public [document API](https://www.federalregister.gov/developers/documentation/api/v1) and retains its `effective_on` field, document identity, API URL, and retrieval timestamp. The prompt, stored report metadata, and evidence manifest share that receipt. Report generation and offline publication validation require the exact recorded date. Text-only sources, unsupported publishers, null dates, and failed lookups display `Unknown`; their source excerpts remain available. Lookups use a fixed HTTPS endpoint, no redirects, and a five-second total budget capped by the remaining invocation deadline. This is the publisher's document-level date, not an interpretation of a particular provision's deadline or legal applicability.

### Structured Plan, Repairs, and Advisory Grounding Checks

Report contract v7 (building directly on v6) is written for compliance, risk, audit, and control owners. The model writes three bounded narrative fields: one or two executive paragraphs that group findings into themes and lead with the most important development, and for each finding a headline and a short statement of why it matters for control assurance. Validation repairs or drops problems instead of refusing the report:

- Narrative fields become plain single lines: markup, links, and line breaks are removed. Missing fields receive application fallbacks, such as a summary built from the finding headlines, and paragraphs cite only sources with a kept finding or regulatory change.
- A finding focus or quotation that differs from its source only in case, quotes, dashes, or spacing is restored to the source's spelling. A focus that is not in the excerpt is kept as a plain review label. An evidence origin is taken from where the quotation actually appears.
- A finding whose quotation cannot be found in its source, or that has an unknown control, is dropped, and an unknown priority becomes medium. A regulatory row that fails the primary-source rules is dropped. Sector mappings and extra fields are ignored.
- The report is refused only when no finding or regulatory change survives. That refusal keeps the field-level diagnostic so the existing retry can correct it.

Grounding rules are advisory and logged as warnings, so they can be tightened against real output. They flag figures (including magnitudes written as words) that are absent from a cited source, along with acronyms, calendar names, and capitalized names after a sentence's first word. They also flag CVE identifiers or severity scores, second-person exposure claims, and obligation, penalty, deadline, compliance-duty, or regulator-notification language that the cited source does not use. Repeated quotations and style limits are flagged as well. Warnings name the field and rule without echoing the text.

Up to six findings retain one source ID each, an exact article-field excerpt and its `summary` or `content` origin, an exact short identifying focus (at most eight words and 80 characters, shorter than its evidence passage), a dominant control, and a review priority. Each headline begins with its focus, followed by a present-tense verb, so the words that distinguish findings come first. Every finding then shows the same fields in the same order: review priority with control area and owner, why it matters, source evidence, evidence to request, decision trigger, and reference controls. Owners, evidence requests, triggers, and the ISO/IEC 27001:2022 Annex A, NIST CSF 2.0, ISO/IEC 42001:2023, NIST AI RMF 1.0, OWASP Top 10 for LLM and Agentic Applications, and MITRE ATLAS reference controls are application-owned review aids, not compliance determinations. One scope note replaces per-line inference labels. Findings follow the order the narrative introduces them, then priority. Identical findings share one entry with all their citations; a quotation already in the regulatory table is referenced without being repeated in the Markdown, and the reading view shows the finding's own quotation instead. Sector-only mappings are refused: the contract has no independently evidenced sector-consequence field, so it omits an Industry section instead of supplying unsupported relevance.

Editorial checks are separate from factual grounding. A v6 or v7 report has one or two cited narrative paragraphs, an application scope note that states conditional applicability, the fixed finding structure, and distinct brief, evidence, and source sections. Each quotation appears once as source evidence. Whole-report recomposition rejects any body that the retained plan does not reproduce exactly. Archived v3, v4, v5, and v6 publications continue to verify with the renderer and contract rules of their own contract version.

Finding headlines and significance text in a v6 or v7 report use the citations on that finding's source-evidence line. CVE validation and reader-surface checks derive this context only when the entire body exactly reproduces the retained plan; every identifier must still occur in the finding's own source inventory. Other report text retains the same-line citation requirement. The reader's camelCase leak heuristic preserves spelling inside exact validated v6/v7 source quotations, including publisher and vendor names, while keeping generated prose and metadata checked.

### Article Evidence Extraction Receipts

Ingestion retains up to two article receipts with their `summary` or `content` origins separately from headline identity. Each receipt contains the original field (`raw_text`, at most 4096 UTF-8 bytes), extraction version 1, and at most 700 characters of extracted text cut at a word boundary. The shared static-text boundary tokenizes raw HTML before decoding text-node entities, so references cannot alter attribute or tag boundaries. It extracts balanced supported HTML, preserves inline word continuity and block spacing, and excludes comments and hidden/non-content subtrees. It refuses oversized input, nested encoding, ambiguous or unknown markup, invisible control/format characters, stylesheets, and presentation-dependent `class`/`style`/`id` attributes. This conservative subset can refuse useful publisher content; it does not execute scripts, fetch resources, or infer CSS visibility.

Findings quote the exact extracted text. Publication re-runs extraction from the retained raw field and version and requires identical text, so a normalization label alone cannot attest a quote. The headline passes through the same boundary only for copy detection; its original identity is unchanged. Canonical character-stream comparison rejects whole, partial, and repeated headline copies despite typography or word splitting. Raw receipts and the selected origin survive storage, composition, manifest, and offline validation; the model sees only extracted eligible passages. Historical origins are never reconstructed from a flattened snippet.

### Catalog, Prior-Archive Orientation, and Reader Projections

The control catalog, priorities, sectors, finding labels, risk keywords, and regulatory publishers are authored in `agent/core/contracts/report-catalog-v7.json`, and the provider schema for report plans in `agent/core/contracts/report-v7.schema.json`. Contract v7 adds the `ai_and_agentic_governance` control area (with ISO/IEC 42001:2023, NIST AI RMF 1.0, OWASP Top 10 for LLM and Agentic Applications, and MITRE ATLAS reference controls) and the `AI and agentic system governance` risk keyword category while preserving `report-catalog-v6.json` and `report-v6.schema.json` verbatim as immutable historical contracts. The renderer in `agent/core/report_plan.py` is versioned: contracts v3 through v6 remain available for exact verification of existing publications, not for new publication. Historical Markdown and manifests are not upgraded. Exact quote correspondence is a mechanical grounding check, not proof of a source's truth, a complete quotation, an appropriate model-selected priority, or legal applicability.

Optional bounded prior-archive lookup (`agent/core/prior_coverage.py`, enabled via `--archive-dir`) performs deterministic, zero-network matching across up to 30 archived v5/v6/v7 `evidence-manifest.json` snapshots strictly earlier than the current run, skipping symlinks, malformed directories, legacy schemas, and `[Virtual Event]` promotions. Matches are restricted strictly to canonical normalized URLs (`normalize_reporting_url`) and CVEs present in the current run's selected `source_evidence`, returning only structured metadata (`archive_id`, `published_at`, `matched_source_ids`, `matched_urls`, `matched_cves`, `control_ids`, `finding_count`) with zero prior prose or foreign URLs. When no archive directory is configured or no current-run evidence matches, the report prompt stays byte-identical to baseline. When matches exist, a bounded orientation block is appended strictly for editorial delta framing; it cannot be cited as a source and does not relax direct-quote grounding.

Retained source positions and original URL identities remain unchanged through storage and publication, including repeated URLs. Markdown destination escaping happens only when rendering links, so it cannot change SentryDigest reporting fragments or shift the plan's source numbers. The reading view uses compact numbered citations keyed by source title and URL, omits the Sourced Regulatory Changes section from HTML while preserving it verbatim in `index.md` and archived `report.md`, and adds a review map below the executive summary when a v5 or v6 plan reproduces the report. Failed-refresh notices derive both displayed timestamps from publication state and keep diagnostics under expandable details.

## Static Artifact and Publication Admission

### Static Artifact Builder and Acceptance

`scripts/build_static_artifact.py` copies the tracked `site/` tree of one commit, byte for byte, into `builds/<sha256>/artifact/` with a prebuilt `deploy/.vercel/output/` layout whose config is only `{"version": 3}`. It refuses files that differ from that commit, symlinks, private or implementation files, incomplete archive entries, missing required files (including `llms.txt` and `current-findings.json`), and JSON or XML that does not parse. Run the builder from a trusted checkout. Its committed site checks validate the copy, and the candidate renderer must match the builder revision because Node executes it during validation. The receipt records both revisions. `current.json` names the accepted build. A failed, interrupted, or concurrent build leaves the accepted build in place.

```bash
make static-artifact REVISION="$(git rev-parse HEAD)" ARTIFACT_STORE=<store> ARTIFACT_RECEIPTS=<receipts-dir>
make test-static-artifact
```

The store and receipts directory must be outside the repository. Route acceptance for a built store is `scripts/tests/static_artifact_acceptance.py`. Reader acceptance in `scripts/tests/artifact_browser/` uses an existing Playwright 1.62.1 install.

`.github/workflows/site-size.yml` builds the committed site every Monday and opens one GitHub issue when the site or its largest file has used 75% of a size limit in `scripts/build_static_artifact.py`. Publishing stops at 100%.

### Provider Price Controls, Model Profiles, and Generation Admission

Every unowned OpenRouter chat route disables provider fallbacks and enforces zero prompt, completion, request, and image price ceilings, including caller-selected aliases or IDs without a `:free` suffix. The documented `:online` modifier and standalone/combined `@preset/` references are refused because they can add separately billed server search/tools outside those token ceilings. The API limit is 16,000 tokens per completion and the standalone CLI defaults to 8,000. If the model reaches its limit without returning text, the client logs a fixed warning and applies the existing retry and deadline rules. The default route is `openrouter/nvidia/nemotron-3.5-lightning:free`.

Scheduled and dispatched runs on this exact route pass `--max-tokens 16000 --extended-report-budget`. Analysis keeps 16,000 tokens and 360 seconds per attempt. Only Lightning report plans get 32,000 tokens and 600 seconds per attempt, including reasoning. All attempts share 1,560 seconds, subject to the earlier caller deadline. The workflow sets a 1,680-second CLI deadline inside a 30-minute step. Other routes keep 16,000 tokens per call, a 780-second shared budget and a 900-second CLI deadline.

The workflow sets `GRC_STAGE_ROUTING=on` by default. This opts the exact Lightning configuration into free analysis and a paid first plan. With relevance decisions enabled, the analysis stage runs only when they are unavailable. Set `GRC_STAGE_ROUTING=off` to restore Lightning first for both stages. The standalone CLI defaults to `off` and requires the extended budget to opt in. Explicit free or off stage settings always override paid selection. The report envelope keeps the configured route and actual author. Each stage records its requested, selected and attested model separately. Starting a stage directly on the paid route produces no failed Lightning attempt.

For each default stage, two consecutive persisted primary transport timeouts on distinct admission keys less than 24 hours apart open its circuit. The second timeout starts six hours of diversion to the other route. Analysis can therefore start paid, while a diverted plan uses free Lightning with no paid fallback. After cooldown the next ordinary invocation of that stage probes the primary once, without a backup. A timeout reopens the circuit. Success or a different observed primary result breaks the streak. At 24 hours after the latest observation, ordinary routing resumes. A local timeout leaves provider dispatch and completion unknown. HTTP errors, exhausted preflight budgets, correction requests, diversions and backup failures cannot create timeout evidence. See `stage_route` for the decision and `model_attempt` for attempts.

The serialized main workflow reads `.github/model-deadlines.json` from refreshed main before invocation. Each stage retains at most two admission keys and Unix timestamps. Missing or invalid history cannot authorize paid analysis. A stage override leaves its saved history untouched. Turning routing off bypasses reads and writes. The standalone command has no persistent circuit by default.

The sidecar travels only with an existing publication or retention commit. Unchanged, skipped, interrupted or superseded runs can leave an earlier timeout uncleared, causing an earlier diversion or an extra probe. Lost timeout observations can delay diversion. On a push race a conflicting retention rebase stops and an automatically rebased publication preserves newer upstream state. No state-only publication is created.

Only a confirmed HTTP 429 or 503 from Lightning permits a reactive switch to the paid route. Both paid paths use a single text-only request to `deepseek/deepseek-v4.1-flash-1214` through the canonical OpenRouter endpoint. It requests low reasoning effort, requires parameter support and zero data retention, denies data collection, and restricts routing to DigitalOcean without provider fallbacks. Each paid request has at most 360 seconds within the shared deadline. A timeout or failed backup ends the stage. A report plan must pass the same evidence checks before publication.

The request caps input at $0.15 and output at $0.60 per million tokens, with zero request and image fees. The budget check reserves all 1,048,576 context tokens as input plus up to 16,000 output tokens, or $0.1668864 against a $0.17 ceiling per stage. The two stages together reserve at most $0.34 per invocation, excluding relevance decisions. Admission requires the exact model and provider, one completed answer, and measured token counts and cost within the limits. Discounted rates are permitted. Missing billing, external keys or tool charges disqualify a response. Rejecting a response cannot reverse a charge already incurred.

The prepared `openrouter/google/gemini-4-argon` profile pins `google-vertex/global` (provider Google), with the default service tier, no fallback, collection denied, ZDR filtering, and text price ceilings of $2/M input and $10/M combined output. It remains disabled for live execution; only the explicit offline mock path is available. ZDR eligibility does not mean zero retention: Vertex can retain flagged prompts for safety for up to 90 days, without training. Review effective provider/account policy and obtain separate data, retention, and budget approval before any future live activation. A policy refusal must stop without relaxing filters or changing account settings.

Generation admission (`publication/cli.js admit`) settles once `report-data.json` identifies the run's report handle as `completed` or `failed`, even when composition or publication subsequently fails. A refused report records `not-published`, preserves the last-good publication, and retains input deduplication; later distinct inputs can proceed. Interrupted runs without a terminal observation leave an unresolved outcome. When either Lightning stage permits a paid backup, generation waits for commit-trailer recovery or explicit `readmit=true` after verification. Until then every run that reaches admission is held: it sends no model request, ends as failed, and names the earlier run and the recovery steps in its error and job summary. Ordinary skips, such as a release that was already processed, stay green. Automatic readmission remains available for Lightning with both stages explicitly free or off, and for other `:free` primary routes. Exhausted plan-validation retries carry an actionable diagnostic as `report_quality`, distinct from a provider-provenance refusal. Publication success is separate from generation and validation success.
