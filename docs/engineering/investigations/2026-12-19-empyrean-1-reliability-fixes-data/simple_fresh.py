"""The registered simple-mates harness (step1.py simple) with a fresh seed, for a disjoint set of positions.

Usage: python simple_fresh.py STEP1_DIR SEED JAR NETWORK OUT
"""
import sys

sys.path.insert(0, sys.argv[1])
import step1  # noqa: E402

seed = int(sys.argv[2])
original = step1.simple_positions
step1.simple_positions = lambda seed=seed, per=25: original(seed=seed, per=per)
step1.simple(sys.argv[3], sys.argv[4], sys.argv[5])
