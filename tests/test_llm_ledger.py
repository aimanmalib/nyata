import pytest

from nyata import config, llm


def test_cost_uses_configured_prices():
    price = config.llm()["price_usd_per_mtok"]
    u = llm.Usage(1_000_000, 1_000_000)
    assert u.cost_usd() == pytest.approx(price["input"] + price["output"])


def test_ledger_sums_spend(tmp_path):
    led = llm.Ledger(tmp_path / "l.sqlite3")
    led.record("t", "m", llm.Usage(1000, 1000), ts=100.0)
    led.record("t", "m", llm.Usage(1000, 1000), ts=200.0)
    one = llm.Usage(1000, 1000).cost_usd()
    assert led.spent() == pytest.approx(2 * one)
    assert led.spent(since=150.0) == pytest.approx(one)


def test_daily_cap_blocks_calls(tmp_path, monkeypatch):
    cfg = dict(config.llm())
    cfg["budget"] = {"usd_per_day": 0.001, "usd_total": 100.0, "reads_per_hour_per_ip": 6}
    monkeypatch.setattr(config, "llm", lambda: cfg)
    led = llm.Ledger(tmp_path / "l.sqlite3")
    now = 1_000_000.0
    led.record("t", "m", llm.Usage(100_000, 0), ts=now)
    with pytest.raises(llm.BudgetExceeded, match="daily"):
        led.check(now=now)
    led.check(now=now + 86400)  # next day is open again


def test_total_cap_blocks_calls(tmp_path, monkeypatch):
    cfg = dict(config.llm())
    cfg["budget"] = {"usd_per_day": 100.0, "usd_total": 0.001, "reads_per_hour_per_ip": 6}
    monkeypatch.setattr(config, "llm", lambda: cfg)
    led = llm.Ledger(tmp_path / "l.sqlite3")
    led.record("t", "m", llm.Usage(100_000, 0), ts=1.0)
    with pytest.raises(llm.BudgetExceeded, match="total"):
        led.check(now=10 * 86400.0)


def test_no_key_means_no_client(tmp_path, monkeypatch):
    cfg = dict(config.llm())
    cfg["key_file"] = str(tmp_path / "missing.env")
    monkeypatch.setattr(config, "llm", lambda: cfg)
    assert llm.api_key() is None
    assert llm.client() is None


def test_key_read_from_key_file(tmp_path, monkeypatch):
    f = tmp_path / "k.env"
    f.write_text("OTHER=x\nANTHROPIC_API_KEY='abc'\n")
    cfg = dict(config.llm())
    cfg["key_file"] = str(f)
    monkeypatch.setattr(config, "llm", lambda: cfg)
    assert llm.api_key() == "abc"
