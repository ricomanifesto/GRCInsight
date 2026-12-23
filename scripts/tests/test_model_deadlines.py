"""Exercise the real sidecar staging boundary with local Git references only."""

import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "scripts/model_deadlines.sh"
STATE = ".github/model-deadlines.json"


def test_sidecar_follows_serialized_main_admission_and_both_publication_paths():
    workflow = (ROOT / ".github/workflows/generate-report.yml").read_text()
    assert "GRC_STAGE_ROUTING: ${{ vars.GRC_STAGE_ROUTING || 'on' }}" in workflow
    assert "GRC_ADMISSION_KEY: ${{ steps.admission.outputs.admission_key }}" in workflow
    assert "cancel-in-progress: false" in workflow
    assert workflow.index("model_deadlines.sh read") < workflow.index("publication/cli.js invoked")
    for name in ("Persist retained publication state", "Commit and push report"):
        block = workflow.split(f"- name: {name}\n")[1].split("\n    - name:")[0]
        assert block.count("model_deadlines.sh stage") == block.count("git rebase") > 0
        assert block.rindex("git rebase") < block.rindex("model_deadlines.sh stage")
        assert block.rindex("model_deadlines.sh stage") < block.rindex("git commit --amend")


def test_race_preserves_newer_deadlines_on_automatic_rebase(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "test@example.org",
        "GIT_COMMITTER_EMAIL": "test@example.org",
        "RUNNER_TEMP": str(tmp_path),
        "GRC_STAGE_ROUTING": "on",
    }

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, env=env).decode().strip()

    def helper(operation):
        subprocess.run(["bash", str(HELPER), operation], cwd=repo, env=env, check=True)

    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", str(repo))
    path = repo / STATE
    path.parent.mkdir()
    path.write_text('{"version":1}')
    git("add", STATE)
    git("commit", "-qm", "empty")
    git("checkout", "-qb", "generation")
    helper("read")
    assert (tmp_path / "model-deadlines.json").read_text() == path.read_text()
    next_state = '{"version":1,"analysis":[["run:1",1000]]}'
    (tmp_path / "next-model-deadlines.json").write_text(next_state)
    (repo / "report").write_text("saved")
    git("add", "report")
    helper("stage")
    assert git("show", ":" + STATE) == next_state
    git("commit", "-qm", "generation")
    git("checkout", "-q", "main")
    newer = '{"version":1,"analysis":[["run:2",1001]]}'
    path.write_text(newer)
    git("commit", "-qam", "newer")
    git("checkout", "-q", "generation")
    git("fetch", "-q", "origin", "main")
    # The ordinary retained-report rebase stops on conflicting state.
    retained = subprocess.run(
        ["git", "rebase", "origin/main"], cwd=repo, env=env, capture_output=True
    )
    assert retained.returncode != 0
    assert git("show", "origin/main:" + STATE) == newer
    git("rebase", "--abort")
    git("rebase", "-X", "theirs", "origin/main")
    assert git("show", ":" + STATE) == next_state
    helper("stage")
    git("commit", "--amend", "--no-edit")
    assert git("show", "HEAD:" + STATE) == newer
    assert git("diff", "--name-only", "origin/main") == "report"
