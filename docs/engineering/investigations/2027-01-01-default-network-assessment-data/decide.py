"""The registered next step after each stage. It reads the verdicts of the run folder and applies section 4.7 of the plan. It measures nothing and changes nothing.

    python3 decide.py RUN_DIR
    python3 decide.py check         every row of the table, needs no run

Two questions are kept apart. "Network" is which network Vex ships as its optional evaluator. "Default" is what plays when no option is set.
The owner's decisions stand in two files of the run folder:
  stage1/owner.txt         on a correctness rule that is unresolved, one line each: "h512_s8_a pass REASON" or "h512_s8_a fault REASON"
  native/acceptance.txt    on the measured memory. First line "report SHA256" of the report.json it is about, then one line each: "classical accepted", "empyrean-1 refused",
                           "h512_s8_a accepted" for what is above an anchor, and "default empyrean-1 accepted" or "default h512_s8_a refused" for what a default would add.
                           It counts for that report and no other, and it moves no anchor
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matches  # noqa: E402

C, E, H = "classical", "empyrean-1", "h512_s8_a"
LATER = "A candidate is not qualified. Section 5 of the plan has the checks that are left"


def decide(s):
    """s: the results so far. A missing key is a stage that has not ended with a verdict.
    stop       why nothing may be started before a person has acted
    screening  {"optional_level": bool (h512_s8_a, registered rules, old suite), "correct": {evaluator: True, False (a fault) or None (unresolved)},
                "severe": bool (h512_s8_a against Empyrean I), "rules": {network: bool (the other rules for a default)}, "endgames", "threads": {network: bool},
                "rest_on_stockfish": {network: [rules]}}
    native     {"pass": {network: bool}, "pass_plain": {network: bool}, "needs_acceptance": [evaluators]}
    accepted   {evaluator or "default NETWORK": bool}
    faulted    True when a fault of h512_s8_a was found in a match or in the native session, whatever came after it
    sprt       "H1", "H0" or "UNDECIDED"
    external   {"stronger_than_classical": {network: bool}, "outcome": CONFIRMED, CONSISTENT, UNRESOLVED, CONTRADICTED or None}"""
    notes = []
    if "stop" in s:
        return f"STOP: {s['stop']}", notes
    if "screening" not in s:
        return "RUN stage 1", notes
    one = s["screening"]
    correct = one["correct"]
    if False in (correct[C], correct[E]):
        return "STOP: a correctness fault in the released build. It is investigated before anything else is played", notes
    notes += [f"{n}: the verdict of these rules rests on moves that Stockfish adjudicated and nobody proved: {', '.join(r)}" for n, r in one["rest_on_stockfish"].items() if r]
    alive = one["optional_level"] and correct[H] is not False and one["severe"]
    if not alive:
        notes.append("h512_s8_a failed the screening. Its assessment ends, Empyrean I stays the network, and nothing is repeated or tuned for it")
    if s.get("faulted") and alive:
        alive = False
        notes.append("a match or the native session showed a fault of h512_s8_a. Its assessment ends and Empyrean I stays the network")
    if "native" not in s:
        return "RUN stage 2", notes
    two, accepted = s["native"], s.get("accepted", {})
    if alive and not two["pass"][H]:
        alive = False
        notes.append("h512_s8_a missed a resource limit. Its assessment ends and Empyrean I stays the network")
    unresolved = [n for n in (C, E, H) if correct[n] is None and (n != H or alive)]
    if unresolved:
        return f"OWNER: the correctness of {', '.join(unresolved)} is unresolved. It is resolved by evidence or decided in stage1/owner.txt before any game", notes
    asked = [e for e in two["needs_acceptance"] if e != H or alive] + [f"default {E}"] + ([f"default {H}"] if alive else [])
    open_ = [e for e in asked if e not in accepted]
    if open_:
        return f"OWNER: accept or refuse the measured memory of: {', '.join(open_)}. Before any game", notes
    refused = [e for e, yes in accepted.items() if not yes]  # a refusal counts even where nothing was asked
    if H in refused:
        alive = False
        notes.append("the memory of h512_s8_a was refused. Its assessment ends and Empyrean I stays the network")
    if {C, E} & set(refused):
        notes.append("refused for the released build: " + ", ".join(sorted({C, E} & set(refused))) + ". No release before it is back in the room of its anchor")
    if alive and "sprt" not in s:
        return "RUN stage 3", notes
    if alive and s["sprt"] != "H1":
        alive = False
        notes.append("no demonstrated gain over Empyrean I. Empyrean I stays the network, and the match is not extended or repeated")
    if "external" not in s:
        return f"RUN stage 4 {'with' if alive else 'without'} h512_s8_a", notes
    four = s["external"]
    if alive != (four["outcome"] is not None):
        return "STOP: the campaign was judged with the wrong evaluators", notes
    network = E
    if alive and four["outcome"] in ("CONFIRMED", "CONSISTENT"):
        network = H
    elif alive:
        notes.append(f"external comparison {four['outcome']}: the gain of the direct match is not supported by other opponents. Empyrean I stays the network, without more games")
    notes.append(f"stronger network: {network}")
    able = {n: correct[n] is True and one["rules"][n] and one["endgames"][n] and one["threads"][n] and two["pass"][n] and n not in refused and f"default {n}" not in refused
            and four["stronger_than_classical"].get(n, False) for n in (E, H)}
    candidate = network if able[network] else E if able[E] else None
    if candidate is None:
        return "DEFAULT STAYS Classical", notes
    if candidate != network:
        notes.append("decided on 2027-01-01: Empyrean I is then the one bundled network, if it completes the checks that are left. If it does not, Classical stays the default and h512_s8_a is the optional network")
    notes.append(LATER)
    if not two["pass_plain"][candidate]:
        return f"DEFAULT CANDIDATE {candidate}, only where the vector module is present: it missed a limit without the module", notes
    return f"DEFAULT CANDIDATE {candidate}: ask the owner for the match without the vector module", notes


def ending(places, good):
    """("good", place), ("open", None), ("again", place), ("network", place) or ("stop", why) for a run and its repetition. places: [(verdict file, folder of cause.txt)]."""
    for k, (verdict, ops) in reversed(list(enumerate(places))):
        if not verdict.exists():
            continue
        text = verdict.read_text()
        if good(text):
            return "good", ops
        word, why = text.split(":")[0].split()[0], matches.cause(ops)
        if word == "HELD" and not matches.replay(ops):
            if why == "network":
                return "network", ops
            return "stop", f"{ops.name} is HELD. " + {None: "Its cause is not written down yet", "engine": "The released build has a fault",
                                                      "unknown": "Its cause is unknown. It stays HELD until the cause is found or the owner decides in owner.txt"}[why]
        return ("again", ops) if k == 0 else ("stop", f"{ops.name} was void as well. The owner decides about the host")
    return "open", None


def owner_on_correctness(text):
    out = {}
    for x in (line.split() for line in text.splitlines() if line.strip()):
        assert len(x) > 2 and x[0] in (C, E, H) and x[1] in ("pass", "fault"), f"stage1/owner.txt: {' '.join(x)}"
        out[x[0]] = x[1] == "pass"
    return out


def acceptances(text, report):
    """{what: bool}. An acceptance of other figures than those of `report` is refused, so none can be carried to a later measurement."""
    (key, digest), *lines = [line.replace(",", " ").split() for line in text.splitlines() if line.strip()]
    assert key == "report" and digest == hashlib.sha256(report).hexdigest(), "native/acceptance.txt is not about this report.json"
    out = {}
    for x in lines:
        name, rest = (" ".join(x[:2]), x[2:]) if x[0] == "default" else (x[0], x[1:])
        assert name in (C, E, H, f"default {E}", f"default {H}") and rest and rest[0] in ("accepted", "refused"), f"native/acceptance.txt: {' '.join(x)}"
        out[name] = rest[0] == "accepted"
    return out


def read(run):
    s, load = {}, lambda p: json.loads((run / p).read_text())
    one = run / "stage1"
    causes = {x.name: matches.cause(x) for x in sorted(one.glob("restart-*"))}  # of parts that were interrupted and have not been started again
    if "engine" in causes.values():
        s["stop"] = f"stage 1 showed a fault of the released build ({', '.join(k for k, v in causes.items() if v == 'engine')})"
    dead = "network" in causes.values()  # then the parts of h512_s8_a alone need not be finished
    if dead:
        s["faulted"] = True
    alone = [one / f for f in ("registered.json", "reports.json", "endgames-correctness.json", f"endgames-{H}.json", f"threads-{H}.json")]
    files = [one / f for f in ("fresh/verdict.json", f"endgames-{E}.json", f"threads-{E}.json")] + ([] if dead else alone)
    if all(f.exists() for f in files):
        if dead:
            plain, load = load, lambda p: plain(p) if (run / p).exists() else {"status": "pass", "pass": False, "optional_level_pass": False}
        fresh, others = load("stage1/fresh/verdict.json"), [load(f"stage1/{f}.json")["status"] for f in ("reports", "endgames-correctness")]
        status = {n: [fresh[n]["correctness"]["status"], *(others if n == H else [])] for n in (C, E, H)}
        assert all(x in ("pass", "unresolved", "fault") for v in status.values() for x in v), status
        correct = {n: False if "fault" in x else None if "unresolved" in x else True for n, x in status.items()}
        decided = owner_on_correctness((one / "owner.txt").read_text()) if (one / "owner.txt").exists() else {}
        assert all(correct[n] is None for n in decided), "stage1/owner.txt decides what the evidence has settled"
        s["screening"] = {"correct": correct | decided, "severe": fresh[H]["severe_for_the_network_question"]["pass"], "rules": {n: fresh[n]["pass_apart_from_correctness"] for n in (E, H)},
                          "rest_on_stockfish": {n: fresh[n]["proved_moves_alone_reported_only"]["verdicts_that_change"] for n in (E, H)},
                          **{k: {n: load(f"stage1/{k}-{n}.json")["pass"] for n in (E, H)} for k in ("endgames", "threads")}}
        s["screening"]["optional_level"] = load("stage1/registered.json")["optional_level_pass"] and s["screening"]["endgames"][H] and s["screening"]["threads"][H]
    sessions = [run / f"native/session-{k}" for k in (1, 2)]
    state, where = ending([(x / "verdict.txt", x) for x in sessions], lambda t: t.startswith(("PASS", "FAIL")))
    if any(matches.cause(x) == "network" for x in sessions):
        s["faulted"] = True
    if state == "good":
        report = (where / "report.json").read_bytes()
        r = json.loads(report)
        s["native"] = {"pass": r["pass"], "pass_plain": r["pass_plain"], "needs_acceptance": [e for e, a in r["acceptance"].items() if a["needs_acceptance"]]}
        if (run / "native/acceptance.txt").exists():
            s["accepted"] = acceptances((run / "native/acceptance.txt").read_text(), report)
    elif state == "stop" or state == "network" and where == sessions[1]:  # after a fault of h512_s8_a in session 1, session 2 measures the released evaluators
        s["stop"] = where if state == "stop" else "the second native session is HELD as well. The owner decides how the released evaluators are measured"
    names = ["sprt", *(b[0] for b in matches.blocks(True))]
    for name in names:
        good = (lambda t: t.split(":")[0] in ("H1", "H0", "UNDECIDED")) if name == "sprt" else (lambda t: ": valid" in t)
        state, where = ending([(run / f"{n}-ops/verdict.txt", run / f"{n}-ops") for n in (name, f"{name}-2")], good)
        if state == "stop":
            s["stop"] = where
        elif state == "network":
            s["faulted"] = True
        elif state == "good" and name == "sprt":
            s["sprt"] = (where / "verdict.txt").read_text().split(":")[0]
    if (run / "external-verdict.json").exists():
        r = load("external-verdict.json")
        s["external"] = {"stronger_than_classical": {{"v0.10.0-empyrean-1": E, "v0.10.0-h512-s8-a": H}[k]: v["stronger"] for k, v in r["network_against_classical_on_the_same_50_openings"].items()},
                         "outcome": r.get("experimental_h512_s8_a", {}).get("outcome")}
    return s


def check():
    yes = {n: True for n in (C, E, H, f"default {E}", f"default {H}")}

    def state(optional=True, correct=(True, True, True), severe=True, rules=(True, True), native=(True, True), plain=(True, True), ask=(), accepted=yes, sprt="H1", outcome="CONFIRMED", stronger=(True, True),
              upto=5, faulted=False, rest=()):
        s = {"screening": {"optional_level": optional, "correct": dict(zip((C, E, H), correct)), "severe": severe, "rules": dict(zip((E, H), rules)), "endgames": {E: True, H: True}, "threads": {E: True, H: True},
                           "rest_on_stockfish": {E: [], H: list(rest)}},
             "native": {"pass": dict(zip((E, H), native)), "pass_plain": dict(zip((E, H), plain)), "needs_acceptance": list(ask)}, "accepted": accepted, "sprt": sprt,
             "external": {"stronger_than_classical": dict(zip((E, H), stronger)), "outcome": outcome}}
        return {k: v for k, v in list(s.items())[:upto]} | ({"faulted": True} if faulted else {})
    word = lambda **k: decide(state(**k))[0]  # noqa: E731
    assert decide({})[0] == "RUN stage 1" and word(upto=1) == "RUN stage 2" and word(upto=3) == "RUN stage 3" and word(upto=4) == "RUN stage 4 with h512_s8_a"
    assert word(upto=2).startswith(f"OWNER: accept or refuse the measured memory of: default {E}, default {H}.") and f"{E}, {H}, default" in word(upto=2, ask=(E, H))
    assert word(upto=2, ask=(H,), native=(True, False)).endswith(f"memory of: default {E}. Before any game")       # no question about a network that is out already
    for bad in ({"optional": False}, {"correct": (True, True, False)}, {"severe": False}, {"native": (True, False)}, {"ask": (H,), "accepted": yes | {H: False}}, {"faulted": True}):
        assert word(upto=3, **bad) == "RUN stage 4 without h512_s8_a" and word(outcome=None, **bad).startswith("DEFAULT CANDIDATE empyrean-1"), bad
    # An unresolved correctness rule stops every game, for any evaluator and whatever else is known. Stage 2 plays nothing and may run.
    for correct in ((None, True, True), (True, None, True), (True, True, None), (None, None, None)):
        assert word(upto=1, correct=correct) == "RUN stage 2"
        assert all(word(upto=n, correct=correct).startswith("OWNER: the correctness of") for n in (2, 3, 4, 5)), correct
    assert word(upto=3, correct=(True, True, None), optional=False) == "RUN stage 4 without h512_s8_a"              # it is out already, so nothing is left to resolve
    for end in ("H0", "UNDECIDED"):
        assert word(upto=4, sprt=end) == "RUN stage 4 without h512_s8_a" and word(sprt=end, outcome=None).startswith("DEFAULT CANDIDATE empyrean-1")
    assert all(word(outcome=o).startswith("DEFAULT CANDIDATE h512_s8_a:") for o in ("CONFIRMED", "CONSISTENT"))
    assert all(word(outcome=o).startswith("DEFAULT CANDIDATE empyrean-1") for o in ("UNRESOLVED", "CONTRADICTED"))
    assert word(plain=(True, False)).startswith("DEFAULT CANDIDATE h512_s8_a, only where the vector module")
    for only_e in ({"rules": (True, False)}, {"accepted": yes | {f"default {H}": False}}, {"stronger": (True, False)}):  # the stronger network cannot be the default
        said, notes = decide(state(**only_e))
        assert said.startswith("DEFAULT CANDIDATE empyrean-1") and any("the one bundled network, if it completes" in n for n in notes) and LATER in notes, only_e
        assert word(upto=3, **{k: v for k, v in only_e.items() if k != "stronger"}) == "RUN stage 3"                   # failing a default rule does not stop the other question
    assert decide(state())[1][-1] == LATER
    assert word(ask=(E,), accepted=yes | {E: False}, outcome="UNRESOLVED") == "DEFAULT STAYS Classical" == word(accepted=yes | {f"default {E}": False, f"default {H}": False})
    assert word(rules=(False, False)) == "DEFAULT STAYS Classical" == word(stronger=(False, False))
    assert word(correct=(True, False, True)).startswith("STOP") and word(correct=(False, True, True)).startswith("STOP") and word(outcome=None).startswith("STOP")
    assert "nobody proved: aggregate" in decide(state(rest=("aggregate",)))[1][0]

    report = b'{"a": 1}'
    good = f"report {hashlib.sha256(report).hexdigest()}\nh512_s8_a accepted\ndefault empyrean-1 refused, too much\n"
    assert acceptances(good, report) == {H: True, f"default {E}": False}
    for text, data in ((good, b'{"a": 2}'), ("h512_s8_a accepted\nclassical accepted", report), (good + "default accepted", report), (good + "h512_s8_a maybe", report)):
        try:
            acceptances(text, data)
        except AssertionError:
            continue
        raise SystemExit(f"accepted: {text}")
    assert owner_on_correctness("h512_s8_a pass the mate was proved by hand\nclassical fault x\n") == {H: True, C: False}

    with tempfile.TemporaryDirectory() as folder:
        run = Path(folder)

        def put(name, text, why=None, owner=None):
            (run / name).mkdir(parents=True, exist_ok=True)
            for file, content in (("verdict.txt", text), ("cause.txt", why or ""), ("owner.txt", owner or "")):
                (run / name / file).write_text(content)
        for where in ("sprt-ops", "native/session-1", "stockfish-4_v0.10.0-h512-s8-a_1-ops"):
            for why, said in ((None, "not written down"), ("engine: reproduced", "released build"), ("unknown: looked for a day", "stays HELD until")):
                put(where, "HELD: a crash", why)
                assert said in read(run)["stop"], where
            for why, owner in (("outside: event 41 in the system log", None), ("unknown: looked for a day", "void: decided")):
                put(where, "HELD: a crash", why, owner)
                assert "stop" not in read(run)
            put(where, "VOID: the host was disturbed")
            assert not {"stop", "sprt", "native", "faulted"} & set(read(run))
            second = where[:-1] + "2" if where.startswith("native") else where.replace("-ops", "-2-ops")
            put(second, "VOID: the host was disturbed")
            assert "void as well" in read(run)["stop"]
            (run / second / "verdict.txt").unlink()
        put("stockfish-4_v0.10.0-h512-s8-a_1-ops", "HELD: a crash", "network: reproduced with this network alone")
        assert read(run)["faulted"] and "stop" not in read(run)
        put("sprt-2-ops", "H1: stronger")
        assert read(run)["sprt"] == "H1"

    with tempfile.TemporaryDirectory() as folder:  # the records of stages 1 and 2 as their scripts write them
        run = Path(folder)
        (run / "stage1/fresh").mkdir(parents=True)

        def stage1(fresh=(), rules=(True, True), severe=True, **files):
            for name, content in ({"registered": {"optional_level_pass": True}, "reports": {"status": "pass"}, "endgames_correctness": {"status": "pass"}, "endgames_empyrean_1": {"pass": True},
                                   "endgames_h512_s8_a": {"pass": True}, "threads_empyrean_1": {"pass": True}, "threads_h512_s8_a": {"pass": True}} | files).items():
                kind, _, rest = name.partition("_")
                rest = {"h512_s8_a": H, "empyrean_1": E}.get(rest, rest)
                (run / f"stage1/{kind}{'-' + rest if rest else ''}.json").write_text(json.dumps(content))
            (run / "stage1/fresh/verdict.json").write_text(json.dumps({n: {
                "correctness": {"status": dict(fresh).get(n, "pass")}, "pass_apart_from_correctness": dict(zip((E, H), rules)).get(n), "severe_for_the_network_question": {"pass": severe},
                "proved_moves_alone_reported_only": {"verdicts_that_change": []}} for n in (C, E, H)}))
            return read(run)["screening"]
        good = stage1()
        assert good["correct"] == {C: True, E: True, H: True} and good["optional_level"] and good["severe"] and good["rules"] == good["endgames"] == good["threads"] == {E: True, H: True}
        for word_, value in (("unresolved", None), ("fault", False)):
            for n in (C, E, H):
                assert stage1(fresh={n: word_})["correct"] == {C: True, E: True, H: True} | {n: value}
            for file in ("reports", "endgames_correctness"):
                assert stage1(**{file: {"status": word_}})["correct"] == {C: True, E: True, H: value}, file
        assert stage1(fresh={H: "unresolved"}, reports={"status": "fault"})["correct"][H] is False
        for file in ("endgames_h512_s8_a", "threads_h512_s8_a", "registered"):
            assert not stage1(**{file: {"pass": False, "optional_level_pass": False}})["optional_level"], file
        assert stage1(endgames_empyrean_1={"pass": False})["endgames"] == {E: False, H: True} and stage1(threads_empyrean_1={"pass": False})["threads"] == {E: False, H: True}
        assert not stage1(severe=False)["severe"] and stage1(rules=(True, False))["rules"] == {E: True, H: False}
        stage1(fresh={H: "unresolved"})
        for text, value in ((f"{H} pass proved by hand", True), (f"{H} fault reproduced by hand", False)):
            (run / "stage1/owner.txt").write_text(text)
            assert read(run)["screening"]["correct"][H] is value
        for fresh in ({}, {H: "fault"}):  # the owner takes back nothing that the evidence has settled
            try:
                stage1(fresh=fresh)
            except AssertionError:
                continue
            raise SystemExit("owner.txt went over settled evidence")
        (run / "stage1/owner.txt").unlink()
        # A part of h512_s8_a without its end: nothing goes on, unless the written cause is a fault of that network.
        for name in ("registered", "reports", "endgames-correctness", f"endgames-{H}", f"threads-{H}"):
            stage1()
            (run / f"stage1/{name}.json").unlink()
            restart = run / "stage1/restart-part"
            restart.mkdir()
            for why, said in ((None, "RUN stage 1"), ("unknown", "RUN stage 1"), ("outside: event 41", "RUN stage 1"), ("engine: reproduced", "STOP: stage 1 showed a fault"), ("network: reproduced", "RUN stage 2")):
                (restart / "cause.txt").write_text(why or "")
                step, notes = decide(read(run))
                assert step.startswith(said) and (why != "network: reproduced" or "h512_s8_a failed the screening" in notes[0] or "showed a fault of h512_s8_a" in notes[0]), (name, why, step)
            (restart / "cause.txt").unlink()
            restart.rmdir()
        (run / f"stage1/endgames-{E}.json").unlink()
        assert "screening" not in read(run)
        stage1()

        def session(k, text, why=""):
            (run / f"native/session-{k}").mkdir(parents=True, exist_ok=True)
            (run / f"native/session-{k}/verdict.txt").write_text(text)
            (run / f"native/session-{k}/cause.txt").write_text(why)
        session(1, "HELD: a step failed", "network: reproduced")
        assert decide(read(run))[0] == "RUN stage 2"
        session(2, "PASS: x")
        (run / "native/session-2/report.json").write_text(json.dumps({"pass": {E: True, H: True}, "pass_plain": {E: True, H: True}, "acceptance": {}}))
        digest = hashlib.sha256((run / "native/session-2/report.json").read_bytes()).hexdigest()
        (run / "native/acceptance.txt").write_text(f"report {digest}\ndefault {E} accepted\ndefault {H} accepted\n")
        assert decide(read(run))[0] == "RUN stage 4 without h512_s8_a"                                               # the good second session does not take the fault back
        session(1, "VOID: the host was disturbed")
        assert decide(read(run))[0] == "RUN stage 3"
        (run / "native/acceptance.txt").write_text(f"report {digest}\ndefault {E} accepted\ndefault {H} accepted\n{H} refused\n")
        assert decide(read(run))[0] == "RUN stage 4 without h512_s8_a"                                               # a refusal counts although nothing was asked
    for part in ("endgames", "threads"):
        s = state(outcome="UNRESOLVED")
        s["screening"][part] = {E: False, H: True}
        assert decide(s)[0] == "DEFAULT STAYS Classical", part
    print("known answers ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    elif len(sys.argv) == 2 and (Path(sys.argv[1]) / "REHEARSAL").exists():
        print("REHEARSAL: nothing in this folder decides anything")
    elif len(sys.argv) == 2:
        step, said = decide(read(Path(sys.argv[1])))
        print("\n".join([step, *(f"- {n}" for n in said)]))
    else:
        raise SystemExit(__doc__)
