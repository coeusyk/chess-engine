"""Plants one fault at a time in what Searcher does when a search is stopped around the mate verification, and reports
which interrupted tests fail.
   python3 interrupt_mutants.py OUT.txt [name ...]
Run from the repository root, on a commit that holds the tests of UnprovenMateScoreTest that stop every recorded node.
Nothing in the checkout is changed: develop and the checked out commit are unpacked into a temporary directory."""
import glob
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

DEVELOP = "a417664cbb9fcc1c828ae5528f7d7a8ea82a0dec"
BEFORE = "597af6df"  # this branch before those tests
PACKAGE = "engine-core/src/test/java/coeusyk/game/chess/core/search/"
SEARCHER = "engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java"
CLASS = "UnprovenMateScoreTest"
DRIVER = "anInterruptedVerificationStoresNothingAndRestoresTheState"
CONFIGURED = "aStopAtAnyEntryOfAnyRecordedNodeLeavesNothingBehind"
CONSTRUCTED = "aStopInAVerificationThatStartsWithNoMoveSearchedLeavesNothingBehind"
OFF = "aStopInsideAnyVerificationLeavesNothingBehindWithTheMateDistanceBoundsOff"

# column name, tree, test class, test method
COLUMNS = [
    ("develop test on develop", "develop", CLASS, DRIVER),
    ("develop test on candidate", "candidate", "UnprovenDevelopTest", DRIVER),
    ("branch test before", "candidate", "UnprovenBeforeTest", DRIVER),
    ("new cases, bounds off", "candidate", CLASS, OFF),
    ("new cases, as configured", "candidate", CLASS, CONFIGURED),
    ("constructed node, as configured", "candidate", CLASS, CONSTRUCTED),
    ("develop test, bounds off (kept)", "candidate", CLASS, DRIVER),
]

# Text of alphaBeta and quiescence that is the same on develop and on the candidate.
ABORT = """            if (aborted) {
                return bestScore == -INF ? alpha : bestScore;
            }
"""
UNMAKE = """            evaluator.onUnmake();
            board.unmakeMove();
            moveIndex++;

"""
SKIPPED = """                mateVerifications++;
                searchingSkipped = true;
"""
STORE_GUARD = "        if (!aborted && bestScore != -INF) {\n"
RAZOR = """            if (aborted) {
                if (ACCT) acctAbortReturns++;
                return alpha;
            }

            if (qScore <= alpha) {"""
ENTRY = """            aborted = true;
            if (ACCT) acctAbortReturns++;
            return alpha;
        }

        // Draw detection"""
QENTRY = """            aborted = true;
            return alpha;
        }
"""
QABORT_EVASION = """                if (aborted) {
                    return bestScore;
                }
"""
QABORT_CAPTURE = """            if (aborted) {
                return bestScore;
            }
"""
# The abort return after each of the two capture stages of quiescence, told apart by what follows it.
AFTER_A_CAPTURE = """            if (score > bestScore) {
                bestScore = score;
            }
            if (score > alpha) {
                alpha = score;
            }
            if (alpha >= beta) {
"""
QABORT_PIECE_CAPTURE = QABORT_CAPTURE + AFTER_A_CAPTURE + "                // Beta cutoff from non-pawn captures"
QABORT_PAWN_CAPTURE = QABORT_CAPTURE + AFTER_A_CAPTURE + "                break;"
QUNMAKE_EVASION = """                int score = -quiescence(board, -beta, -alpha, ply + 1, qPly + 1, shouldStopHard);
                evaluator.onUnmake();
"""
QUNMAKE_CAPTURE = """            int score = -quiescence(board, -beta, -alpha, ply + 1, qPly + 1, shouldStopHard);
            evaluator.onUnmake();
"""

# What the node claims when it leaves on an abort, and ways to keep it.
CLAIM = "(bestScore == -INF ? alpha : bestScore)"
CLAMPED = f"""Math.max(-CORRECTION_HISTORY_MAX,
                        correctionHistory[colorIdx][pawnKey] + {CLAIM} - staticEvalRaw)"""


def store(bound=f"resolveBound({CLAIM}, alphaOrig, beta)"):
    return f"transpositionTable.store(zobrist, bestMove, effectiveDepth, scoreToTT({CLAIM}, ply), {bound});"


LEARN = f"correctionHistory[colorIdx][pawnKey] = {CLAMPED};"


def on_abort(statement, condition=None):
    """Runs statement when the node leaves after an aborted child, after the move was taken back."""
    line = statement if condition is None else f"if ({condition}) {{ {statement} }}"
    return [(ABORT, ABORT.replace("                return", f"                {line}\n                return"), 1)]


def before_unmake(body, condition="aborted && searchingSkipped"):
    return [(UNMAKE, f"            if ({condition}) {{ {body} }}\n" + UNMAKE, 1)]


def at_start(statement):
    return [(SKIPPED, SKIPPED + f"                {statement}\n", 1)]


# name, list of (old, new, number of occurrences), meaning of a mutant that no test sees
MUTANTS = [
    ("none", [], None),
    # The abort after a child.
    ("abort after a child ignored", [(ABORT, "", 1)], None),
    ("abort after a child ignored in the skipped moves", [(ABORT, ABORT.replace("if (aborted)", "if (aborted && !searchingSkipped)"), 1)], None),
    ("abort after a quiescence child ignored", [(QABORT_EVASION, "", 1), (QABORT_CAPTURE, "", 2)], None),
    ("abort after a quiescence evasion ignored", [(QABORT_EVASION, "", 1)], None),
    ("abort after a quiescence capture ignored",
     [(QABORT_PIECE_CAPTURE, QABORT_PIECE_CAPTURE[len(QABORT_CAPTURE):], 1)],
     "the recorded searches do not reach the difference"),
    ("abort after a quiescence pawn capture ignored",
     [(QABORT_PAWN_CAPTURE, QABORT_PAWN_CAPTURE[len(QABORT_CAPTURE):], 1)],
     "the recorded searches do not reach the difference"),
    ("aborted first pass goes on to the skipped moves", [(ABORT, """            if (aborted && !searchingSkipped && mustSearchSkippedMoves(skippedCount, bestScore, alpha)) {
                mi = moveCount - 1;
                continue;
            }
""" + ABORT, 1)],
     "no recorded search is stopped in its first pass with skipped moves waiting and a mated best score"),
    ("abort ignored in the skipped moves while no move was searched",
     [(ABORT, ABORT.replace("if (aborted)", "if (aborted && !(searchingSkipped && bestScore == -INF))"), 1)],
     "the one node that reaches this skips only captures, so the aborted child's return cuts off and only the returned"
     " value differs. With a quiet skipped move the cut off would store a killer, and no recorded node has that"),
    ("abort after razoring ignored", [(RAZOR, "            if (qScore <= alpha) {", 1)],
     "an aborted razoring quiescence on (alpha, alpha + 1) never returns above alpha, because a score above alpha ends it"
     " before another node is entered. The node returns at once either way and only the returned value differs"),
    # What is kept from the aborted node.
    ("claim stored on an abort in the skipped moves", on_abort(store(), "searchingSkipped"), None),
    ("claim stored as a lower bound", on_abort(store("TTBound.LOWER_BOUND"), "searchingSkipped"), None),
    ("claim stored as exact", on_abort(store("TTBound.EXACT"), "searchingSkipped"), None),
    ("claim stored on an abort with no move searched", on_abort(store(), "searchingSkipped && bestScore == -INF"), None),
    ("claim learned on an abort with no move searched", on_abort(LEARN, "searchingSkipped && bestScore == -INF"), None),
    ("score stored after an aborted child, in either pass", on_abort(store(), "bestScore != -INF"), None),
    ("correction history learns the claim on an abort in the skipped moves", on_abort(LEARN, "searchingSkipped"), None),
    ("correction history learns after an aborted child, in either pass", on_abort(LEARN), None),
    ("quiet history penalises the tried quiets on an abort in the skipped moves", on_abort(
        "for (int q = 0; q < quietsTriedCount; q++) quietHistory.penalize(board, quietsTriedAtPly[q], depth);",
        "searchingSkipped"), None),
    ("quiet history rewards the aborted move", on_abort("updateHistory(move, board, depth);"), None),
    ("aborted move stored as a killer", on_abort("storeKillerMove(ply, move);"), None),
    ("abort breaks out and the store and history ignore it", [
        (ABORT, ABORT.replace("return bestScore == -INF ? alpha : bestScore;", "break;"), 1),
        (STORE_GUARD, STORE_GUARD.replace("!aborted && ", ""), 1)], None),
    # State that is not put back.
    ("move not taken back on an abort in the skipped moves", before_unmake("return " + CLAIM + ";"), None),
    ("move not taken back on an abort with no move searched",
     before_unmake("return " + CLAIM + ";", "aborted && searchingSkipped && bestScore == -INF"), None),
    ("board not taken back, evaluator is", before_unmake("evaluator.onUnmake(); return " + CLAIM + ";"), None),
    ("evaluator not taken back, board is", before_unmake("board.unmakeMove(); return " + CLAIM + ";"), None),
    ("quiescence move not taken back on an abort", [
        (QUNMAKE_EVASION, QUNMAKE_EVASION.replace("                evaluator", "                if (aborted) return alpha;\n                evaluator"), 1),
        (QUNMAKE_CAPTURE, QUNMAKE_CAPTURE.replace("            evaluator", "            if (aborted) return alpha;\n            evaluator"), 2)], None),
    # The claim counts as verified before the skipped moves are searched.
    ("claim stored before the skipped moves are searched", at_start(store()), None),
    ("claim stored as a lower bound before the skipped moves are searched", at_start(store("TTBound.LOWER_BOUND")), None),
    ("claim learned before the skipped moves are searched", at_start(LEARN), None),
    # An abort in the verification taken for a withdrawn claim.
    ("aborted verification returns another score", on_abort("return alphaOrig;", "searchingSkipped"),
     "every caller tests the abort flag before it uses the score, so only the direct caller of a test sees the value"),
    ("abort flag cleared, claim kept as verified", [(ABORT, ABORT.replace(
        "                return", "                if (searchingSkipped) { aborted = false; break; }\n                return"), 1)], None),
    ("abort flag cleared, claim returned", on_abort("aborted = false;", "searchingSkipped"), None),
    ("aborted verification breaks out, store guard kept", [(ABORT, ABORT.replace(
        "return bestScore == -INF ? alpha : bestScore;", "break;"), 1)],
     "the store and the history stay behind the abort flag, so only the returned score differs, which callers discard"),
    ("store guard no longer tests the abort flag", [(STORE_GUARD, STORE_GUARD.replace("!aborted && ", ""), 1)],
     "every path with the flag set returns before the store, so the test of the flag is never the deciding one"),
    # The stop itself.
    ("stop does not set the abort flag", [(ENTRY, ENTRY.replace("            aborted = true;\n", ""), 1)], None),
    ("stop in quiescence does not set the abort flag", [(QENTRY, QENTRY.replace("            aborted = true;\n", ""), 1)], None),
    ("stopped node searches on", [(ENTRY, ENTRY.replace("            return alpha;\n", ""), 1)], None),
    ("stopped quiescence node searches on", [(QENTRY, QENTRY.replace("            return alpha;\n", ""), 1)], None),
]

# Assertion messages of the new cases that say what the stops reach. They are not invariants of a stopped search.
FLOORS = re.compile(r"only \d+ (nodes were stopped|stops fell)|no node starts its verification|"
                    r"the node searched a move before|no stop inside the node's own")


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def unpack(commit, target):
    target.mkdir()
    subprocess.run(["tar", "-x", "-C", str(target)], input=git("archive", commit), check=True)


def apply(text, changes, name):
    for old, new, occurrences in changes:
        assert text.count(old) == occurrences, f"{name}: {text.count(old)} occurrences of {old!r}"
        text = text.replace(old, new)
    return text


def verdict(column, case):
    """Returns the cell of the matrix and the line that explains it."""
    failure = case.find("failure")
    if failure is None:
        failure = case.find("error")
    if failure is None:
        return "-", "passes"
    message = (failure.get("message") or failure.get("type") or "").replace("\n", " ")
    # A check that fails inside the search arrives wrapped, with the position as its message and the check as its cause.
    cause = re.search(r"^Caused by: [\w.$]+: (.*)$", failure.text or "", re.MULTILINE)
    if cause:
        message = f"{cause.group(1)} (in the search of {message})"
    threshold = re.match(r"only (\d+) searches were stopped inside a verification", message)
    if threshold:
        # Develop's test fails on its threshold on the candidate without any fault, so that alone detects nothing there.
        cell = "-" if column == "develop test on candidate" else "count"
        return cell, f"threshold: {threshold.group(1)} stops inside a verification"
    if FLOORS.match(message):
        return "reach", message[:200]
    return "FAIL", message[:200]


def run(tree, selectors):
    reports = tree / "engine-core/target/surefire-reports"
    shutil.rmtree(reports, ignore_errors=True)
    for stale in tree.glob("engine-core/target/classes/coeusyk/game/chess/core/search/Searcher*.class"):
        stale.unlink()
    done = subprocess.run(
        ["mvn", "-B", "-q", "-o", "-pl", "engine-core", "test", f"-Dtest={','.join(selectors)}",
         "-Dsurefire.failIfNoSpecifiedTests=false", "-Dmaven.test.failure.ignore=true", "-Dsurefire.timeout=600"],
        cwd=tree, capture_output=True, text=True)
    cases = {}
    for path in glob.glob(str(reports / "TEST-*.xml")):
        for case in ET.parse(path).getroot().iter("testcase"):
            cases[case.get("classname").rsplit(".", 1)[-1], case.get("name")] = case
    if done.returncode or len(cases) != len(selectors):
        raise SystemExit(f"maven exit {done.returncode}, {len(cases)} of {len(selectors)} tests ran\n{done.stdout[-4000:]}")
    return cases


def main():
    out_path = pathlib.Path(sys.argv[1]).resolve()
    wanted = sys.argv[2:]
    with tempfile.TemporaryDirectory() as temporary:
        trees = {"develop": pathlib.Path(temporary, "develop"), "candidate": pathlib.Path(temporary, "candidate")}
        unpack(DEVELOP, trees["develop"])
        unpack("HEAD", trees["candidate"])
        for name, commit in [("UnprovenDevelopTest", DEVELOP), ("UnprovenBeforeTest", BEFORE)]:
            source = git("show", f"{commit}:{PACKAGE}{CLASS}.java").decode()
            (trees["candidate"] / f"{PACKAGE}{name}.java").write_text(source.replace(CLASS, name))
        originals = {tree: (path / SEARCHER).read_text() for tree, path in trees.items()}
        matrix = []
        with open(out_path, "w") as out:
            def say(line):
                print(line, flush=True)
                out.write(line + "\n")
                out.flush()

            say(f"candidate {git('rev-parse', '--short=8', 'HEAD').decode().strip()}, develop {DEVELOP[:8]}, "
                f"branch test before {BEFORE}")
            for name, changes, unseen in MUTANTS:
                if wanted and name not in wanted:
                    continue
                cases = {}
                for tree, path in trees.items():
                    (path / SEARCHER).write_text(apply(originals[tree], changes, name))
                    selected = [(cls, method) for _, t, cls, method in COLUMNS if t == tree]
                    found = run(path, [f"{cls}#{method}" for cls, method in selected])
                    cases.update({(tree, cls, method): found[cls, method] for cls, method in selected})
                say(f"MUTANT {name}")
                row = []
                for column, tree, cls, method in COLUMNS:
                    cell, why = verdict(column, cases[tree, cls, method])
                    row.append(cell)
                    say(f"    {column}: {cell}: {why}")
                matrix.append((name, row, unseen))
            say("")
            say("FAIL: an assertion on what a stopped search leaves behind, or on the claim, fails.")
            say("count: develop's test stops short of its threshold of stops inside a verification.")
            say("reach: a new case reaches too few verifications, or not the kind it is for.")
            say("-: the test passes. For develop's test on the candidate, also: only its threshold fails, as without a fault.")
            say("mutant | " + " | ".join(column for column, *_ in COLUMNS))
            for name, row, _ in matrix:
                say(f"{name} | " + " | ".join(row))
            say("")
            say("Faults on which each column fails, of " + str(len(matrix) - 1) + ", an assertion only:")
            names = [column for column, *_ in COLUMNS]
            seen = {column: {name for name, row, _ in matrix if row[i] == "FAIL"} for i, column in enumerate(names)}
            for column in names:
                say(f"    {column}: {len(seen[column])}")
            configured = seen["new cases, as configured"] | seen["constructed node, as configured"]
            say(f"    both new cases that run as configured, together: {len(configured)}")
            for title, missed in [
                    ("Develop's test fails on these and the cases as configured do not",
                     seen["develop test on develop"] - configured),
                    ("The case with the bounds off fails on these and the cases as configured do not",
                     seen["new cases, bounds off"] - configured),
                    ("The cases as configured fail on these and the case with the bounds off does not",
                     configured - seen["new cases, bounds off"])]:
                say(f"{title}: {', '.join(sorted(missed)) or 'none'}")
            say("")
            say("Faults that no column reports, and why:")
            for name, row, unseen in matrix:
                if name != "none" and all(cell == "-" for cell in row):
                    say(f"{name}: {unseen or 'NO REASON RECORDED'}")


main()
