#!/usr/bin/env python3
"""Sensitivity lines under the definitions of the study of 2026-12-28: a move counts when it is proved to force mate
within the file's label plus t moves. The tool itself does not use the label. Also prints how much longer than the
shortest the proved longer mates are.

    python label_bounds.py REFERENCE.jsonl CANDIDATE.jsonl REFERENCE.jar [VERDICTS.jsonl]

With the verdict cache of the same prover and jar nothing is proved again."""

import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import mate_moves as mm  # noqa: E402


def main(reference, candidate, jar, cache=None):
    sides = {"reference": mm.load_rows(reference), "candidate": mm.load_rows(candidate)}
    result = mm.compare(sides, mm.Prover(Path(jar), cache=cache).ask)
    for ev, e in result["evaluators"].items():
        print(f"== {ev}: {e['positions']} positions with a known mate")
        for t in range(mm.EXPLORATION + 1):
            pairs = {}
            for i, moves in e["moves"].items():
                label = result["positions"][i][2]
                a, b = (e["results"][s][i][1] for s in sides)
                pairs[i] = (a.within(label + t) if a else False, b.within(label + t) if b else False,
                            moves[0] == moves[1])
            p = mm.paired(pairs)
            print(f"  within the label + {t}: resolved {p['resolved']}: reference {p['reference']}, candidate "
                  f"{p['candidate']}, lost {len(p['lost'])}, gained {len(p['gained'])}, p={p['p']:.3g}, "
                  f"{len(p['unresolved'])} unresolved, p from {p['smallest'][0]:.3g} (lost {p['smallest'][1]}, gained "
                  f"{p['smallest'][2]}) to {p['largest'][0]:.3g} (lost {p['largest'][1]}, gained {p['largest'][2]})")
        for side in sides:
            beyond = collections.Counter()
            for i, (category, verdict, _) in e["results"][side].items():
                if category == "longer":
                    beyond[verdict.proved - result["shortest"][i][1]] += 1
            print(f"  {side}: proved longer mates by moves beyond the smallest mate proved: "
                  + ", ".join(f"+{k}: {beyond[k]}" for k in sorted(beyond)))


if __name__ == "__main__":
    main(*sys.argv[1:])
