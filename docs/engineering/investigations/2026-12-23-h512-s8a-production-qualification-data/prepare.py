"""Inputs of stage 1, rebuilt from committed records. Writes mates.tsv and threads.fens into OUT_DIR and checks them.

    python -I prepare.py OUT_DIR

The original mates.tsv (SHA-256 4074329b...) and the file it was cut from are no longer on disk. The registered harness reads only the
position, the mate length and the row number of its first 1,000 lines, and all three are in the committed records of 2026-12-18. The check
runs the harness's own reader over the rebuilt file and compares all 1,070 positions, their order and their goals with those records.
"""
import importlib.util
import json
import re
import sys
import zipfile
from pathlib import Path

QUAL = Path(__file__).resolve().parent.parent / "2026-12-18-empyrean-1-qualification-data"


def harness():
    spec = importlib.util.spec_from_file_location("step1", QUAL / "step1.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def records(name, archive=QUAL / "step1-results.zip"):
    with zipfile.ZipFile(archive) as z:
        return [json.loads(line) for line in z.read(name).decode().splitlines() if line.strip()]


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    recorded = [r for r in records("tactics-develop.jsonl") if r["eval"] == "classical"]
    lichess = [r for r in recorded if r["id"].startswith("mates-")]
    for k, r in enumerate(lichess):
        assert re.match(rf"mates-{k}-row\d+$", r["id"]), r["id"]
    (out / "mates.tsv").write_text("".join(f"{r['fen']}\t{r['mate']}\t{r['id'].split('-row')[1]}\n" for r in lichess), encoding="utf-8")
    want = [(r["id"], r["fen"], r["mate"], r["bm"]) for r in recorded]
    got = [(r["id"], r["fen"], r["mate"], r["bm"]) for r in harness().tactical_positions(out / "mates.tsv")]
    assert got == want and len(want) == 1070, "the rebuilt suite is not the registered one"
    fens = [r["fen"] for r in records("threads-develop.jsonl")]
    assert len(fens) == 50
    (out / "threads.fens").write_text("\n".join(fens) + "\n", encoding="utf-8")
    print(f"registered suite rebuilt: {len(got)} positions equal in id, position, goal and order; {len(fens)} positions for four threads")


if __name__ == "__main__":
    main()
