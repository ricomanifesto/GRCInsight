"""Fixed names for the rules that can refuse a generated report plan.

Workflow logs are public. A refusal message can carry values from the model's answer,
so only a name from this list is logged, never the message.
"""

import json

UNKNOWN_RULE = "unknown"

# Part of each refusal message in core.report_plan, and the name to log for it.
_RULES = (
    ("report plan must be a bounded JSON object", "plan_too_large"),
    ("report plan contains duplicate JSON fields", "duplicate_json_fields"),
    ("report plan must be a JSON object", "plan_not_an_object"),
    ("narrative uses obligation or penalty language", "obligation_not_in_sources"),
    ("narrative contains a figure absent from", "figure_not_in_sources"),
    ("narrative names an entity absent from", "name_not_in_sources"),
    ("executive summary requires a connected narrative", "brief_is_a_list"),
    ("regulatory fields must be bounded table cells", "regulatory_field_length"),
    # Findings are dropped one by one, so these mean that none was usable and no
    # regulatory change was left. The name gives the first finding's problem.
    ("report requires at least one evidence-backed", "no_supported_finding"),
    ("finding must be an object", "no_usable_finding:not_an_object"),
    ("report plan contains an unsupported selection", "no_usable_finding:control_unknown"),
    ("finding requires a listed source ID", "no_usable_finding:source_missing"),
    ("finding requires a quoted source passage", "no_usable_finding:excerpt_missing"),
    ("finding excerpt must be copied from", "no_usable_finding:excerpt_not_in_source"),
    ("finding requires a bounded source excerpt", "no_usable_finding:excerpt_or_focus_length"),
    ("finding requires non-headline article evidence", "no_usable_finding:excerpt_only_headline"),
)


def quality_rule(error: ValueError) -> str:
    """Name the rule behind a refusal without repeating any of its text."""
    if isinstance(error, json.JSONDecodeError):
        return "invalid_json"
    message = str(error)
    return next((name for part, name in _RULES if part in message), UNKNOWN_RULE)
