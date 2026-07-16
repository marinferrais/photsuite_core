"""Logging building blocks shared by the pipelines' ``logs.py`` modules.

Every pipeline follows the same pattern — one hierarchical logger tree
(``phot_calib``, ``mophot``, …), configured once per invocation by a CLI
entry point, never by library code:

* handlers attached here are tagged as *owned*, so :func:`teardown` only ever
  touches these and never a handler a host application added to the logger;
* teardown flushes and closes, so repeated runs in one process neither
  duplicate lines nor leave the log file locked (matters on Windows, where an
  open handle blocks deletion/rename);
* the file format is ``time level step message`` (step = child-logger
  suffix), so the log reads as a lab notebook of the run.

The functions are parameterized by the package logger: each pipeline's
``logs.py`` shrinks to its policy choices (file naming, console default,
tqdm or plain stderr) and delegates the mechanics here.
"""

from __future__ import annotations

import logging
import sys
from contextlib import contextmanager
from pathlib import Path

# Tag for handlers attached by this module, so setup/teardown only ever
# touches these, never a handler a host application may have attached.
_OWNED = "_photsuite_owned"

_DATE_FMT = "%Y-%m-%d %H:%M:%S"


def init_package_logger(name: str) -> logging.Logger:
    """The package logger, library-safe: DEBUG level, ``NullHandler`` so the
    package stays quiet when imported without ``setup()``, no propagation."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    logger.addHandler(logging.NullHandler())
    logger.propagate = False
    return logger


class FileFormatter(logging.Formatter):
    """``time level step message`` — step is the child-logger suffix."""

    def __init__(self, step_width: int = 10):
        super().__init__(
            f"%(asctime)s %(levelname)-7s %(step)-{step_width}s %(message)s",
            datefmt=_DATE_FMT,
        )

    def format(self, record):
        record.step = record.name.rsplit(".", 1)[-1]
        return super().format(record)


class ConsoleFormatter(logging.Formatter):
    """Plain message on INFO/DEBUG; ``LEVEL: message`` for WARNING and above,
    so the terminal stays readable but problems still stand out."""

    def format(self, record):
        msg = record.getMessage()
        if record.levelno >= logging.WARNING:
            return f"{record.levelname}: {msg}"
        return msg


class TqdmHandler(logging.Handler):
    """Console handler that routes records through ``tqdm.write`` so log
    output does not clash with an active tqdm progress bar. ``tqdm`` is
    imported lazily: only pipelines that use progress bars depend on it."""

    def emit(self, record):
        try:
            from tqdm.auto import tqdm

            tqdm.write(self.format(record))
            self.flush()
        except Exception:
            self.handleError(record)


def attach_file_handler(
    logger: logging.Logger,
    log_file: Path,
    *,
    mode: str = "a",
    step_width: int = 10,
) -> logging.Handler | None:
    """Attach an owned DEBUG file handler (parent dirs created). A file-open
    failure is downgraded to a single stderr note and returns None — logging
    must never break a run."""
    try:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, mode=mode, encoding="utf-8")
    except OSError as exc:
        print(
            f"{logger.name}: could not open log file ({exc}); "
            "file logging disabled for this run.",
            file=sys.stderr,
        )
        return None
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(FileFormatter(step_width=step_width))
    setattr(fh, _OWNED, True)
    logger.addHandler(fh)
    return fh


def attach_console_handler(
    logger: logging.Logger,
    verbosity: int = 0,
    *,
    tqdm: bool = False,
) -> logging.Handler:
    """Attach an owned console handler: warnings only at verbosity 0, INFO at
    1, DEBUG at 2+. ``tqdm=True`` routes through ``tqdm.write`` instead of a
    plain stderr stream."""
    level = {0: logging.WARNING, 1: logging.INFO}.get(verbosity, logging.DEBUG)
    ch = TqdmHandler() if tqdm else logging.StreamHandler(sys.stderr)
    ch.setLevel(level)
    ch.setFormatter(ConsoleFormatter())
    setattr(ch, _OWNED, True)
    logger.addHandler(ch)
    return ch


def teardown(logger: logging.Logger, handlers: list[logging.Handler] | None = None) -> None:
    """Flush, close and detach the handlers we own (all of them if None).
    Safe to call when nothing was set up."""
    targets = (
        handlers
        if handlers is not None
        else [h for h in list(logger.handlers) if getattr(h, _OWNED, False)]
    )
    for h in targets:
        try:
            h.flush()
            h.close()
        except Exception:
            pass
        if h in logger.handlers:
            logger.removeHandler(h)


@contextmanager
def capture_warnings(logger: logging.Logger):
    """Collect WARNING+ messages emitted through ``logger`` inside the block,
    so a stage's warnings can be replayed in an end-of-run summary / stored
    in the manifest."""
    captured: list[str] = []

    class _Collector(logging.Handler):
        def emit(self, record):
            captured.append(record.getMessage())

    collector = _Collector(level=logging.WARNING)
    logger.addHandler(collector)
    try:
        yield captured
    finally:
        logger.removeHandler(collector)


def quiet_dependency_warnings() -> None:
    """Silence the non-actionable ``warnings.warn`` storms our dependencies
    emit on real data — chiefly astropy's per-frame WCS header "fixups"
    (``FITSFixedWarning``) when a telescope writes non-standard or deprecated
    keywords, plus FITS card-verification and erfa date noise.

    The pipelines' OWN warnings go through their loggers, so they are
    untouched and still always shown. Only the fixup/date categories are
    filtered — ``AstropyUserWarning`` (below-horizon, NaN-in-data, …) is
    deliberately left visible. Process-global and idempotent: CLIs call it at
    setup and worker pools call it from their initializers.
    """
    import warnings

    for module, name in (
        ("astropy.wcs", "FITSFixedWarning"),
        ("astropy.io.fits.verify", "VerifyWarning"),
        ("erfa", "ErfaWarning"),
    ):
        try:
            category = getattr(__import__(module, fromlist=[name]), name)
        except Exception:
            continue
        warnings.filterwarnings("ignore", category=category)
