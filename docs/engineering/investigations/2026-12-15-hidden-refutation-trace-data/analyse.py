import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
ok = [r for r in rows if "m" in r]
print("positions", len(rows), "complete", len(ok))
ev = [r for r in ok if r["s"] - r["s_res"] >= 100]
print("events (full - restricted >= 100 cp):", len(ev))
for r in ok:
    d = r["s"] - r["s_res"]
    flag = "EVENT" if d >= 100 else ("small" if d >= 50 else "")
    changed = "m_changed" if r["m_c"] != r["m"] else ""
    print(f'{r["pos"]:6} m={r["m"]} full={r["s"]:6} res={r["s_res"]:6} diff={d:5} {flag:5} | cf: best={r["m_c"]} s={r["s_c"]:6} {changed:9} cands={r["cf_cands"]:3} flips={r["cf_flips"]:2} | shadow final fl={r["sh_fl_final"]:3} hid={r["sh_hidden_final"]:2} all fl={r["sh_fl_all"]:4} hid={r["sh_hidden_all"]:3}')
print()
for thr in (50, 100):
    ev2 = [r for r in ok if r["s"] - r["s_res"] >= thr]
    exposed = [r for r in ev2 if r.get("cf_m_root") is not None and r["cf_m_root"] <= r["s_res"] + 50]
    print(f"threshold {thr}: events {len(ev2)}, ply-1 LMR exemption exposes it (root result of m <= restricted+50): {len(exposed)}",
          [r["pos"] for r in ev2], "exposed:", [r["pos"] for r in exposed])
print("non-events: cf changed best move:", sum(1 for r in ok if r["s"] - r["s_res"] < 100 and r["m_c"] != r["m"]), "of", sum(1 for r in ok if r["s"] - r["s_res"] < 100))
print("events: cf changed best move:", sum(1 for r in ev if r["m_c"] != r["m"]), "of", len(ev))
print("shadow totals (ply1 under best root move, all iterations): fail-lows", sum(r["sh_fl_all"] for r in ok), "hidden", sum(r["sh_hidden_all"] for r in ok))
print("shadow totals (final iteration): fail-lows", sum(r["sh_fl_final"] for r in ok), "hidden", sum(r["sh_hidden_final"] for r in ok))
print("cf totals final iter: candidates", sum(r["cf_cands"] for r in ok), "unreduced beats alpha", sum(r["cf_flips"] for r in ok))
