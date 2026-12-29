"""Production publication: public-site configuration, site URL boundary, the
generation admission path, and the publisher workflow."""

import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
SITE_CONFIG = json.loads((ROOT / "publication" / "site.json").read_text())
LEGAL_STATES = (
    {"mode": "disabled", "proof": "off"},
    {"mode": "prepare", "proof": "off"},
    {"mode": "prepare", "proof": "on"},
    {"mode": "active", "proof": "on"},
)
PRODUCTION = {
    "SentryDigest": "https://sentrydigest.ricomanifesto.com/",
    "SentryInsight": "https://sentryinsight.ricomanifesto.com/",
    "GRCInsight": "https://grcinsight.ricomanifesto.com/",
}


def _legacy(site: str) -> str:
    return f"https://ricomanifesto.github.io/{site}/"


def _emitted(site: str) -> str:
    origins = SITE_CONFIG["origins"][site]
    return origins[origins["emitted"]]


def _workflow(name: str) -> str:
    return (ROOT / ".github" / "workflows" / name).read_text()


def test_publication_configuration_is_a_legal_activation_state():
    # Any legal state passes the ordinary gates; the shipped initial state is
    # verified separately as a candidate fact.
    config = SITE_CONFIG
    assert config["site"] == "GRCInsight"
    assert config["publication"] in LEGAL_STATES
    for site, production in PRODUCTION.items():
        assert config["origins"][site]["legacy"] == _legacy(site)
        assert config["origins"][site]["production"] == production
        assert config["origins"][site]["emitted"] in ("legacy", "production")
    assert config["payload_builder"] == ["python3", "-B", "scripts/build_static_artifact.py"]
    assert "consumers" not in config
    assert config["publication"] == {"mode": "active", "proof": "on"}


def test_site_urls_come_from_the_emitted_origin():
    import build_site
    import check_site_report
    from public_site import accepted_origins, emitted_origin

    assert emitted_origin("GRCInsight") == _emitted("GRCInsight")
    assert build_site.PUBLIC_SITE_URL == _emitted("GRCInsight")
    assert check_site_report.PUBLIC_SITE_URL == _emitted("GRCInsight")
    assert accepted_origins("SentryDigest") == (
        "https://ricomanifesto.github.io/SentryDigest/",
        "https://sentrydigest.ricomanifesto.com/",
    )


def test_evidence_feed_home_accepts_both_configured_digest_origins():
    import check_site_report
    from public_site import accepted_origins

    # Evidence feed homes keep the existing public-URL validation, which
    # already accepts either configured SentryDigest origin.
    for url in accepted_origins("SentryDigest"):
        assert check_site_report.canonical_public_url(url, "feed home") == url
    assert not hasattr(check_site_report, "check_feed_home_url")


@pytest.mark.parametrize("emitted", ["legacy", "production"])
def test_every_legal_state_and_emission_keeps_report_history_valid(tmp_path, emitted):
    config = json.loads(json.dumps(SITE_CONFIG))
    config["publication"] = LEGAL_STATES[0]
    for origins in config["origins"].values():
        origins["emitted"] = emitted
    config_path = tmp_path / "site.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    script = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, "scripts")
import public_site
public_site.SITE_CONFIG_PATH = Path({str(config_path)!r})
import build_site
import check_site_report
check_site_report.validate_archive_history(Path("site/archive"), Path("site/archive/index.html").read_text())
feed_homes = [check_site_report.canonical_public_url(url, "feed home") for url in public_site.accepted_origins("SentryDigest")]
print(json.dumps({{"build": build_site.PUBLIC_SITE_URL, "check": check_site_report.PUBLIC_SITE_URL, "feed_homes": feed_homes}}))
"""
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    observed = json.loads(result.stdout)
    expected = PRODUCTION["GRCInsight"] if emitted == "production" else _legacy("GRCInsight")
    assert observed["build"] == observed["check"] == expected
    # Archived reports keep the origins they were written with and still
    # validate; evidence feed homes from either Digest origin stay accepted.
    assert observed["feed_homes"] == [_legacy("SentryDigest"), PRODUCTION["SentryDigest"]]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is required")
def test_shared_publication_kit(tmp_path):
    """Run the kit's test files side by side, one Node process per file.

    One kit test lists the temporary directory to prove that scratch directories
    are removed, and other files create scratch directories with the same names.
    Each file gets its own TMPDIR so that it sees only its own.
    """
    tests = sorted((ROOT / "publication" / "test").glob("*.test.js"))
    assert tests

    def run(test: Path) -> subprocess.CompletedProcess[str]:
        scratch = tmp_path / test.name
        scratch.mkdir()
        return subprocess.run(
            ["node", "--test", "--test-concurrency=1", str(test)],
            cwd=ROOT,
            env={**os.environ, "TMPDIR": str(scratch)},
            capture_output=True,
            text=True,
            check=False,
        )

    with ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        results = list(pool.map(run, tests))
    failures = [
        f"{test.name}\n{result.stdout[-4000:]}{result.stderr[-2000:]}"
        for test, result in zip(tests, results)
        if result.returncode != 0
    ]
    assert not failures, "\n".join(failures)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is required")
def test_schedule_preflight_script():
    result = subprocess.run(
        ["node", "--test", str(ROOT / "scripts" / "tests" / "test_schedule_preflight.mjs")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr[-2000:]


def test_only_sentrydigest_releases_can_start_event_driven_generation():
    workflow = _workflow("generate-report.yml")
    assert re.search(r"on:\n  repository_dispatch:\n    types: \[sentrydigest-updated\]\n", workflow)
    assert "readmit:" in workflow
    admit = workflow.index("- name: Admit generation")
    assert admit < workflow.index("- name: Generate GRC report")
    assert re.search(
        r"- name: Generate GRC report\n\s+id: generate\n\s+if: steps\.admission\.outputs\.decision == 'admitted'",
        workflow,
    )


def test_admitted_events_send_the_snapshot_and_record_the_paid_call():
    workflow = _workflow("generate-report.yml")
    assert "*:free) READMIT=true ;;" in workflow
    assert "ADMITTED_FEED_URL: ${{ steps.admission.outputs.feed_url }}" in workflow
    assert re.search(r'if \[ -n "\$ADMITTED_FEED_URL" \]; then\n\s+FEED_URL="\$ADMITTED_FEED_URL"', workflow)
    start = workflow.index("- name: Record generation start")
    generate = workflow.index("- name: Generate GRC report")
    evaluate = workflow.index("- name: Evaluate generated report")
    assert start < generate < evaluate
    assert 'node publication/cli.js invoked --key "$ADMISSION_KEY" --run-id "$GITHUB_RUN_ID"' in workflow
    assert "--handle" not in workflow
    assert 'REPORT_ID="report-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"' in workflow
    assert "ADMISSION_FEED: ${{ steps.admission.outputs.feed_url }}" in workflow
    assert "Admission-Key:" in workflow
    assert "Admission-Feed:" in workflow
    assert "if: always() && steps.start.outcome == 'success'" in workflow
    assert "node publication/cli.js complete" in workflow


def test_retained_and_published_commits_reach_the_publisher():
    workflow = _workflow("generate-report.yml")
    assert re.search(
        r"  generate-report:\n    needs: preflight\n"
        r"    if: github\.ref == 'refs/heads/main' && needs\.preflight\.outputs\.should_run == 'true'\n",
        workflow,
    )
    assert re.search(r"outputs:\n\s+head_sha: \$\{\{ steps\.head\.outputs\.head_sha \}\}", workflow)
    # The pushed remote head, not the run-start commit or an unpushed local one.
    assert 'git fetch --quiet origin "$GITHUB_REF_NAME"\n        echo "head_sha=$(git rev-parse FETCH_HEAD)" >> "$GITHUB_OUTPUT"' in workflow
    assert re.search(
        r"  publish:\n    needs: \[preflight, generate-report\]\n    if: always\(\) && github\.ref == 'refs/heads/main'\n"
        r"    permissions:\n      contents: write\n"
        r"    uses: \./\.github/workflows/publish-production\.yml\n    with:\n"
        r"      invocation: publish\n"
        r"      source_sha: \$\{\{ needs\.generate-report\.outputs\.head_sha \|\| github\.sha \}\}",
        workflow,
    )
    assert "deploy-site.yml" not in workflow
    assert "Dispatch Pages deployment" not in workflow
    assert "cancel-in-progress: false" in workflow
    assert "cancel-in-progress: true" not in workflow


def test_publisher_workflow_is_explicit_and_serialized():
    workflow = _workflow("publish-production.yml")
    assert re.search(r"^on:\n  workflow_call:", workflow, re.M)
    assert "  workflow_dispatch:" in workflow
    assert not re.search(r"^  (push|schedule|repository_dispatch):", workflow, re.M)
    assert re.search(r"^permissions:\n  contents: read\n", workflow, re.M)
    assert "  publish:\n    if: github.ref == 'refs/heads/main'\n    permissions:\n      contents: write\n" in workflow
    assert "group: publish-production\n  cancel-in-progress: false" in workflow
    assert re.search(r"- name: Run repository gate\n\s+if: inputs\.invocation == 'publish'\n\s+run: make check-site", workflow)
    assert "secrets." not in workflow and "actions: write" not in workflow


def test_reader_links_use_emitted_origins_without_rewriting_evidence():
    import build_site
    from public_site import emitted_origin

    markdown = '## Sources\n' + '\n'.join(
        f'[Source {site}](https://ricomanifesto.github.io/{site}/archive/2026-11-06/?view=full#item-1)'
        for site in PRODUCTION
    )
    original = markdown
    html = build_site.render_report(markdown)
    for site in PRODUCTION:
        assert f'href="{emitted_origin(site)}archive/2026-11-06/?view=full#item-1"' in html
    assert markdown == original


def test_reader_links_do_not_rewrite_unrelated_hosts_or_prefixes():
    import build_site

    urls = [
        'https://ricomanifesto.github.io/SentryDigest-other/archive/',
        'https://example.com/SentryDigest/#source',
        'https://ricomanifesto.github.io.evil.example/SentryDigest/',
    ]
    html = build_site.render_report('## Sources\n' + '\n'.join(f'[Source]({url})' for url in urls))
    for url in urls:
        assert f'href="{url}"' in html
