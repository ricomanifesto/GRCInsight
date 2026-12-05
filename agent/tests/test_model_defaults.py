import pytest

from config.settings import Settings
from core.runtime import get_report_id, reset_report_id, set_report_id
from services import model_service
from services.model_service import GRCModelService
from services.openrouter_client import OpenRouterClient, parse_openrouter_model

DEFAULT_LLM_MODEL = "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"


def test_settings_default_uses_free_openrouter_report_model():
    assert Settings.model_fields["llm_model"].default == DEFAULT_LLM_MODEL


def test_openrouter_report_model_parses_to_provider_and_nested_model_id():
    model = parse_openrouter_model("openrouter/nvidia/nemotron-3-ultra-550b-a55b:free")

    assert model.provider_id == "openrouter"
    assert model.model_id == "nvidia/nemotron-3-ultra-550b-a55b:free"


def test_model_service_uses_openrouter_client_when_api_key_is_configured(monkeypatch):
    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "test-key")

    service = GRCModelService(
        model_name="openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
        max_tokens=4096,
    )

    assert isinstance(service.client, OpenRouterClient)
    assert service.client.max_tokens == 4096


def test_model_service_bounds_openrouter_retries_within_budget(monkeypatch):
    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "test-key")

    service = GRCModelService(
        model_name="openrouter/openrouter/free",
        max_tokens=16000,
    )

    assert isinstance(service.client, OpenRouterClient)
    assert service.client.max_attempts == 2
    assert service.client.timeout == 360.0
    assert service.client.total_timeout == 780.0


def test_model_service_uses_the_invocation_deadline(monkeypatch):
    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "test-key")

    service = GRCModelService(
        model_name="openrouter/openrouter/free",
        max_tokens=16000,
        model_deadline=700.0,
    )

    assert isinstance(service.client, OpenRouterClient)
    assert service.client._deadline == 700.0


def test_model_service_requires_an_openrouter_key(monkeypatch):
    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "")

    try:
        GRCModelService(
            model_name="openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
            max_tokens=4096,
        )
    except ValueError as exc:
        assert "OPENROUTER_API_KEY is required" in str(exc)
    else:
        raise AssertionError("model-backed analysis must require OpenRouter credentials")


def test_model_service_rejects_non_openrouter_models_when_api_key_is_configured(monkeypatch):
    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "test-key")

    try:
        GRCModelService(model_name="anthropic/claude-sonnet-4-6", max_tokens=4096)
    except ValueError as exc:
        assert "openrouter/provider-model" in str(exc)
    else:
        raise AssertionError("OpenRouter config must reject non-OpenRouter models")


@pytest.mark.parametrize(
    ("report_id", "expected"),
    [
        ("report_20261107_181614_123", "report_20261107_181614_123"),
        ("report-123456789-1", "report-123456789-1"),
        (None, None),
        ("report with spaces", None),
    ],
)
def test_runtime_scopes_the_report_identity_to_its_invocation(report_id, expected):
    token = set_report_id(report_id)
    try:
        assert get_report_id() == expected
    finally:
        reset_report_id(token)
    assert get_report_id() is None
