"""Prints the short outputs of every shard."""
import pathlib
import sys

for path in sorted(pathlib.Path(sys.argv[1]).rglob("*")):
    if path.suffix in (".out", ".txt") and path.stat().st_size < 20000:
        print(f"== {path}\n{path.read_text()}")
