import pytest

from app.utils import parameter_provider
from app.utils.parameter_provider import ParameterProvider

@pytest.fixture
def config(monkeypatch, tmp_path):
    path = tmp_path / "config.properties"
    path.write_text("test.value=from-file\ntest.port=8001", encoding="utf-8")
    monkeypatch.setattr(parameter_provider, "CONFIG_PATH", path)
    monkeypatch.setattr(ParameterProvider, "_parameters", None)
    for key in ("test.value", "test.port", "test.missing"):
        monkeypatch.delenv(key, raising=False)
    return path

@pytest.mark.parametrize("value", ["from-environment", ""])
def test_environment_has_priority(config, monkeypatch, value):
    assert ParameterProvider.get_required("test.value") == "from-file"
    monkeypatch.setenv("test.value", value)
    assert ParameterProvider.get("test.value") == value
    assert ParameterProvider.get_required("test.value") == value

def test_integer_environment_has_priority(config, monkeypatch):
    monkeypatch.setenv("test.port", "9000")
    assert ParameterProvider.get_int("test.port") == 9000

def test_file_and_default(config):
    assert ParameterProvider.get("test.value", "default") == "from-file"
    assert ParameterProvider.get("test.missing", "default") == "default"
    with pytest.raises(KeyError):
        ParameterProvider.get_required("test.missing")

def test_environment_is_read_before_file(config, monkeypatch):
    config.unlink()
    monkeypatch.setenv("test.value", "from-environment")
    assert ParameterProvider.get_required("test.value") == "from-environment"