#!/usr/bin/env python3
"""Rebuild analysis.txt from the records in this folder. Standard library only, a few minutes, runs no engine.

run.py and analyse.py are the registered files, unchanged. run.py expected the workstation layout it was run in, so
this script points it at the copies here and at roots.tsv of the earlier review.
"""
import contextlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import analyse
import run

HERE = Path(__file__).resolve().parent
run.ROOTS = HERE.parent / "2026-12-25-external-research-review-data/disagreement/roots.tsv"
run.OUT, run.NET = HERE / "records", HERE / "network"

with open(HERE / "analysis.txt", "w") as out, contextlib.redirect_stdout(out):
    analyse.main()
