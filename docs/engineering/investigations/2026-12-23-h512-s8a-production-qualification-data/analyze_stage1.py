"""Verdicts of stage 1 from the raw records, by the rules of the plan (docs/superpowers/plans/2026-12-23-h512-s8a-production-qualification.md).

    python -I analyze_stage1.py tactics TACTICS.jsonl RESEARCH.jsonl REACHABILITY.tsv [SEVERITY.json]
    python -I analyze_stage1.py severity TACTICS.jsonl RESEARCH.jsonl REACHABILITY.tsv STOCKFISH OUT.json
    python -I analyze_stage1.py threads THREADS.jsonl
    python -I analyze_stage1.py endgames CLASSICAL/summary.json NETWORK/summary.json
    python -I analyze_stage1.py check REACHABILITY.tsv     known answers: the published figures of 2026-12-18 and 2026-12-19

"tactics" prints the registered gate twice: as written, over every position, and with the owner's distinction of 2026-12-23, over the positions
that are not proven unreachable. The second one decides. Both are published. A mate counts as found when the engine reports a forced mate for the
side to move, of any length, as in the registered harness.
"""
import collections
import json
import math
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prepare = load("prepare", HERE / "prepare.py")
found = prepare.harness().found
MATE_RANGE = 100_000 - 128  # MATE_SCORE - MAX_PLY of the engine


def read(path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    assert not any("stop" in r for r in rows), "the 90-minute limit was reached: no verdict"
    return rows


def classes(path):
    return dict((c[0], c[2]) for c in (line.split("\t") for line in Path(path).read_text(encoding="utf-8").splitlines()[1:]))


def at_least(k, n):
    """One-sided exact sign test: the chance of k or more of n when both sides are equal."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2**n if n else 1.0


def gate(rows, research, keep):
    by = {(r["id"], r["eval"]): r for r in rows if keep(r["id"])}
    again = {r["id"]: r for r in research if r["eval"] == "nnue"}
    ids = [i for i, e in by if e == "classical"]
    assert all((i, "nnue") in by for i in ids)
    mates = [i for i in ids if by[i, "classical"]["mate"]]
    c, n = ({i for i in mates if found(by[i, e])} for e in ("classical", "nnue"))
    only_c, only_n = c - n, n - c
    assert only_c <= set(again), "a mate that only Classical finds was not searched again"
    still = sorted((i for i in only_c if not found(again[i])), key=lambda i: (by[i, "classical"]["mate"], i))
    short = [i for i in still if by[i, "classical"]["mate"] <= 3]
    gap, p = (len(only_c) - len(only_n)) / len(mates), at_least(len(only_c), len(only_c) + len(only_n))
    return {"positions": len(ids), "known_mates": len(mates), "classical_found": len(c), "network_found": len(n), "both": len(c & n),
            "only_classical": len(only_c), "only_network": len(only_n), "net_gap_percent": round(100 * gap, 2), "sign_test_p": round(p, 4),
            "aggregate_pass": not (gap > 0.02 and p < 0.05), "still_missed_at_10M": still, "short_still_missed": short,
            "short_mate_pass": not short, "pass": not short and not (gap > 0.02 and p < 0.05)}


def correctness(rows, research):
    """Failures that block at any count, on every position, reachable or not, for each side."""
    out = {}
    for e in ("classical", "nnue"):
        mine = [r for r in rows + research if r["eval"] == e]
        bad = {"error": [r["id"] for r in mine if "error" in r], "illegal_move": [r["id"] for r in mine if r.get("legal") is False],
               "false_mate": [r["id"] for r in mine if r.get("pv_check") == "wrong"], "desync": [r["id"] for r in mine if r.get("desync")],
               "static_in_mate_range": [r["id"] for r in mine if abs(r.get("static") or 0) >= MATE_RANGE]}
        out[e] = {k: v for k, v in bad.items() if v} | {"searches": len(mine), "truncated_mate_lines": sum(r.get("pv_check") == "truncated" for r in mine)}
    return out


def tactics(rows, research, table, severity=None):
    c = classes(table)
    mine = [r for r in rows if r["eval"] == "nnue"]
    assert set(c) == {r["id"] for r in mine}
    bad = correctness(rows, research)
    result = {"as_written": gate(rows, research, lambda i: True), "deciding": gate(rows, research, lambda i: c[i] == "blocking"),
              "diagnostic_only": {i: {e: found(next(r for r in rows if r["id"] == i and r["eval"] == e)) for e in ("classical", "nnue")}
                                  for i, k in c.items() if k == "diagnostic"},
              "correctness": bad, "correctness_pass": set(bad["nnue"]) == {"searches", "truncated_mate_lines"}}
    result["default_level_pass"] = result["correctness_pass"] and result["deciding"]["pass"]
    if severity is not None:
        severe = [i for i in result["deciding"]["short_still_missed"] if severity[i]["severe"]]
        result["severe"] = severe
        result["optional_level_pass"] = result["correctness_pass"] and result["deciding"]["aggregate_pass"] and not severe
    return result


def severity(tactics_file, research_file, table, stockfish, out):
    """Does the network's move at 10,000,000 nodes still win by force? Stockfish 19 at 10,000,000 nodes answers for the position after it. A position that is proven
    unreachable decides nothing and is not asked: Stockfish 19 ends itself on mates-438, which has too many pieces for White."""
    rows, research, kind = read(tactics_file), read(research_file), classes(table)
    policy = load("policy", HERE.parent / "2026-12-20-empyrean-1-adoption-policies-data" / "policy_effect.py")
    again = {r["id"]: r for r in research if r["eval"] == "nnue"}
    result = {}
    for i in gate(rows, research, lambda i: True)["short_still_missed"]:
        if kind[i] != "blocking":
            result[i] = {"move": again[i]["bestmove"], "network_score": [again[i]["kind"], again[i]["value"]], "not_asked": kind[i], "severe": None}
            continue
        after = policy.stockfish_after(stockfish, again[i]["fen"], again[i]["bestmove"])
        kept = after.get("result") == "checkmate on the board" or (after.get("score") is not None and after["score"][0] == "mate" and after["score"][1] < 0)
        result[i] = {"move": again[i]["bestmove"], "network_score": [again[i]["kind"], again[i]["value"]], "stockfish_after": after, "severe": not kept}
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return result


def endgames(classical, network):
    c, n = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (classical, network))
    kept = lambda s, goal: s[goal].get(f"completed {goal}", 0)  # noqa: E731
    lost = {g: kept(c, g) - kept(n, g) for g in ("win", "draw")}
    first = {k: n[k] for k in ("first_move", "first_move_deep")}
    clean = all(set(v) == {"correct"} for v in first.values()) and not n["without_verified_outcome"] and not c["without_verified_outcome"]
    return {"classical": {g: c[g] for g in ("win", "draw")}, "network": {g: n[g] for g in ("win", "draw")}, "network_first_move": first,
            "fewer_than_classical": lost, "larger_positions": {"classical": c["larger positions"], "network": n["larger positions"]},
            "requests": [c["tablebase"]["requests"], n["tablebase"]["requests"]], "pass": clean and lost["win"] <= 1 and lost["draw"] <= 1}


def threads(path):
    rows = read(path)
    bad = [r["id"] for r in rows if "error" in r or r.get("legal") is not True or r.get("desync")]
    return {"searches": len(rows), "failures": bad, "depths": [min(r["depth"] for r in rows if r.get("depth")), max(r["depth"] for r in rows if r.get("depth"))],
            "pass": len(rows) == 50 and not bad}


def check(table):
    """The figures published for Empyrean I on develop (2026-12-18) and for candidate C (2026-12-19), from their committed raw records."""
    names = lambda g: {"-".join(i.split("-")[:2]) for i in g["short_still_missed"]}  # noqa: E731  "mates-60-row1144629" is mates-60
    d = gate(prepare.records("tactics-develop.jsonl"), prepare.records("research-develop.jsonl"), lambda i: True)
    assert (d["positions"], d["known_mates"], d["classical_found"], d["network_found"], d["both"], d["only_classical"], d["only_network"]) == (1070, 1050, 730, 708, 662, 68, 46)
    assert (d["net_gap_percent"], d["sign_test_p"], len(d["still_missed_at_10M"]), d["pass"]) == (2.10, 0.0244, 9, False)
    assert names(d) == {"mates-438", "mates-443", "mates-60", "mates-704"}
    z = HERE.parent / "2026-12-19-empyrean-1-reliability-fixes-data" / "records.zip"
    rows = [r | {"eval": e} for e, f in (("classical", "tactics/registered-classical.jsonl"), ("nnue", "tactics/C/registered.jsonl")) for r in prepare.records(f, z)]
    research = [r | {"eval": "nnue"} for r in prepare.records("tactics/C/research.jsonl", z)]
    c = gate(rows, research, lambda i: True)
    assert (c["classical_found"], c["network_found"], c["net_gap_percent"]) == (730, 771, -3.90)
    assert names(c) == {"mates-438", "mates-60", "src-3"}
    kind = classes(table)
    c = gate(rows, research, lambda i: kind[i] == "blocking")
    assert names(c) == {"mates-60", "src-3"} and c["positions"] == 1069
    assert collections.Counter(kind.values()) == {"blocking": 1069, "diagnostic": 1}
    assert at_least(5, 5) == 1 / 32 and at_least(0, 7) == 1.0
    # Candidate C missed mates-438 too. A referee that refuses it, as Stockfish 19 does, must not be asked about it, and is asked about every other one.
    asked = []
    with tempfile.TemporaryDirectory() as folder:
        files = [Path(folder) / f for f in ("rows", "research", "out")]
        for file, content in zip(files, (rows, research)):
            file.write_text("\n".join(map(json.dumps, content)))
        global load
        real, load = load, lambda name, path: types.SimpleNamespace(stockfish_after=lambda exe, fen, move: asked.append(fen) or {"score": ("cp", -500)})
        try:
            s = severity(files[0], files[1], table, None, files[2])
        finally:
            load = real
    assert len(asked) == 2 and {"-".join(i.split("-")[:2]): r["severe"] for i, r in s.items()} == {"mates-438": None, "mates-60": True, "src-3": True}
    assert tactics(rows, research, table, s)["severe"] == c["short_still_missed"]
    return "known answers ok"


if __name__ == "__main__":
    what, *a = sys.argv[1:]
    if what == "tactics":
        answer = tactics(read(a[0]), read(a[1]), a[2], json.loads(Path(a[3]).read_text()) if len(a) > 3 else None)
    else:
        answer = {"severity": severity, "threads": threads, "endgames": endgames, "check": check}[what](*a)
    print(json.dumps(answer, indent=1))
