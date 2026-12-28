"""Counts from the parity mode of lab/measure.py (branch lab/mate-distance-a417664c), arms base (develop a417664c),
off and on (merged code 3d0eee60, key off and on) and base-i, both-i (the same with the counts of instrument.py).
   python3 parity_report.py   (reads out/parity.ARM.EVAL.0.jsonl)"""
import json
import math

for ev in ("classical", "nnue"):
    a = {arm: {r["id"]: r for r in map(json.loads, open(f"out/parity.{arm}.{ev}.0.jsonl"))} for arm in ("base", "off", "on", "base-i", "both-i")}
    ids = list(a["base"])
    b31 = [i for i in ids if i.startswith("bench31")]
    same = lambda x, y, sel: sum(a[x][i]["h"] == a[y][i]["h"] for i in sel)
    quiet = [i for i in ids if a["base-i"][i]["mw"] == 0]
    other = [i for i in ids if i not in quiet]
    print(f"{ev}: bench31 {len(b31)}: key off = develop {same('off', 'base', b31)}; all {len(ids)}: key off = develop {same('off','base',ids)}")
    print(f"  counts jar = plain: develop {same('base-i','base',ids)}, both {same('both-i','on',ids)}")
    print(f"  no mate window in develop tree: {len(quiet)}, identical with key on {same('on','base',quiet)}; with a mate window {len(other)}, identical {same('on','base',other)}")
    print(f"  all identical with key on {same('on','base',ids)}; of bench31 {same('on','base',b31)}; differing with a mate score printed: {[i for i in ids if a['on'][i]['h']!=a['base'][i]['h'] and (a['on'][i]['mate_in_lines'] or a['base'][i]['mate_in_lines'])]}")
    for x in ("base-i", "both-i"):
        print(f"  {x}: entries {sum(a[x][i]['entries'] for i in ids)}, cw {sum(a[x][i]['cw'] for i in ids)}, mate writes {sum(a[x][i]['mc'] for i in ids)}")
    r = [math.log(a["both-i"][i]["entries"]/a["base-i"][i]["entries"]) for i in ids]
    print(f"  calls both/develop geomean {math.exp(sum(r)/len(r)):.3f}, ratio of sums {sum(a['both-i'][i]['entries'] for i in ids)/sum(a['base-i'][i]['entries'] for i in ids):.3f}")
