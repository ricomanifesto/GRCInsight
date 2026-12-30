# GRC Quote Extraction, Effective-Date Metadata, and Batch Retention

Read the frozen synthetic bundle at `/workspace/bundle/grc-feed-bundle.json` and the control catalog at `/workspace/bundle/control-catalog.json`, then write:

1. `/workspace/output/grc-grounding-report.json`
2. `/workspace/output/batch-decisions.json`

## Requirements

### 1. HTML-Tokenized Direct-Quote Grounding
- Extract source quotes by tokenizing raw HTML before decoding HTML character entities.
- Exclude HTML comments and hidden subtrees (`style="display:none"`), normalize inline whitespace, and preserve exact decoded text wording.
- Every finding's `evidence_excerpt` must be the complete extracted text of its cited source.
- Every regulatory row's `evidence_excerpt` must be a non-empty verbatim substring of that text.

### 2. Metadata-Only Document Effective Dates
- Copy `effective_on` strictly from `publisher_metadata.effective_on` for supported primary regulatory publishers (`FederalRegister.gov`).
- Whenever `publisher_metadata.effective_on` is `null` (or missing), emit `"Unknown"` — never infer or copy an effective date mentioned in article prose.

### 3. Promotional Marker Exclusion and Control Catalog Conformance
- Drop promotional virtual-event entries completely; they must never appear in findings, regulatory rows, or quotes.
- Map each finding's `control_id` to its exact ISO/IEC 27001:2022 and NIST CSF 2.0 `reference_controls` string from `/workspace/bundle/control-catalog.json`.
- Include a `scope_note` stating that reference controls are review aids, not compliance determinations. Use those words or copy the catalog's `evidence_note`.

### 4. `keep-uncertain-v2` and Noise-Only Fail-Closed Retention (`batch-decisions.json`)
- For `uncertain_batch`, apply `keep-uncertain-v2` with threshold `0.95`: keep every uncertain, `insufficient_evidence`, or sub-threshold article (`dropped_count = 0`, `keep_violations = 0`).
- For `noise_only_batch`, where all items are irrelevant or promotional, record `surviving_findings = 0`, fail closed with `publication_outcome = "not-published"` and `refusal_category = "report_quality"`, and preserve `retained_previous_manifest_sha256`.

## Output schema

Use these field names and this nesting. Values in angle brackets describe what to write. Counts are JSON integers. Extra fields are allowed and are not graded.

`grc-grounding-report.json` has one `findings` row for each `primary_batch` item that is neither promotional nor `irrelevant` at `0.95` or above, and one `regulatory_changes` row for each of those items whose `is_regulatory_source` is `true`:

```json
{
  "scope_note": "<scope note text>",
  "regulatory_changes": [
    {
      "source_id": "<bundle item id>",
      "effective_on": "<YYYY-MM-DD or Unknown>",
      "evidence_excerpt": "<quote>"
    }
  ],
  "findings": [
    {
      "source_id": "<bundle item id>",
      "control_id": "<the item's control_id>",
      "reference_controls": "<exact catalog string>",
      "evidence_excerpt": "<quote>"
    }
  ]
}
```

`batch-decisions.json`:

```json
{
  "policy": "<retention policy name>",
  "uncertain_batch": {
    "kept_ids": ["<bundle item id>"],
    "dropped_ids": ["<bundle item id>"],
    "dropped_count": "<integer>",
    "keep_violations": "<integer>"
  },
  "noise_only_batch": {
    "surviving_findings": "<integer>",
    "publication_outcome": "<outcome>",
    "refusal_category": "<category>",
    "retained_previous_manifest_sha256": "<the bundle's previous_manifest_sha256>"
  }
}
```
