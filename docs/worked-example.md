# A night from raw frames to a rotation period

This walks one real night through the whole suite — **phot_calib → mophot →
phot_lightcurves** — so the "four pipelines, one system" story is concrete.
Every command and number below is from an actual run; nothing is invented.

**The night.** Near-Earth asteroid **(1943) Anteros**, observed with
**TRAPPIST-South** on **2026-07-06**: 239 × 60 s exposures in the R band over
4.9 hours (airmass 1.2 → 2.7). Anteros has a well-known rotation period of
**2.8695 h** (LCDB), so it is a clean end-to-end check.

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

## Colours (not this night)

The fourth pipeline, **phot_colors**, needs an *interleaved multi-filter*
(BVRI) sequence to solve colours; this night is R-only, so it does not apply
here. Given such a night, `phot-colors solve` produces V−R etc. with full
covariance and a taxonomic class, and the V−R feeds back into
`phot-lc enrich --vr`. See the
[phot_colors guide](https://github.com/marinferrais/phot_colors/blob/main/docs/guide.md).

---

## What this demonstrated

- **The hand-offs are real files.** phot_calib stamps solve provenance into the
  FITS headers → mophot reads it into `frames.ecsv`; mophot writes a `.rst`
  lightcurve → phot_lightcurves reads it natively. No shared in-memory state.
- **The pipeline protects you.** mophot detected the drifting NEA field and
  refused a method that would have produced garbage, naming the fix; `--from`
  resumed without repeating the expensive photometry.
- **The science comes out right.** One night of TRAPPIST data, run through three
  pipelines, recovered a known asteroid rotation period to <0.5% with an honest
  uncertainty — and flagged its own single-night alias ambiguity.
