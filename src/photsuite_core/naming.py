"""Minor-planet / comet target-name resolution, shared by the suite.

Single home for the ``rocks`` handling that phot_calib (log columns, folder
names), mophot (Horizons target ids, report titles) and phot_lightcurves
(display labels, catalog keys) each used to carry as a diverging copy — the
resolution rules cannot drift between pipelines anymore, and every consumer
gets the same hardening:

* **the Jupyter-asyncio guard**: inside a running asyncio event loop (a
  Jupyter kernel) resolution is restricted to rocks' synchronous LOCAL
  index, because rocks' network lookup re-enters the running loop via
  nest_asyncio and is broken under Python ≥3.12 (the "cannot enter context"
  storm). Previously only phot_lightcurves had this guard;
* ``rocks`` stays an **optional** dependency: every helper falls back to the
  raw input string when it is not installed.

:func:`rocks_id` is the uncached guarded primitive; ``resolve_name_number``
is its memoized variant for hot lookup paths (catalog keys resolved once per
entry, not once per call).
"""

import asyncio
import logging
import re
from functools import lru_cache

import numpy as np

# optional minor-planet name resolution; callers fall back to the raw OBJECT
# string when it is unavailable.
try:
    import rocks
except ImportError:  # pragma: no cover
    rocks = None
else:
    # rocks logs an ERROR for every designation it cannot identify (comets,
    # GRBs, ...); those are expected in a mixed log, so keep them out of output
    logging.getLogger("rocks").setLevel(logging.CRITICAL)


def _event_loop_running():
    """True when called from within a running asyncio loop (e.g. Jupyter)."""
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


def _local_lookup(raw):
    """Resolve a name using only rocks' synchronous local index.

    Returns (name, number) on a hit and (None, nan) on a miss — never touching
    rocks' async network path. Falls back to a miss if rocks' private lookup
    is unavailable (e.g. a future rocks refactor renames it)."""
    try:
        from rocks.resolve import _local_lookup as _rocks_local

        success, (name, number, _ssodnet_id) = _rocks_local(raw)
    except Exception:
        return None, np.nan
    return (name, number) if success else (None, np.nan)


def rocks_id(raw):
    """Guarded ``rocks.id``: ``(name, number)``, with ``name`` None and
    ``number`` NaN on a miss (or when ``rocks`` is not installed).

    Inside a running asyncio loop only rocks' synchronous local index is
    used (see module docstring); outside a loop the full ``rocks.id`` path
    (network fallback included) applies. Uncached — use
    :func:`resolve_name_number` on hot paths.
    """
    if rocks is None:
        return None, np.nan
    raw = str(raw)
    if _event_loop_running():
        return _local_lookup(raw)
    return rocks.id(raw)


@lru_cache(maxsize=None)
def resolve_name_number(raw):
    """Memoized :func:`rocks_id` — one lookup per distinct identifier."""
    return rocks_id(str(raw))


def resolve_target_label(raw):
    """Nicely formatted display label for a raw target string.

    ``"(number) name"`` when the asteroid is numbered, the bare name when it
    is only named, and the original string when ``rocks`` cannot identify it.
    Memoized via :func:`resolve_name_number`.
    """
    raw = str(raw)
    name, num = resolve_name_number(raw)
    if name is None:
        return raw
    if num is None or (isinstance(num, float) and np.isnan(num)):
        return str(name)
    return f"({num}) {name}"


def is_comet(name):
    """True for a comet designation: periodic (``'10P'``, ``'0010P'``, ``'3D'``)
    or provisional (``'C/2023 A3'``, ``'P/2019 ...'``)."""
    s = str(name).strip()
    return bool(re.match(r"(?i)^0*\d+[PDI]\b", s) or re.match(r"(?i)^[CPDXA]/", s))


def resolve_target(name):
    """Resolve a target to its Horizons id.

    Comets are returned as their designation with leading zeros stripped
    (``'0010P'`` -> ``'10P'``); asteroids are resolved via ``rocks`` when
    available.
    """
    if is_comet(name):
        return re.sub(r"^0+(?=\d)", "", str(name).strip())
    if rocks is not None:
        rid = rocks_id(name)[0]
        if rid is not None:
            return rid
    return name


def format_target_name(name):
    """Human-readable target name.

    Comets keep their designation (``'10P'``); asteroids resolve via ``rocks`` to
    ``'(44) Nysa'`` (``'(164400) 2005 GN59'`` when only a provisional designation
    exists, a bare designation if unnumbered). Falls back to the raw input.
    """
    if is_comet(name):
        return resolve_target(name)
    if rocks is None:
        return str(name)
    try:
        resolved, number = rocks_id(name)
    except Exception:
        return str(name)
    if resolved is None:
        return str(name)
    numbered = number is not None and not np.isnan(number)
    return f"({int(number)}) {resolved}" if numbered else str(resolved)


def resolve_object(name):
    """Resolve an OBJECT header value to ``(number, name)`` via ``rocks``.

    ``number`` is the minor-planet number as a string (empty for unnumbered or
    unresolved objects); ``name`` is the resolved name or provisional
    designation, or an empty string when ``rocks`` cannot identify the target
    (comets, GRBs, ...). Returns ``("", "")`` when ``rocks`` is unavailable.
    """
    if rocks is None or not str(name).strip():
        return "", ""
    try:
        resolved, number = rocks_id(name)
    except Exception:
        return "", ""
    if resolved is None:
        return "", ""
    numbered = number is not None and not np.isnan(number)
    return (str(int(number)) if numbered else ""), str(resolved)
