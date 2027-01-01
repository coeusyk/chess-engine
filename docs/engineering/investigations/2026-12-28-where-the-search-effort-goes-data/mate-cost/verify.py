"""Recompute of the screen from the raw rows: reported mates against moves actually played. Stdlib only, about a second.
"Plays the mate" = bestmove is the first move of a mate that some arm reported for that position at 1,000,000 calls."""
import collections
import json
import pathlib

root = pathlib.Path(__file__).parent
S = collections.defaultdict(dict)
for run in ("run-52161299244", "run-52162696092", "run-52162839084"):
    for f in sorted((root / run).rglob("screen-*.jsonl")):
        _, arm, ev, _ = f.stem.split("-")
        for line in f.read_text().split("\n"):
            if line:
                r = json.loads(line)
                S[arm, ev][r["id"]] = r


def found(r):
    return r.get("kind") == "mate" and r["value"] > 0


for ev in ("classical", "nnue"):
    off = S["off", ev]
    known = [i for i, r in off.items() if r["mate"]]
    for verified_only in (False, True):
        win = collections.defaultdict(set)
        for d in S.values():
            for i, r in d.items():
                if found(r) and (not verified_only or r.get("check") == "verified"):
                    win[i].add(r["pv"][0])

        def plays(d, i):
            return d[i]["best"] in win[i]

        print(ev, "verified lines only" if verified_only else "any reported mate line")
        for arm in ("off", "mdp", "noq", "checks", "stop", "prune"):
            d = S[arm, ev]
            new = [i for i in known if found(d[i]) and not found(off[i])]
            print("  %-6s reported %d | plays %d, gained %d, lost %d | reported gains %d, develop already plays %d" % (
                arm, sum(found(d[i]) for i in known), sum(plays(d, i) for i in known),
                sum(plays(d, i) and not plays(off, i) for i in known),
                sum(plays(off, i) and not plays(d, i) for i in known), len(new), sum(plays(off, i) for i in new)))
