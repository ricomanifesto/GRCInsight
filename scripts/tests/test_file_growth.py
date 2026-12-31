"""Unit tests for the advisory >2,000-LOC file-growth reporter."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from check_file_growth import (  # noqa: E402
    collect_growth_warnings,
    is_eligible_path,
    main,
)

GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=GIT_ENV,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _init_repo(repo: Path) -> None:
    _git(repo, "init", "--quiet", "--initial-branch=main")


def _lines(count: int, prefix: str = "x = 1") -> str:
    return "".join(f"{prefix}  # {i}\n" for i in range(count))


def test_is_eligible_path_excludes_site_contracts_and_publication():
    assert is_eligible_path("agent/services/openrouter_client.py")
    assert is_eligible_path("scripts/check_schedule_preflight.mjs")
    assert is_eligible_path("scripts/tests/artifact_browser/reader.spec.js")
    assert not is_eligible_path("site/static/app.js")
    assert not is_eligible_path("site/index.md")
    assert not is_eligible_path("contracts/portfolio-primitives-verifier-v6.py")
    assert not is_eligible_path("publication/cli.js")
    assert not is_eligible_path("docs/architecture.md")


def test_warns_non_blocking_when_large_file_grows_and_skips_when_shrunk(tmp_path: Path, capsys):
    _init_repo(tmp_path)
    src = tmp_path / "agent" / "large.py"
    src.parent.mkdir(parents=True)
    src.write_text(_lines(2005), encoding="utf-8")
    excluded = tmp_path / "site" / "generated.js"
    excluded.parent.mkdir(parents=True)
    excluded.write_text(_lines(2005, "// line"), encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "--quiet", "-m", "initial")

    src.write_text(_lines(2015), encoding="utf-8")
    excluded.write_text(_lines(2050, "// line"), encoding="utf-8")

    rc = main(["--repo-root", str(tmp_path), "--base", "HEAD"])
    captured = capsys.readouterr()
    assert rc == 0
    lines = [line for line in captured.out.splitlines() if line]
    assert len(lines) == 1
    assert lines[0].startswith("::warning file=agent/large.py,line=1,title=File size guidance::")
    assert "2015 lines (+10 vs HEAD; threshold 2000)" in lines[0]

    src.write_text(_lines(2005), encoding="utf-8")
    assert collect_growth_warnings(tmp_path, base_ref="HEAD") == []
    src.write_text(_lines(2002), encoding="utf-8")
    assert collect_growth_warnings(tmp_path, base_ref="HEAD") == []


def test_rename_compares_against_old_path_line_count(tmp_path: Path):
    _init_repo(tmp_path)
    old_file = tmp_path / "agent" / "old_name.py"
    old_file.parent.mkdir(parents=True)
    old_file.write_text(_lines(2010), encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "--quiet", "-m", "initial")

    new_file = tmp_path / "agent" / "new_name.py"
    _git(tmp_path, "mv", "agent/old_name.py", "agent/new_name.py")
    assert collect_growth_warnings(tmp_path, base_ref="HEAD") == []

    new_file.write_text(_lines(2015), encoding="utf-8")
    warnings = collect_growth_warnings(tmp_path, base_ref="HEAD")
    assert len(warnings) == 1
    assert warnings[0].path == "agent/new_name.py"
    assert warnings[0].previous_lines == 2010
    assert warnings[0].current_lines == 2015
    assert warnings[0].delta == 5


def test_single_commit_repo_without_base_ref_exits_zero(tmp_path: Path, monkeypatch):
    _init_repo(tmp_path)
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "--quiet", "-m", "only")
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    assert main(["--repo-root", str(tmp_path)]) == 0
