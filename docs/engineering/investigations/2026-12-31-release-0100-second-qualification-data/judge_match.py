"""Applies the registered rules to one finished release match. Read it only after the match has ended.

    QUIET_HOST=... python3 repo/docs/engineering/investigations/2026-12-31-release-0100-second-qualification-data/judge_match.py RUN_DIR A|B|C

Order (sections 2 and 5 of docs/releases/v0.10.0-readiness-2.md):
  HELD         a crash, stall or illegal move of either side, or more than 5 losses of NEW on time. Also a log, PGN or record that is not the one the run left,
               because a fault cannot be excluded then. It comes before VOID, so that harm done by the change cannot end as a void run
  ATTRIBUTION  every loss on time needs a line in A-ops/attribution.txt before anything else is said: GAME new|old|outside REASON.
               One line for each game, and nothing else in the file. No score is shown before
  BLOCKED      a loss of NEW on time that is attributed to the engine, whatever else is true of the run
  VOID         the run is incomplete, disturbed or changed, or OLD lost more than 5 games on time. No game counts
  the outcome  of release_outcome.py
The log and the PGN are validated against each other again, and against the record and the hashes that the run left.
Exit status: 0 PASS, 1 FAIL or BLOCKED, 3 no verdict yet or none at all. All that is printed is also in A-ops/verdict.txt.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "tools")]
import match_validation  # noqa: E402
from release_outcome import PAIRS, outcome, screen  # noqa: E402

FATAL = re.compile(r"disconnects|connection stalls|illegal move")  # the pattern of watch_match.sh
LATE = re.compile(r"^Finished game (\d+) \((\S+) vs (\S+)\): \S+ \{(White|Black) loses on time")
MAX_LATE = 5


def attributed(path, late):
    """{game: new|old|outside} of the losses on time. A loss of one side is never put on the other side."""
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []
    read = [re.match(r"\s*(\d+)\s+(new|old|outside)\s+\S", x) for x in lines]
    if None in read or len({int(m[1]) for m in read}) != len(read):
        return {}  # a line that cannot be read, or two for one game: nothing is attributed before the file is clear
    named = {int(m[1]): m[2] for m in read}
    return {game: named[game] for game, side in late.items() if named.get(game) in (side.lower(), "outside")}


def judge(run, match, say):
    m, ops = run / match, run / f"{match}-ops"
    log = (m / "match.log").read_text(encoding="utf-8", errors="replace") if (m / "match.log").exists() else ""
    code = (ops / "exit.txt").read_text().strip()
    say(f"match {match}, runner exit {code}")
    void = [] if code == "0" else [f"the runner ended with {code}"]
    if (ops / "stop-requested.txt").exists():
        say((ops / "stop-requested.txt").read_text().strip())

    now = match_validation.classify_files(str(m / "match.log"), str(m / "match.pgn"), expected_games=2 * PAIRS[match], max_unterminated=6)
    say(f"log and PGN {now.state}, {now.games} games, {now.complete_pairs} complete pairs")
    if now.state != match_validation.COMPLETE_CAP or now.complete_pairs != PAIRS[match] or now.score[0] != "NEW":
        void.append(f"the match is not complete: {'; '.join(now.reasons) or 'pairs or names'}")
    try:
        saved = json.loads((m / "provenance.json").read_text(encoding="utf-8")).get("completion", {})
    except (OSError, ValueError):
        saved = {}
    if [saved.get(k) for k in ("state", "games", "complete_pairs")] != [now.state, now.games, now.complete_pairs]:
        void.append("the record of the run says something else than its log and PGN")
    changed = (m / "match.log").exists() + (ops / "evidence.sha256").exists() and subprocess.run(
        ["sha256sum", "-c", "--quiet", str(ops / "evidence.sha256")], cwd=m, capture_output=True).returncode
    if subprocess.run(["bash", str(run / "verify_run.sh")], capture_output=True).returncode:
        void.append("the run folder is not the prepared one")
    host = subprocess.run([sys.executable, os.environ["QUIET_HOST"], "judge", str(m / "monitor"), str(ops / "wsl-busy.jsonl")], capture_output=True, text=True)
    (ops / "host.json").write_text(host.stdout)
    say(f"host valid: {'no' if host.returncode else 'yes'} {' '.join(host.stdout.split())}")
    if host.returncode:
        void.append("the host was disturbed")

    lines = [x.strip() for x in log.splitlines()]  # as match_validation.py reads them
    fatal = [x for x in lines if FATAL.search(x)]
    late = {int(x[1]): x[2] if x[4] == "White" else x[3] for x in map(LATE.match, lines) if x}
    lost = {side: sum(s == side for s in late.values()) for side in ("NEW", "OLD")}
    say(f"losses on time NEW {lost['NEW']}, OLD {lost['OLD']}. Lines with a crash, stall or illegal move: {len(fatal)}")
    if lost["OLD"] > MAX_LATE:
        void.append("OLD lost too many games on time")
    for x in fatal:
        say(x)
    cause = attributed(ops / "attribution.txt", late)
    for game, side in late.items():
        say(f"game {game}: loss of {side} on time, attributed to {cause.get(game, 'nothing yet')}")
    if changed:
        say("HELD: the log, the PGN or the record is not the one the run left, so a fault cannot be excluded, no verdict")
        return 3
    if fatal or lost["NEW"] > MAX_LATE:
        say("HELD: a fault or the time losses of NEW have to be explained first, no verdict")
        return 3
    if set(cause) != set(late):
        say(f"ATTRIBUTION MISSING: {match}-ops/attribution.txt needs a line for every loss on time, the score is not read before")
        return 3
    if "new" in cause.values():
        say("BLOCKED: NEW lost on time by its own fault, that blocks the release")
        return 1
    if void:
        say(f"VOID: no verdict, and no game is counted. {'. '.join(void)}")
        return 3
    r = screen((m / "match.pgn").read_text(encoding="utf-8"))
    low, high, verdict = outcome(match, r["elo"], r["se"])
    say(f"pairs {r['pairs']}\nscore {r['score']:.4f}\nelo {r['elo']:.2f}\nse {r['se']:.2f}\nlower bound {low:.2f}\nupper bound {high:.2f}")
    say(f"MATCH {match}: {verdict}")
    return {"PASS": 0, "FAIL": 1}.get(verdict.split(",")[0], 3)


def main():
    run, match = Path(sys.argv[1]).resolve(), sys.argv[2]
    assert match in PAIRS, __doc__
    ops, said = run / f"{match}-ops", []
    if not (ops / "exit.txt").exists():
        print("NOT ENDED")
        return 3
    try:
        status = judge(run, match, said.append)
    except Exception as error:  # nothing that stops the judge is a verdict
        said.append(f"NO VERDICT: {error!r}")
        status = 3
    text = "\n".join(said) + "\n"
    (ops / "verdict.txt").write_text(text, encoding="utf-8")
    print(text, end="")
    return status


if __name__ == "__main__":
    sys.exit(main())
