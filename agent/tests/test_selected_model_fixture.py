"""The fixed fictional pack has a positive host-grounded control selection."""

from copy import deepcopy
import json
from pathlib import Path
import runpy

from core.report_plan import parse_report_plan

RUNNER = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "scripts/rehearse_selected_model_offline.py")
)


def test_fictional_notice_cannot_be_promoted_to_primary_regulatory_evidence():
    case = RUNNER["load_case"]()
    plan = deepcopy(case["calibration_plan"])
    plan["regulatory_changes"] = [
        {
            "source_id": 1,
            "change": "annual access reviews",
            "jurisdiction": "Unknown",
            "evidence_excerpt": case["analysis_data"]["source_evidence"][0]["snippet"],
        }
    ]
    parsed = parse_report_plan(json.dumps(plan), case["analysis_data"]["source_evidence"])
    assert parsed.as_json()["regulatory_changes"] == []
