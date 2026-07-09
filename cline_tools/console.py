"""Console helpers shared by Cline tools."""

import sys


def configure_utf8_stdio() -> None:
    """Keep Korean/emoji logs from crashing on legacy Windows consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
