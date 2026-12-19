"""For information only, outside part 2's rules: the mirror of 2c. For each short mate only the network finds after
both re-searches, Classical's chosen move at 10,000,000 nodes is checked by Stockfish 19 at 10,000,000 nodes, with
policy_effect.stockfish_after unchanged.

    python -I mirror_severity.py STOCKFISH OUT.json
"""
import importlib.util
import json
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("policy_effect", Path(__file__).with_name("policy_effect.py"))
assert spec is not None and spec.loader is not None
pe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pe)

CASES = {
    "registered": ("effect-registered.json", "reg-Classical-research.jsonl", "registered-classical.jsonl"),
    "new": ("effect-new.json", "new-Classical-research.jsonl", "new-Classical.jsonl"),
}

out = {}
for name, (effect, research, first) in CASES.items():
    only = json.load(open(effect))["2b"]["candidate_only"]
    res, base = pe.records(research), pe.records(first)
    for i in only:
        rec = res.get(i) or base[i]
        sf = pe.stockfish_after(sys.argv[1], base[i]["fen"], rec["bestmove"])
        score = sf.get("score")
        keeps = sf.get("result") == "checkmate on the board" or (score is not None and score[0] == "mate" and score[1] < 0)
        sf.update(classical_move=rec["bestmove"], classical_score=[rec.get("kind"), rec.get("value")],
                  mate=base[i]["mate"], searched_at=rec.get("nodes_limit"), attacker_keeps_forced_mate=keeps)
        out[f"{name}:{i}"] = sf
        print(name, i, json.dumps(sf), flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1)
