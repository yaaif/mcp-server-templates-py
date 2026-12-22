import pytest

from template_mcp_server.config import ConfigError, Settings, load_settings


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)


def test_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "9100")
    monkeypatch.setenv("MCP_PATH", "custom/")
    monkeypatch.setenv("MCP_STATELESS", "false")
    monkeypatch.setenv("MCP_ALLOWED_ORIGINS", "https://a.example, https://b.example")
    settings = load_settings()
    assert settings.port == 9100
    assert settings.mcp_path == "/custom"
    assert settings.mcp_stateless is False
    assert settings.mcp_allowed_origins == ("https://a.example", "https://b.example")


def test_platform_mode_uses_the_platform_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UPSTREAM_AUTH_MODE", "platform")
    monkeypatch.setenv("UPSTREAM_AUTH_TOKEN", "external")
    monkeypatch.setenv("YAAIF_MCP_PLATFORM_API_KEY", "ymp-key")
    assert load_settings().upstream_auth_token == "ymp-key"


@pytest.mark.parametrize(("key", "value"), [("PORT", "abc"), ("OTEL_ENABLED", "maybe"), ("MCP_PATH", "/sse")])
def test_bad_values_stop_the_start(monkeypatch: pytest.MonkeyPatch, key: str, value: str) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(ConfigError):
        load_settings()


def test_health_path_is_reserved() -> None:
    with pytest.raises(ConfigError):
        Settings(mcp_path="/healthz")
