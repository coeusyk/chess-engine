"""Openings, order and verdicts of the two match stages: h512_s8_a against Empyrean I, and the external campaign.

    python3 matches.py openings BOOK.epd OUT_DIR            the opening file of every block and openings.json. Plays nothing
    python3 matches.py blocks with|without                  the blocks in playing order, with or without h512_s8_a:  NAME PROFILE OPPONENT GAMES FILE
    python3 matches.py equal RUN_DIR                        do the compared sides differ in the evaluator alone? From the prepared arguments
    python3 matches.py sprt RUN_DIR NAME                    verdict of the match between the two networks, after adjudication.json and evaluator.txt exist
    python3 matches.py block RUN_DIR NAME                   is this external block valid? No score is shown
    python3 matches.py external RUN_DIR with|without        the campaign, when every block is valid
    python3 matches.py replay OPS_DIR                       exit 0 when the written cause of a HELD run allows its repetition
    python3 matches.py second-session SESSION_DIR           the same for the native session
    python3 matches.py rates                                how often each outcome of the network comparison is reached
    python3 matches.py check                                known answers, needs no engine

Exit status: 0 a verdict, 3 none (HELD or VOID). A word is printed first:
  VOID  a failure outside Vex that is demonstrated: the host record shows a disturbance, or the log names the opponent as the side that crashed or had too many faults.
        Nothing counts, and the run is repeated once, with the spare seed or the same openings
  HELD  everything else that is no result: a crash, stall or illegal move of Vex, a run that ended early, files that changed, a check of the players that did not pass, no
        host record, and on a quiet host too many losses of Vex on time. A disturbed host explains lost time and nothing else. HELD is never repeated by itself. The cause is
        looked for and written to NAME-ops/cause.txt, one word and then the evidence:
          network   a fault of h512_s8_a. Its assessment ends
          engine    a fault of the released build. The batch stops
          outside   a demonstrated failure of host, runner or files, with the evidence behind the word. The run becomes VOID
          unknown   the run stays HELD
        Only the owner can decide an unknown cause, in NAME-ops/owner.txt: network, engine or void, and the reason behind the word

The opening book is pinned. An opening belongs to one opponent only, and both networks play the same ones against it. Blocks of the two networks alternate as A B B A,
so a slow drift of the host falls on both. Classical plays the first 50 openings of chess22k's first block, which gives all three evaluators one opponent in common.

The comparison of the networks is the mean over the three opponents, with equal weight, of the difference in points per game on the same opening (both colours).
  CONFIRMED     the two-sided 95 percent interval lies above 0
  CONTRADICTED  it lies below 0
  CONSISTENT    neither, and the one-sided 95 percent lower limit is above -0.03 points per game (about 20 Elo near an even score)
  UNRESOLVED    everything else
"""
import hashlib
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[3] / "tools"
BOOK_SHA256 = "2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347"
SALT = "default-network-external-20270101 "
OPPONENTS = ("chess22k-1.14", "stockfish-4", "stockfish-8")
CLASSICAL, EMPYREAN, H512 = "v0.10.0-classical", "v0.10.0-empyrean-1", "v0.10.0-h512-s8-a"
PER_BLOCK, SHARED = 75, 50  # openings, each played with both colours
MARGIN, MAX_FAULTS, SPRT_GAMES, SPRT_LATE = 0.03, 3, 8_000, 10
REHEARSAL = {"rehearsal-match": 24, "rehearsal-stop": 8_000, "rehearsal-block": 12}  # games of launch_rehearsal.ps1. They test the tooling and count nowhere
T49 = 2.0096  # two-sided 95 percent for 50 openings
FATAL = re.compile(r"disconnects|connection stalls|illegal move")


def blocks(with_h512):
    """(name, profile, opponent, games, opening file) in playing order."""
    out = []
    for k, opponent in enumerate(OPPONENTS):
        first, second = (EMPYREAN, H512) if k % 2 == 0 else (H512, EMPYREAN)
        for profile, half in ((first, 1), (second, 1), (second, 2), (first, 2)):
            if with_h512 or profile == EMPYREAN:
                out.append((f"{opponent}_{profile}_{half}", profile, opponent, 2 * PER_BLOCK, f"{opponent}-{half}.epd"))
        if k == 0:
            out.append((f"{opponent}_{CLASSICAL}", CLASSICAL, opponent, 2 * SHARED, f"{opponent}-classical.epd"))
    return out + [(f"carballo-1.8_{CLASSICAL}", CLASSICAL, "carballo-1.8", 2 * SHARED, "carballo-1.8.epd")]


def openings(book, out):
    data, out = Path(book).read_bytes(), Path(out)
    assert hashlib.sha256(data).hexdigest() == BOOK_SHA256, "not the pinned book"
    lines = [x for x in data.decode().splitlines() if x.strip()]
    chosen, seen = [], set()
    for line in sorted(lines, key=lambda x: hashlib.sha256((SALT + x).encode()).hexdigest()):
        place = " ".join(line.split()[:4])
        if place not in seen:
            seen.add(place)
            chosen.append(line)
    files, at = {}, 0
    for opponent in OPPONENTS:
        for half in (1, 2):
            files[f"{opponent}-{half}.epd"] = chosen[at:at + PER_BLOCK]
            at += PER_BLOCK
    files["chess22k-1.14-classical.epd"] = files["chess22k-1.14-1.epd"][:SHARED]
    files["carballo-1.8.epd"] = chosen[at:at + SHARED]
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"book_sha256": BOOK_SHA256, "salt": SALT, "openings_in_all": at + SHARED, "files": {}}
    for name, rows in files.items():
        text = "\n".join(rows) + "\n"
        (out / name).write_bytes(text.encode())
        manifest["files"][name] = {"openings": len(rows), "sha256": hashlib.sha256(text.encode()).hexdigest()}
    (out / "openings.json").write_bytes((json.dumps(manifest, indent=1) + "\n").encode())
    print(json.dumps(manifest, indent=1))


def parts(run, name):
    """(tokens of the first engine, of the second, and the rest) of the prepared arguments."""
    a = json.loads((run / name / "arguments.json").read_text(encoding="utf-8-sig"))["Arguments"]
    first, second = (i for i, x in enumerate(a) if x == "-engine")
    end = a.index("-each")
    return a[first:second], a[second:end], a[end:]


def equal(run):
    """The sides that are compared differ in the evaluator and in nothing else, by the prepared arguments of every match."""
    evaluator = lambda x: x.startswith(("option.EvalType=", "option.EvalFile=", "option.StrictNnue="))  # noqa: E731
    output = lambda rest: [x for x in rest if not x.endswith(".pgn")]  # noqa: E731
    new, old, rest = parts(run, "sprt")
    left = [[x for x in side if not x.startswith(("name=", "option.EvalFile="))] for side in (new, old)]
    assert left[0] == left[1] and new.count("option.EvalType=NNUE") == old.count("option.EvalType=NNUE") == 1, "the two sides of the match differ in more than the network"
    spare = parts(run, "sprt-2")
    seed = lambda r: [x for i, x in enumerate(output(r)) if output(r)[i - 1] != "-srand"]  # noqa: E731
    assert (new, old, seed(rest)) == (spare[0], spare[1], seed(spare[2])), "the repetition is another match"
    seen, vex, control = {}, set(), set()
    for name, _, opponent, _, file in blocks(True):
        a, b, rest = parts(run, name)
        c = parts(run, f"{name}-2")
        assert (a, b, output(rest)) == (c[0], c[1], output(c[2])), f"the repetition of {name} is another block"
        vex.add(tuple(x for x in a if not evaluator(x)))
        assert seen.setdefault((opponent, file), (b, output(rest))) == (b, output(rest)), f"{name}: another opponent, opening file or condition"
        control.add(tuple(x for i, x in enumerate(output(rest)) if not x.startswith("file=") and output(rest)[i - 1] != "-games"))
    assert len(vex) == 1 and len(control) == 1, "the blocks differ in more than evaluator, opponent, openings and number of games"
    print(f"equal: the match differs in EvalFile only, {len(blocks(True))} blocks differ in the evaluator of Vex, the opponent, its openings and the number of games only")
    print(" ".join(x for x in new if not x.startswith(("cmd=", "dir=", "arg=", "-engine", "proto"))), "|", " ".join(seed(parts(run, "sprt")[2])[:20]))


def validation():
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import match_validation
    return match_validation


def host(ops):
    """The record of quiet_host.py, or None when there is none that can be read."""
    try:
        return json.loads((ops / "host.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def disturbed(ops):
    return not host(ops)["valid"]


def ended(run, name):
    m, ops = run / name, run / f"{name}-ops"
    code = (ops / "exit.txt").read_text().strip() if (ops / "exit.txt").exists() else None
    assert code is not None, f"{name} has not ended"
    log = (m / "match.log").read_text(encoding="utf-8", errors="replace") if (m / "match.log").exists() else ""
    return m, ops, code, log


def cause(ops):
    """Why a run is HELD: None (not written down yet), network, engine, outside, unknown, or void (the owner's word). The owner's word goes first. It settles a cause that
    is not known, so "void" cannot take back a fault that is written down."""
    first = (ops / "cause.txt").read_text().split()[:1] if (ops / "cause.txt").exists() else []
    found = first[0].strip(":,.").lower() if first else None
    owner = (ops / "owner.txt").read_text().split()[:1] if (ops / "owner.txt").exists() else []
    assert not (owner and owner[0].strip(":,.").lower() == "void" and found in ("network", "engine")), f"{ops}: owner.txt says void, and cause.txt names a fault ({found})"
    for file, words in ((ops / "owner.txt", ("network", "engine", "void")), (ops / "cause.txt", ("network", "engine", "outside", "unknown"))):
        text = file.read_text().split() if file.exists() else []
        if text:
            word = text[0].strip(":,.").lower()
            assert word in words, f"{file}: the first word has to be one of {', '.join(words)}"
            assert word == "unknown" or len(text) > 1, f"{file}: the evidence or the reason is missing behind '{word}'"
            return word
    return None


def replay(ops):
    return cause(ops) in ("outside", "void")


def second_session(session):
    """May the native session be measured again? session is the folder of the first one. Without a verdict.txt it was killed."""
    word = (session / "verdict.txt").read_text().split(":")[0] if (session / "verdict.txt").exists() else "HELD"
    return word == "VOID" or word == "HELD" and (replay(session) or cause(session) == "network")


def held(ops, text):
    return f"{'VOID' if replay(ops) else 'HELD'}: {text}. Cause: {cause(ops) or 'not written down yet'}"


def broken(m, ops, code):
    """What makes a run no evidence whatever its games say. No state of the host explains any of it."""
    files = {f: hashlib.sha256((m / f).read_bytes()).hexdigest() for f in ("match.log", "match.pgn") if (m / f).exists()}
    kept = dict(x.split()[::-1] for x in (ops / "evidence.sha256").read_text().splitlines()) if (ops / "evidence.sha256").exists() else {}
    if len(files) < 2:
        return f"the log or the PGN is missing (runner exit {code})"
    if files != kept:
        return "the log or the PGN is not the one that the match left"
    if (ops / "changed.txt").exists():
        return "the run folder changed during the match"
    if not (ops / "evaluator.txt").exists() or "evaluator check: PASS" not in (ops / "evaluator.txt").read_text():
        return "the check of who played has not passed"
    return None if host(ops) else "there is no host record"


def sprt(run, name, games=None):
    m, ops, code, log = ended(run, name)
    fatal, late, games = [x for x in log.splitlines() if FATAL.search(x)], log.count("loses on time"), games or SPRT_GAMES
    if fatal:
        return 3, held(ops, f"{len(fatal)} crash, stall or illegal move lines: " + " | ".join(fatal[:3]))
    if why := broken(m, ops, code):
        return 3, held(ops, why)
    mv, files = validation(), (str(m / "match.log"), str(m / "match.pgn"))
    state = mv.classify_files(*files, expected_games=games, sprt=True, max_unterminated=6)
    stopped = not state.success and (ops / "stop-requested.txt").exists()  # by watch.sh, at the limit of time or after too many losses on time
    if stopped:
        state = mv.classify_files(*files, expected_games=games, sprt=True, max_unterminated=6, stop_requested=True)
    if state.state == mv.INVALID_EVIDENCE or not state.success and not stopped:
        return 3, held(ops, f"the match is not complete ({state.state}, runner exit {code}). {'; '.join(state.reasons)}")
    if disturbed(ops):
        return 3, "VOID: the host was disturbed"
    if late > SPRT_LATE:
        return 3, held(ops, f"{late} losses on time on a quiet host")
    if stopped:
        return 0, "UNDECIDED: the limit of time was reached without a bound. Empyrean I stays"
    if not (ops / "adjudication.json").exists():
        return 3, held(ops, "the adjudication check gave no result")
    answer = json.loads((ops / "adjudication.json").read_text())
    assert answer["alpha"] == 0.05 and answer["games"] == state.games, "adjudication.json is not from this match"
    return 0, {"accepted": "H1: h512_s8_a is stronger than Empyrean I at 5+0.05. It is the replacement candidate",
               "rejected": "H0: a gain of 10 Elo is rejected. Empyrean I stays"}.get(
                   answer["verdict"], "UNDECIDED: no demonstrated gain. Empyrean I stays") + f". {json.dumps({k: answer[k] for k in ('games', 'wld_recorded', 'llr_recorded', 'llr_corrected', 'verdict')})}"


def block(run, name, games, opponent):
    """('ok', games of the PGN), or (HELD or VOID, reason). Losses on time are results and count, up to the limit of faults. A crash or stall of the opponent leaves a game
    without a result, so a single one makes the block void. The log names the side, so that failure is demonstrated."""
    m, ops, code, log = ended(run, name)
    mv = validation()
    lines = [x for x in log.splitlines() if FATAL.search(x)]
    own, other = Counter(), Counter()
    late = re.compile(r"^Finished game \d+ \((\S+) vs (\S+)\): \S+ \{(White|Black) (.*)\}$")
    for x in map(late.match, log.splitlines()):
        if x and re.search(r"loses on time|disconnects|connection stalls|illegal move", x[4]):
            (own if (x[1] if x[3] == "White" else x[2]) == "Vex" else other)["late" if "time" in x[4] else "fatal"] += 1
    said = f"{name}: Vex {dict(own)}, opponent {dict(other)}, {len(lines)} lines with a crash, stall or illegal move"
    hold = lambda text: tuple(held(ops, text).split(": ", 1))  # noqa: E731
    if own["fatal"] or len(lines) != own["fatal"] + other["fatal"]:
        return hold(said)
    if why := broken(m, ops, code):
        return hold(f"{name}: {why}")
    state = mv.classify_files(str(m / "match.log"), str(m / "match.pgn"), expected_games=games, max_unterminated=6)
    complete = state.state == mv.COMPLETE_CAP and state.complete_pairs == games // 2
    # A crash of the opponent takes the result of its own game away. Only that many games may be missing for it.
    crashes = sum(bool(re.search(r"disconnects|connection stalls", x)) for x in lines)
    if not complete and not (crashes and state.closed and state.state != mv.INVALID_EVIDENCE and state.abandoned == crashes and state.games + state.unterminated == games):
        return hold(f"{name}: not complete ({state.state}, runner exit {code}). {'; '.join(state.reasons)}")
    if crashes or sum(other.values()) > MAX_FAULTS:
        return "VOID", f"{name}: the opponent had {dict(other)}"
    if disturbed(ops):
        return "VOID", f"{name}: the host was disturbed"
    if own["late"] > MAX_FAULTS:
        return hold(said)
    played = mv.parse_pgn((m / "match.pgn").read_text(encoding="utf-8", errors="replace"))
    assert all({g.white, g.black} == {"Vex", opponent} for g in played)
    return "ok", played


def pair_points(games):
    """{opening: points of Vex per game over both colours}"""
    by = defaultdict(list)
    for g in games:
        white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[g.result]
        by[g.opening].append(white if g.white == "Vex" else 1.0 - white)
    assert all(len(v) == 2 for v in by.values()), "an opening was not played with both colours"
    return {k: sum(v) / 2 for k, v in by.items()}


def moments(values):
    n, mean = len(values), sum(values) / len(values)
    return n, mean, math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1) / n)


def elo(score):
    return None if not 0 < score < 1 else round(-400 * math.log10(1 / score - 1), 1)


def outcome(mean, se):
    if mean - 1.96 * se > 0:
        return "CONFIRMED"
    if mean + 1.96 * se < 0:
        return "CONTRADICTED"
    return "CONSISTENT" if mean - 1.645 * se > -MARGIN else "UNRESOLVED"


def campaign(points):
    """points: {(profile, opponent): {opening: points}}. The report of the whole campaign."""
    pairings = {}
    for (profile, opponent), p in points.items():
        n, mean, se = moments(list(p.values()))
        z = T49 if n == SHARED else 1.96
        low, high = max(0.0, mean - z * se), min(1.0, mean + z * se)
        pairings[f"{profile} against {opponent}"] = {"games": 2 * n, "score": round(mean, 4), "score_95": [round(low, 4), round(high, 4)],
                                                     "elo_difference": elo(mean), "elo_difference_95": [elo(low), elo(high)]}
    out = {"released_configurations": {k: v for k, v in pairings.items() if not k.startswith(H512)}}

    def difference(a, b, opponent):
        x, y = points[a, opponent], points[b, opponent]
        assert set(y) <= set(x) if b == CLASSICAL else set(x) == set(y), f"{a} and {b} did not play the same openings against {opponent}"
        return moments([x[o] - y[o] for o in y])
    out["network_against_classical_on_the_same_50_openings"] = {}
    for profile in (EMPYREAN, H512):
        if (profile, OPPONENTS[0]) in points:
            n, mean, se = difference(profile, CLASSICAL, OPPONENTS[0])
            out["network_against_classical_on_the_same_50_openings"][profile] = {
                "difference": round(mean, 4), "interval_95": [round(mean - T49 * se, 4), round(mean + T49 * se, 4)], "stronger": mean - T49 * se > 0}
    if (H512, OPPONENTS[0]) in points:
        parts = {o: difference(H512, EMPYREAN, o) for o in OPPONENTS}
        mean, se = sum(p[1] for p in parts.values()) / 3, math.sqrt(sum(p[2] ** 2 for p in parts.values())) / 3
        out["experimental_h512_s8_a"] = {
            "pairings": {k: v for k, v in pairings.items() if k.startswith(H512)},
            "by_opponent_reported_only": {o: {"difference": round(m, 4), "se": round(s, 4)} for o, (_, m, s) in parts.items()},
            "difference": round(mean, 4), "se": round(se, 4), "interval_95": [round(mean - 1.96 * se, 4), round(mean + 1.96 * se, 4)],
            "one_sided_lower_95": round(mean - 1.645 * se, 4), "outcome": outcome(mean, se)}
    return out


def external(run, with_h512):
    points, bad = defaultdict(dict), []
    for name, profile, opponent, games, _ in blocks(with_h512):
        # A block that was void and repeated has the repetition in NAME-2, and only that one counts.
        chosen = f"{name}-2" if (run / f"{name}-2" / "match.log").exists() else name  # a repetition that was refused before its start is none
        assert chosen == name or block(run, name, games, opponent)[0] == "VOID", f"{name} was repeated and was not void"
        state, what = block(run, chosen, games, opponent)
        if state != "ok":
            bad.append(f"{state}: {what}")
            continue
        new = pair_points(what)
        assert not set(new) & set(points[profile, opponent]), "an opening was played in two blocks"
        points[profile, opponent].update(new)
    return (3, "\n".join(bad)) if bad else (0, json.dumps(campaign(points), indent=1))


def rates():
    # 0.37 is the spread of the paired difference for each opening in December, pooled over two opponents (0.31 and 0.41).
    for sd in (0.31, 0.37, 0.41):
        se = sd / math.sqrt(450)
        print(f"spread {sd}: standard error {se:.4f} points, two-sided interval +-{1.96 * se:.4f}")
        random.seed(1)
        for true in (-0.03, -0.015, 0.0, 0.015, 0.03, 0.045, 0.06):
            c = Counter(outcome(random.gauss(true, se), se) for _ in range(40_000))
            print(f"  true {true:+.3f}: " + "  ".join(f"{k} {c[k] / 40_000:.3f}" for k in ("CONFIRMED", "CONSISTENT", "UNRESOLVED", "CONTRADICTED")))


def check():
    both, alone = blocks(True), blocks(False)
    assert sum(b[3] for b in both) == 2_000 and sum(b[3] for b in alone) == 1_100 and len({b[0] for b in both}) == 14
    played = Counter((b[1], b[2]) for b in both for _ in range(b[3]))
    assert all(played[p, o] == 300 for p in (EMPYREAN, H512) for o in OPPONENTS) and played[CLASSICAL, "chess22k-1.14"] == played[CLASSICAL, "carballo-1.8"] == 100
    assert [b[1] for b in both if b[2] == "stockfish-4"] == [H512, EMPYREAN, EMPYREAN, H512]
    for o in OPPONENTS:  # both networks get the same files
        assert len({tuple(sorted(b[4] for b in both if b[1:3] == (p, o))) for p in (EMPYREAN, H512)}) == 1
    assert [outcome(*x) for x in ((.04, .017), (.0, .017), (-.01, .017), (-.04, .017))] == ["CONFIRMED", "CONSISTENT", "UNRESOLVED", "CONTRADICTED"]
    points = {}
    for o in OPPONENTS:
        points[EMPYREAN, o] = {i: (i % 3) / 2 for i in range(150)}
        points[H512, o] = {i: min(1.0, (i % 3) / 2 + 0.25 * (i % 2)) for i in range(150)}
    points[CLASSICAL, OPPONENTS[0]] = {i: 0.0 if i % 5 else 0.5 for i in range(50)}
    points[CLASSICAL, "carballo-1.8"] = {i: 0.5 + 0.25 * (i % 2) for i in range(50)}
    r = campaign(points)
    direct = sum(points[H512, o][i] - points[EMPYREAN, o][i] for o in OPPONENTS for i in range(150)) / 450
    assert abs(r["experimental_h512_s8_a"]["difference"] - direct) < 1e-4 and r["experimental_h512_s8_a"]["outcome"] == "CONFIRMED"
    assert r["network_against_classical_on_the_same_50_openings"][EMPYREAN]["stronger"] and not any(H512 in k for k in r["released_configurations"])
    assert "experimental_h512_s8_a" not in campaign({k: v for k, v in points.items() if k[0] != H512})
    print("known answers ok")


def main():
    what, *a = sys.argv[1:] or [""]
    if what == "openings":
        return openings(*a)
    if what == "blocks":
        return print("\n".join(" ".join(map(str, b)) for b in blocks({"with": True, "without": False}[a[0]])))
    if what == "equal":
        return equal(Path(a[0]))
    if what == "replay":
        sys.exit(0 if replay(Path(a[0])) else 3)
    if what == "second-session":
        sys.exit(0 if second_session(Path(a[0])) else 3)
    if what in ("rates", "check"):
        return {"rates": rates, "check": check}[what]()
    if what == "sprt":
        code, text = sprt(Path(a[0]), a[1], REHEARSAL.get(a[1]))
    elif what == "block":
        games, opponent = (REHEARSAL[a[1]], "carballo-1.8") if a[1] in REHEARSAL else next((b[3], b[2]) for b in blocks(True) if b[0] == a[1].removesuffix("-2"))
        state, text = block(Path(a[0]), a[1], games, opponent)
        code, text = (0, f"{a[1]}: valid, {len(text)} games") if state == "ok" else (3, f"{state}: {text}")
    elif what == "external":
        code, text = external(Path(a[0]), {"with": True, "without": False}[a[1]])
    else:
        raise SystemExit(__doc__)
    print(text)
    sys.exit(code)


if __name__ == "__main__":
    main()
