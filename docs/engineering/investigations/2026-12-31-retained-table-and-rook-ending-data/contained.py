"""contained.py A B : 100 bare-king and 100 ordinary positions from an empty table: move, score, depth and node count of two builds."""
import json
import sys

import equal
import lab

a, b = sys.argv[1:3]
bare = sum((lab.positions(k, 25, 179, m) for k, m in (("kbbk", 10), ("kbnk", 20), ("kqk", 6), ("krk", 10))), [])
ordinary = equal.positions()[0][:100]
for name, fens, nets in (("bare king", bare, (False,)), ("ordinary", ordinary, (False, True))):
    for net in nets:
        x, y = (equal.searches(s, net, fens, []) for s in (a, b))
        print(json.dumps({"a": a, "b": b, "set": name, "net": net, "searches": len(x), "different": sum(p != q for p, q in zip(x, y))}), flush=True)
# With the table kept, outside the class: sequences of 20 moves
seq = equal.positions()[1][:5]
for net in (False, True):
    x, y = (equal.searches(s, net, [], seq) for s in (a, b))
    print(json.dumps({"a": a, "b": b, "set": "ordinary, table kept", "net": net, "searches": len(x), "different": sum(p != q for p, q in zip(x, y)) + abs(len(x) - len(y))}), flush=True)
