"""Hidden tests for T2 (never shown to the agents). Every behaviour is stated in prompts/t2.txt."""
import tomllib
from pathlib import Path

import pytest

from parcelhub import api, config
from parcelhub.ratelimit import RateLimited, RateLimiter


def limiter(tmp_path, text):
    p = tmp_path / "r.toml"
    p.write_text(text)
    return RateLimiter.from_toml(p)


def test_customer_limit(tmp_path):
    rl = limiter(tmp_path, "[customers.a]\nrequests_per_minute = 2\n")
    rl.check("a", 600.0)
    rl.check("a", 610.0)
    with pytest.raises(RateLimited):
        rl.check("a", 620.0)


def test_fixed_window_resets(tmp_path):
    rl = limiter(tmp_path, "[customers.a]\nrequests_per_minute = 1\n")
    rl.check("a", 659.9)
    rl.check("a", 660.0)  # new window floor(660/60) = 11


def test_window_is_floor_not_sliding(tmp_path):
    rl = limiter(tmp_path, "[customers.a]\nrequests_per_minute = 1\n")
    rl.check("a", 600.0)
    with pytest.raises(RateLimited):
        rl.check("a", 659.0)


def test_default_applies_to_unlisted(tmp_path):
    rl = limiter(tmp_path, "[default]\nrequests_per_minute = 1\n[customers.a]\nrequests_per_minute = 3\n")
    rl.check("zzz", 0.0)
    with pytest.raises(RateLimited):
        rl.check("zzz", 1.0)
    for t in (0.0, 1.0, 2.0):
        rl.check("a", t)


def test_default_applies_to_listed_without_value(tmp_path):
    rl = limiter(tmp_path, '[default]\nrequests_per_minute = 1\n[customers.b]\nname = "B"\n')
    rl.check("b", 0.0)
    with pytest.raises(RateLimited):
        rl.check("b", 1.0)


def test_no_limit_without_values(tmp_path):
    rl = limiter(tmp_path, '[customers.a]\nname = "A"\n')
    for i in range(500):
        rl.check("a", 5.0 + i * 0.01)


def test_rejected_does_not_count(tmp_path):
    rl = limiter(tmp_path, "[customers.a]\nrequests_per_minute = 2\n")
    rl.check("a", 0.0)
    rl.check("a", 1.0)
    for t in (2.0, 3.0, 4.0):
        with pytest.raises(RateLimited):
            rl.check("a", t)
    rl.check("a", 60.0)
    rl.check("a", 61.0)


def test_customers_are_independent(tmp_path):
    rl = limiter(tmp_path, "[default]\nrequests_per_minute = 1\n")
    rl.check("a", 0.0)
    rl.check("b", 0.0)


def test_rates_toml_values():
    data = tomllib.loads(Path(config.RATES_FILE).read_text())
    assert data["default"]["requests_per_minute"] == 60
    assert data["customers"]["acme"]["requests_per_minute"] == 120


def test_api_has_module_limiter():
    assert isinstance(api.LIMITER, RateLimiter)


def test_handle_request_rejects_before_work(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "LIMITER", limiter(tmp_path, "[customers.acme]\nrequests_per_minute = 1\n"))
    payload = {"weight_g": 900, "from_postcode": "M1 1AA", "to_postcode": "M2 2BB"}
    api.handle_request("acme", "quote", payload, now=120.0)
    with pytest.raises(RateLimited):
        api.handle_request("acme", "quote", payload, now=121.0)


def test_rejected_create_stores_nothing(tmp_path, monkeypatch):
    from datetime import datetime
    from parcelhub.models import Address
    monkeypatch.setattr(api, "LIMITER", limiter(tmp_path, "[customers.acme]\nrequests_per_minute = 1\n"))
    api.handle_request("acme", "quote", {"weight_g": 900, "from_postcode": "M1 1AA", "to_postcode": "M2 2BB"}, now=1.0)
    before = len(api.STORE)
    a = Address("A", "1 St", "Leeds", "LS1 1AA")
    with pytest.raises(RateLimited):
        api.handle_request("acme", "create", {"sender": a, "recipient": a, "weight_g": 500,
                                              "at": datetime(2026, 12, 8, 9, 0)}, now=5.0)
    assert len(api.STORE) == before


def test_now_defaults_to_clock(tmp_path, monkeypatch):
    monkeypatch.setattr("time.time", lambda: 1000.0)
    monkeypatch.setattr(api, "LIMITER", limiter(tmp_path, "[customers.acme]\nrequests_per_minute = 1\n"))
    payload = {"weight_g": 900, "from_postcode": "M1 1AA", "to_postcode": "M2 2BB"}
    api.handle_request("acme", "quote", payload)
    with pytest.raises(RateLimited):
        api.handle_request("acme", "quote", payload)
