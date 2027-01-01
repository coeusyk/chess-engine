#!/usr/bin/env python3
"""The attacker mates of the study's V3 set at several node budgets: mate proven, and mating move played.

"Proven" is what the study counted: the last info line shows a mate score for the side to move. "Move" compares the move
returned with the first move of the puzzle's solution. The two answer different questions, and only the second one is
what a game sees.

usage: mate_budgets.py --jar JAR --set v3-mates.jsonl --out OUT.json --budgets 200000,2000000 --network NET [NET ...]
"""
import argparse
import json

from outcome_moves import Engine


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--jar", required=True)
    p.add_argument("--set", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--budgets", required=True)
    p.add_argument("--network", nargs="+", required=True)
    a = p.parse_args()
    rows = [r for r in map(json.loads, open(a.set, encoding="utf-8")) if r["role"] == "attacker"]
    out = []
    for network in a.network:
        engine = Engine(a.jar, network, raw=False, hash_mb=64)
        for budget in map(int, a.budgets.split(",")):
            res = []
            for r in rows:
                move, score, depth = engine.go(r["fen"], f"nodes {budget}")
                res.append({"id": r["id"], "m": r["exact_mate_in"], "move": move, "score": score, "depth": depth,
                            "solution": move == r["solution_uci"][0]})
            out.append({"network": network.rsplit("/", 1)[-1], "budget": budget, "rows": res})
            proven = [x for x in res if x["score"] and x["score"][0] == "mate" and x["score"][1] > 0]
            print(f"{out[-1]['network']:18s} {budget:>9d} proven {len(proven)}  proven at the exact length "
                  f"{sum(x['score'][1] == x['m'] for x in proven)}  solution move {sum(x['solution'] for x in res)}  "
                  f"neither {sum(not x['solution'] and x not in proven for x in res)}", flush=True)
        engine.quit()
    json.dump(out, open(a.out, "w"))


if __name__ == "__main__":
    main()
