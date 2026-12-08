"""Unit tests for database configuration."""

import pytest

from energia_ar.config import ConfigurationError, DatabaseSettings


@pytest.fixture
def valid_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide an isolated, valid database configuration."""
    monkeypatch.setattr(
        "energia_ar.config.load_dotenv",
        lambda **kwargs: False,
    )

    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", "5432")
    monkeypatch.setenv("POSTGRES_DB", "energia_test")
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")


@pytest.mark.unit
def test_load_valid_settings(valid_env: None) -> None:
    settings = DatabaseSettings.from_env()

    assert settings.host == "127.0.0.1"
    assert settings.port == 5432
    assert settings.database == "energia_test"
    assert settings.user == "test_user"
    assert settings.password == "test_password"


@pytest.mark.unit
@pytest.mark.parametrize(
    "variable",
    [
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    ],
)
def test_missing_required_variable(
    valid_env: None,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
) -> None:
    monkeypatch.delenv(variable, raising=False)

    with pytest.raises(ConfigurationError, match=variable):
        DatabaseSettings.from_env()


@pytest.mark.unit
@pytest.mark.parametrize("value", ["", "   "])
def test_blank_required_variable(
    valid_env: None,
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("POSTGRES_HOST", value)

    with pytest.raises(ConfigurationError, match="POSTGRES_HOST"):
        DatabaseSettings.from_env()


@pytest.mark.unit
@pytest.mark.parametrize("port", ["abc", "54.32"])
def test_non_integer_port(
    valid_env: None,
    monkeypatch: pytest.MonkeyPatch,
    port: str,
) -> None:
    monkeypatch.setenv("POSTGRES_PORT", port)

    with pytest.raises(ConfigurationError, match="must be an integer"):
        DatabaseSettings.from_env()


@pytest.mark.unit
@pytest.mark.parametrize("port", ["-1", "0", "65536"])
def test_port_out_of_range(
    valid_env: None,
    monkeypatch: pytest.MonkeyPatch,
    port: str,
) -> None:
    monkeypatch.setenv("POSTGRES_PORT", port)

    with pytest.raises(ConfigurationError, match="must be between"):
        DatabaseSettings.from_env()


@pytest.mark.unit
@pytest.mark.parametrize("port", [1, 65535])
def test_valid_port_boundaries(
    valid_env: None,
    monkeypatch: pytest.MonkeyPatch,
    port: int,
) -> None:
    monkeypatch.setenv("POSTGRES_PORT", str(port))

    assert DatabaseSettings.from_env().port == port


@pytest.mark.unit
def test_password_not_exposed_in_repr(valid_env: None) -> None:
    settings = DatabaseSettings.from_env()

    assert "test_password" not in repr(settings)
    assert "password=" not in repr(settings)
