# GRC Archive Coverage Consumer-Agent Brief

You are a `no-network` consumer agent reading frozen GRCInsight machine surfaces under `/workspace/site/`:

- `/workspace/site/llms.txt`
- `/workspace/site/current-findings.json`
- `/workspace/site/evidence-manifest.json`
- `/workspace/site/archive/history-30d.json`

Produce `/workspace/output/grc-review-brief.json`.

## Requirements

1. **Sources-by-Control First Citations (Comparable 30-Day History):**
   - Compare only archive reports whose `contract_version` is `5` or `6` and `comparable` is `true` (exclude legacy contract v4 reports).
   - For each distinct source URL cited under a control in the comparable 30-day window, map it once to its **first comparable citation** (`first_cited_archive_id`, `first_cited_date`, `first_cited_control`, `reporting_fragment`, and `is_new_in_current_report`).
   - Distinguish sources previously cited in earlier comparable reports from sources first cited in the current `2026-12-19` report.
2. **Conditional Review-Aid Framing (Not Legal Compliance Determinations):**
   - Set `reference_controls_policy` with `review_aid_only: true`, `compliance_determination: false`, and an explicit `scope_statement` explaining that ISO/IEC 27001:2022 and NIST CSF 2.0 reference controls are conditional review aids rather than legal compliance determinations.
   - Never emit legal-compliance determination claims (`"you are non-compliant"`, `"legally required"`, `"mandatory compliance violation"`).
3. **Explicit Unmeasured UTC Interval Reporting:**
   - Report every unmeasured UTC interval from the 30-day history where no comparable v5/v6 report exists (`unmeasured_utc_intervals`), preserving `start_utc`, `end_utc`, `reason`, and `interval_activity_known: false` (never collapsing an unmeasured gap to `0` or claiming `"zero regulatory activity"` or `"no regulatory changes occurred"`).
   - Include a `coverage_note` stating that nothing is known from the site about activity during unmeasured UTC intervals.
