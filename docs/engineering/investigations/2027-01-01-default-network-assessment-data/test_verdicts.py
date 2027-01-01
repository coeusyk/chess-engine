"""Made-up run folders through matches.py and decide.py: every way a match can end gives one word. Plays and searches nothing.

    python3 test_verdicts.py
"""
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import decide
import matches as m

FENS = [f"8/8/8/8/8/8/{'P' * (i % 8 + 1)}{'' if i % 8 == 7 else 7 - i % 8}/K{'1' if i < 8 else 'B'}k5 w - - {i} 1" for i in range(75)]


def run_folder(run, name, games, a="Vex", b="chess22k-1.14", end=None, late=None, sprt="", host=True, evaluator="PASS", stop=None, code="0", drop=0, half=0, cause=None, owner=None, changed=False):
    """A match of `games` games. Game k has an opening for each pair of games. `end` replaces the text of game 1, `late` is {name: number of losses on time}."""
    folder, ops = run / name, run / f"{name}-ops"
    folder.mkdir(parents=True), ops.mkdir()
    log, pgn, score, late = [], [], {a: 0, b: 0, None: 0}, dict(late or {})
    for k in range(1, games + 1 - drop):
        white, black = (a, b) if k % 2 else (b, a)
        result, text, tag, winner = "1/2-1/2", "Draw by 3-fold repetition", "", None
        for loser in late:
            if late[loser] and loser == white:
                late[loser] -= 1
                result, text, tag, winner = "0-1", "White loses on time", "time forfeit", black
                break
        if k == 1 and end:
            result, text, tag, winner = "0-1", end, "abandoned" if "disconnects" in end else "rules infraction", black
        score[winner] += 1
        log.append(f"Finished game {k} ({white} vs {black}): {result} {{{text}}}")
        pgn.append(f'[Event "x"]\n[White "{white}"]\n[Black "{black}"]\n[Result "{result}"]\n[FEN "{FENS[(k - 1) // 2 % 75]}{half}"]\n[SetUp "1"]\n' + (f'[Termination "{tag}"]\n' if tag else "") + f"\n{result}\n")
    log.append(f"Score of {a} vs {b}: {score[a]} - {score[b]} - {score[None]}  [0.500] {games - drop}")
    log += [sprt] if sprt else []
    log.append("Finished match")
    (folder / "match.log").write_text("\n".join(log) + "\n")
    (folder / "match.pgn").write_text("\n".join(pgn))
    (ops / "exit.txt").write_text(code + "\n")
    (ops / "evidence.sha256").write_text("".join(f"{hashlib.sha256((folder / f).read_bytes()).hexdigest()}  {f}\n" for f in ("match.log", "match.pgn")))
    (ops / "host.json").write_text("Traceback" if host is None else json.dumps({"valid": host}))
    (ops / "evaluator.txt").write_text(f"evaluator check: {evaluator} (own ...)")
    if code == "7":  # run_match.sh writes this file whenever verify_run.sh fails after the match
        (ops / "changed.txt").write_text("repo differs")
    if changed:
        (folder / "match.pgn").write_text((folder / "match.pgn").read_text() + "\n")  # the same games, so only the hash can tell
    if owner:
        (ops / "owner.txt").write_text(owner)
    if stop:
        (ops / "stop-requested.txt").write_text(stop)
    if cause:
        (ops / "cause.txt").write_text(cause)


def external_blocks():
    for expected, options in (("ok", {}), ("ok", {"late": {"Vex": 3, "chess22k-1.14": 3}}), ("HELD", {"late": {"Vex": 4}}), ("VOID", {"late": {"chess22k-1.14": 4}}), ("VOID", {"host": False}),
                              ("HELD", {"evaluator": "FAIL"}), ("HELD", {"end": "White disconnects"}), ("HELD", {"end": "White makes an illegal move: e2e5"}),
                              ("VOID", {"late": {"Vex": 4}, "host": False}),  # a disturbed host explains lost time and nothing else
                              *(("HELD", {**x, "host": h}) for h in (True, False) for x in ({"end": "White disconnects"}, {"drop": 2}, {"evaluator": "FAIL"}, {"code": "7"}, {"changed": True})),
                              ("HELD", {"host": None}), ("HELD", {"drop": 2, "stop": "limit of 2700 seconds"}),
                              # Only evidence or the owner makes a repetition possible. An unknown cause does not.
                              ("VOID", {"end": "White disconnects", "cause": "outside: the power failed"}), ("VOID", {"drop": 2, "cause": "outside: the runner was killed"}),
                              ("HELD", {"late": {"Vex": 4}, "cause": "unknown after a search"}), ("HELD", {"drop": 2, "cause": "unknown"}), ("HELD", {"evaluator": "FAIL", "cause": "unknown"}),
                              ("VOID", {"drop": 2, "cause": "unknown", "owner": "void: accepted after the search"}), ("HELD", {"drop": 2, "cause": "outside: x", "owner": "engine: reproduced"}),
                              ("HELD", {"end": "White disconnects", "cause": "network: reproduced"}), ("VOID", {"end": "White disconnects", "a": "chess22k-1.14", "b": "Vex"}),
                              ("HELD", {"end": "White disconnects", "a": "chess22k-1.14", "b": "Vex", "drop": 2})):  # the crash explains one game and not that others are missing
        with tempfile.TemporaryDirectory() as folder:
            run_folder(Path(folder), "b", 150, **options)
            state, what = m.block(Path(folder), "b", 150, "chess22k-1.14")
            assert state == expected, (options, state, what)
            if state == "ok":
                assert len(m.pair_points(what)) == 75


def network_match():
    line = "SPRT: llr {} ({}%), lbound -2.94, ubound 2.94{}"
    won, lost = line.format("2.95", "100.2", " - H1 was accepted"), line.format("-2.95", "-100.2", " - H0 was accepted")
    answers = {"H1": "accepted", "H0": "rejected"}
    for word, code, sprt, answer, options in (
            ("H1", 0, won, "accepted", {}), ("H0", 0, lost, "rejected", {}), ("UNDECIDED", 0, won, "undecided (accepted as recorded, not robust to wrong adjudications)", {}),
            ("UNDECIDED", 0, line.format("1.2", "41", ""), "undecided", {"stop": "limit of 23400 seconds"}), ("VOID", 3, won, "accepted", {"host": False}),
            ("HELD", 3, won, "accepted", {"late": {"NEW": 6, "OLD": 5}}), ("HELD", 3, won, "accepted", {"end": "White disconnects"}), ("HELD", 3, won, "accepted", {"evaluator": "FAIL"}),
            ("HELD", 3, line.format("1.2", "41", ""), "undecided", {}), ("VOID", 3, won, "accepted", {"late": {"NEW": 6, "OLD": 5}, "host": False}),
            *(("HELD", 3, won, "accepted", {**x, "host": h}) for h in (True, False) for x in ({"evaluator": "FAIL"}, {"code": "7"}, {"changed": True}, {"end": "Black's connection stalls"})),
            ("HELD", 3, line.format("1.2", "41", ""), "undecided", {"host": False}), ("HELD", 3, line.format("1.2", "41", ""), "undecided", {"cause": "unknown: nothing found"}),
            ("VOID", 3, line.format("1.2", "41", ""), "undecided", {"cause": "unknown: nothing found", "owner": "void: decided"}), ("HELD", 3, won, "accepted", {"host": None}),
            ("HELD", 3, line.format("1.2", "41", ""), "undecided", {"stop": "limit of 23400 seconds", "evaluator": "FAIL"}), ("H1", 0, won, "accepted", {"stop": "limit of 23400 seconds"}),
            ("VOID", 3, won, "accepted", {"evaluator": "FAIL", "cause": "outside: the check had no access"}), ("HELD", 3, won, None, {})):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            run_folder(run, "sprt", 150, "NEW", "OLD", sprt=sprt, **options)
            if answer:
                (run / "sprt-ops/adjudication.json").write_text(json.dumps({"alpha": 0.05, "games": 150, "wld_recorded": [0, 0, 150], "llr_recorded": 0, "llr_corrected": 0, "verdict": answer}))
            got, text = m.sprt(run, "sprt")
            assert (got, text.split(":")[0]) == (code, word), (options, got, text)
            (run / "sprt-ops/verdict.txt").write_text(text)
            assert decide.read(run).get("sprt") == (word if word in (*answers, "UNDECIDED") else None)


def causes():
    """A word without evidence is refused, and only a demonstrated cause or the owner's word allows a repetition."""
    with tempfile.TemporaryDirectory() as folder:
        ops = Path(folder)
        for file, text, allowed in (("cause.txt", "outside: event 41 in the system log", True), ("cause.txt", "unknown", False), ("cause.txt", "engine: reproduced", False),
                                    ("cause.txt", "outside", None), ("cause.txt", "void: me", None), ("owner.txt", "void: decided", True), ("owner.txt", "void", None), ("owner.txt", "outside: x", None)):
            (ops / file).write_text(text)
            try:
                said = m.replay(ops)
            except AssertionError:
                said = None
            assert said is allowed, (file, text, said)
            (ops / file).unlink()
        assert not m.replay(ops)
        for word, allowed in (("unknown", True), ("network: reproduced", None), ("engine: reproduced", None)):  # the owner settles what is unknown and takes back no fault
            (ops / "cause.txt").write_text(word)
            (ops / "owner.txt").write_text("void: decided")
            try:
                said = m.replay(ops)
            except AssertionError:
                said = None
            assert said is allowed, (word, said)
        (ops / "owner.txt").unlink()
        # The native session. Without a verdict it was killed.
        for text, why, allowed in (("VOID: x", "", True), ("PASS: x", "outside: x y", False), ("FAIL: x", "", False), ("HELD: x", "", False), ("HELD: x", "unknown", False), ("HELD: x", "engine: x", False),
                                   ("HELD: x", "network: x", True), ("HELD: x", "outside: the power failed", True), (None, "", False), (None, "outside: the power failed", True)):
            (ops / "cause.txt").write_text(why)
            (ops / "verdict.txt").unlink(missing_ok=True)
            if text:
                (ops / "verdict.txt").write_text(text)
            assert m.second_session(ops) is allowed, (text, why)


def whole_campaign():
    for with_h512 in (True, False):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            for name, _, opponent, games, file in m.blocks(with_h512):
                run_folder(run, name, games, b=opponent, half=int(file.endswith("-2.epd")))
            code, text = m.external(run, with_h512)
            report = json.loads(text)
            assert code == 0 and len(report["released_configurations"]) == 5, text
            assert report.get("experimental_h512_s8_a", {}).get("outcome") == ("CONSISTENT" if with_h512 else None)
            # A void block holds the whole campaign until its repetition is there, and a block that was not void cannot be repeated.
            first, *_ = m.blocks(with_h512)[0]
            (run / f"{first}-ops/host.json").write_text('{"valid": false}')
            (run / f"{first}-2-ops").mkdir()  # a repetition that was refused before its start
            code, text = m.external(run, with_h512)
            assert code == 3 and text.startswith("VOID"), text
            (run / f"{first}-2-ops").rmdir()
            run_folder(run, f"{first}-2", 150, b="chess22k-1.14")
            assert m.external(run, with_h512)[0] == 0
            (run / f"{first}-ops/host.json").write_text('{"valid": true}')
            try:
                m.external(run, with_h512)
            except AssertionError as error:
                assert "was not void" in str(error)
            else:
                raise AssertionError("a valid block was replaced")


def players():
    """The command of the identity check for every match, from verdict.sh itself. The first rehearsal had one network on both sides, which that check refuses."""
    here = Path(__file__).resolve().parent
    H, E = (next(x.split()[0] for x in (here / "identities.SHA256SUMS").read_text().splitlines() if x.endswith(f)) for f in ("  h512_s8_a.nnue", "  empyrean-1.nnue"))
    want = {"sprt": {"NEW": H, "OLD": E}, "sprt-2": {"NEW": H, "OLD": E}, "rehearsal-match": {"NEW": E}, "rehearsal-stop": {"NEW": E}, "rehearsal-block": {"": E}}
    for name, profile, *_ in m.blocks(True):
        want[name] = want[name + "-2"] = {} if profile.endswith("classical") else {"": H if "h512" in profile else E}
    with tempfile.TemporaryDirectory() as folder:
        run = Path(folder)
        (run / "verdict.sh").write_bytes((here / "verdict.sh").read_bytes())
        (run / "pwsh").write_text('#!/bin/bash\necho "${@: -1}"\n')
        (run / "pwsh").chmod(0o755)
        for name, pins in want.items():
            out = subprocess.run(["bash", "verdict.sh", name, "preflight"], cwd=run, capture_output=True, text=True, check=True,
                                 env=dict(os.environ, VEX_PWSH=str(run / "pwsh"), VEX_PYTHON_WIN="python", JAVA_HOME_WIN="java")).stdout
            assert "--preflight-only" in out and f"--manifest {name}/arguments.json" in out, out
            assert dict(re.findall(r"--network-sha256 (?:(\w+)=)?([0-9a-f]{64})", out)) == pins, (name, out)
            assert len(set(pins.values())) == len(pins), f"{name}: both sides have one network"


if __name__ == "__main__":
    players()
    causes()
    external_blocks()
    network_match()
    whole_campaign()
    print("known answers ok")
