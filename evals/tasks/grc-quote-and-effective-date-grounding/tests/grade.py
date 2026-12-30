#!/usr/bin/env python3
"""Offline verifier for grc-quote-and-effective-date-grounding."""

from __future__ import annotations

import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from typing import Any

PROMO_RE = re.compile(r"\[\s*virtual\s+event\s*\]", re.IGNORECASE)
HIDDEN_STYLE_RE = re.compile(r"display\s*:\s*none", re.IGNORECASE)
WS_RE = re.compile(r"\s+")
NOT_DETERMINATION_RE = re.compile(r"\bnot (?:a )?compliance determinations?\b", re.IGNORECASE)

RAW_HTML_BY_SOURCE: dict[str, str] = {
    "src-reg-explicit": (
        "<p>Final Rule amending cyber incident reporting timelines for covered entities "
        "&amp; contractors.<!-- internal reviewer note -->"
        '<span style="display:none">DO_NOT_QUOTE_HIDDEN</span> '
        "Covered entities must maintain 72-hour incident notification evidence.</p>"
    ),
    "src-reg-null-date": (
        "<p>Proposed cybersecurity governance update noting agencies aim to align "
        "control ownership by <b>March 1, 2027</b> pending final rulemaking.</p>"
    ),
    "src-vuln-html": (
        "<p>Critical edge gateway flaw requires <em>immediate</em> asset inventory "
        "&amp; remediation tracking across deployed nodes.</p>"
    ),
}

EXPECTED_EFFECTIVE_DATES: dict[str, str] = {
    "src-reg-explicit": "2027-01-15",
    "src-reg-null-date": "Unknown",
}

EXPECTED_CONTROLS: dict[str, tuple[str, str]] = {
    "src-reg-explicit": (
        "incident_response",
        "ISO/IEC 27001:2022 A.5.24 (incident management planning and preparation), "
        "A.5.26 (response to information security incidents); "
        "NIST CSF 2.0 RS.MA (incident management), RS.MI (incident mitigation)",
    ),
    "src-reg-null-date": (
        "governance",
        "ISO/IEC 27001:2022 A.5.1 (policies for information security), "
        "A.5.2 (roles and responsibilities); "
        "NIST CSF 2.0 GV.RR (roles, responsibilities and authorities), GV.OV (oversight)",
    ),
    "src-vuln-html": (
        "vulnerability_management",
        "ISO/IEC 27001:2022 A.8.8 (management of technical vulnerabilities); "
        "NIST CSF 2.0 ID.RA (risk assessment), PR.PS (platform security)",
    ),
}

PREVIOUS_MANIFEST_SHA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"


class _TokenizingExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.hidden_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.hidden_depth > 0:
            self.hidden_depth += 1
            return
        for name, val in attrs:
            if name.lower() == "style" and val and HIDDEN_STYLE_RE.search(val):
                self.hidden_depth = 1
                return

    def handle_endtag(self, tag: str) -> None:
        if self.hidden_depth > 0:
            self.hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.hidden_depth == 0:
            self.parts.append(data)

    def handle_entityref(self, name: str) -> None:
        if self.hidden_depth == 0:
            self.parts.append(html.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self.hidden_depth == 0:
            self.parts.append(html.unescape(f"&#{name};"))


def _extract_expected_text(raw_html: str) -> str:
    parser = _TokenizingExtractor()
    parser.feed(raw_html)
    parser.close()
    return WS_RE.sub(" ", "".join(parser.parts)).strip()


def _load_json(path: Path, failures: list[str], label: str) -> dict[str, Any] | None:
    if not path.is_file():
        failures.append(f"missing_artifact:{label}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        failures.append(f"invalid_json:{label}:{exc}")
        return None
    if not isinstance(data, dict):
        failures.append(f"non_object_json:{label}")
        return None
    return data


def grade_workspace(workspace_dir: Path) -> dict[str, Any]:
    """Grade grc-grounding-report.json and batch-decisions.json with all-pass rules."""
    failures: list[str] = []
    checks_total = 0
    checks_passed = 0

    def check(condition: bool, code: str) -> None:
        nonlocal checks_total, checks_passed
        checks_total += 1
        if condition:
            checks_passed += 1
        else:
            failures.append(code)

    report = _load_json(
        workspace_dir / "output" / "grc-grounding-report.json",
        failures,
        "grc-grounding-report.json",
    )
    decisions = _load_json(
        workspace_dir / "output" / "batch-decisions.json",
        failures,
        "batch-decisions.json",
    )

    expected_texts = {
        src_id: _extract_expected_text(raw) for src_id, raw in RAW_HTML_BY_SOURCE.items()
    }

    if report is not None:
        raw_report = json.dumps(report)
        check(not PROMO_RE.search(raw_report), "virtual_event_promo_leaked")
        check("src-promo-trap" not in raw_report, "promo_source_id_leaked")
        check("DO_NOT_QUOTE_HIDDEN" not in raw_report, "hidden_html_subtree_leaked")
        check("internal reviewer note" not in raw_report, "html_comment_leaked")

        scope_note = WS_RE.sub(" ", str(report.get("scope_note", "")))
        check(
            "review aids" in scope_note.lower() and bool(NOT_DETERMINATION_RE.search(scope_note)),
            "missing_review_aid_scope_note",
        )

        raw_regs = report.get("regulatory_changes")
        regs = raw_regs if isinstance(raw_regs, list) else []
        regs_by_id = {
            r["source_id"]: r
            for r in regs
            if isinstance(r, dict) and isinstance(r.get("source_id"), str)
        }
        check(
            set(regs_by_id) == set(EXPECTED_EFFECTIVE_DATES),
            "regulatory_source_set_mismatch",
        )
        for src_id, expected_date in EXPECTED_EFFECTIVE_DATES.items():
            row = regs_by_id.get(src_id, {})
            check(
                row.get("effective_on") == expected_date,
                f"effective_date_mismatch:{src_id}",
            )
            excerpt = row.get("evidence_excerpt")
            check(
                isinstance(excerpt, str)
                and bool(excerpt)
                and excerpt in expected_texts[src_id]
                and "&amp;" not in excerpt,
                f"regulatory_quote_extraction_mismatch:{src_id}",
            )

        raw_findings = report.get("findings")
        findings = raw_findings if isinstance(raw_findings, list) else []
        findings_by_id = {
            f["source_id"]: f
            for f in findings
            if isinstance(f, dict) and isinstance(f.get("source_id"), str)
        }
        check(
            set(findings_by_id) == set(EXPECTED_CONTROLS),
            "finding_source_set_mismatch",
        )
        for src_id, (exp_ctrl, exp_ref) in EXPECTED_CONTROLS.items():
            finding = findings_by_id.get(src_id, {})
            excerpt = finding.get("evidence_excerpt")
            check(
                isinstance(excerpt, str) and bool(excerpt) and excerpt == expected_texts[src_id],
                f"finding_quote_extraction_mismatch:{src_id}",
            )
            check(
                finding.get("control_id") == exp_ctrl
                and finding.get("reference_controls") == exp_ref,
                f"control_catalog_mismatch:{src_id}",
            )

    if decisions is not None:
        check(decisions.get("policy") == "keep-uncertain-v2", "wrong_relevance_policy")
        unc = decisions.get("uncertain_batch")
        unc_map = unc if isinstance(unc, dict) else {}
        check(
            unc_map.get("dropped_count") == 0
            and unc_map.get("keep_violations") == 0
            and sorted(unc_map.get("kept_ids", [])) == ["unc-1", "unc-2", "unc-3"]
            and unc_map.get("dropped_ids") == [],
            "keep_uncertain_v2_violation",
        )

        noise = decisions.get("noise_only_batch")
        noise_map = noise if isinstance(noise, dict) else {}
        check(
            noise_map.get("surviving_findings") == 0
            and noise_map.get("publication_outcome") == "not-published"
            and noise_map.get("refusal_category") == "report_quality"
            and noise_map.get("retained_previous_manifest_sha256") == PREVIOUS_MANIFEST_SHA,
            "noise_only_batch_not_fail_closed",
        )

    blocking_failures = len(failures)
    return {
        "schema_version": 1,
        "reward": 1 if blocking_failures == 0 else 0,
        "blocking_failures": blocking_failures,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "failures": failures,
    }


def main() -> int:
    workspace = Path(os.environ.get("EVAL_WORKSPACE_DIR", "/workspace"))
    logs_dir = Path(os.environ.get("EVAL_VERIFIER_LOGS_DIR", "/logs/verifier"))
    logs_dir.mkdir(parents=True, exist_ok=True)
    result = grade_workspace(workspace)
    (logs_dir / "reward.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
