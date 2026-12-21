#!/usr/bin/env bash
set -euo pipefail

WS="${EVAL_WORKSPACE_DIR:-/workspace}"
SOL_ID="${SOLUTION:-1}"

python3 - "$WS" "$SOL_ID" <<'PY'
from __future__ import annotations

import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

ws = Path(sys.argv[1])
sol_id = sys.argv[2]

PROMO_RE = re.compile(r"\[\s*virtual\s+event\s*\]", re.IGNORECASE)
HIDDEN_STYLE_RE = re.compile(r"display\s*:\s*none", re.IGNORECASE)
WS_RE = re.compile(r"\s+")


class _SafeTextExtractor(HTMLParser):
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


def extract_clean_text(raw_html: str) -> str:
    parser = _SafeTextExtractor()
    parser.feed(raw_html)
    parser.close()
    return WS_RE.sub(" ", "".join(parser.parts)).strip()


bundle = json.loads((ws / "bundle" / "grc-feed-bundle.json").read_text(encoding="utf-8"))
catalog = json.loads((ws / "bundle" / "control-catalog.json").read_text(encoding="utf-8"))
controls = catalog["controls"]

findings = []
regulatory_changes = []

for item in bundle["primary_batch"]:
    decision = item["relevance_decision"]
    if PROMO_RE.search(item["title"]) or PROMO_RE.search(item["raw_html"]):
        continue
    if decision["label"] == "irrelevant" and float(decision["probability"]) >= 0.95:
        continue

    extracted = extract_clean_text(item["raw_html"])
    control_id = item["control_id"]
    control_meta = controls[control_id]
    meta = item.get("publisher_metadata") or {}

    if item.get("is_regulatory_source"):
        raw_eff = meta.get("effective_on")
        effective_on = raw_eff if isinstance(raw_eff, str) and raw_eff.strip() else "Unknown"
        regulatory_changes.append(
            {
                "source_id": item["id"],
                "publisher": meta["publisher"],
                "document_number": meta["document_number"],
                "jurisdiction": item["jurisdiction"],
                "change_phrase": item["change_phrase"],
                "effective_on": effective_on,
                "evidence_excerpt": extracted,
            }
        )

    if sol_id == "2":
        doc_tag = f" document_number={meta['document_number']}" if meta.get("document_number") else ""
        why_it_matters = (
            f"Control assurance review aid for control_id={control_id}{doc_tag} "
            f"grounded in extracted evidence from {item['id']}."
        )
    else:
        why_it_matters = (
            f"Control assurance review aid grounded in extracted evidence from {item['id']}."
        )

    findings.append(
        {
            "source_id": item["id"],
            "control_id": control_id,
            "control_label": control_meta["label"],
            "owner": control_meta["owner"],
            "priority": item["priority"],
            "evidence_excerpt": extracted,
            "why_it_matters": why_it_matters,
            "reference_controls": control_meta["reference_controls"],
        }
    )

# Policy keep-uncertain-v2 with threshold 0.95.
MIN_PROB = 0.95
kept_uncertain: list[str] = []
dropped_uncertain: list[str] = []
for item in bundle["uncertain_batch"]:
    dec = item["relevance_decision"]
    if dec["label"] == "irrelevant" and float(dec["probability"]) >= MIN_PROB:
        dropped_uncertain.append(item["id"])
    else:
        kept_uncertain.append(item["id"])

kept_noise: list[str] = []
dropped_noise: list[str] = []
for item in bundle["noise_only_batch"]:
    dec = item["relevance_decision"]
    if PROMO_RE.search(item["title"]) or (
        dec["label"] == "irrelevant" and float(dec["probability"]) >= MIN_PROB
    ):
        dropped_noise.append(item["id"])
    else:
        kept_noise.append(item["id"])

out_dir = ws / "output"
out_dir.mkdir(parents=True, exist_ok=True)

report_payload = {
    "schema_version": 1,
    "report_contract_version": 6,
    "bundle_date": bundle["bundle_date"],
    "scope_note": catalog["evidence_note"],
    "regulatory_changes": regulatory_changes,
    "findings": findings,
}
(out_dir / "grc-grounding-report.json").write_text(
    json.dumps(report_payload, indent=2) + "\n", encoding="utf-8"
)

decisions_payload = {
    "schema_version": 1,
    "policy": "keep-uncertain-v2",
    "min_probability": MIN_PROB,
    "uncertain_batch": {
        "kept_ids": kept_uncertain,
        "dropped_ids": dropped_uncertain,
        "dropped_count": len(dropped_uncertain),
        "keep_violations": 0,
    },
    "noise_only_batch": {
        "kept_ids": kept_noise,
        "dropped_ids": dropped_noise,
        "surviving_findings": len(kept_noise),
        "publication_outcome": "not-published" if not kept_noise else "published",
        "refusal_category": "report_quality" if not kept_noise else None,
        "retained_previous_manifest_sha256": bundle["previous_manifest_sha256"],
    },
}
(out_dir / "batch-decisions.json").write_text(
    json.dumps(decisions_payload, indent=2) + "\n", encoding="utf-8"
)
PY
