"""Summary of the replays: moves that lose the outcome. Run inside this folder."""
import collections, json


def rows(name):
    return [json.loads(line) for line in open(name)]


def single(name):
    n, bad, scores = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    for r in rows(name):
        kind = r["kind"].split("|")[0]
        n[kind] += 1
        bad[kind] += r["move"] not in r["want"].split()
        scores[kind].append(r["score"])
    print(name)
    for kind, count in n.items():
        s = sorted(scores[kind])
        print(f"  {kind:14} {bad[kind]:3} of {count} wrong, score {s[0]} to {s[-1]}")


for name in ("fresh-base.jsonl", "fresh-new.jsonl", "three-new.jsonl"):
    single(name)
last = [r for r in rows("lines-new.jsonl") if r["ply"] == 6]
print("lines-new.jsonl", dict(collections.Counter((r["state"], r["move"] == r["played"]) for r in last)))
KEEP = {("pawn-opposition", 2): "d5c5", ("rook-philidor", 10): "c7d8", ("rook-side-defence", 20): "e4e5", ("mate-knbk", 56): "d7c6"}
for r in rows("fail-new.jsonl"):
    want = KEEP.get((r["id"], r["ply"]))
    if want:
        print(f"  {r['id']:18} {r['state']:17} {r['move']} {'right' if r['move'] == want else 'wrong'} {r['score']}")
