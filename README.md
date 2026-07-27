# photsuite-core

The shared core of the `phot_*` asteroid photometry suite — and, as every
pipeline depends on it, the natural front page for the suite as a whole.

## The suite

Four pipelines, each its own repo/package, chained through files (never
Python state):

```
raw FITS frames (one night, one telescope)
    │
[phot_calib]        bias/dark/flat calibration + plate-solving
    │                 → calibrated FITS, WCS + PLTSOLVD/WCSRMS provenance,
    │                   grouped one folder per target/filter/night;
    │                   platesolve.ecsv night QC
[mophot]            moving-object photometry of one night
    │                 → lightcurves/<slug>.ecsv (+ .rst / ALCDEF exports),
    │                   diagnostics, movie
[phot_lightcurves]  multi-night lightcurves: shifting, Fourier, periods
    │                 → results/<observer>.ecsv catalog rows, plots
[phot_colors]       colours from multi-filter sequences + taxonomy
                      → colors ECSV, reflectance, classification
                      (its V−R feeds back into `phot-lc enrich --vr`)
```

Each hand-off is a documented file contract (see the `docs/` of the
producing pipeline): mophot ingests phot_calib's calibrated folders and
reads its solve provenance from the headers; phot_lightcurves reads
mophot's per-target ECSV natively; phot_colors consumes phot_lightcurves'
readers, Fourier machinery and period results as a package dependency.

**[docs/worked-example.md](docs/worked-example.md)** runs real data of asteroid
(1943) Anteros through all four pipelines — phot_calib → mophot →
phot_lightcurves for the rotation period (recovered to <0.5% of the literature
value), and phot_colors on a BVRI campaign for the colours and taxonomy — with
the actual commands and outputs at every step.

Development layout: the repos are cloned as siblings and resolve each
other via `[tool.uv.sources]` path dependencies (`uv sync` in any pipeline
picks up the rest); each repo's CI checks the needed siblings out next to
it. All packages share the same conventions: Python ≥ 3.11, ruff at 100
columns, hatchling with the version single-sourced in `__init__.py`,
PEP 735 dev groups, MIT.

## What lives in the core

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
