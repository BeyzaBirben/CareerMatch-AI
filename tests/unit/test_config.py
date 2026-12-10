import pytest
from pydantic import ValidationError

from careermatch.config import Settings


@pytest.fixture(autouse=True)
def clear_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CAREERMATCH_APP_NAME", "CAREERMATCH_UPLOAD_LIMIT_MB", "JOOBLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def test_defaults_do_not_require_api_keys() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "CareerMatch AI"
    assert settings.upload_limit_mb == 5
    assert settings.jooble_api_key is None


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAREERMATCH_APP_NAME", "Test application")
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", "8")
    settings = Settings(_env_file=None)
    assert settings.app_name == "Test application"
    assert settings.upload_limit_mb == 8


def test_api_key_is_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOOBLE_API_KEY", "synthetic-test-key")
    settings = Settings(_env_file=None)
    assert settings.jooble_api_key is not None
    assert settings.jooble_api_key.get_secret_value() == "synthetic-test-key"
    assert "synthetic-test-key" not in repr(settings)
    assert "synthetic-test-key" not in settings.model_dump_json()


@pytest.mark.parametrize("value", ["0", "-1", "1.5", "21", "invalid"])
def test_invalid_upload_limits_are_rejected(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(("setting", "expected"), [("1", 1), ("5", 5), ("8", 5), ("20", 5)])
def test_effective_upload_limit(monkeypatch, setting, expected):
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", setting)
    assert Settings(_env_file=None).effective_upload_mib == expected
