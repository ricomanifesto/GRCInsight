"""Unowned model requests cannot evade the server's free policy or output cap."""

import asyncio
import importlib.util
import json
from pathlib import Path
import sys

import httpx
import pytest

from models.api import GRCAnalysisConfig
from services import model_service
from services.openrouter_client import OpenRouterClient, parse_openrouter_model

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_cli():
    cli_path = REPO_ROOT / "scripts" / "generate_report.py"
    spec = importlib.util.spec_from_file_location("generate_report_cli_admission", cli_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "model_id",
    [
        "vendor/paid",
        "openrouter/auto",
        "openrouter/free",
        "vendor/model:free",
        "~vendor/alias",
    ],
)
def test_every_unowned_chat_route_has_zero_price_and_no_fallback(model_id):
    calls = []

    def respond(request):
        payload = json.loads(request.content)
        calls.append(payload)
        assert payload["provider"] == {
            "allow_fallbacks": False,
            "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
        }
        return httpx.Response(
            200, json={"model": "vendor/resolved", "choices": [{"message": {"content": "answer"}}]}
        )

    client = OpenRouterClient(
        api_key="synthetic", max_tokens=8000, transport=httpx.MockTransport(respond)
    )
    asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=parse_openrouter_model("openrouter/" + model_id),
            title="synthetic",
        )
    )
    assert len(calls) == 1


@pytest.mark.parametrize("cap", [16001, 0, False, True, 8000.5, "8000"])
def test_direct_client_output_override_refuses_before_post(cap):
    calls = []

    def forbidden_post(request):
        calls.append(request)
        raise AssertionError("Unexpected POST")

    client = OpenRouterClient(
        api_key="synthetic",
        max_tokens=8000,
        transport=httpx.MockTransport(forbidden_post),
    )
    client.max_tokens = cap
    with pytest.raises(ValueError):
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/vendor/paid"),
                title="synthetic",
            )
        )
    assert not calls


def test_direct_cli_rejects_oversized_output_before_workflow(tmp_path, monkeypatch):
    cli = _load_cli()
    calls = []

    async def forbidden(*_args, **_kwargs):
        calls.append(True)
        raise AssertionError("workflow invoked")

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", forbidden)
    exit_code = cli.main(
        [
            "--feed-url",
            "https://feed.example.test/rss",
            "--model",
            "openrouter/vendor/paid",
            "--max-tokens",
            "16001",
            "--output",
            str(tmp_path / "report-data.json"),
        ],
        env={},
    )
    assert exit_code != 0
    assert not calls


def test_api_output_default_is_preserved_and_strictly_server_bounded():
    assert GRCAnalysisConfig().max_tokens == 16000
    for value in (16001, True, "16000"):
        with pytest.raises(ValueError):
            GRCAnalysisConfig.model_validate({"max_tokens": value})


@pytest.mark.parametrize("value", [16001, 0, False, float("inf"), "16000"])
def test_direct_constructor_refuses_unbounded_allowances(value):
    with pytest.raises(ValueError):
        OpenRouterClient(api_key="synthetic", max_tokens=value)


@pytest.mark.parametrize(
    "identifier",
    [
        "vendor/model:online",
        "vendor/model:free:online",
        "vendor/model:ONLINE",
        " vendor/model : online ",
        "vendor/model:free: Online :floor",
        "@preset/example",
        "vendor/model@preset/example",
        "@PRESET/example",
        "vendor/model@ preset / example",
    ],
)
def test_implicit_billable_search_and_presets_refuse_before_transport(identifier):
    calls = []

    def forbidden(request):
        calls.append(request)
        raise AssertionError("Unexpected POST")

    client = OpenRouterClient(
        api_key="synthetic", max_tokens=8000, transport=httpx.MockTransport(forbidden)
    )
    with pytest.raises(ValueError, match="indirect"):
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/" + identifier),
                title="synthetic",
            )
        )
    assert not calls


def test_direct_service_rejects_oversize_before_key_attribute(monkeypatch):
    class NoKey:
        @property
        def openrouter_api_key(self):
            raise AssertionError("key attribute accessed")

    monkeypatch.setattr(model_service, "settings", NoKey())
    with pytest.raises(ValueError, match="server policy"):
        model_service.GRCModelService(model_name="openrouter/vendor/paid", max_tokens=16001)


@pytest.mark.parametrize("extended", [False, True])
def test_free_policy_and_report_budget_through_workflow(monkeypatch, tmp_path, extended):
    from core import workflow

    case = json.loads((Path(__file__).parent / "fixtures/selected_model_case.json").read_text())
    feed_url = "https://digest.example.test/rss.xml"
    feed = {
        "title": case["feed_info"]["title"],
        "link": "https://digest.example.test/",
        "last_updated": "Wed, 04 Nov 2026 12:00:00 GMT",
        "entries": [
            {
                "title": source["title"],
                "link": source["url"],
                "description": source["snippet"],
                "content": "",
            }
            for source in case["analysis_data"]["source_evidence"]
        ],
    }
    payloads = []

    async def fetch(_url):
        return feed

    async def enrich(articles):
        return articles

    def respond(request):
        payload = json.loads(request.content)
        index = len(payloads)
        payloads.append(payload)
        answer = (
            "Article 1: Title: Fictional compliance notice verdict relevant\n"
            "Article 2: Title: Fictional supplier access incident verdict relevant"
            if index == 0
            else json.dumps(case["calibration_plan"])
        )
        return httpx.Response(
            200,
            json={
                "model": payload["model"],
                "choices": [{"finish_reason": "stop", "message": {"content": answer}}],
            },
        )

    def service(**kwargs):
        value = model_service.GRCModelService(**kwargs)
        value.client.transport = httpx.MockTransport(respond)
        return value

    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "synthetic")
    monkeypatch.setattr(model_service.settings, "llm_model", "openrouter/vendor/paid")
    monkeypatch.setattr(workflow, "GRCModelService", service)
    monkeypatch.setattr(workflow.rss_service, "fetch_feed", fetch)
    monkeypatch.setattr(workflow.rss_service, "enrich_articles", enrich)
    if extended:
        cli = _load_cli()
        result = cli.main(
            [
                "--feed-url",
                feed_url,
                "--max-tokens",
                "16000",
                "--extended-report-budget",
                "--deadline-seconds",
                "1680",
                "--output",
                str(tmp_path / "report-data.json"),
            ],
            env={},
        )
        assert result == 0
        assert [p["max_tokens"] for p in payloads] == [16000, 32000]
    else:
        response = asyncio.run(
            workflow.run_grc_analysis_endpoint(
                feed_url,
                GRCAnalysisConfig.model_validate(
                    {
                        "model": "openrouter/vendor/paid",
                        "max_tokens": 8000,
                        "extended_report_budget": True,
                        "provider": {"allow_fallbacks": True, "max_price": {"prompt": 100}},
                    }
                ),
            )
        )
        assert response.status == "completed" and len(payloads) == 2
        assert [p["max_tokens"] for p in payloads] == [8000, 8000]
    assert all("reasoning" not in p for p in payloads)
    assert all(
        payload["provider"]
        == {
            "allow_fallbacks": False,
            "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
        }
        for payload in payloads
    )
