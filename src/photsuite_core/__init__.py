"""photsuite_core — the shared core of the phot_* asteroid photometry suite.

Code that phot_calib, mophot and phot_lightcurves used to carry as diverging
copies lives here once:

* :mod:`photsuite_core.registry` — the observatory-registry mechanics
  (deep merge, cached TOML loading) and the ONE bundled
  ``data/observatories.toml`` all pipelines resolve instruments from.
* :mod:`photsuite_core.naming` — minor-planet / comet target-name resolution
  via ``rocks``, with the Jupyter-asyncio guard applied for every consumer.
* :mod:`photsuite_core.logs` — the hierarchical-logger building blocks
  (owned-handler setup/teardown, tqdm-aware console, warning capture,
  dependency-warning quieting).

Each pipeline keeps its own thin ``registry.py`` / ``naming.py`` / ``logs.py``
façade so its public API is unchanged; only the shared mechanics moved.
"""

__version__ = "0.1.0"
