"""Round 3: one short row per run. python3 compact.py OUT.jsonl RUN.jsonl...
The file name gives the set (test, price or screen) and the evaluator: <set>-<eval>-<i>.jsonl."""
import json
import os
import sys

from screen import found

with open(sys.argv[1], "w", encoding="utf-8") as out:
    for path in sys.argv[2:]:
        group, ev, _ = os.path.basename(path).split("-", 2)
        for text in open(path, encoding="utf-8"):
            r = json.loads(text)
            hit = None if r["kind"] == "price" else found(r, r["bm"].split())
            out.write(json.dumps([group, ev, r["id"], r["variant"], hit and hit[0], r["entries"], r["best"]],
                                 separators=(",", ":")) + "\n")
