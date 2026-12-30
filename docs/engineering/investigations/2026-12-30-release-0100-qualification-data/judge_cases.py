"""python3 judge_cases.py   runs judge_match.sh on small made-up run folders, one for every branch, and checks what it says

No engine and no game: the log lines have the form of cutechess-cli 1.5.1, and the results are chosen for the score they give.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAIRS = {"A": 1000, "B": 500, "C": 1000}
NEW_LATE = "Finished game 7 (NEW vs OLD): 0-1 {White loses on time}\n", "Finished game 8 (OLD vs NEW): 1-0 {Black loses on time}\n"
OLD_LATE = "Finished game 7 (NEW vs OLD): 1-0 {Black loses on time}\n", "Finished game 8 (OLD vs NEW): 0-1 {White loses on time}\n"


def pgn(pairs, won, lost):
    """`won` pairs give NEW 2 of 2, `lost` pairs 0, the others 1."""
    out = []
    for i in range(pairs):
        first, second = ("1-0", "0-1") if i < won else ("0-1", "1-0") if i < won + lost else ("1/2-1/2", "1/2-1/2")
        for white, black, result in (("NEW", "OLD", first), ("OLD", "NEW", second)):
            out.append(f'[Event "t"]\n[White "{white}"]\n[Black "{black}"]\n[Result "{result}"]\n[FEN "{i}"]\n\n1. e4 {result}\n')
    return "\n".join(out)


def judge(match, won=0, lost=0, log="", code=0, state="COMPLETE_CAP", disturbed=0, attribution=None, pairs=None, ended=True):
    with tempfile.TemporaryDirectory() as folder:
        run = Path(folder)
        (run / "repo").symlink_to(HERE.parents[3])
        shutil.copy(HERE / "judge_match.sh", run)
        m, ops = run / match, run / f"{match}-ops"
        (m / "monitor").mkdir(parents=True)
        ops.mkdir()
        if ended:
            (ops / "exit.txt").write_text(f"{code}\n")
        if attribution:
            (ops / "attribution.txt").write_text(attribution)
        (m / "provenance.json").write_text(json.dumps({"completion": {"state": state, "games": 1, "complete_pairs": 1}}))
        (m / "match.log").write_text(log)
        (m / "match.pgn").write_text(pgn(pairs or PAIRS[match], won, lost))
        (m / "monitor" / "monitor-summary.json").write_text(json.dumps({"started_utc": "2026-12-30T00:00:00Z", "finished_utc": "2026-12-30T00:10:40Z"}))
        (m / "monitor" / "pressure.jsonl").write_text("".join(json.dumps(
            {"utc": f"2026-12-30T00:{32 * i // 60:02d}:{32 * i % 60:02d}Z", "loadavg": "0.9 0 0" if i <= disturbed else "0.1 0 0", "host_cpu_pct": 45.0}) + "\n" for i in range(1, 21)))
        (ops / "wsl-busy.jsonl").write_text(json.dumps({"wsl_busy_threads": 0.1, "seconds": 640}) + "\n")
        quiet = HERE.parent / "2026-12-22-h512-output-heads-data" / "quiet_host.py"
        done = subprocess.run(["bash", str(run / "judge_match.sh"), match], env={**os.environ, "QUIET_HOST": str(quiet)}, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return done.stdout + done.stderr


CASES = [
    # what, arguments, text that has to be there, text that must not be there
    ("A passes", dict(match="A", won=120), "MATCH A: PASS", "HELD"),
    ("A shows nothing", dict(match="A", won=20, lost=20), "MATCH A: HELD", "PASS"),
    ("A fails", dict(match="A", lost=120), "MATCH A: FAIL", "PASS"),
    ("B passes", dict(match="B"), "MATCH B: PASS", "FAIL"),
    ("B is open", dict(match="B", won=70, lost=84), "MATCH B: INCONCLUSIVE", "PASS"),
    ("B fails", dict(match="B", lost=120), "MATCH B: FAIL", "PASS"),
    ("C passes", dict(match="C"), "MATCH C: PASS", "FAIL"),
    ("C is open", dict(match="C", won=124, lost=146), "MATCH C: INCONCLUSIVE", "PASS"),
    ("C fails, though the loss is below the margin", dict(match="C", lost=20), "MATCH C: FAIL", "PASS"),
    ("crash of OLD", dict(match="A", won=120, log="Finished game 3 (NEW vs OLD): 1-0 {Black disconnects}\n", code=1, state="INTERRUPTED"), "HELD: a fault", "elo "),
    ("stall of NEW on a disturbed host", dict(match="A", log="Finished game 3 (NEW vs OLD): 0-1 {White's connection stalls}\n", disturbed=9), "HELD: a fault", "elo "),
    ("illegal move", dict(match="C", log="Finished game 3 (NEW vs OLD): 0-1 {White makes an illegal move: e1e3}\n"), "HELD: a fault", "elo "),
    ("6 time losses of NEW", dict(match="A", won=120, log="".join(NEW_LATE) * 3, attribution="x\n"), "HELD: a fault", "elo "),
    ("6 time losses of OLD", dict(match="A", won=120, log="".join(OLD_LATE) * 3, attribution="x\n"), "VOID", "elo "),
    ("1 time loss of NEW, not attributed", dict(match="A", won=120, log=NEW_LATE[1]), "ATTRIBUTION MISSING", "elo "),
    ("1 time loss of NEW, attributed", dict(match="A", won=120, log=NEW_LATE[0], attribution="engine\n"), "blocks the release", "HELD"),
    ("1 time loss of OLD, attributed", dict(match="A", won=120, log=OLD_LATE[0], attribution="host\n"), "MATCH A: PASS", "blocks the release"),
    ("runner failed", dict(match="A", won=120, code=1), "VOID", "elo "),
    ("not complete", dict(match="A", won=120, state="INTERRUPTED"), "VOID", "elo "),
    ("2 of 20 samples disturbed", dict(match="A", won=120, disturbed=2), "VOID", "elo "),
    ("1 of 20 samples disturbed", dict(match="A", won=120, disturbed=1), "MATCH A: PASS", "VOID"),
    ("wrong number of pairs", dict(match="B", pairs=499), "no outcome", "MATCH B"),
    ("still running", dict(match="A", won=120, ended=False), "NOT ENDED", "elo "),
]

bad = 0
for what, arguments, want, never in CASES:
    said = judge(**arguments)
    ok = want in said and never not in said
    bad += not ok
    print("ok   " if ok else "WRONG", what, "->", next((x for x in said.splitlines() if want in x), said))
print(f"{len(CASES)} cases, {bad} wrong")
raise SystemExit(bool(bad))
