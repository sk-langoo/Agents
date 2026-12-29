import pytest
import backend.main as main

@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DB', tmp_path / 'test.sqlite3')


@pytest.fixture
def missing_browser(monkeypatch):
    """Make negative authorization cases independent of installed browsers."""
    monkeypatch.setenv("PROMETHEUS_BROWSER_EXECUTABLE", "/nonexistent/prometheus-browser")
    monkeypatch.delenv("PROMETHEUS_BROWSER_CHANNEL", raising=False)
