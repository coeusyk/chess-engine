"""python3 judge_cases.py   runs judge_match.py on small made-up run folders, one for every branch, and checks what it says, saves and returns

No engine and no game: the log and the PGN have the form of cutechess-cli 1.5.1, and the results are chosen for the score they give.
The last cases run verify_run.sh on a small repository.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAIRS = {"A": 1000, "B": 500, "C": 1000}
QUIET = HERE.parent / "2026-12-22-h512-output-heads-data" / "quiet_host.py"
PASSED, FAILED, NONE = 0, 1, 3


def files(pairs, won, lost, late, fault):
    """(log, PGN). NEW wins both games of `won` pairs, loses both of `lost`, draws the others. `late` maps a game to the side that lost it on time, and
    `fault` is (game, side, text). Games with an odd number have NEW as White."""
    log, pgn, score = [], [], {"NEW": 0, "OLD": 0, None: 0}
    for game in range(1, 2 * pairs + 1):
        pair, white, black = (game - 1) // 2, *(("NEW", "OLD") if game % 2 else ("OLD", "NEW"))
        winner, tag = "NEW" if pair < won else "OLD" if pair < won + lost else None, "adjudication"
        loser = late.get(game)
        if loser:
            tag, text = "time forfeit", f"{'White' if loser == white else 'Black'} loses on time"
        if fault and fault[0] == game:
            loser, colour = fault[1], "White" if fault[1] == white else "Black"
            tag, text = ("rules infraction" if "illegal" in fault[2] else "abandoned"), colour + fault[2]
        if loser:
            winner = "OLD" if loser == "NEW" else "NEW"
        else:
            text = "Draw by adjudication" if winner is None else f"{'White' if winner == white else 'Black'} wins by adjudication"
        result = "1/2-1/2" if winner is None else "1-0" if winner == white else "0-1"
        score[winner] += 1
        log.append(f"Finished game {game} ({white} vs {black}): {result} {{{text}}}")
        pgn.append(f'[Event "t"]\n[Round "{game}"]\n[White "{white}"]\n[Black "{black}"]\n[Result "{result}"]\n[FEN "{pair}"]\n[Termination "{tag}"]\n\n1. e4 {result}\n')
    log += [f"Score of NEW vs OLD: {score['NEW']} - {score['OLD']} - {score[None]}  [0.500] {2 * pairs}", "Finished match"]
    return "\n".join(log) + "\n", "\n".join(pgn)


def judge(match, won=0, lost=0, late={}, fault=None, code=0, disturbed=0, attribution="", pairs=None, ended=True, folder_ok=True, after=None):
    with tempfile.TemporaryDirectory() as folder:
        run, pairs = Path(folder), pairs or PAIRS[match]
        m, ops = run / match, run / f"{match}-ops"
        (m / "monitor").mkdir(parents=True)
        ops.mkdir()
        (run / "verify_run.sh").write_text(f"exit {0 if folder_ok else 1}\n")
        if ended:
            (ops / "exit.txt").write_text(f"{code}\n")
        (ops / "attribution.txt").write_text(attribution)
        log, pgn = files(pairs, won, lost, late, fault)
        (m / "match.log").write_text(log)
        (m / "match.pgn").write_text(pgn)
        broken = fault and "illegal" not in fault[2]
        (m / "provenance.json").write_text(json.dumps({"completion": {"state": "INTERRUPTED" if broken else "COMPLETE_CAP", "games": 2 * pairs, "complete_pairs": pairs}}))
        (ops / "evidence.sha256").write_text("".join(f"{hashlib.sha256((m / f).read_bytes()).hexdigest()}  {f}\n" for f in ("match.log", "match.pgn", "provenance.json")))
        if after:
            after(m)
        (m / "monitor" / "monitor-summary.json").write_text(json.dumps({"started_utc": "2026-12-30T00:00:00Z", "finished_utc": "2026-12-30T00:10:40Z"}))
        (m / "monitor" / "pressure.jsonl").write_text("".join(json.dumps(
            {"utc": f"2026-12-30T00:{32 * i // 60:02d}:{32 * i % 60:02d}Z", "loadavg": "0.9 0 0" if i <= disturbed else "0.1 0 0", "host_cpu_pct": 45.0}) + "\n" for i in range(1, 21)))
        (ops / "wsl-busy.jsonl").write_text(json.dumps({"wsl_busy_threads": 0.1, "seconds": 640}) + "\n")
        done = subprocess.run([sys.executable, str(HERE / "judge_match.py"), folder, match], env={**os.environ, "QUIET_HOST": str(QUIET)}, capture_output=True, text=True)
        saved = (ops / "verdict.txt").read_text() if ended else done.stdout
        return done.stdout if saved == done.stdout else "the saved verdict differs from the printed one", done.returncode


def other_pgn(m):
    (m / "match.pgn").write_text(files(1000, 200, 0, {}, None)[1])


def other_match(m):
    log, pgn = files(1000, 200, 0, {}, None)
    (m / "match.log").write_text(log)
    (m / "match.pgn").write_text(pgn)


def indented(m):
    """The same evidence with a space before every line of the log, hashed as the run would have."""
    log = "".join(f" {x}\n" for x in (m / "match.log").read_text().splitlines())
    (m / "match.log").write_text(log)
    sums = m.parent / f"{m.name}-ops/evidence.sha256"
    sums.write_text(f"{hashlib.sha256(log.encode()).hexdigest()}  match.log\n" + "".join(sums.read_text().splitlines(True)[1:]))


def empty_log(m):
    (m / "match.log").write_text("")


NEW6, OLD6 = {g: "NEW" for g in range(1, 7)}, {g: "OLD" for g in range(1, 7)}
ENGINE, HOST = "7 new no cause is shown\n", "7 outside gap in the samples\n"
CASES = [
    # what, arguments, text that has to be there, exit status, text that must not be there
    ("A passes", dict(match="A", won=120), "MATCH A: PASS", PASSED, "HELD"),
    ("A shows nothing", dict(match="A", won=20, lost=20), "MATCH A: HELD", NONE, "PASS"),
    ("A fails", dict(match="A", lost=120), "MATCH A: FAIL", FAILED, "PASS"),
    ("B passes", dict(match="B", won=5, lost=5), "MATCH B: PASS", PASSED, "FAIL"),
    ("B is open", dict(match="B", won=70, lost=84), "MATCH B: INCONCLUSIVE", NONE, "PASS"),
    ("B fails", dict(match="B", lost=120), "MATCH B: FAIL", FAILED, "PASS"),
    ("C passes", dict(match="C", won=5, lost=5), "MATCH C: PASS", PASSED, "FAIL"),
    ("C is open", dict(match="C", won=124, lost=146), "MATCH C: INCONCLUSIVE", NONE, "PASS"),
    ("C fails, though the loss is below the margin", dict(match="C", lost=20), "MATCH C: FAIL", FAILED, "PASS"),
    ("crash of OLD", dict(match="A", won=120, fault=(3, "OLD", " disconnects"), code=1), "HELD: a fault", NONE, "elo "),
    ("stall of NEW on a disturbed host", dict(match="A", fault=(3, "NEW", "'s connection stalls"), disturbed=9, code=1), "HELD: a fault", NONE, "elo "),
    ("illegal move", dict(match="C", fault=(3, "NEW", " makes an illegal move: e1e3")), "HELD: a fault", NONE, "elo "),
    ("6 time losses of NEW", dict(match="A", won=120, late=NEW6, attribution="".join(f"{g} outside x\n" for g in NEW6)), "HELD: a fault", NONE, "elo "),
    ("6 time losses of OLD", dict(match="A", won=120, late=OLD6, attribution="".join(f"{g} old x\n" for g in OLD6)), "VOID", NONE, "elo "),
    ("1 time loss of NEW, not attributed", dict(match="A", won=120, late={7: "NEW"}), "ATTRIBUTION MISSING", NONE, "elo "),
    ("1 time loss of NEW, attributed to old", dict(match="A", won=120, late={7: "NEW"}, attribution="7 old x\n"), "ATTRIBUTION MISSING", NONE, "elo "),
    ("1 time loss of NEW, another game attributed", dict(match="A", won=120, late={8: "NEW"}, attribution=HOST), "ATTRIBUTION MISSING", NONE, "elo "),
    ("1 time loss of NEW, by the engine", dict(match="A", won=120, late={7: "NEW"}, attribution=ENGINE), "BLOCKED", FAILED, "PASS"),
    ("the same on a disturbed host", dict(match="A", won=120, late={7: "NEW"}, attribution=ENGINE, disturbed=9), "BLOCKED", FAILED, "VOID"),
    ("the same in a run that failed", dict(match="A", won=120, late={7: "NEW"}, attribution=ENGINE, code=1), "BLOCKED", FAILED, "VOID"),
    ("the same beside 6 time losses of OLD", dict(match="A", won=120, late={**{g + 10: "OLD" for g in range(6)}, 7: "NEW"}, attribution=ENGINE + "".join(f"{g + 10} old x\n" for g in range(6))),
     "BLOCKED", FAILED, "VOID"),
    ("not attributed on a disturbed host", dict(match="A", won=120, late={7: "NEW"}, disturbed=9), "ATTRIBUTION MISSING", NONE, "VOID"),
    ("1 time loss of NEW, from outside", dict(match="A", won=120, late={7: "NEW"}, attribution=HOST), "MATCH A: PASS", PASSED, "BLOCKED"),
    ("1 time loss of OLD, by itself", dict(match="A", won=120, late={8: "OLD"}, attribution="8 old x\n"), "MATCH A: PASS", PASSED, "BLOCKED"),
    ("runner failed", dict(match="A", won=120, code=1), "VOID", NONE, "elo "),
    ("one pair short", dict(match="B", pairs=499), "VOID", NONE, "elo "),
    ("2 of 20 samples disturbed", dict(match="A", won=120, disturbed=2), "VOID", NONE, "elo "),
    ("1 of 20 samples disturbed", dict(match="A", won=120, disturbed=1), "MATCH A: PASS", PASSED, "VOID"),
    ("another PGN after the run", dict(match="A", lost=120, after=other_pgn), "HELD: the log", NONE, "elo "),
    ("another log and PGN after the run", dict(match="A", lost=120, after=other_match), "HELD: the log", NONE, "elo "),
    ("an empty log after the run", dict(match="A", won=120, late={7: "NEW"}, attribution=ENGINE, after=empty_log), "HELD: the log", NONE, "elo "),
    ("two lines for one game", dict(match="A", won=120, late={7: "NEW"}, attribution=ENGINE + HOST), "ATTRIBUTION MISSING", NONE, "elo "),
    ("a line that cannot be read", dict(match="A", won=120, late={7: "NEW"}, attribution=HOST + "game 7 was new\n"), "ATTRIBUTION MISSING", NONE, "elo "),
    ("a log with leading spaces", dict(match="A", won=120, late={7: "NEW"}, after=indented), "ATTRIBUTION MISSING", NONE, "elo "),
    ("a changed run folder", dict(match="A", won=120, folder_ok=False), "VOID", NONE, "elo "),
    ("still running", dict(match="A", won=120, ended=False), "NOT ENDED", NONE, "elo "),
]


def folder_cases():
    """verify_run.sh on a run folder with one file and a repository with one commit: (what, changes it, has to pass)."""
    def git(repo, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null", *a], cwd=repo, check=True, capture_output=True, text=True).stdout
    for what, change, passes in (("nothing changed", lambda r: None, True), ("a jar changed", lambda r: (r / "new.jar").write_text("y"), False),
                                 ("a script in repo changed", lambda r: (r / "repo/tool.py").write_text("y = 22"), False),
                                 ("a file added to repo", lambda r: (r / "repo/match_validation.py").write_text("x"), False),
                                 ("another commit in repo", lambda r: git(r / "repo", "commit", "--allow-empty", "-qm", "b"), False),
                                 ("commits.txt changed", lambda r: (r / "commits.txt").write_text("0\n"), False)):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            (run / "repo").mkdir()
            (run / "repo/tool.py").write_text("x = 1")
            git(run / "repo", "init", "-q"), git(run / "repo", "add", "tool.py"), git(run / "repo", "commit", "-qm", "a")
            (run / "new.jar").write_text("x")
            (run / "commits.txt").write_text(git(run / "repo", "rev-parse", "HEAD"))
            (run / "verify_run.sh").write_bytes((HERE / "verify_run.sh").read_bytes())
            sums = subprocess.run(["sha256sum", "new.jar", "commits.txt", "verify_run.sh"], cwd=run, capture_output=True, check=True).stdout
            (run / "SHA256SUMS").write_bytes(sums)
            change(run)
            yield what, (subprocess.run(["bash", str(run / "verify_run.sh")], capture_output=True).returncode == 0) == passes


bad = 0
for what, arguments, want, status, never in CASES:
    said, code = judge(**arguments)
    ok = want in said and never not in said and code == status
    bad += not ok
    print("ok   " if ok else "WRONG", what, "->", f"{code},", next((x for x in said.splitlines() if want in x), said))
for what, ok in folder_cases():
    bad += not ok
    print("ok   " if ok else "WRONG", "run folder:", what)
print(f"{len(CASES) + 6} cases, {bad} wrong")
raise SystemExit(bool(bad))
