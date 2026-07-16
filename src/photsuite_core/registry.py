"""Observatory-registry mechanics shared by the pipelines' ``registry.py``.

The pipelines keep their own ``Registry`` classes (they expose different
views of the data: phot_calib's flat ``obsparam`` dict, mophot's typed
accessors, phot_lightcurves' name↔code tables) — what lives here once is:

* the ONE bundled ``data/observatories.toml`` every pipeline resolves
  instruments from (:func:`bundled_observatories`), so the per-package
  copies cannot drift apart again;
* the merge/load mechanics: :func:`deep_merge`, :func:`read_toml`;
* the SHARED user-override hooks every pipeline honours after its own:
  the ``$PHOTSUITE_OBSERVATORIES`` environment variable and
  ``~/.config/photsuite/observatories.toml`` — so a single personal file
  can configure the whole suite.

Bundled-file schema (a superset serving all three consumers): blocks keyed
by IAU/MPC code with ``name`` (long human label), ``abbrv`` (short display
code used in file names and plot labels), ``aliases`` (header/user values
mapping to the code), ``instruments`` (INSTRUME values), the phot_calib
calibration constants (``px_scale``, ``trim``, ``radec_separator``, …), the
mophot photometry constants (``gain``, ``read_noise``, ``diameter_cm``,
``elevation_m``) and the global ``[keywords]`` / ``[bands]`` / ``[generic]``
/ ``[defaults]`` tables. Loaders ignore the keys they do not use.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

_BUNDLED = Path(__file__).with_name("data") / "observatories.toml"

# Suite-wide user override hooks, honoured by every pipeline after its own
# package-specific env var / config path.
SHARED_ENV_VAR = "PHOTSUITE_OBSERVATORIES"
SHARED_USER_CONFIG = Path.home() / ".config" / "photsuite" / "observatories.toml"


def bundled_observatories() -> Path:
    """Path of the suite's bundled observatory registry."""
    return _BUNDLED


def shared_user_config() -> Path | None:
    """The suite-wide override in effect, or None: ``$PHOTSUITE_OBSERVATORIES``
    (if set and existing), else ``~/.config/photsuite/observatories.toml``
    (if existing). Package-specific overrides take precedence over this in
    every consumer — see each pipeline's ``user_config_path``."""
    env = os.environ.get(SHARED_ENV_VAR)
    if env and Path(env).expanduser().is_file():
        return Path(env).expanduser()
    if SHARED_USER_CONFIG.is_file():
        return SHARED_USER_CONFIG
    return None


def deep_merge(base: dict, over: dict) -> dict:
    """Recursively merge ``over`` into ``base`` (in place). Nested tables merge
    key-wise; scalars and lists from ``over`` replace those in ``base``."""
    for key, val in over.items():
        if key in base and isinstance(base[key], dict) and isinstance(val, dict):
            deep_merge(base[key], val)
        else:
            base[key] = val
    return base


def read_toml(path) -> dict:
    with open(path, "rb") as fh:
        return tomllib.load(fh)
