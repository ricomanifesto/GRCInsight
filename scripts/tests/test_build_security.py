"""Defensive build, CI and workflow boundary contracts; no live providers."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def step_block(source, name):
    return source.split(f"- name: {name}\n", 1)[1].split("- name:", 1)[0]


def test_every_container_base_is_immutable_and_server_images_are_non_root():
    source = (ROOT / "agent/Dockerfile").read_text()
    images = re.findall(r"^FROM (\S+)", source, re.M)
    assert images
    for image in images:
        assert re.search(r"@sha256:[a-f0-9]{64}$", image), image
    assert re.search(r"^USER (?!root\b|0\b)\S+", source, re.M)


def test_build_contexts_exclude_operator_secrets_and_repository_metadata():
    for name in (".dockerignore", "agent/.dockerignore"):
        rules = (ROOT / name).read_text().splitlines()
        assert {".env", ".env.*", ".git", ".venv", "data"} <= set(rules)


def test_compose_service_binds_loopback_and_receives_the_auth_key():
    source = (ROOT / "docker-compose.yml").read_text()
    assert '"127.0.0.1:8081:8081"' in source
    assert "API_KEY=${API_KEY:?API_KEY is required}" in source
    assert (
        "LLM_MODEL=${LLM_MODEL:-openrouter/nvidia/nemotron-3-ultra-550b-a55b:free}"
        in source
    )


def test_actions_are_sha_pinned_and_pr_ci_explicitly_read_only():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        for action in re.findall(r"uses:\s*(\S+)", path.read_text()):
            assert action.startswith("./") or re.fullmatch(
                r"[^@]+@[a-f0-9]{40}", action
            ), (path, action)
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "\npermissions:\n  contents: read\n" in ci


def test_dynamic_workflow_values_only_enter_scripts_via_environment():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        # A run block ends at its next peer key/step. Workflow expressions in
        # that block become shell source; env/with/if expressions remain data.
        for match in re.finditer(
            r"^( +)run: [|>]\n((?:\1 +.*\n|\n)*)", path.read_text(), re.M
        ):
            assert "${{" not in match[2], path


def test_generation_keeps_openrouter_secret_scoped_and_untraced():
    workflow = (ROOT / ".github/workflows/generate-report.yml").read_text()
    global_env = workflow.split("jobs:", 1)[0]
    assert "OPENROUTER_API_KEY" not in global_env
    assert "aws " not in workflow
    for name in ("Validate model runtime configuration", "Generate GRC report"):
        step = step_block(workflow, name)
        assert "OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}" in step
        shell = step.split("run: |", 1)[1]
        assert "set +x" in shell
        assert "--api-key" not in shell
