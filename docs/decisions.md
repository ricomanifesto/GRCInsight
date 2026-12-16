# Report decisions

## Keep source positions stable through rendering

Two feed entries can share a URL and carry different excerpts. Collapsing
them by URL before validating the report could bind a quote to the wrong
entry. The [workflow](../agent/core/workflow.py) assigns positions after selection.
The [plan](../agent/core/report_plan.py) refers to those positions, and the
[composer](../scripts/compose_site_report.py) keeps the evidence alongside
the rendered Markdown.

The manifest can contain repeated URLs. The reading view can still group
citations without changing which text supported each finding. When changing
citation formatting, check duplicate URLs and escaping in the
[plan tests](../agent/tests/test_report_plan.py) and run `make check-site`.

## Limit historical comparisons to reproducible reports

A URL can appear in older prose without a reliable mapping to a control.
[Source history](../scripts/source_history.py) compares reports only when
their v5 or v6 plan reproduces the published text. Older reports stay
readable. The archive shows gaps in comparable coverage.

As a result, “first cited” means the earliest match in that comparable set.
A new report format needs a reproducible mapping before its findings can
participate in the comparison. See the [site builder tests](../agent/tests/test_site_builder.py)
for a plan that fails to reproduce the published text.
