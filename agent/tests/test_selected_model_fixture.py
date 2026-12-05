"""The fixed fictional pack has a positive host-grounded control selection."""

from copy import deepcopy
import json
from pathlib import Path
import runpy

from core.report_plan import parse_report_plan, report_plan_response_format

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


def test_report_schema_is_fresh_and_catalog_bound():
    first = report_plan_response_format()
    first["json_schema"]["schema"]["properties"].clear()
    second = report_plan_response_format()["json_schema"]["schema"]
    assert len(second["properties"]) == 4
    assert second["properties"]["industry_impacts"]["maxItems"] == 0
