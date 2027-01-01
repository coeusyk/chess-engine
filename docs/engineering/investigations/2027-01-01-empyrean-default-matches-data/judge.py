"""Verdicts of the three matches of README.md. Plays and searches nothing.

    python3 judge.py verdict RUN_DIR NAME       after the checks of run.sh. Exit 0: a verdict. 3: HELD or VOID, as in matches.py of the assessment
    python3 judge.py players RUN_DIR NAME       who played the long match? From engines.log, what the engines said in it
    python3 judge.py check                      known answers, needs no engine

The two SPRT matches are judged by sprt() of matches.py: the same faults, host rule and adjudication check, with their own cap. Only the words for the result are new.
"""
import hashlib
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2027-01-01-default-network-assessment-data"))
import matches  # noqa: E402

NETWORK = "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748"
CAPS = {"sprt-plain": 4000, "sprt-module": 2000, "long": 100}
MEANS = {"sprt-plain": {"H1": "Empyrean I is stronger than Classical in a plain java -jar. It stays eligible as the default there",
                        "H0": "a gain of 10 Elo is rejected. Empyrean I is not the default of a plain java -jar",
                        "UNDECIDED": "no demonstrated gain within the cap or the limit of time. Empyrean I is not the default of a plain java -jar"},
         "sprt-module": {"H1": "Empyrean I is stronger than Classical on the released build with the vector module",
                         "H0": "a gain of 10 Elo is rejected. Empyrean I is no default",
                         "UNDECIDED": "no demonstrated gain within the cap or the limit of time. The step is not passed"}}


def last_line(path):
    return path.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1] if path.exists() and path.stat().st_size else ""


def vector(ops, *when):
    """The vector checks of this match that have not passed."""
    return [w for w in when if not last_line(ops / f"vector-{w}.txt").startswith("vector check: PASS")]


def sprt(run, name, kind):
    code, text = matches.sprt(run, name, CAPS[kind])
    if code:
        return code, text
    if missing := vector(run / f"{name}-ops", "before", "live", "after"):
        return 3, matches.held(run / f"{name}-ops", f"the vector check has not passed: {', '.join(missing)}")
    word = text.split(":")[0]
    return 0, f"{word}: {MEANS[kind][word]}. {text[text.index('{'):] if '{' in text else ''}".strip()


def players(text):
    """Every process that played as NEW loaded the pinned network, and every one that played as OLD was told Classical and loaded none. Empty when that holds."""
    said = defaultdict(list)
    for line in text.splitlines():
        if m := re.match(r"\d+ [<>](NEW|OLD)\((\d+)\): (.*)", line):
            said[m[1], m[2]].append(m[3])
    bad = [] if {side for side, _ in said} == {"NEW", "OLD"} else [f"only {sorted({s for s, _ in said})} spoke"]
    for (side, number), lines in said.items():
        networks = {x.split()[5] for x in lines if x.startswith("info string NNUE network sha256 ")}
        told = {x for x in lines if x.startswith("setoption name EvalType ")}
        if networks != ({NETWORK} if side == "NEW" else set()) or told != {f"setoption name EvalType value {'NNUE' if side == 'NEW' else 'Classical'}"}:
            bad.append(f"{side}({number}) loaded {sorted(networks)} after {sorted(told)}")
        if "setoption name Threads value 4" not in lines:
            bad.append(f"{side}({number}) was not told to use four threads")
        if any("without the vector module" in x for x in lines):
            bad.append(f"{side}({number}) ran without the vector module")
    return bad


def long(run, name):
    m, ops, code, log = matches.ended(run, name)
    fatal = [x for x in log.splitlines() if matches.FATAL.search(x)]
    if fatal:
        return 3, matches.held(ops, f"{len(fatal)} crash, stall or illegal move lines: " + " | ".join(fatal[:3]))
    if why := matches.broken(m, ops, code):
        return 3, matches.held(ops, why)
    mv = matches.validation()
    state = mv.classify_files(str(m / "match.log"), str(m / "match.pgn"), expected_games=CAPS["long"], max_unterminated=2)
    stopped = (ops / "stop-requested.txt").exists()
    if matches.disturbed(ops):
        return 3, "VOID: the host was disturbed"
    if missing := vector(ops, "before", "after"):
        return 3, matches.held(ops, f"the vector check has not passed: {', '.join(missing)}")
    if stopped:
        return 0, f"UNDECIDED: the limit of 4 hours came before game {CAPS['long']}. The step is not passed"
    if state.state != mv.COMPLETE_CAP or state.complete_pairs != CAPS["long"] // 2:
        return 3, matches.held(ops, f"the match is not complete ({state.state}, runner exit {code}). {'; '.join(state.reasons)}")
    games = mv.parse_pgn((m / "match.pgn").read_text(encoding="utf-8", errors="replace"))
    result, pairs = {"wins": 0, "draws": 0, "losses": 0}, defaultdict(list)
    for g in games:
        white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[g.result]
        mine = white if g.white == "NEW" else 1.0 - white
        result[{1.0: "wins", 0.5: "draws", 0.0: "losses"}[mine]] += 1
        pairs[g.opening].append(mine)
    assert len(pairs) == 50 and all(len(v) == 2 for v in pairs.values()), "an opening was not played with both colours"
    _, mean, se = matches.moments([sum(v) / 2 for v in pairs.values()])
    low, high = max(0.0, mean - matches.T49 * se), min(1.0, mean + matches.T49 * se)
    late = log.count("loses on time")
    report = {**result, "score": round(mean, 4), "score_95": [round(low, 4), round(high, 4)], "elo": matches.elo(mean), "elo_95": [matches.elo(low), matches.elo(high)], "lost_on_time": late}
    passed = high >= 0.5 and late == 0
    return 0, f"{'PASS' if passed else 'FAIL'}: {json.dumps(report)}"


def verdict(run, name):
    kind = re.sub("-2$", "", name)
    return long(run, name) if kind == "long" else sprt(run, name, kind)


def check():
    """The rules that are new here. The rest is covered by the checks of matches.py."""
    line = lambda side, n, text, way="<": f"12 {way}{side}({n}): {text}"  # noqa: E731
    good = [line("NEW", 0, "setoption name Threads value 4", ">"), line("NEW", 0, "setoption name EvalType value NNUE", ">"), line("NEW", 0, f"info string NNUE network sha256 {NETWORK}"),
            line("OLD", 1, "setoption name Threads value 4", ">"), line("OLD", 1, "setoption name EvalType value Classical", ">")]
    assert players("\n".join(good)) == []
    for bad in (good[:3], good[:2] + good[3:], good[:2] + [good[2].replace("490f", "31ad")] + good[3:], good + [line("OLD", 1, f"info string NNUE network sha256 {NETWORK}")],
                good + [line("NEW", 2, "setoption name Threads value 4", ">")], good + [line("NEW", 0, "info string NNUE runs without the vector module and is slower")], good[1:]):
        assert players("\n".join(bad)), bad

    def made_up(results, late=0, quiet=True, stop=False, who=True, vector_after=True):
        """A long match of 50 openings with the given points of NEW in each game."""
        run = Path(tempfile.mkdtemp())
        m, ops = run / "long", run / "long-ops"
        m.mkdir()
        ops.mkdir()
        log, pgn = [], []
        for i, points in enumerate(results):
            white, black = ("NEW", "OLD") if i % 2 == 0 else ("OLD", "NEW")
            mine = {1: "1-0", 0: "0-1", 0.5: "1/2-1/2"}[points if white == "NEW" else 1 - points]
            why = "{White loses on time}" if i < late else "{White mates}" if mine == "1-0" else "{Black mates}" if mine == "0-1" else "{Draw by 3-fold repetition}"
            log += [f"Started game {i + 1} of 100 ({white} vs {black})", f"Finished game {i + 1} ({white} vs {black}): {mine} {why}"]
            forfeit = '[Termination "time forfeit"]\n' if i < late else ""
            pgn.append(f'[Event "?"]\n[Round "{i + 1}"]\n[White "{white}"]\n[Black "{black}"]\n[Result "{mine}"]\n[FEN "8/8/8/8/8/8/8/K1k5 w - - 0 {i // 2 + 1}"]\n[SetUp "1"]\n[PlyCount "2"]\n{forfeit}\n1. Ka2 Kc2 {mine}\n')
        score = [results.count(x) for x in (1, 0, 0.5)]
        end = [] if stop else [f"Score of NEW vs OLD: {score[0]} - {score[1]} - {score[2]}  [0.500] {len(results)}", "Finished match"]
        (m / "match.log").write_text("\n".join(log + end) + "\n")
        (m / "match.pgn").write_text("\n".join(pgn))
        (ops / "evidence.sha256").write_text("".join(f"{hashlib.sha256((m / f).read_bytes()).hexdigest()}  {f}\n" for f in ("match.log", "match.pgn")))
        (ops / "exit.txt").write_text("0")
        (ops / "evaluator.txt").write_text("evaluator check: PASS" if who else "evaluator check: FAIL")
        (ops / "vector-before.txt").write_text("vector check: PASS\n")
        (ops / "vector-after.txt").write_text(f"vector check: {'PASS' if vector_after else 'FAIL'}\n")
        (ops / "host.json").write_text(json.dumps({"valid": quiet}))
        if stop:
            (ops / "stop-requested.txt").write_text("limit")
        return verdict(run, "long")
    even, lost = [1, 0] * 50, ([0, 0, 0, 1] * 25)
    for made, want in ((made_up(even), (0, "PASS")), (made_up([1, 1, 1, 0] * 25), (0, "PASS")), (made_up(lost), (0, "FAIL")), (made_up([0, 1] + even[2:], late=1), (0, "FAIL")),
                       (made_up(even, quiet=False), (3, "VOID")), (made_up(even, who=False), (3, "HELD")), (made_up(even, vector_after=False), (3, "HELD")), (made_up(even[:60]), (3, "HELD")), (made_up(even[:60], stop=True), (0, "UNDECIDED"))):
        assert (made[0], made[1].split(":")[0]) == want, (made, want)
    assert '"wins": 50' in made_up(even)[1] and '"score": 0.25' in made_up(lost)[1]
    print("known answers: all right")


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    if what == "check":
        check()
    elif what == "players":
        found = players((Path(rest[0]) / rest[1] / "engines.log").read_text(encoding="utf-8-sig", errors="replace"))
        print("\n".join(found) + ("\n" if found else "") + f"evaluator check: {'FAIL' if found else 'PASS'} (from what the engines said during the match)")
        sys.exit(bool(found))
    else:
        code, text = verdict(Path(rest[0]), rest[1])
        print(text)
        sys.exit(code)
