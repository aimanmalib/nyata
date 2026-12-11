import pytest


@pytest.fixture(autouse=True)
def _isolated_state(tmp_path, monkeypatch):
    """Tests never touch the real state/ folder or the real model key."""
    monkeypatch.setenv("NYATA_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("nyata.llm.client", lambda: None)  # a key file on the host never reaches tests


@pytest.fixture(autouse=True)
def _fresh_rate_limit():
    """Each test starts with an empty rate-limit window."""
    from nyata.app import limiter

    limiter.reset()
    yield
    limiter.reset()
