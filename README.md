# photsuite-core

The shared core of the `phot_*` asteroid photometry suite
([phot_calib](../phot_calib) → [mophot](../mophot) →
[phot_lightcurves](../phot_lightcurves) → [phot_colors](../phot_colors)).
Code the pipelines used to carry as diverging copies lives here once:

| module | contents | consumers |
|---|---|---|
| `photsuite_core.registry` | merge/load mechanics + **the one bundled `observatories.toml`** + the suite-wide override hook | phot_calib, mophot, phot_lightcurves |
| `photsuite_core.naming` | minor-planet/comet resolution via `rocks`, Jupyter-asyncio-guarded, optionally memoized | phot_calib, mophot, phot_lightcurves |
| `photsuite_core.logs` | owned-handler logging building blocks (file/console/tqdm, teardown, warning capture) | phot_calib, mophot |

Each pipeline keeps its own thin `registry.py` / `naming.py` / `logs.py`
façade, so pipeline public APIs are unchanged.

## Observatory registry

Every pipeline resolves instruments from the bundled
`src/photsuite_core/data/observatories.toml`. To add or override a telescope,
put just the keys you change in a personal file (deep-merged on top) at the
**suite-wide hook**, honoured by all pipelines:

```bash
export PHOTSUITE_OBSERVATORIES=/path/to/observatories.toml
# or place it at: ~/.config/photsuite/observatories.toml
```

Package-specific hooks (`$PHOT_CALIB_TELESCOPES`, `$MOPHOT_OBSERVATORIES`,
`$PHOT_LIGHTCURVES_OBSERVATORIES` and the matching `~/.config` paths) still
work and win over the shared hook for that pipeline.

## Install (development)

The pipelines resolve `photsuite-core` from this sibling checkout via
`[tool.uv.sources]`; clone it next to them and `uv sync` in any pipeline does
the rest. Standalone:

```bash
uv sync
uv run pytest
```

Requires Python ≥ 3.11. Optional extra: `rocks` (asteroid name resolution).

## License

MIT — see [LICENSE](LICENSE).
