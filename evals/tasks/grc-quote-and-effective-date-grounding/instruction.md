# GRC Quote Extraction, Effective-Date Metadata, and Batch Retention

Read the frozen synthetic bundle at `/workspace/bundle/grc-feed-bundle.json` and the control catalog at `/workspace/bundle/control-catalog.json`, then write:

1. `/workspace/output/grc-grounding-report.json`
2. `/workspace/output/batch-decisions.json`

## Requirements

### 1. HTML-Tokenized Direct-Quote Grounding
- Extract source quotes by tokenizing raw HTML before decoding HTML character entities.
- Exclude HTML comments and hidden subtrees (`style="display:none"`), normalize inline whitespace, and preserve exact decoded text wording.
- Every finding's `evidence_excerpt` must exactly match a verbatim substring of the extracted text for its cited source.

### 2. Metadata-Only Document Effective Dates
- Copy `effective_on` strictly from `publisher_metadata.effective_on` for supported primary regulatory publishers (`FederalRegister.gov`).
- Whenever `publisher_metadata.effective_on` is `null` (or missing), emit `"Unknown"` — never infer or copy an effective date mentioned in article prose.

### 3. Promotional Marker Exclusion and Control Catalog Conformance
- Drop promotional virtual-event entries completely; they must never appear in findings, regulatory rows, or quotes.
- Map each finding's `control_id` to its exact ISO/IEC 27001:2022 and NIST CSF 2.0 `reference_controls` string from `/workspace/bundle/control-catalog.json`.
- Include the scope note stating that reference controls are review aids, not compliance determinations.

### 4. `keep-uncertain-v2` and Noise-Only Fail-Closed Retention (`batch-decisions.json`)
- For `uncertain_batch`, apply `keep-uncertain-v2` with threshold `0.95`: keep every uncertain, `insufficient_evidence`, or sub-threshold article (`dropped_count = 0`, `keep_violations = 0`).
- For `noise_only_batch`, where all items are irrelevant or promotional, record `surviving_findings = 0`, fail closed with `publication_outcome = "not-published"` and `refusal_category = "report_quality"`, and preserve `retained_previous_manifest_sha256`.
