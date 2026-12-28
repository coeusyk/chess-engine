"""Round 3 tables. python3 aggregate3.py lab/late.tsv tactics.tsv COMPACT.jsonl..."""
import hashlib
import json
import math
import random
import sys

CAP = 20_000_000
random.seed(1)
late = [line.rstrip("\n").split("\t") for line in open(sys.argv[1], encoding="utf-8")]
mates = {f[0]: (f[1], int(f[5])) for f in (line.rstrip("\n").split("\t") for line in open(sys.argv[2], encoding="utf-8"))}
runs = {}
for path in sys.argv[3:]:
    for text in open(path, encoding="utf-8"):
        group, ev, ident, variant, found, entries, best = json.loads(text)
        runs.setdefault((group, ev), {}).setdefault(ident, {})[variant] = (found, entries, best)


def ratio(values):
    logs = [math.log(v) for v in values]
    means = sorted(sum(random.choices(logs, k=len(logs))) / len(logs) for _ in range(2000))
    return "%.3f [%.3f, %.3f]" % (math.exp(sum(logs) / len(logs)), math.exp(means[49]), math.exp(means[1949]))


def sign_p(a, b):
    n = a + b
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n) if n else 1.0


for ev in ("classical", "nnue"):
    kind = {f[0]: ("quiet" if f[6] == "quiet" else "mates " + f[6]) for f in late if f[5] == ev and f[8] == "1"}
    test = runs[("test", ev)]
    for group in ("mates A", "mates B", "quiet"):
        ids = [i for i in test if kind[i] == group and test[i]["base"][0]]
        if not ids:
            continue
        for v in ("rfpoff", "orfp", "krfp"):
            pairs = [(test[i]["base"][0], test[i][v][0] or CAP) for i in ids]
            print(f"test {ev} {group} n {len(ids)} {v}: {ratio([y / x for x, y in pairs])} better "
                  f"{sum(y < x / 1.25 for x, y in pairs)} worse {sum(y > x * 1.25 for x, y in pairs)} lost "
                  f"{sum(not test[i][v][0] for i in ids)} newly<=1M {sum(x > 1e6 >= y for x, y in pairs)}")
    price = runs[("price", ev)]
    for name, keep in (("bench31", lambda n: n <= 31), ("middle40", lambda n: n > 31)):
        ids = [i for i in price if keep(int(i[1:]))]
        for v in ("rfpoff", "orfp", "krfp"):
            print(f"price {ev} {name} {v}: entries per position {ratio([price[i][v][1] / price[i]['base'][1] for i in ids])}"
                  f" total {sum(price[i][v][1] for i in ids) / sum(price[i]['base'][1] for i in ids):.3f}"
                  f" moves changed {sum(price[i][v][2] != price[i]['base'][2] for i in ids)} of {len(ids)}")
    screen = runs[("screen", ev)]
    # The halves come from the position alone, never from an outcome: excluding the selected late positions instead
    # would remove exactly the places where develop fails.
    half = {i: int(hashlib.sha256(mates[i][0].encode()).hexdigest()[-1], 16) % 2 for i in screen}
    for label, keep in (("all", (0, 1)), ("discovery half", (0,)), ("test half", (1,))):
        ids = [i for i in screen if half[i] in keep]
        for v in ("rfpoff", "orfp", "krfp"):
            won = [i for i in ids if screen[i][v][0] and not screen[i]["base"][0]]
            lost = [i for i in ids if screen[i]["base"][0] and not screen[i][v][0]]
            print(f"screen {ev} {label} n {len(ids)} base found {sum(bool(screen[i]['base'][0]) for i in ids)} {v} found "
                  f"{sum(bool(screen[i][v][0]) for i in ids)} (+{len(won)} -{len(lost)}, sign test p "
                  f"{sign_p(len(won), len(lost)):.3g}, mates in 3 or less lost {sum(0 < mates[i][1] <= 3 for i in lost)})")
