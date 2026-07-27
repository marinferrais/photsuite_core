# (1943) Anteros through the whole suite

This walks real data of near-Earth asteroid **(1943) Anteros** through all four
pipelines — **phot_calib → mophot → phot_lightcurves** for the rotation period
(Stages 1–3), and **phot_colors** for the colours and taxonomy (Stage 4) — so
the "four pipelines, one system" story is concrete. Every command and number
below is from an actual run; nothing is invented.

Two real datasets of the same object:

- **Stages 1–3** use one night from **TRAPPIST-South**, 2026-07-06: 239 × 60 s
  exposures in the R band over 4.9 hours (airmass 1.2 → 2.7). Anteros has a
  well-known rotation period of **2.8695 h** (LCDB), a clean end-to-end check.
- **Stage 4** needs *multi-filter* data, so it uses a separate **BVRI campaign**
  from **TRAPPIST-North** (6 nights over ~26 days).

The pipelines hand off through files, so each stage is a separate command and
you can inspect the products in between.

---

## Stage 1 — phot_calib: raw frames → calibrated, plate-solved images

`phot_calib` turns the raw night into bias/dark/flat-corrected, plate-solved
frames grouped one folder per target/filter, and records what it did:

```bash
pc run listraw.txt          # ingest → trim → masters → calibrate → platesolve → report
pc status datacalib/20260706
```

`pc status` prints the night manifest. For this night every stage is `done`:

```
ingest      239 files
trim        239 trimmed
masters     (reused from earlier nights)
calibrate   group 1943/R/B2 — 239 frames, 0 skipped
platesolve  239 solved, 239 refined, 0 skipped
report      video written
```

The output is `datacalib/20260706/1943_TS_2026-07-06_R/` (239 calibrated
frames) plus the night table, `platesolve.ecsv`, and `manifest.json`. Every
frame header now carries the **plate-solve provenance** that mophot will read —
for a typical frame:

```
PLTSOLVD = True         WCSSOLVR = twirl
WCSMETH  = refined      WCSRMS   = 0.177   / arcsec
WCSNMTCH = 12
```

That header stamp — not a shared file path — is the whole calib→mophot
contract, so the calibrated frames stay self-describing wherever they move.

---

## Stage 2 — mophot: calibrated frames → a lightcurve

Point mophot at the calibrated frames with a one-screen config
(`night.toml`):

```toml
[paths]
files = 'datacalib/20260706/1943_TS_2026-07-06_R/*.fits'
work_dir = 'work'

[target]
id = "1943"                 # resolved via Horizons

[photometry]
n_jobs = 4

[report]
video = false
```

The observatory is resolved automatically from the headers (`TELESCOP =
TRAPPIST`, `INSTRUME = FLI-New` → TRAPPIST-South, IAU code **I40**). Run it:

```bash
mophot run night.toml
```

`ingest` reads 239 frames, **0 rejected**, median 268 detected stars, median
FWHM 2.1 px — and carries phot_calib's provenance straight into `frames.ecsv`
(`plate_solved = True`, median `wcs_rms_arcsec = 0.22`). `track` queries
Horizons once (cached) for Anteros's position in every frame; `photometry`
measures every detection and the forced target.

Then `calibrate` **stops with a deliberate error**:

```
ERROR: calibrate failed: method 'broeg' needs a common-star ensemble but the
field drifts 563 px — use zeropoint or selfcal
```

This is the field-regime guard doing its job. TRAPPIST tracked the *asteroid*
non-sidereally, so the stars sweep 563 px across the detector during the night
— there is no fixed common-star ensemble for the Broeg method. On a drifting
field you use `selfcal` (relative, chains detections into a star network) or
`zeropoint` (catalog). The expensive photometry is already done and cached, so
just switch the method and resume from calibrate:

```bash
mophot run night.toml --set calibrate.method=selfcal --from calibrate
```

`calibrate` reports `regime = drifting`, **494 comparison stars**, 1 control
star; `lightcurve` writes the product of record. Headline metrics
(`mophot status work/`):

```
calibrate   selfcal, drifting, n_comps=494, n_controls=1
lightcurve  232 points, scatter 5.46 mmag, control_rms 16.85 mmag
```

The deliverable phot_lightcurves reads is
`work/lightcurves/1943_I40_2026-07-06_R.rst` (`.rst` is the interchange
format; `1943.ecsv` is read natively too).

---

## Stage 3 — phot_lightcurves: a lightcurve → a rotation period

Load the mophot export and search for the period. Over one 4.9 h night the
period is only ~1.7 rotations, so start with a periodogram, then refine:

```python
from phot_lightcurves import LightCurve

lc = LightCurve("work/lightcurves/1943_I40_2026-07-06_R.rst")

fap = lc.false_alarm_probability(order=2, pmin=2.0, pmax=6.0, n_bootstrap=500)
# periodogram peak 3.02 h, FAP 0.002  (highly significant)

lc.period = fap["peak_period"]
order = lc.auto_order()                        # Bonferroni F-test → order 6
res = lc.fit_period(p0=fap["peak_period"], window=0.5, order=order, n_boot=300)
amp, amp_err = lc.fit_amplitude(n_boot=300)
```

Result:

```
P   = 2.880 ± 0.004 h        (order 6, phase coverage 1.00)
amp = 0.140 ± 0.003 mag
```

The χ² search **refined the 3.02 h periodogram peak down to 2.880 h** — the
literature value is **2.8695 h**, a match to better than 0.5%. An alias check
confirms it is the real period, not a harmonic: the Fourier-fit rms is
identical (0.0064 mag) at the fitted 2.880 h and at the literature 2.8695 h, so
this single night cannot separate them — exactly the single-night alias caveat
the [phot_lightcurves methods doc](https://github.com/marinferrais/phot_lightcurves/blob/main/docs/methods.md)
notes. Combining more nights (phot_lightcurves' `shift` + `Catalog`) tightens
it further.

---

## Stage 4 — phot_colors: multi-filter photometry → colours + taxonomy

Colours need an *interleaved multi-filter* sequence, which the R-only night
above does not have — so this stage uses a separate **BVRI campaign** of Anteros
(TRAPPIST-North, 6 nights, 152 points: 100 R, 20 B, 19 V, 13 I). phot_colors
reads the same `.rst` schema. Solve the colours:

```bash
phot-colors solve 01943_TN_2026_BVRI.rst -o colors.ecsv
```

```
night-to-night scatter inflates the combined covariance by birge=3.72
  (reflectance/classification widen accordingly)
colours (R-referenced, 6 nights, model=poly):
  B-V = +0.839 ± 0.038         V-I = +0.892 ± 0.034
  V-R = +0.408 ± 0.138  [inflated]   R-I = +0.485 ± 0.149  [inflated]
  B-I = +1.731 ± 0.042         B-R = +1.246 ± 0.173  [inflated]
```

Two things to read here. First, phot_colors solves each night jointly (a
per-band constant — the colour — plus a rotation trend per sequence), so the
0.14 mag rotation does not leak into the colours. Second, the colours **against
R** (V−R, R−I, B−R) come out with large night-to-night scatter (Birge ≈ 3.7) and
are flagged `[inflated]`, while the colours *not* involving R (B−V, V−I, B−I)
are tight and consistent (Birge = 1.0).

Is that rotational contamination the detrending missed? Feed in the period from
Stage 3 and check:

```bash
phot-colors solve 01943_TN_2026_BVRI.rst --model fourier -p 2.8695 -o colors_f.ecsv
```

The Birge is essentially unchanged (3.74), so the scatter is **not** rotational
— it points to a zero-point inconsistency between the R lightcurve points and
the sparse BVI points across nights, which is a real data issue worth chasing
rather than a pipeline artefact. Crucially, the classifier does not ignore it:
the (now-inflated) covariance is what it consumes.

```bash
phot-colors classify colors.ecsv
```

```
colour-space (Dandy 2003):      best T;  within 1-sigma: T, S, D, X, R, Q
reflectance-space (Bus-DeMeo):  best D;  within 1-sigma: D, L, Sv, T, S, K, ...
```

The relative reflectance spectrum behind that (from `phot-colors report`,
normalised at V) rises to the red:

```
B 0.84   V 1.00   R 1.06   I 1.19
```

That reddish, red-rising spectrum is consistent with
the S/L complex expected for Anteros (an L/S-type) — but the classification is
honestly **degenerate**: with the R-relative colours inflated, many classes sit
within 1σ and the data cannot separate them. That is the correct answer for this
campaign, not a false-precise single class. The measured V−R then feeds back
into the lightcurve reduction via `phot-lc enrich --vr`, closing the loop.

See the [phot_colors guide](https://github.com/marinferrais/phot_colors/blob/main/docs/guide.md)
and [methods](https://github.com/marinferrais/phot_colors/blob/main/docs/methods.md).

---

## What this demonstrated

- **The hand-offs are real files.** phot_calib stamps solve provenance into the
  FITS headers → mophot reads it into `frames.ecsv`; mophot writes a `.rst`
  lightcurve → phot_lightcurves reads it natively; the same `.rst` schema feeds
  phot_colors, whose V−R feeds back into `phot-lc enrich`. No shared in-memory
  state.
- **The pipeline protects you.** mophot detected the drifting NEA field and
  refused a method that would have produced garbage, naming the fix; `--from`
  resumed without repeating the expensive photometry.
- **The science comes out right — and the errors are honest.** One night
  recovered the known rotation period to <0.5% (and flagged its own single-night
  alias). The BVRI campaign returned a reddish spectrum consistent with Anteros's
  S/L complex, but reported an appropriately *degenerate* class because the
  R-relative colours were inconsistent night-to-night — the pipeline inflated the
  covariance and refused false precision rather than hiding the problem.
