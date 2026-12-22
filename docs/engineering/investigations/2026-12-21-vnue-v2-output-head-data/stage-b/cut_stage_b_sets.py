#!/usr/bin/env python3
"""Cut the stage B gate sets with the generator of #562: puzzle buckets 14 to 17, endgame seed 2026122105.

Same classes, counts and labels as `cut_qual_sets.py`, which is imported and not copied. Different: the seed, the puzzle
buckets, and the exclusions, which also hold the sets of stage A and of #562. Position ids start with `bm-` and `beg-`, so
that a result can never be matched with a position of #562 that has the same number.

Run with: uv run --offline --with chess --with numpy --with pyarrow python cut_stage_b_sets.py
"""
import hashlib
import json
import pathlib
import sys

import chess

HERE = pathlib.Path(__file__).resolve().parent
INVESTIGATIONS = HERE.parents[1]
QUAL = INVESTIGATIONS / "2026-12-21-empyrean-candidate-qualification-data"
sys.path.insert(0, str(QUAL))
import cut_qual_sets as q  # noqa: E402

EXTRA_SETS = [
    QUAL / "sets" / "qual-mates.jsonl",
    QUAL / "sets" / "qual-endgame.jsonl",
    HERE.parent / "sets" / "vnue-v2-general.jsonl",
    HERE.parent / "sets" / "vnue-v2-endgame.jsonl",
]
RENAME = {"qual-mates.jsonl": ("stage-b-mates.jsonl", "qm-", "bm-"),
          "qual-endgame.jsonl": ("stage-b-endgame.jsonl", "qeg-", "beg-")}

load_v3 = q.load_v3_canon_keys


def load_direct_keys(v3_dir):
    keys = load_v3(v3_dir)
    for path in EXTRA_SETS:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        keys.update(q.canon_key(chess.Board(r["fen"])) for r in rows)
        print(f"  also excluded: {path.name} ({len(rows)} rows)", flush=True)
    return keys


def main():
    q.SEED, q.BUCKETS, q.OUT_DIR, q.load_v3_canon_keys = 2026122105, {14, 15, 16, 17}, HERE / "sets", load_direct_keys
    q.main()

    out, sums, seen = HERE / "sets", [], set()
    excluded = load_direct_keys(q.V3_DIR)
    for old, (new, old_id, new_id) in RENAME.items():
        rows = [json.loads(line) for line in (out / old).read_text(encoding="utf-8").splitlines()]
        for r in rows:
            assert r["id"].startswith(old_id)
            r["id"] = new_id + r["id"][len(old_id):]
            key = q.canon_key(chess.Board(r["fen"]))
            assert key not in excluded and key not in seen, r["id"]
            seen.add(key)
        text = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
        (out / new).write_text(text, encoding="utf-8")
        (out / old).unlink()
        sums.append(f"{hashlib.sha256(text.encode()).hexdigest()}  {new}")

    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["stage_b_mates"], manifest["stage_b_endgame"] = manifest.pop("qual_mates"), manifest.pop("qual_endgame")
    manifest["direct_canon_keys"] = manifest.pop("v3_direct_canon_keys")
    manifest["direct_canon_sets"] = ["the four V3 sets of the direction study"] + [p.name for p in EXTRA_SETS]
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print("\n".join(sums))


if __name__ == "__main__":
    main()
