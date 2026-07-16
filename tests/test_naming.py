"""Target-name resolution: comet rules, rocks fallbacks, the asyncio guard."""

import numpy as np
import pytest

from photsuite_core import naming


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """Hermetic by default: no real rocks; each test installs its own fake.
    The memoized lookup cache is cleared so fakes never leak across tests."""
    monkeypatch.setattr(naming, "rocks", None)
    naming.resolve_name_number.cache_clear()
    yield
    naming.resolve_name_number.cache_clear()


class _FakeRocks:
    def __init__(self, table):
        self._table = table

    def id(self, name):
        return self._table.get(str(name), (None, float("nan")))


def test_is_comet():
    assert naming.is_comet("10P")
    assert naming.is_comet("0010P")
    assert naming.is_comet("3D")
    assert naming.is_comet("C/2023 A3")
    assert naming.is_comet("P/2019 X1")
    assert not naming.is_comet("466")
    assert not naming.is_comet("1997 NC1")
    assert not naming.is_comet("Nysa")


def test_resolve_target_strips_comet_zeros():
    assert naming.resolve_target("0010P") == "10P"
    assert naming.resolve_target("10P") == "10P"


def test_resolve_target_falls_back_without_rocks():
    assert naming.resolve_target("1997 NC1") == "1997 NC1"


def test_format_target_name_numbered(monkeypatch):
    monkeypatch.setattr(naming, "rocks", _FakeRocks({"00044": ("Nysa", 44)}))
    assert naming.format_target_name("00044") == "(44) Nysa"
    assert naming.format_target_name("unknown thing") == "unknown thing"


def test_resolve_object_returns_number_and_name(monkeypatch):
    monkeypatch.setattr(naming, "rocks", _FakeRocks({"00466": ("Tisiphone", 466)}))
    assert naming.resolve_object("00466") == ("466", "Tisiphone")
    assert naming.resolve_object("") == ("", "")
    assert naming.resolve_object("GRB240101A") == ("", "")


def test_resolve_object_without_rocks():
    assert naming.resolve_object("00466") == ("", "")


def test_resolve_name_number_memoizes(monkeypatch):
    calls = []

    class _Counting:
        def id(self, name):
            calls.append(name)
            return ("Nysa", 44)

    monkeypatch.setattr(naming, "rocks", _Counting())
    assert naming.resolve_name_number("44") == ("Nysa", 44)
    assert naming.resolve_name_number("44") == ("Nysa", 44)
    assert calls == ["44"]


def test_resolve_target_label(monkeypatch):
    monkeypatch.setattr(naming, "rocks", _FakeRocks({"44": ("Nysa", 44)}))
    assert naming.resolve_target_label("44") == "(44) Nysa"
    assert naming.resolve_target_label("nope") == "nope"


def test_asyncio_guard_uses_local_lookup_only(monkeypatch):
    """Inside a running loop the network path (rocks.id) must never run."""

    class _Exploding:
        def id(self, name):  # pragma: no cover - the guard must prevent this
            raise AssertionError("network path used inside a running loop")

    monkeypatch.setattr(naming, "rocks", _Exploding())
    monkeypatch.setattr(naming, "_event_loop_running", lambda: True)
    monkeypatch.setattr(naming, "_local_lookup", lambda raw: ("Nysa", 44))
    assert naming.rocks_id("44") == ("Nysa", 44)


def test_local_lookup_miss_is_none_nan(monkeypatch):
    monkeypatch.setattr(naming, "rocks", object())  # rocks "installed"
    monkeypatch.setattr(naming, "_event_loop_running", lambda: True)
    name, number = naming.rocks_id("definitely unknown")
    assert name is None and np.isnan(number)
