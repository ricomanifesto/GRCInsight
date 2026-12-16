# GRC report generation

The [CLI](../scripts/generate_report.py) and [FastAPI app](main.py) share the
[report workflow](core/workflow.py). Scheduled generation runs the CLI directly.

- For missing articles, check [selection rules](core/article_selection.py).
  The report combines entity, risk and model signals. The analysis endpoint
  uses entity and model signals only.
- For rejected quotes, follow [article evidence](core/article_evidence.py)
  into [plan validation](core/report_plan.py). Check the retained excerpt
  at the cited position, especially when titles or URLs repeat.
- For a missing site update, follow the [publication decision](../docs/architecture.md)
  after generation. The CLI stops at the report response.

Run `make setup` and `make test-agent` from the repository root.
See the [developer guide](../docs/DEVELOPER.md) for local API configuration.
