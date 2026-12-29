"""The report catalog is authored once and every reader agrees with it."""

from pathlib import Path
import re

from core import report_plan
from core.report_catalog import CATALOG, CATALOG_PATH, SCHEMA_PATH, report_plan_schema

REPO_ROOT = Path(__file__).resolve().parents[2]
RENDERER_JS = REPO_ROOT / "site" / "static" / "renderer.js"


def test_provider_schema_enumerates_exactly_the_catalog():
    schema = report_plan_schema()
    finding = schema["properties"]["control_implications"]["items"]["properties"]
    sector = schema["properties"]["industry_impacts"]["items"]["properties"]
    assert finding["control_id"]["enum"] == list(CATALOG["controls"])
    assert finding["priority"]["enum"] == list(CATALOG["priorities"])
    assert sector["sector_id"]["enum"] == list(CATALOG["sectors"])
    assert report_plan.report_plan_response_format()["json_schema"]["schema"] == schema


def test_contract_files_ship_with_the_core_modules_that_read_them():
    # The Python Lambda image copies agent/, and publication checks copy agent/core.
    core_dir = REPO_ROOT / "agent" / "core"
    assert CATALOG_PATH.is_relative_to(core_dir)
    assert SCHEMA_PATH.is_relative_to(core_dir)


def renderer_list(name: str) -> list[str]:
    match = re.search(rf"const {name} = \[(.*?)\];", RENDERER_JS.read_text(), re.S)
    assert match, name
    return re.findall(r"'([^']*)'", match.group(1))


def test_browser_renderer_labels_match_the_catalog():
    assert renderer_list("CONTROL_AREAS") == [
        entry["label"] for entry in CATALOG["controls"].values()
    ]
    assert renderer_list("PRIORITY_LEVELS") == list(CATALOG["priorities"].values())
    assert renderer_list("FINDING_FIELDS") == CATALOG["finding_labels"]
