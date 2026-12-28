#!/usr/bin/env python3
"""Rebuilds result.txt from the rows of the run with the frozen study.py, and compares the two byte for byte.

    python3 recompute.py

Added after the run. It is not a frozen file. It needs python-chess, which study.py imports, and no jar, network, Java
or judge: the rows of every step are unpacked first, and study.py keeps the parts that are already there.
"""
import os
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'study'))
import study  # noqa: E402

study.check_sums()
MISSING = '/nonexistent'        # if a row file were absent, study.py would try to start an engine here and fail
with tempfile.TemporaryDirectory() as out:
    with tarfile.open(os.path.join(HERE, 'rows.tar.gz')) as rows:
        rows.extractall(out, filter='data')
    verdict, report = study.pipeline(study.load_positions(), {'reference': MISSING, 'candidate': MISSING}, MISSING,
                                     MISSING, study.JUDGE_NODES, out, 1, log=lambda *args: None)
with open(os.path.join(HERE, 'result.txt'), 'rb') as handle:
    same = handle.read() == report.encode('utf-8')
print(report.split('\n', 1)[0])
print('result.txt is what the rows give' if same else 'DIFFERENT from result.txt')
sys.exit(0 if same and verdict == 'PASS' else 1)
