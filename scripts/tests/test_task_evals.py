"""Unit and integration tests for GRCInsight's zero-dependency evaluation harness."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals import (  # noqa: E402
    DEFAULT_CONTAINER_TESTS,
    DEFAULT_CONTAINER_VERIFIER_LOGS,
    DEFAULT_CONTAINER_WORKSPACE,
    ERROR_POLICY,
    REWARD_SCHEMA_VERSION,
    TASK_SCHEMA_VERSION,
    classify_trial_error,
    compare_assembly_ablation,
    copy_filtered_tree,
    evaluate_rubric_alignment,
    lint_task,
    load_evalignore,
    main as harness_main,
    prepare_pairwise_comparison,
    record_pairwise_preference,
    regrade_trial,
    run_oracle_trial,
    summarize_trials,
    transfer_sanitized_artifacts,
    validate_reward_payload,
)

TASKS_DIR = REPO_ROOT / "evals" / "tasks"
GROUNDING_TASK = TASKS_DIR / "grc-quote-and-effective-date-grounding"
ARCHIVE_TASK = TASKS_DIR / "grc-archive-coverage-agent"
PINNED_IMAGE = "python:3.11-slim@sha256:" + "a" * 64


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _create_minimal_task(root: Path, *, multi_step: bool = False) -> Path:
    task = root / "sample-task"
    if not multi_step:
        _write(
            task / "task.toml",
            "schema_version = 1\n"
            'name = "sample-task"\n'
            'artifacts = ["/workspace/output/report.json"]\n'
            "[environment]\n"
            'network_mode = "no-network"\n'
            "[agent]\n"
            'user = "agent"\n'
            "[verifier]\n"
            'environment_mode = "separate"\n'
            "[verifier.environment]\n"
            'network_mode = "no-network"\n',
        )
        _write(task / "instruction.md", "# Sample\n")
        _write(task / "environment" / "Dockerfile", f"FROM {PINNED_IMAGE}\nUSER agent\n")
        _write(
            task / "solution" / "solve.sh",
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'WS="${EVAL_WORKSPACE_DIR:-/workspace}"\n'
            'mkdir -p "$WS/output"\n'
            'echo \'{"ok": true}\' > "$WS/output/report.json"\n',
        )
        _write(task / "tests" / "Dockerfile", f"FROM {PINNED_IMAGE}\n")
        _write(
            task / "tests" / "test.sh",
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'LOGS="${EVAL_VERIFIER_LOGS_DIR:-/logs/verifier}"\n'
            'mkdir -p "$LOGS"\n'
            'cat > "$LOGS/reward.json" <<EOF\n'
            '{"schema_version": 1, "reward": 1, "blocking_failures": 0, '
            '"checks_passed": 1, "checks_total": 1, "failures": []}\n'
            "EOF\n",
        )
        return task

    _write(
        task / "task.toml",
        "schema_version = 1\n"
        'name = "sample-multistep"\n'
        'multi_step_reward_strategy = "mean"\n'
        'artifacts = ["/workspace/output/step1.txt", "/workspace/output/step2.txt"]\n'
        "[environment]\n"
        'network_mode = "no-network"\n'
        "[agent]\n"
        'user = "agent"\n'
        "[verifier]\n"
        'environment_mode = "separate"\n'
        "[verifier.environment]\n"
        'network_mode = "no-network"\n'
        "[[steps]]\n"
        'id = "step-1"\n'
        'path = "steps/step-1"\n'
        'artifacts = ["/workspace/output/step1.txt"]\n'
        "min_reward = { reward = 1.0, checks_passed = 1 }\n"
        "[[steps]]\n"
        'id = "step-2"\n'
        'path = "steps/step-2"\n'
        'artifacts = ["/workspace/output/step2.txt"]\n',
    )
    _write(task / "environment" / "Dockerfile", f"FROM {PINNED_IMAGE}\nUSER agent\n")
    for idx in (1, 2):
        step = task / "steps" / f"step-{idx}"
        _write(step / "instruction.md", f"# Step {idx}\n")
        _write(
            step / "solution" / "solve.sh",
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'WS="${EVAL_WORKSPACE_DIR:-/workspace}"\n'
            'mkdir -p "$WS/output"\n'
            f'echo "${{SOLUTION:-1}}" > "$WS/output/step{idx}.txt"\n',
        )
        _write(step / "tests" / "Dockerfile", f"FROM {PINNED_IMAGE}\n")
        _write(
            step / "tests" / "test.sh",
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'WS="${EVAL_WORKSPACE_DIR:-/workspace}"\n'
            'LOGS="${EVAL_VERIFIER_LOGS_DIR:-/logs/verifier}"\n'
            'mkdir -p "$LOGS"\n'
            f'VAL="$(cat "$WS/output/step{idx}.txt")"\n'
            'if [ "$VAL" = "fail" ]; then\n'
            '  echo \'{"schema_version": 1, "reward": 0, "blocking_failures": 1, '
            '"checks_passed": 0, "checks_total": 1, "failures": ["forced"]}\' '
            '> "$LOGS/reward.json"\n'
            "else\n"
            '  echo \'{"schema_version": 1, "reward": 1, "blocking_failures": 0, '
            '"checks_passed": 1, "checks_total": 1, "failures": []}\' '
            '> "$LOGS/reward.json"\n'
            "fi\n",
        )
    return task


class TaskEvalsTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_constants_and_canonical_tasks_pass_lint(self) -> None:
        self.assertEqual(TASK_SCHEMA_VERSION, 1)
        self.assertEqual(REWARD_SCHEMA_VERSION, 1)
        self.assertEqual(DEFAULT_CONTAINER_WORKSPACE, "/workspace")
        self.assertEqual(DEFAULT_CONTAINER_TESTS, "/tests")
        self.assertEqual(DEFAULT_CONTAINER_VERIFIER_LOGS, "/logs/verifier")
        for task_dir in (GROUNDING_TASK, ARCHIVE_TASK):
            with self.subTest(task=task_dir.name):
                report = lint_task(task_dir)
                self.assertTrue(report.ok, report.to_dict())
                self.assertEqual(report.issues, ())

    def test_lint_detects_schema_security_and_boundary_violations(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        self.assertFalse(lint_task(empty).ok)

        task = _create_minimal_task(self.root)
        _write(
            task / "task.toml",
            "schema_version = 1\n"
            'artifacts = ["/workspace/output", "/workspace/output/sub", '
            '"/logs/verifier/x", "../escape"]\n'
            "[environment]\n"
            'network_mode = "bridge"\n'
            "[environment.env]\n"
            'MODEL = "openai/gpt-4o:online"\n'
            "[agent]\n"
            'user = "root"\n'
            "[agent.env]\n"
            'PRESET = "@preset/fast"\n'
            "[verifier]\n"
            'environment_mode = "shared"\n',
        )
        _write(
            task / "environment" / "Dockerfile",
            "FROM python:3.11-slim\n"
            "COPY tests/ /workspace/tests/\n"
            'ADD ["solution/solve.sh", "/workspace/"]\n',
        )
        _write(task / "tests" / "Dockerfile", "RUN echo missing-from\n")
        _write(task / ".evalignore", "secret.txt\n")
        _write(task / "environment" / "bundle" / "helper.py", "print(1)\n")
        _write(task / "environment" / "deploy-receipt.json", "{}\n")
        _write(task / "environment" / "claude.md", "private\n")
        _write(
            task / "environment" / "promo.txt",
            "&amp;#91;Virtual Event&amp;#93; Register Now\n",
        )
        (task / "instruction.md").unlink()

        report = lint_task(task)
        rules = {issue.rule for issue in report.issues}
        expected_rules = {
            "required-files",
            "separate-verifier",
            "verifier-no-network",
            "non-root-agent",
            "pinned-base-image",
            "agent-image-test-leak",
            "artifact-hygiene",
            "evalignore-scope",
            "zero-price-route-safety",
            "public-artifact-boundary",
        }
        self.assertTrue(expected_rules.issubset(rules), f"Missing rules: {expected_rules - rules}")

    def test_evalignore_filtering_excludes_selftest_files(self) -> None:
        patterns = load_evalignore(GROUNDING_TASK / "tests")
        self.assertIn("selftest_verifier.py", patterns)

        dest = self.root / "copied-tests"
        copied = copy_filtered_tree(GROUNDING_TASK / "tests", dest)
        self.assertIn("grade.py", copied)
        self.assertIn("test.sh", copied)
        self.assertNotIn("selftest_verifier.py", copied)
        self.assertFalse((dest / "selftest_verifier.py").exists())
        self.assertFalse((dest / ".evalignore").exists())

    def test_sanitized_artifact_transfer_filters_symlinks_fifos_and_setuid(
        self,
    ) -> None:
        agent_ws = self.root / "agent-ws"
        verifier_ws = self.root / "verifier-ws"
        out_dir = agent_ws / "output"
        out_dir.mkdir(parents=True)

        good = out_dir / "report.json"
        good.write_text('{"ok": true}\n', encoding="utf-8")
        os.chmod(good, 0o6755)

        secret = self.root / "outside-secret.txt"
        secret.write_text("do-not-leak", encoding="utf-8")
        (out_dir / "escape-link").symlink_to(secret)
        (out_dir / "internal-link").symlink_to("report.json")
        os.mkfifo(out_dir / "named-pipe")

        report = transfer_sanitized_artifacts(
            agent_ws,
            ["/workspace/output", "/workspace/missing-file.json"],
            verifier_ws,
        )
        self.assertIn("output/report.json", report.transferred_files)
        self.assertFalse((verifier_ws / "output" / "escape-link").exists())
        self.assertFalse((verifier_ws / "output" / "named-pipe").exists())
        extracted_mode = stat.S_IMODE(os.lstat(verifier_ws / "output" / "report.json").st_mode)
        self.assertEqual(extracted_mode & (stat.S_ISUID | stat.S_ISGID), 0)
        reasons = {entry["reason"] for entry in report.skipped_entries}
        self.assertIn("symlink_outside_root", reasons)
        self.assertIn("special_file", reasons)
        self.assertIn("missing", reasons)

    def test_validate_reward_payload_and_error_classification(self) -> None:
        valid = validate_reward_payload(
            {
                "schema_version": 1,
                "reward": 1,
                "blocking_failures": 0,
                "checks_passed": 2,
                "checks_total": 2,
                "failures": [],
            }
        )
        self.assertEqual(valid["reward"], 1)
        with self.assertRaises(ValueError):
            validate_reward_payload({"schema_version": 1, "reward": 1, "blocking_failures": 1})

        self.assertEqual(len(ERROR_POLICY), 6)
        self.assertTrue(classify_trial_error("ApiRateLimitError").should_retry)
        self.assertTrue(classify_trial_error("AgentTimeoutError").has_valid_reward)
        summary = summarize_trials(
            [
                {"reward": 1, "passed": True},
                {"reward": 0, "error_type": "AgentTimeoutError"},
                {"reward": 0, "error_type": "ApiRateLimitError"},
            ]
        )
        self.assertEqual(summary["valid_trials"], 2)
        self.assertEqual(summary["invalid_trials"], 1)
        self.assertEqual(summary["mean_reward"], 0.5)

    def test_oracle_and_regrade_on_grc_grounding_task_both_solutions(self) -> None:
        for sol_id in ("1", "2"):
            with self.subTest(solution_id=sol_id):
                trial_dir = self.root / f"grounding-sol-{sol_id}"
                result = run_oracle_trial(GROUNDING_TASK, trial_dir, solution_id=sol_id)
                self.assertTrue(result.passed, result.to_dict())
                self.assertEqual(result.reward, 1.0)
                self.assertEqual(result.blocking_failures, 0)

                regrade_dir = self.root / f"grounding-regrade-{sol_id}"
                regraded = regrade_trial(GROUNDING_TASK, trial_dir, regrade_dir)
                self.assertTrue(regraded.passed, regraded.to_dict())
                self.assertEqual(regraded.regraded_from, trial_dir.name)
                self.assertEqual(regraded.artifacts_manifest, result.artifacts_manifest)

        tampered = self.root / "grounding-sol-1" / "artifacts" / "output" / "batch-decisions.json"
        tampered.write_text('{"tampered": true}\n', encoding="utf-8")
        with self.assertRaises(ValueError):
            regrade_trial(
                GROUNDING_TASK,
                self.root / "grounding-sol-1",
                self.root / "grounding-tampered-out",
            )

    def test_oracle_and_regrade_on_grc_archive_coverage_task_both_solutions(
        self,
    ) -> None:
        for sol_id in ("1", "2"):
            with self.subTest(solution_id=sol_id):
                trial_dir = self.root / f"archive-sol-{sol_id}"
                result = run_oracle_trial(ARCHIVE_TASK, trial_dir, solution_id=sol_id)
                self.assertTrue(result.passed, result.to_dict())
                self.assertEqual(result.reward, 1.0)
                self.assertEqual(result.blocking_failures, 0)

                regrade_dir = self.root / f"archive-regrade-{sol_id}"
                regraded = regrade_trial(ARCHIVE_TASK, trial_dir, regrade_dir)
                self.assertTrue(regraded.passed, regraded.to_dict())
                self.assertEqual(regraded.artifacts_manifest, result.artifacts_manifest)

    def test_multistep_early_stopping_and_mean_strategy(self) -> None:
        task = _create_minimal_task(self.root, multi_step=True)
        res_early = run_oracle_trial(task, self.root / "early-stop", solution_id="fail")
        self.assertTrue(res_early.stopped_early)
        self.assertEqual(len(res_early.steps), 1)
        self.assertEqual(res_early.reward, 0.0)

        res_pass = run_oracle_trial(task, self.root / "multi-pass", solution_id="1")
        self.assertFalse(res_pass.stopped_early)
        self.assertEqual(len(res_pass.steps), 2)
        self.assertEqual(res_pass.reward, 1.0)

    def test_negative_control_verifier_selftests_all_pass(self) -> None:
        selftests = [
            GROUNDING_TASK / "tests" / "selftest_verifier.py",
            ARCHIVE_TASK / "tests" / "selftest_verifier.py",
        ]
        for script in selftests:
            with self.subTest(script=script.relative_to(REPO_ROOT).as_posix()):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)

    def test_pairwise_preference_rubric_alignment_and_offline_regrade(self) -> None:
        trial_a = self.root / "pair-sol-1"
        trial_b = self.root / "pair-sol-2"
        run_oracle_trial(GROUNDING_TASK, trial_a, solution_id="1")
        run_oracle_trial(GROUNDING_TASK, trial_b, solution_id="2")

        packet = prepare_pairwise_comparison(trial_a, trial_b, seed="grc-seed-1")
        self.assertEqual(packet["schema_version"], 1)
        self.assertEqual(packet["task_name"], "grc-quote-and-effective-date-grounding")
        self.assertEqual(packet["blocked_candidates"], [])
        reviewer_json = json.dumps(packet["reviewer_view"])
        self.assertNotIn("solution_id", reviewer_json)
        self.assertNotIn("pair-sol-1", reviewer_json)

        shown_left = packet["blind_mapping"]["shown_left"]
        choice_for_b = "right" if shown_left == "a" else "left"

        ledger = self.root / "preferences.jsonl"
        pref_b = record_pairwise_preference(
            ledger,
            packet,
            choice_for_b,
            rationale="Explicitly cites control_id and document_number in why_it_matters",
        )
        self.assertEqual(pref_b["winner"], "b")

        digest_a = packet["blind_mapping"]["trial_a_digest"]
        digest_b = packet["blind_mapping"]["trial_b_digest"]

        before = evaluate_rubric_alignment(
            [pref_b],
            {
                digest_a: {"blocking_clear": True, "effective_dates_exact": 1},
                digest_b: {"blocking_clear": True, "effective_dates_exact": 1},
            },
        )
        self.assertEqual(len(before["unexplained_ties"]), 1)

        regrade_a = regrade_trial(GROUNDING_TASK, trial_a, self.root / "regrade-pair-a")
        regrade_b = regrade_trial(GROUNDING_TASK, trial_b, self.root / "regrade-pair-b")
        self.assertTrue(regrade_a.passed and regrade_b.passed)

        report_a = json.loads(
            (
                self.root / "regrade-pair-a" / "artifacts" / "output" / "grc-grounding-report.json"
            ).read_text(encoding="utf-8")
        )
        report_b = json.loads(
            (
                self.root / "regrade-pair-b" / "artifacts" / "output" / "grc-grounding-report.json"
            ).read_text(encoding="utf-8")
        )
        cites_doc_a = any(
            "document_number=" in item["why_it_matters"] for item in report_a["findings"]
        )
        cites_doc_b = any(
            "document_number=" in item["why_it_matters"] for item in report_b["findings"]
        )
        self.assertFalse(cites_doc_a)
        self.assertTrue(cites_doc_b)

        after = evaluate_rubric_alignment(
            [pref_b],
            {
                digest_a: {"blocking_clear": True, "cites_document_number": cites_doc_a},
                digest_b: {"blocking_clear": True, "cites_document_number": cites_doc_b},
            },
        )
        self.assertEqual(after["agreement_rate"], 1.0)
        self.assertEqual(after["reversal_rate"], 0.0)
        self.assertEqual(after["unexplained_ties"], [])

    def test_assembly_fingerprint_single_lever_ablation_and_cli(self) -> None:
        base_dir = self.root / "ablate-base"
        cand_single_dir = self.root / "ablate-single"
        cand_confounded_dir = self.root / "ablate-confounded"

        res_base = run_oracle_trial(ARCHIVE_TASK, base_dir, solution_id="1")
        self.assertEqual(len(res_base.verifier_sha256), 64)
        run_oracle_trial(ARCHIVE_TASK, cand_single_dir, solution_id="2")

        single = compare_assembly_ablation(base_dir, cand_single_dir)
        self.assertEqual(single["varied_axes"], ["model_route"])
        self.assertFalse(single["confounded"])
        self.assertEqual(single["deltas"]["reward"], 0.0)

        run_oracle_trial(
            ARCHIVE_TASK,
            cand_confounded_dir,
            solution_id="2",
            context_sha256="b" * 64,
            tools_sha256="c" * 64,
            model_route="candidate/model-b",
        )
        confounded = compare_assembly_ablation(base_dir, cand_confounded_dir)
        self.assertEqual(confounded["varied_axes"], ["context", "tools", "model_route"])
        self.assertTrue(confounded["confounded"])

        mismatch_dir = self.root / "ablate-mismatch"
        shutil.copytree(cand_single_dir, mismatch_dir)
        mismatched = json.loads((mismatch_dir / "result.json").read_text(encoding="utf-8"))
        mismatched["verifier_sha256"] = "0" * 64
        (mismatch_dir / "result.json").write_text(json.dumps(mismatched), encoding="utf-8")
        with self.assertRaises(ValueError):
            compare_assembly_ablation(base_dir, mismatch_dir)

        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(harness_main(["lint", str(ARCHIVE_TASK), "--json"]), 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])

        buf_ab = io.StringIO()
        with redirect_stdout(buf_ab):
            self.assertEqual(
                harness_main(["ablation", str(base_dir), str(cand_single_dir), "--json"]),
                0,
            )
        self.assertFalse(json.loads(buf_ab.getvalue())["confounded"])


if __name__ == "__main__":
    unittest.main()
