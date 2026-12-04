#!/usr/bin/env python3
"""Stops a running match gracefully, and delivers the console interrupt that makes cutechess-cli stop.

    python match_stop.py LOG          ask the launcher that was started with `--log-path LOG` to stop the match
    python match_stop.py --deliver PID   (used by the launchers, Windows only) interrupt cutechess-cli process PID

LOG is the same path that was passed to sprt_linux.py or fixed_count_match.py. This writes `LOG.stop`. The launcher
polls for that file, delivers one interrupt to cutechess-cli, waits for it to exit, validates the log and PGN with
`--stop-requested`, writes the provenance record and exits with status 2 (a stopped run is not a completed one). The
launcher also does the same for SIGINT or SIGTERM sent to it, so Ctrl+C in the launcher's own console works.

Why this exists (#267 SPRT, 2026-12-03): the only way to stop a native match early was to send Ctrl+C to the console
that cutechess-cli shared with its launcher. Cute Chess stopped cleanly, but the launcher died with it before it
finalized anything: no closing statistics, no provenance, no validation, and the run was classified INVALID_EVIDENCE.
The launchers now start cutechess-cli in its own console (Windows) or session (POSIX), so an interrupt aimed at it
cannot reach them, and the launcher stays alive to finalize the archive.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Optional, Sequence


def request_stop(log_path: str) -> Path:
    """Creates the stop file the launcher watches for. Idempotent."""
    path = Path(log_path + ".stop")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("stop requested\n", encoding="utf-8")
    return path


def deliver_console_interrupt(pid: int) -> None:
    """Windows: attaches to the console of `pid` and sends it CTRL_C_EVENT. Runs in its own short-lived process,
    because attaching to another console and ignoring Ctrl+C would otherwise change the calling launcher."""
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.FreeConsole()
    if not kernel32.AttachConsole(pid):
        raise OSError(ctypes.get_last_error(), f"AttachConsole({pid}) failed: the process is gone or has no console")
    try:
        kernel32.SetConsoleCtrlHandler(None, True)  # this helper must not die of the event it sends
        if not kernel32.GenerateConsoleCtrlEvent(0, 0):  # CTRL_C_EVENT to every process on that console
            raise OSError(ctypes.get_last_error(), "GenerateConsoleCtrlEvent failed")
        time.sleep(1.0)
    finally:
        kernel32.FreeConsole()


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Stop a running match gracefully.")
    p.add_argument("log", nargs="?", help="The --log-path of the running launcher.")
    p.add_argument("--deliver", type=int, metavar="PID", help="Send the console interrupt to cutechess-cli PID (Windows).")
    args = p.parse_args(argv)
    if args.deliver is not None:
        if sys.platform != "win32":
            p.error("--deliver is for Windows; elsewhere the launcher sends SIGINT itself")
        deliver_console_interrupt(args.deliver)
        return 0
    if not args.log:
        p.error("give the launcher's --log-path, or --deliver PID")
    print(f"Stop requested: wrote {request_stop(args.log)}. The launcher stops cutechess-cli within about a second "
          f"and finalizes the archive; it exits with status 2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
