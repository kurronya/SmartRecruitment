import pytest


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setenv("PRELOAD_MODELS", "0")
    monkeypatch.setenv("LEVEL_FALLBACK", "none")
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.delenv("AI_SERVICE_API_KEY", raising=False)
    from config import get_settings
    from services.fallback import get_fallback

    get_settings.cache_clear(); get_fallback.cache_clear()
    yield
    get_settings.cache_clear(); get_fallback.cache_clear()
