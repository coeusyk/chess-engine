"""Razoring ablation of the Empyrean I qualification (slice T of the reliability plan, revision 2).

The searches reuse step1.py of the qualification unchanged: its Engine, its tactics() loop (one arm, one shard of
positions) and its re-search settings. Only the position list, the arm and the JVM options are set here.

    python -I ablation.py rows-registered MATES_TSV OUT.jsonl
    python -I ablation.py rows-disjoint MATES_TSV START COUNT OUT.jsonl
    python -I ablation.py run ARM JAR NETWORK ROWS.jsonl OUT.jsonl SHARDS
    python -I ablation.py research ARM JAR NETWORK CLASSICAL.jsonl NETWORK.jsonl OUT.jsonl SHARDS
    python -I ablation.py stats CLASSICAL.jsonl NETWORK.jsonl RESEARCH.jsonl
    python -I ablation.py compare BEFORE.jsonl AFTER.jsonl

ARM is classical, nnue, or nnue-norazor (the network with -Dvex.off=razoring, passed through JDK_JAVA_OPTIONS so the
harness's java command stays as registered).
"""
import importlib.util
import json
import math
import multiprocessing
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "step1", HERE.parent / "2026-12-18-empyrean-1-qualification-data" / "step1.py")
step1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step1)

ARMS = {"classical": ("classical", None), "nnue": ("nnue", None), "nnue-norazor": ("nnue", "-Dvex.off=razoring")}


def write_rows(rows, out):
    with open(out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)


def disjoint_rows(mates_tsv, start, count):
    """The same row format as step1.tactical_positions, for rows start .. start + count - 1 of mates.tsv."""
    lines = Path(mates_tsv).read_text(encoding="utf-8").splitlines()
    rows = []
    for k in range(start, start + count):
        fen, white_mate, row = lines[k].split("\t")
        rows.append({"id": f"mates-{k}-row{row}", "fen": fen, "mate": abs(int(white_mate)), "bm": None})
    return rows


def _env(arm, out):
    """Sets the JVM options of the arm, and logs each engine's echo of them to OUT.echo when it closes."""
    if ARMS[arm][1]:
        os.environ["JDK_JAVA_OPTIONS"] = ARMS[arm][1]
    else:
        os.environ.pop("JDK_JAVA_OPTIONS", None)
    base = step1.Engine

    class Logged(base):
        def close(self):
            echo = [l for l in self.all if "search switches" in l or "Picked up JDK_JAVA_OPTIONS" in l]
            with open(out + ".echo", "a", encoding="utf-8") as f:
                f.write(json.dumps({"arm": arm, "echo": echo}) + "\n")
            super().close()

    step1.Engine = Logged


def _shard(arm, jar, network, rows, out):
    _env(arm, out)
    ev = ARMS[arm][0]
    step1.EVALS = (ev,)
    step1.tactical_positions = lambda _: rows
    step1.tactics(jar, network if ev == "nnue" else None, None, out)


def _research_shard(arm, jar, network, rows, out, nodes=10_000_000):
    """step1.research for the network side only, with its settings: ucinewgame, go nodes N movetime 120000."""
    _env(arm, out)
    engine = step1.Engine(jar, network)
    with open(out, "a", encoding="utf-8") as f:
        try:
            for row in rows:
                engine.send("ucinewgame")
                rec = {k: row[k] for k in ("id", "fen", "mate")}
                rec.update(eval=arm, nodes_limit=nodes)
                rec.update(engine.search(row["fen"], None, f"go nodes {nodes} movetime 120000", 180))
                rec["pv_check"] = step1.check_pv(row["fen"], rec)
                f.write(json.dumps(rec) + "\n")
                f.flush()
        finally:
            engine.close()


def _parallel(target, arm, jar, network, rows, out, shards):
    parts = [rows[i::shards] for i in range(shards)]
    procs = [multiprocessing.Process(target=target, args=(arm, jar, network, part, f"{out}.shard{i}"))
             for i, part in enumerate(parts) if part]
    for p in procs:
        p.start()
    for p in procs:
        p.join()
    order = {r["id"]: n for n, r in enumerate(rows)}
    merged = []
    for i in range(shards):
        path = Path(f"{out}.shard{i}")
        if path.exists():
            merged += [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    merged.sort(key=lambda r: order.get(r.get("id"), len(order)))
    write_rows(merged, out)


def found(r):
    return step1.found(r)


def stats(classical, network, research):
    c = {r["id"]: r for r in map(json.loads, open(classical)) if r.get("mate")}
    n = {r["id"]: r for r in map(json.loads, open(network)) if r.get("mate")}
    ids = sorted(set(c) & set(n))
    both = sum(found(c[i]) and found(n[i]) for i in ids)
    c_only = [i for i in ids if found(c[i]) and not found(n[i])]
    n_only = [i for i in ids if found(n[i]) and not found(c[i])]
    total = len(ids)
    a, b = len(c_only), len(n_only)
    p = sum(math.comb(a + b, k) for k in range(a, a + b + 1)) / 2 ** (a + b) if a + b else 1.0
    res = {r["id"]: r for r in map(json.loads, open(research))} if research and Path(research).exists() else {}
    still = [i for i in c_only if i in res and not found(res[i])]
    short = [i for i in still if c[i]["mate"] <= 3]
    guard = [r["id"] for r in list(c.values()) + list(n.values()) if (r.get("seconds") or 0) >= 19.5]
    wrong = [r["id"] for r in list(c.values()) + list(n.values()) if r.get("pv_check") == "wrong"]
    errors = [r["id"] for r in list(c.values()) + list(n.values()) if "error" in r]
    out = {"known_mates": total, "classical_found": both + a, "network_found": both + b, "both": both,
           "classical_only": a, "network_only": b, "net_gap": a - b,
           "net_gap_percent": round(100 * (a - b) / total, 2) if total else None, "sign_test_p": round(p, 4),
           "researched": sum(i in res for i in c_only), "still_missed": len(still), "still_missed_mate_le3": short,
           "guard_hits": guard, "pv_wrong": wrong, "errors": errors}
    print(json.dumps(out, indent=1))
    return out


def compare(before, after):
    """Mates found by BEFORE and not by AFTER (lost), and the reverse (gained), on the known mates of both files."""
    b = {r["id"]: r for r in map(json.loads, open(before)) if r.get("mate")}
    a = {r["id"]: r for r in map(json.loads, open(after)) if r.get("mate")}
    ids = sorted(set(a) & set(b))
    lost = [i for i in ids if found(b[i]) and not found(a[i])]
    gained = [i for i in ids if found(a[i]) and not found(b[i])]
    nodes = lambda d: sum(d[i]["nodes"] or 0 for i in ids)
    out = {"positions": len(ids), "lost": len(lost), "gained": len(gained), "lost_ids": lost,
           "gained_ids": gained, "net_lost": len(lost) - len(gained),
           "median_seconds": [sorted(d[i].get("seconds") or 0 for i in ids)[len(ids) // 2] for d in (b, a)],
           "reported_nodes_sum": [nodes(b), nodes(a)]}
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "rows-registered":
        write_rows(step1.tactical_positions(args[0]), args[1])
    elif cmd == "rows-disjoint":
        write_rows(disjoint_rows(args[0], int(args[1]), int(args[2])), args[3])
    elif cmd == "run":
        arm, jar, network, rows, out, shards = args
        _parallel(_shard, arm, jar, network, [json.loads(l) for l in open(rows)], out, int(shards))
    elif cmd == "research":
        arm, jar, network, classical, net, out, shards = args
        c = {r["id"]: r for r in map(json.loads, open(classical)) if r.get("mate")}
        n = {r["id"]: r for r in map(json.loads, open(net)) if r.get("mate")}
        todo = [n[i] for i in sorted(set(c) & set(n)) if found(c[i]) and not found(n[i])]
        _parallel(_research_shard, arm, jar, network, todo, out, int(shards))
    elif cmd == "stats":
        stats(*args)
    elif cmd == "compare":
        compare(*args)
    elif cmd == "summary":
        # Every number of the report, from the records in the current folder, written to summary.json.
        registered_research = args[0]  # step1 research-develop.jsonl of the qualification (its network rows)
        summary = {
            "registered": {
                "network": stats("registered-classical.jsonl", "registered-nnue.jsonl", registered_research),
                "network_without_razoring": stats("registered-classical.jsonl", "reg-norazor.jsonl",
                                                  "reg-norazor-research.jsonl"),
                "network_to_without_razoring": compare("registered-nnue.jsonl", "reg-norazor.jsonl")},
            "disjoint": {
                "network": stats("dis-classical.jsonl", "dis-nnue.jsonl", "dis-nnue-research.jsonl"),
                "network_without_razoring": stats("dis-classical.jsonl", "dis-norazor.jsonl",
                                                  "dis-norazor-research.jsonl"),
                "network_to_without_razoring": compare("dis-nnue.jsonl", "dis-norazor.jsonl")}}
        Path("summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="ascii")
