"""Splits the time of late moves (hard limit 5 ms) by the stamps of late_diag.py. Usage: split.py FILE...
Under load a stamp line can come later than the 50 ms late_diag.py waits for it. It is then taken for the next move of that engine. Such rows are
left out: the engine's stamps must lie between the driver's first and last stamp of the move (0.05 ms of tolerance)."""
import gzip, json, sys, statistics as st
SEG = [("pipe, position to engine and replay of the moves", lambda d, e: e[1] - d[1]), ("wait for go line", lambda d, e: e[2] - e[1]), ("go: parse, board copy, legal moves, limits", lambda d, e: e[3] - e[2]),
       ("start of the search thread", lambda d, e: e[4] - e[3]), ("network and table bookkeeping", lambda d, e: e[5] - e[4]), ("new Searcher and evaluator", lambda d, e: e[6] - e[5]),
       ("search", lambda d, e: e[7] - e[6]), ("bestmove written", lambda d, e: e[8] - e[7]), ("pipe back to the driver", lambda d, e: d[3] - e[8])]
for f in sys.argv[1:]:
    G = [json.loads(l) for l in (gzip.open(f, 'rt') if f.endswith('.gz') else open(f))]; late, forced, ends, out = [], [], [], 0
    for g in G:
        ends.append((g["end"], len(g["moves"]) // 2))
        for r in g["rows"]:
            if len(r) > 8 and (r[8] < r[4] - 50000 or r[16] > r[7] + 50000): out += 1
            elif len(r) > 8 and r[20] <= 5: late.append(r)
            elif len(r) == 8 and r[3] < 300: forced.append((r[7] - r[5]) / 1e6)
    if not late:
        print(f"\n{f.rsplit('/', 1)[-1]}: no late moves")
        continue
    q = lambda v, p: sorted(v)[min(len(v) - 1, int(p * len(v)))]
    tot = [(r[7] - r[5]) / 1e6 for r in late]
    print(f"\n{f.rsplit('/', 1)[-1]}: {len(late)} late moves with a search, total mean {st.mean(tot):.2f} median {q(tot, .5):.2f} p90 {q(tot, .9):.2f} p99 {q(tot, .99):.2f} max {max(tot):.1f} ms; {len(forced)} without a stamp, {out} rows left out, mean {st.mean(forced or [0]):.2f}")
    s = 0
    for n, fn in SEG:
        v = [fn(r[4:8], r[8:17]) / 1e6 for r in late]; s += st.mean(v)
        print(f"  {st.mean(v):6.2f} mean {q(v, .5):6.2f} median {q(v, .9):6.2f} p90 {max(v):7.1f} max  {n}")
    print(f"  {s:6.2f} sum | depth median {q([r[17] for r in late], .5)} share depth 0 {sum(r[17] < 1 for r in late) / len(late):.2f}, nodes median {q([r[18] for r in late], .5)}, soft {sorted({r[19] for r in late})[:4]} hard {sorted({r[20] for r in late})}; ends {[e for e in ends if e[0] != 'over']}")
