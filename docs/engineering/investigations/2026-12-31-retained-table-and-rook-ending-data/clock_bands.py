"""clock_bands.py DIR LABEL ... : distance to mate lost for each move of the attacker, by the halfmove clock before the move, distance above 12 only."""
import json
import sys

for label in sys.argv[2:]:
    rows = [json.loads(l) for l in open(f"{sys.argv[1]}/{label}.jsonl")]
    band = {"0-30": [], "31-60": [], "61+": []}
    for r in rows:
        d = [abs(x) for x in r["dtz"]]
        for i in range(len(d) - 1):  # one entry for each position with the attacker to move, two plies apart
            if d[i] > 12:
                band["0-30" if 2 * i <= 30 else "31-60" if 2 * i <= 60 else "61+"].append(d[i + 1] - (d[i] - 2))
    print(f"{label:10s}", {k: (len(v), round(sum(v) / len(v), 2)) if v else None for k, v in band.items()})
