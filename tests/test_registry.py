"""Merge mechanics, the bundled file's integrity, the shared override hook."""

import tomllib

import pytest

from photsuite_core import registry

# blocks whose frames the suite pipelines process directly: they must carry
# the full phot_calib + mophot constant sets
SUITE_INSTRUMENTS = ("I40", "Z53", "W39")
CALIB_KEYS = ("name", "abbrv", "px_scale", "radec_separator", "saturated")
MOPHOT_KEYS = ("gain", "read_noise", "diameter_cm", "elevation_m")


@pytest.fixture(scope="module")
def bundled():
    with open(registry.bundled_observatories(), "rb") as fh:
        return tomllib.load(fh)


def test_deep_merge_is_keywise_and_replaces_scalars():
    base = {"a": {"x": 1, "y": 2}, "s": "old", "l": [1, 2]}
    over = {"a": {"y": 20, "z": 30}, "s": "new", "l": [9]}
    merged = registry.deep_merge(base, over)
    assert merged["a"] == {"x": 1, "y": 20, "z": 30}   # tables merge key-wise
    assert merged["s"] == "new"                        # scalars replace
    assert merged["l"] == [9]                          # lists replace wholesale


def test_bundled_file_parses_and_has_global_tables(bundled):
    assert "observatory" in bundled
    for table in ("keywords", "bands", "generic", "defaults"):
        assert table in bundled, f"missing global [{table}] table"


def test_every_block_has_a_name(bundled):
    for code, blk in bundled["observatory"].items():
        assert blk.get("name"), f"[observatory.{code}] has no name"


def test_suite_instruments_carry_full_constant_sets(bundled):
    for code in SUITE_INSTRUMENTS:
        blk = bundled["observatory"][code]
        for key in CALIB_KEYS + MOPHOT_KEYS:
            assert key in blk, f"[observatory.{code}] misses {key}"


def test_unified_registry_is_a_superset_of_all_three_pipelines(bundled):
    codes = set(bundled["observatory"])
    # phot_calib's 3, mophot's 6, phot_lightcurves' 30 (spot-checked sample)
    for code in ("I40", "Z53", "W39", "Z25", "W75", "309",
                 "690", "J43", "U82", "W74", "@jwst", "Y65"):
        assert code in codes, f"code {code} lost in the merge"


def test_ground_sites_carry_coordinates(bundled):
    # Every ground observatory (space ones are keyed '@...') has a geodetic
    # latitude and an east longitude, for Sun-altitude (twilight) cuts.
    for code, blk in bundled["observatory"].items():
        if code.startswith("@"):
            continue
        assert -90 <= blk["latitude_deg"] <= 90, code
        assert -180 <= blk["longitude_deg"] <= 180, code
    ts, tn = bundled["observatory"]["I40"], bundled["observatory"]["Z53"]
    assert (ts["latitude_deg"], ts["longitude_deg"]) == pytest.approx((-29.255, -70.739), abs=2e-3)
    assert (tn["latitude_deg"], tn["longitude_deg"]) == pytest.approx((31.206, -7.866), abs=2e-3)


def test_short_names_resolve_for_lightcurves_semantics(bundled):
    """IAUcodes' code->short-name lookups must keep returning the historical
    short names, now stored as `abbrv`."""
    expected = {"Z53": "TN", "I40": "TS", "W39": "RO", "W75": "SSO2",
                "Z25": "Artemis", "690": "LDT", "J43": "MOSS", "@jwst": "JWST/MIRI"}
    for code, short in expected.items():
        blk = bundled["observatory"][code]
        assert blk.get("abbrv", blk["name"]) == short


def test_shared_user_config_env_hook(tmp_path, monkeypatch):
    override = tmp_path / "obs.toml"
    override.write_text("[observatory.XXX]\nname = 'X'\n", encoding="utf-8")
    monkeypatch.setenv(registry.SHARED_ENV_VAR, str(override))
    assert registry.shared_user_config() == override
    # a set-but-missing shared hook is skipped, not an error (it is shared)
    monkeypatch.setenv(registry.SHARED_ENV_VAR, str(tmp_path / "missing.toml"))
    assert registry.shared_user_config() in (None, registry.SHARED_USER_CONFIG)
