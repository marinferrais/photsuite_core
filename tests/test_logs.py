"""Owned-handler mechanics, warning capture, formatter shapes."""

import logging

from photsuite_core import logs


def _fresh_logger(name):
    logger = logging.getLogger(name)
    logger.handlers.clear()
    return logs.init_package_logger(name)


def test_init_package_logger_is_library_safe():
    logger = _fresh_logger("photsuite_test_init")
    assert logger.level == logging.DEBUG
    assert not logger.propagate
    assert any(isinstance(h, logging.NullHandler) for h in logger.handlers)


def test_attach_and_teardown_only_touch_owned_handlers(tmp_path):
    logger = _fresh_logger("photsuite_test_owned")
    foreign = logging.StreamHandler()
    logger.addHandler(foreign)

    fh = logs.attach_file_handler(logger, tmp_path / "run.log")
    ch = logs.attach_console_handler(logger, verbosity=1)
    assert fh in logger.handlers and ch in logger.handlers

    logs.teardown(logger)
    assert fh not in logger.handlers and ch not in logger.handlers
    assert foreign in logger.handlers  # never touched


def test_attach_file_handler_failure_is_soft(tmp_path, capsys):
    logger = _fresh_logger("photsuite_test_soft")
    # a directory path cannot be opened as a file -> soft failure, None
    blocked = tmp_path / "adir"
    blocked.mkdir()
    assert logs.attach_file_handler(logger, blocked) is None
    assert "file logging disabled" in capsys.readouterr().err


def test_console_verbosity_levels():
    logger = _fresh_logger("photsuite_test_levels")
    assert logs.attach_console_handler(logger, 0).level == logging.WARNING
    assert logs.attach_console_handler(logger, 1).level == logging.INFO
    assert logs.attach_console_handler(logger, 2).level == logging.DEBUG
    logs.teardown(logger)


def test_capture_warnings_collects_warning_and_above():
    logger = _fresh_logger("photsuite_test_capture")
    with logs.capture_warnings(logger) as captured:
        logger.info("not captured")
        logger.warning("captured one")
        logger.error("captured two")
    assert captured == ["captured one", "captured two"]


def test_file_formatter_shows_step_column(tmp_path):
    logger = _fresh_logger("photsuite_test_fmt")
    logfile = tmp_path / "run.log"
    logs.attach_file_handler(logger, logfile, step_width=10)
    logger.getChild("masters").info("built B2")
    logs.teardown(logger)
    text = logfile.read_text(encoding="utf-8")
    assert "masters" in text and "built B2" in text
    assert "INFO" in text


def test_console_formatter_prefixes_warnings_only():
    fmt = logs.ConsoleFormatter()
    rec = logging.LogRecord("x", logging.INFO, "", 0, "hello", None, None)
    assert fmt.format(rec) == "hello"
    rec.levelno, rec.levelname = logging.WARNING, "WARNING"
    assert fmt.format(rec) == "WARNING: hello"
