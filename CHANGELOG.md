# Changelog

Notable changes, newest first. Convention: landed work is recorded here
(one entry per change-set, with the date); `README.md` describes the
package as it is. Releases get a version heading when one is cut.

## 2026-12-03 — 0.2.0, site coordinates

- **Site coordinates in the registry.** Every ground observatory block now
  carries `latitude_deg` (geodetic, north) and `longitude_deg` (east,
  -180..180), derived from the MPC parallax constants (ObsCodes list,
  WGS84; ~100 m). phot_lightcurves uses them for Sun-altitude (twilight)
  flags; personal override files can add them for other codes. `elevation_m`
  is unchanged (mophot's scintillation term reads it), so codes without it
  keep falling back to 0.

## 2026-07-16 — 0.1.0, initial extraction

- Package created as the shared core of the `phot_*` suite, extracted
  from the diverging copies in phot_calib / mophot / phot_lightcurves:
  - `registry`: deep-merge/load mechanics + THE bundled
    `observatories.toml` (union of the three per-package files, which
    had drifted to 3 vs 6 vs 30 codes) + the suite-wide override hook
    (`$PHOTSUITE_OBSERVATORIES` / `~/.config/photsuite/observatories.toml`).
    Schema note: `name` is the long label, `abbrv` the short display
    code — reconciling phot_lightcurves' short-name-as-`name` usage.
  - `naming`: rocks target resolution with the Jupyter-asyncio guard for
    every consumer (previously only phot_lightcurves had it) plus an
    opt-in memoized variant; `rocks` stays optional.
  - `logs`: the owned-handler logging building blocks (file/console/tqdm
    handlers, teardown, warning capture, dependency-warning quieting).
- 24 offline tests; CI on {ubuntu, windows} × {3.11, 3.12}; MIT.
