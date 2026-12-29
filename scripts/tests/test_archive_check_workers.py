"""Checking archived reports side by side gives the same verdict as one at a time."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "agent"), str(ROOT / "scripts")]

import check_site_report  # noqa: E402

DAMAGE = {
    "page": ("index.html", 'class="card report-provenance"', "page is missing provenance"),
    "analysis": ("report.md", "Model-backed", "is not model-backed"),
}


@pytest.fixture
def archive(tmp_path):
    """Enough committed reports for two batches."""
    names = sorted(p.name for p in (ROOT / "site/archive").iterdir() if p.is_dir())[:24]
    for name in names:
        shutil.copytree(ROOT / "site/archive" / name, tmp_path / name)
    return tmp_path, names


def damage(archive_dir: Path, name: str, kind: str) -> str:
    file_name, text, message = DAMAGE[kind]
    path = archive_dir / name / file_name
    content = path.read_text(encoding="utf-8")
    assert text in content
    path.write_text(content.replace(text, "damaged"), encoding="utf-8")
    return f"site report check failed: archive {name} {message}"


def test_the_first_bad_report_fails_the_check_with_any_number_of_workers(archive):
    archive_dir, names = archive
    index = "".join(f'<a href="{name}/">' for name in names)
    for workers in (1, 2):
        check_site_report.validate_archive_history(archive_dir, index, workers=workers)

    # Two bad reports in different batches: the earlier one is always reported.
    damage(archive_dir, names[21], "analysis")
    expected = damage(archive_dir, names[6], "page")
    for workers in (1, 2):
        with pytest.raises(SystemExit) as failure:
            check_site_report.validate_archive_history(archive_dir, index, workers=workers)
        assert str(failure.value) == expected

    # A report the index does not link still fails, ahead of both.
    unlinked = index.replace(f'<a href="{names[3]}/">', "")
    for workers in (1, 2):
        with pytest.raises(SystemExit, match=f"does not link snapshot {names[3]}"):
            check_site_report.validate_archive_history(archive_dir, unlinked, workers=workers)


def test_killing_the_check_does_not_leave_its_caller_waiting():
    program = f"""
import sys
sys.path[:0] = {[str(ROOT / "agent"), str(ROOT / "scripts")]!r}
import check_site_report as check
if __name__ == "__main__":
    print("started", flush=True)
    check.validate_archive_history(check.ARCHIVE_DIR, check.read_text(check.ARCHIVE_INDEX), workers=2)
"""
    check = subprocess.Popen(
        [sys.executable, "-c", program], stdout=subprocess.PIPE, start_new_session=True
    )
    try:
        assert check.stdout.readline() == b"started\n"
        time.sleep(1)
        check.kill()
        # The output closes only when the workers holding it have stopped too.
        check.communicate(timeout=15)
    finally:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(check.pid, signal.SIGKILL)
