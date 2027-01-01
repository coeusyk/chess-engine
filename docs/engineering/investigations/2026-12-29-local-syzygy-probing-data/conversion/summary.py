import json
import sys
from collections import Counter

for path in sys.argv[1:]:
    rows = [json.loads(l) for l in open(path)]
    won = [r for r in rows if r["goal"] == "win"]
    drawn = [r for r in rows if r["goal"] == "draw"]
    print(f"{path.rsplit('/', 1)[-1]}: won {sum(r['success'] for r in won)} of {len(won)}, "
          f"held {sum(r['success'] for r in drawn)} of {len(drawn)}, games with a slip "
          f"{sum(r['first_slip'] is not None for r in rows)}")
    print("   endings", dict(Counter((r["goal"], r["ending"]) for r in rows)))
    print("   longest game", max(r["plies"] for r in rows), "plies, longest won",
          max((r["plies"] for r in won if r["success"]), default=0))
    for r in rows:
        if not r["success"] or r["first_slip"]:
            print("   MISS", r["id"], r["success"], r["ending"], r["plies"], r["first_slip"])
