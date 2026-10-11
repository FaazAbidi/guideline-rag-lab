import logging
import sys

from grl.cli.main import configure_logging


def test_logging_goes_to_stderr_so_libraries_do_not_add_stdout_handlers():
    root = logging.getLogger()
    saved = root.handlers[:]
    root.handlers.clear()
    try:
        configure_logging()
        streams = [getattr(h, "stream", None) for h in root.handlers]
        assert sys.stderr in streams
        assert sys.stdout not in streams
        assert logging.getLogger("docling_ibm_models.Example").hasHandlers()
        assert logging.getLogger("bm25s").getEffectiveLevel() >= logging.WARNING
    finally:
        root.handlers[:] = saved
