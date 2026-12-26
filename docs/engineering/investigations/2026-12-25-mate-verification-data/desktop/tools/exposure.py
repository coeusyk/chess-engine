"""exposure.py PGN_FOLDER OUT.tsv   how often does the correction change anything in positions of ordinary games?

Four positions per game of the match, drawn with a fixed seed from the plies after the opening, searched by both builds with both evaluators at a fixed
node budget (300,000, 16 MB, one thread, ucinewgame before each). Deterministic, so it may run beside light work. Run in the checkout with the tools.
Positions of one match are not independent, and a changed move is not a worse move.
"""
import concurrent.futures, importlib.util, pathlib, random, sys

folder, out = pathlib.Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, "tools")
from pgn_pipeline import archive  # noqa: E402

spec = importlib.util.spec_from_file_location("x1", "docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py")
x1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(x1)
JARS = {"develop": "develop-722c336a.jar", "mate-verify": "mate-verify.jar"}
SHARDS = 4  # times two builds at once


def positions():
    pgn = folder / "match.pgn"
    games, skipped = archive.parse_replayer_output(*archive.run_pgn_replayer(pgn, folder / JARS["develop"], "java"), source_relpath="match.pgn",
                                                   source_sha256=x1.sha256(pgn), quarantined=False, quarantine_reasons=())
    assert len(games) == 1000 and not skipped, (len(games), len(skipped))
    rng, picked = random.Random(584), []
    for g in games:
        for i in sorted(rng.sample(range(len(g.plies)), min(4, len(g.plies)))):
            picked.append((g.game_index, i, g.plies[i].fen_before))
    return picked


def search(build, ev, fens):
    e = x1.Uci(["java", "--add-modules", "jdk.incubator.vector", "-jar", JARS[build]], cwd=folder)
    e.handshake({"Hash": 16, "Threads": 1, "OwnBook": "false", **({"EvalType": "NNUE", "EvalFile": "empyrean-1.nnue"} if ev == "empyrean" else {"EvalType": "Classical"})})
    rows = []
    for fen in fens:
        e.send("ucinewgame"); e.send("position fen " + fen); e.send("go nodes 300000")
        lines, end = e.read_until(lambda s: s.startswith("bestmove"), 120)
        assert end, fen
        info = [s.split() for s in lines if s.startswith("info") and " score " in s]
        if not info:  # one legal move: Vex plays it without a search
            rows.append(("forced", 0, end.split()[1])); continue
        last = info[-1]
        k = last.index("score"); rows.append((" ".join(last[k + 1:k + 3]), last[last.index("nodes") + 1], end.split()[1]))
    e.close()
    return rows


picked = positions()
with open(out, "x") as f, concurrent.futures.ThreadPoolExecutor(2 * SHARDS) as pool:
    f.write("evaluator\tgame\tply\tfen\tdevelop score\tdevelop nodes\tdevelop move\tcandidate score\tcandidate nodes\tcandidate move\n")
    for ev in ("classical", "empyrean"):
        jobs = {(b, s): pool.submit(search, b, ev, [p[2] for p in picked[s::SHARDS]]) for b in JARS for s in range(SHARDS)}
        for s in range(SHARDS):
            for p, a, c in zip(picked[s::SHARDS], jobs["develop", s].result(), jobs["mate-verify", s].result()):
                f.write("\t".join(map(str, (ev, *p, *a, *c))) + "\n")
