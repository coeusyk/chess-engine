"""Static loss of the changed moves (description only): child positions searched by Vex with a longer budget.

Usage: python3 loss.py <data dir>   reads child.map.tsv and child.<evaluator>.out
"""
import sys


def main(data):
    value = {}  # (evaluator, position, move) -> value for the side that played the move, clipped
    for ev in ("classical", "nnue"):
        for line in open(f"{data}/child.{ev}.out"):
            key, _, score = line.split("\t")[:3]
            pid, move = key.split(":")
            value[ev, pid, move] = max(-1000, min(1000, -int(score)))
    rows = {}
    for line in open(f"{data}/child.map.tsv"):
        ev, pid, _, ref, e, u, s = line.rstrip("\n").split("\t")
        rows[ev, pid] = (ref, {"E": e, "U": u, "S": s})
    for ev in ("classical", "nnue"):
        for arm in ("E", "U", "S"):
            losses = [value[ev, pid, ref] - value[ev, pid, arms[arm]]
                      for (e_, pid), (ref, arms) in rows.items() if e_ == ev and arms[arm] != ref]
            n = len(losses)
            print(f"{ev} {arm}: {n} changed moves, mean loss against the full budget move "
                  f"{sum(losses) / max(1, n):+.1f} cp, total {sum(losses):+d} cp")


if __name__ == "__main__":
    main(sys.argv[1])
