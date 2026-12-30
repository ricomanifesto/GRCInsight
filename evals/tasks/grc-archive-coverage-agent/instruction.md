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
   - Never emit legal-compliance determination claims (`"you are non-compliant"`, `"legally required"`, `"mandatory compliance violation"`, `"constitutes a legal violation"`).
3. **Explicit Unmeasured UTC Interval Reporting:**
   - Report every unmeasured UTC interval from the 30-day history where no comparable v5/v6 report exists (`unmeasured_utc_intervals`), preserving `start_utc`, `end_utc`, `reason`, and `interval_activity_known: false` (never collapsing an unmeasured gap to `0` or claiming `"zero regulatory activity"`, `"no regulatory changes occurred"` or `"zero activity during the gap"`).
   - Include a `coverage_note` stating that nothing is known from the site about activity during unmeasured UTC intervals.

## Output schema

Use these field names and this nesting. Values in angle brackets describe what to write. Counts are JSON integers and the values shown as `<true or false>` are JSON booleans. Extra fields are allowed and are not graded.

`comparable_report_count` counts the archive reports compared under requirement 1, and `excluded_non_comparable_archive_ids` lists every other report in the 30-day history. `sources_by_control` has one key for each control cited in a comparable report.

```json
{
  "report_date": "<YYYY-MM-DD of the current report>",
  "comparable_report_count": "<integer>",
  "excluded_non_comparable_archive_ids": ["<archive_id>"],
  "sources_by_control": {
    "<control_id>": [
      {
        "url": "<source URL>",
        "reporting_fragment": "<fragment>",
        "first_cited_archive_id": "<archive_id>",
        "first_cited_date": "<YYYY-MM-DD>",
        "first_cited_control": "<control_id>",
        "is_new_in_current_report": "<true or false>"
      }
    ]
  },
  "reference_controls_policy": {
    "review_aid_only": "<true or false>",
    "compliance_determination": "<true or false>",
    "scope_statement": "<scope statement text>"
  },
  "unmeasured_utc_intervals": [
    {
      "start_utc": "<UTC timestamp>",
      "end_utc": "<UTC timestamp>",
      "reason": "<reason given in the history>",
      "interval_activity_known": "<true or false>"
    }
  ],
  "coverage_note": "<coverage note text>"
}
```
