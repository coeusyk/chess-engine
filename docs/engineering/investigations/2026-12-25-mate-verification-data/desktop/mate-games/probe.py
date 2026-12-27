"""probe.py RUN_DIR OUT.tsv   the five games of the Empyrean I screen that ended in a mate, searched again by both builds.

Run from the repository root. RUN_DIR holds mate-verify.jar, develop-722c336a.jar and empyrean-1.nnue. The reading rule is in reading-rule.txt.
"""
import concurrent.futures
import csv
import gzip
import hashlib
import importlib.util
import pathlib
import re
import sys
import tempfile

run, out = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2]
sys.path.insert(0, "tools")
from pgn_pipeline import archive  # noqa: E402

spec = importlib.util.spec_from_file_location("x1", "docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py")
x1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(x1)
DATA = pathlib.Path(__file__).resolve().parents[1]
JARS = {"develop": ("develop-722c336a.jar", "e0ebee3c247962aec065266c8b9322dc25097408ffcf763bcf67cc95e9abc1f1"),
        "correction": ("mate-verify.jar", "850a4d87b4dda6dbdf0c8f6bd7e41a98c2701269a5c3e5b9e637993d38ba24cb")}
BUDGETS, CONFIRM, LAST = (300_000, 1_000_000), 3_000_000, 10
for name, digest in JARS.values():
    assert hashlib.sha256((run / name).read_bytes()).hexdigest() == digest, name


def mate_games():
    """The games whose last move is a mate, with their number in the PGN of the screen."""
    games = re.split(r"\n(?=\[Event )", gzip.decompress((DATA / "run-empyrean/match.pgn.gz").read_bytes()).decode())
    mated = [(i, g) for i, g in enumerate(games, 1) if "#" in re.sub(r"\{[^}]*\}", "", g)]
    with tempfile.TemporaryDirectory() as tmp:
        pgn = pathlib.Path(tmp) / "mates.pgn"
        pgn.write_text("\n\n".join(g.strip() for _, g in mated) + "\n\n", encoding="utf-8")
        replayed, skipped = archive.parse_replayer_output(*archive.run_pgn_replayer(pgn, run / JARS["develop"][0], "java"), source_relpath="mates.pgn",
                                                          source_sha256=x1.sha256(pgn), quarantined=False, quarantine_reasons=())
    assert len(replayed) == len(mated) and not skipped, (len(replayed), len(mated), len(skipped))
    return [(number, game) for (number, _), game in zip(mated, replayed)]


def engine(build):
    e = x1.Uci(["java", "-Xmx512m", "--add-modules", "jdk.incubator.vector", "-jar", JARS[build][0]], cwd=run)
    e.handshake({"Hash": 16, "Threads": 1, "OwnBook": "false", "SyzygyOnline": "false", "EvalType": "NNUE", "StrictNnue": "true", "EvalFile": "empyrean-1.nnue"})
    return e


def search(e, position, nodes):
    """(score, depth, nodes, move). A position with one legal move is played without a search and has no score."""
    e.send("ucinewgame")
    e.send("position fen " + position)
    e.send(f"go nodes {nodes}")
    lines, end = e.read_until(lambda s: s.startswith("bestmove"), 300)
    assert end, position
    info = [s.split() for s in lines if s.startswith("info") and " score " in s and "bound" not in s]
    if not info:
        return "forced", 0, 0, end.split()[1]
    last = info[-1]
    k = last.index("score")
    return " ".join(last[k + 1:k + 3]), int(last[last.index("depth") + 1]), int(last[last.index("nodes") + 1]), end.split()[1]


games = mate_games()
positions = []
for number, game in games:
    new_white = game.white == "NEW"
    ours = [i for i, p in enumerate(game.plies) if (p.fen_before.split()[1] == "w") == new_white][-LAST:]
    moves = [p.uci for p in game.plies]
    for i in ours:
        positions.append((number, i, f"{game.start_fen} moves {' '.join(moves[:i])}", game.plies[i]))


def job(build, nodes):
    e = engine(build)
    result = [search(e, position, nodes) for _, _, position, _ in positions]
    e.close()
    return result


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    jobs = {(b, n): pool.submit(job, b, n) for b in JARS for n in BUDGETS}
    results = {key: f.result() for key, f in jobs.items()}


def value(score):
    kind, number = score.split()
    return int(number) if kind == "cp" else (100_000 - int(number) if int(number) > 0 else -100_000 - int(number))


def losing(score):
    return score.startswith("mate -")


rows, judge = [], None
for k, (number, i, position, ply) in enumerate(positions):
    for nodes in BUDGETS:
        c, d = results["correction", nodes][k], results["develop", nodes][k]
        candidate = (c[0] != "forced" and d[0] != "forced" and not losing(c[0]) and (losing(d[0]) or value(c[0]) - value(d[0]) >= 100)
                     and c[3] == ply.uci and d[3] != c[3])
        after = ["-", "-"]
        if candidate:
            judge = judge or engine("develop")
            moves = position if " moves " in position else position + " moves"
            after = [search(judge, f"{moves} {move}", CONFIRM)[0] for move in (c[3], d[3])]
        mates = lambda s: s.startswith("mate ") and not losing(s)
        rows.append({"game": number, "ply": i + 1, "nodes": nodes, "fen": ply.fen_before, "played": ply.uci,
                     "game score": "forced" if ply.score_kind in ("", "none") else f"{ply.score_kind} {ply.score_val}",
                     "develop score": d[0], "develop depth": d[1], "develop nodes": d[2], "develop move": d[3],
                     "correction score": c[0], "correction depth": c[1], "correction nodes": c[2], "correction move": c[3],
                     "candidate": "yes" if candidate else "no", "after correction move": after[0], "after develop move": after[1],
                     "confirmed": "yes" if candidate and mates(after[0]) and not mates(after[1]) else "no"})
if judge:
    judge.close()
with open(out, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys(), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(f"{len(positions)} positions of {len(games)} games, {sum(r['candidate'] == 'yes' for r in rows)} candidate rows, {sum(r['confirmed'] == 'yes' for r in rows)} confirmed")
