"""Controls for tools/mate_moves.py and tools/MateProver.java.

Each control plants something wrong (a false mate report, a move that does not mate, a proof with a hole, a draw that
has to be seen) and names the category or finding the tool has to give. The classes that run the prover need Java 21 and
the engine-uci jar; CI requires both with REQUIRE_JAVA_INTEGRATION=1, and python-chess with REQUIRE_PYTHON_CHESS=1."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

try:
    import mate_moves as mm
except ImportError as exc:  # python-chess
    if os.environ.get("REQUIRE_PYTHON_CHESS") == "1":
        raise
    raise unittest.SkipTest(f"python-chess is not installed ({exc})")

from pgn_pipeline.archive import resolve_engine_jar  # noqa: E402

# Three different moves mate at once, one move stalemates, g6h5 does neither.
ALTERNATIVES = "7k/8/5QK1/8/8/8/8/8 w - - 0 1"
# g2g7 mates at once and g2b7 in 2. From halfmove clock 98 the mating side reaches 100 before its second move, from 99
# the defender does after g2b7.
FIFTY = "7k/8/5K2/8/8/8/6Q1/8 w - - {} 80"
# e2f2 mates in 2 from NO_HISTORY. After SHUFFLE from BEFORE_SHUFFLE the placement is the same, and the only reply to
# e2f2 brings a third occurrence, with the mating side to move.
NO_HISTORY = "8/8/8/8/2R5/7k/4K3/8 w - - 6 5"
BEFORE_SHUFFLE = "8/8/8/8/2R5/8/5K1k/8 w - - 0 1"
SHUFFLE = "f2e2 h2h3 e2f2 h3h2 f2e2 h2h3"
# The same placement again, reached after the position e2f2 leads to has occurred twice: e2f2 itself draws.
AFTER_E2F2 = "8/8/8/8/2R5/7k/5K2/8 b - - 7 5"
TWICE = "h3h2 f2e2 h2h3 e2f2 h3h2 f2e2 h2h3"
# Black is mated in 2 whatever it plays, not in 1.
MATED = "1k6/8/1K6/8/8/8/8/7R b - - 0 1"
MATED_TREE = {"b8a8": ["h1h8", {}], "b8c8": ["h1d1", {"c8b8": ["d1d8", {}]}]}
# b8b7 mates in 2. Black's only reply is a pawn move, which resets the clock, so from 99 only the defender's own node
# is drawn.
PAWN_REPLY = "1Q6/8/8/8/8/K1p5/8/k7 w - - {} 1"
# A mate in at most 4 until the fifty-move rule reaches it. The same position turns up in a shallower and a deeper
# iteration with a different clock, so a table key without the clock carries a proof across and finds a mate.
CLOCK_IN_TABLE = "8/7k/1R6/6K1/8/8/8/8 w - - {} 1"
# a1a8 mates at once. g1f1 keeps a rook against a knight with no mate in 5, a1a7 gives the rook away.
ROOK = "7k/6pp/8/1n6/8/8/5PPP/R5K1 w - - 0 1"
# From ROOK these four moves come back to ROOK, its second occurrence.
ONCE_AGAIN = "g1f1 b5d4 f1g1 d4b5"
# Two rows of the known-mate screen that a build without the mate verification reports falsely.
NO_MATE_IN_4 = "2kr4/1bb5/8/1B3Q1p/5P2/2p1q3/2p3PP/5KR1 b - - 0 1"      # c8b8 mates in 5
MATE_BY_ANOTHER = "K1R5/1P1r1n2/1pR3N1/2p1p2r/1BpkBp1N/1bp2Q2/2P2P2/1n2b3 w - - 0 1"  # c6c5 mates in 3, g6f8 in 4
# A UCI engine that scores every position -350 for the side to move and logs what it is told.
STUB_JUDGE = """import sys
log = open(__file__ + ".log", "a")
for line in sys.stdin:
    line = line.strip()
    log.write(line + "\\n")
    log.flush()
    if line == "uci":
        print("id name Stub judge 1\\nuciok", flush=True)
    elif line == "isready":
        print("readyok", flush=True)
    elif line.startswith("go"):
        print("info depth 1 score cp -350 nodes 1 pv a1a1\\nbestmove a1a1", flush=True)
    elif line == "quit":
        break
"""


def row(ident, fen, move, label=None, mate=None, ev="classical", pv=None, moves=None):
    """A row as step1.py writes it. `mate` is the reported mate score."""
    out = {"id": ident, "eval": ev, "fen": fen, "mate": label, "bestmove": move, "kind": "cp" if mate is None else "mate",
           "value": 100 if mate is None else mate, "pv": [move] if pv is None else pv, "depth": 5, "nodes": 1000}
    if moves:
        out["moves"] = moves
    return out


def rows(*items):
    return {(r["eval"], r["id"]): r for r in items}


def compare(reference, candidate, ask, judge=None):
    return mm.compare({"reference": rows(*reference), "candidate": rows(*candidate)}, ask, judge)


def table(mates=None, refuted=None, shortest=mm.Verdict(1, 0)):
    """A stand-in prover: {move: Verdict}, the position's shortest mate, and a default for every other move."""
    def ask(queries):
        return {q: shortest if q.kind == "any" else (mates or {}).get(q.move, refuted or mm.Verdict(0, q.bound))
                for q in queries}
    return ask


YES, NO, UNKNOWN = mm.Verdict(1, 0), mm.Verdict(0, 5), mm.Verdict(0, 0)


def category(result, side, ident, ev="classical"):
    return result["evaluators"][ev]["results"][side][ident][0]


class Comparison(unittest.TestCase):
    """Categories and counts, with a stand-in for the prover and the judge."""

    def test_the_exact_sign_test(self):
        self.assertEqual(1.0, mm.sign_test(0, 0))
        self.assertEqual(1.0, mm.sign_test(3, 3))
        self.assertAlmostEqual(0.0923, mm.sign_test(3, 10), places=4)

    def test_a_proved_move_is_shortest_longer_or_unresolved_by_the_proved_distance_of_the_position(self):
        self.assertEqual("shortest", mm.classify(mm.Verdict(2, 1), 2, 2, 6))
        self.assertEqual("longer", mm.classify(mm.Verdict(3, 2), 2, 2, 6))
        self.assertEqual("longer", mm.classify(mm.Verdict(5, 4), 2, 4, 6))         # longer than a mate in 4 at most
        self.assertEqual("unresolved_shortest", mm.classify(mm.Verdict(4, 3), 2, 4, 6))
        self.assertEqual("unresolved_longer", mm.classify(mm.Verdict(0, 3), 2, 2, 6))
        self.assertEqual("unresolved_shortest", mm.classify(mm.Verdict(0, 1), 3, 3, 7))
        self.assertEqual("unproved", mm.classify(mm.Verdict(0, 6), 2, 2, 6))

    def test_a_tolerance_accepts_a_move_only_when_every_possible_shortest_distance_does(self):
        self.assertIs(False, mm.accepts(mm.Verdict(3, 2), 2, 2, 0))
        self.assertIs(True, mm.accepts(mm.Verdict(3, 2), 2, 2, 1))
        self.assertIsNone(mm.accepts(mm.Verdict(4, 3), 2, 4, 0))
        self.assertIs(False, mm.accepts(mm.Verdict(0, 4), 2, 4, 0))
        self.assertIsNone(mm.accepts(mm.Verdict(0, 3), 2, 4, 0))
        self.assertIsNone(mm.accepts(mm.Verdict(0, 6), 7, None, 0))

    def test_the_shortest_distance_is_proved_and_a_wrong_label_is_named(self):
        ref = [row("a", ALTERNATIVES, "f6d8", 2)]      # labelled 2, proved 1
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = compare(ref, ref, table({"f6d8": YES}))
            mm.show(result, None)
        self.assertEqual((1, 1), result["shortest"]["a"])
        self.assertIn("a: labelled mate in 2, proved mate in 1", out.getvalue())

    def test_an_unresolved_move_is_in_no_count_and_is_a_possible_loss(self):
        result = compare([row("a", ALTERNATIVES, "f6d8", 1)], [row("a", ALTERNATIVES, "f6f7", 1)],
                         table({"f6d8": YES, "f6f7": UNKNOWN}))
        primary = result["evaluators"]["classical"]["primary"]
        self.assertEqual(([], [], ["a"], ["a"]), (primary["lost"], primary["gained"], primary["unresolved"],
                                                  primary["to_resolve"]))
        self.assertEqual((0, 0, 0), (primary["reference"], primary["candidate"], primary["resolved"]))
        self.assertEqual((1, 0), primary["smallest"][1:] if primary["smallest"][1] else primary["largest"][1:])
        self.assertEqual("unresolved_shortest", category(result, "candidate", "a"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mm.show(result, None)
        self.assertIn("unresolved, candidate:", out.getvalue())

    def test_an_unresolved_shortest_distance_counts_no_proved_move_as_shortest(self):
        ref = [row("a", ALTERNATIVES, "f6d8", 3)]
        result = compare(ref, ref, table({"f6d8": mm.Verdict(3, 0)}, shortest=mm.Verdict(0, 1)))
        self.assertEqual("unresolved_shortest", category(result, "candidate", "a"))
        self.assertEqual((2, 3), result["shortest"]["a"])
        self.assertEqual(0, result["evaluators"]["classical"]["primary"]["candidate"])

    def test_the_verdict_is_undetermined_when_the_unresolved_pairs_can_change_it(self):
        pairs = {str(i): (True, False, False) for i in range(7)}
        pairs.update({str(i): (True, None, False) for i in range(7, 12)})
        out = mm.paired(pairs)
        self.assertGreater(out["p"], 0.01)
        self.assertLess(out["smallest"][0], 0.01)
        self.assertEqual("undetermined", out["verdict"])
        self.assertEqual("SIGNIFICANT NET LOSS", mm.paired({str(i): (True, False, False) for i in range(12)})["verdict"])
        self.assertEqual("significant net gain", mm.paired({str(i): (False, True, False) for i in range(12)})["verdict"])

    def test_the_p_range_covers_every_way_and_the_same_move_on_both_sides_turns_out_once(self):
        open_pairs = {str(i): (None, None, False) for i in range(12)}
        out = mm.paired(open_pairs)
        self.assertEqual(1.0, out["largest"][0])
        self.assertAlmostEqual(mm.sign_test(12, 0), out["smallest"][0])
        self.assertEqual("undetermined", out["verdict"])
        alike = mm.paired({i: (None, None, True) for i in open_pairs})
        self.assertEqual((1.0, 1.0, "no significant difference"),
                         (alike["smallest"][0], alike["largest"][0], alike["verdict"]))
        self.assertEqual([], alike["to_resolve"])

    def test_an_undetermined_primary_comparison_exits_unresolved(self):
        fens = [f"7k/8/5QK1/8/8/8/8/8 w - - 0 {n}" for n in range(1, 13)]
        ref = [row(str(n), fen, "f6d8", 1) for n, fen in enumerate(fens)]
        cand = [row(str(n), fen, "f6f7", 1) for n, fen in enumerate(fens)]
        self.assertEqual(3, mm.status(compare(ref, cand, table({"f6d8": YES, "f6f7": UNKNOWN}))))
        self.assertEqual(0, mm.status(compare(ref, cand, table({"f6d8": YES, "f6f7": NO}))))

    def test_a_winning_move_without_a_mate_is_judged_and_without_a_judge_it_is_not(self):
        ref, cand = [row("a", ROOK, "a1a8", 1)], [row("a", ROOK, "g1f1", 1)]
        ask = table({"a1a8": YES})
        result = compare(ref, cand, ask, lambda fen, history, move: mm.Score("cp", 400))
        self.assertEqual("winning", category(result, "candidate", "a"))
        self.assertEqual(["a"], result["evaluators"]["classical"]["primary"]["lost"])
        self.assertEqual("not_judged", category(compare(ref, cand, ask), "candidate", "a"))
        result = compare(ref, cand, ask, lambda fen, history, move: mm.Score("cp", 30))
        self.assertEqual("not_winning", category(result, "candidate", "a"))

    def test_the_winning_threshold_and_what_another_one_changes(self):
        self.assertTrue(mm.Score("cp", 200).winning())
        self.assertFalse(mm.Score("cp", 199).winning())
        self.assertTrue(mm.Score("mate", 7).winning())
        self.assertFalse(mm.Score("mate", -7).winning())
        result = compare([row("a", ROOK, "g1f1", 1)], [row("a", ROOK, "g1f1", 1)], table(),
                         lambda fen, history, move: mm.Score("cp", 250))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mm.show(result, "a stub")
        self.assertIn("winning at +500 instead of +200: reference 0 instead of 1", out.getvalue())

    def test_a_move_that_stalemates_is_not_winning_whatever_the_judge_would_say(self):
        ref = [row("a", ALTERNATIVES, "f6f7", 1)]
        result = compare(ref, ref, table(), lambda fen, history, move: self.fail("the judge was asked"))
        self.assertEqual("not_winning", category(result, "candidate", "a"))

    def test_an_illegal_move_blocks(self):
        result = compare([row("a", ALTERNATIVES, "f6d8", 1)], [row("a", ALTERNATIVES, "a1a2", 1)],
                         table({"f6d8": YES}))
        self.assertEqual(1, mm.status(result))
        self.assertIn("illegal move", result["findings"]["candidate"][0][2])
        self.assertEqual("illegal", category(result, "candidate", "a"))
        self.assertEqual(["a"], result["evaluators"]["classical"]["primary"]["lost"])

    def test_a_missing_move_blocks(self):
        broken = {"id": "a", "eval": "classical", "fen": ALTERNATIVES, "mate": 1, "error": "engine exited"}
        result = compare([row("a", ALTERNATIVES, "f6d8", 1)], [broken], table({"f6d8": YES}))
        self.assertEqual(1, mm.status(result))
        with self.assertRaisesRegex(mm.InvalidEvidence, "the reference has no move"):
            compare([broken], [row("a", ALTERNATIVES, "f6d8", 1)], table())

    def test_an_unresolved_mate_report_exits_unresolved_and_is_not_a_defect(self):
        claim = [row("a", ALTERNATIVES, "g6h5", mate=3)]
        result = compare(claim, claim, table(refuted=UNKNOWN))
        self.assertEqual(3, mm.status(result))
        self.assertEqual([], result["findings"]["candidate"])
        self.assertEqual(1, len(result["unresolved"]["candidate"]))

    def test_a_defect_of_the_reference_does_not_block_the_candidate(self):
        result = compare([row("a", ALTERNATIVES, "a1a2")], [row("a", ALTERNATIVES, "f6d8")], table())
        self.assertEqual(0, mm.status(result))
        self.assertEqual(1, len(result["findings"]["reference"]))

    def test_a_false_report_says_whether_the_reference_makes_it_too_and_blocks_either_way(self):
        false = row("a", ALTERNATIVES, "g6h5", 1, mate=1)
        for reference, answers, origin in (
                (false, {"g6h5": NO}, "inherited"),
                # Another move and another distance: still a false winning report on this position.
                (row("a", ALTERNATIVES, "f6a1", 1, mate=2), {"g6h5": NO, "f6a1": NO}, "inherited"),
                (row("a", ALTERNATIVES, "g6h5", 1), {"g6h5": NO}, "new"),
                # A true report, or a false report of being mated, is not the same defect.
                (row("a", ALTERNATIVES, "f6d8", 1, mate=1), {"g6h5": NO, "f6d8": YES}, "new"),
                (row("a", ALTERNATIVES, "g6h5", 1, mate=-1), {"g6h5": NO}, "new"),
                (row("a", ALTERNATIVES, "g6h5", 1, mate=0), {"g6h5": NO}, "new"),
                # The reference makes such a report and its proof ran out.
                (row("a", ALTERNATIVES, "f6a1", 1, mate=1), {"g6h5": NO, "f6a1": UNKNOWN}, "origin unresolved")):
            with self.subTest(origin=origin, reference=reference["bestmove"], mate=reference["value"]):
                result = compare([reference], [false], table(answers))
                reports = [o for o, (kind, _, _) in zip(result["origins"], result["findings"]["candidate"])
                           if kind == "report"]
                self.assertEqual([origin], reports)
                self.assertEqual(1, mm.status(result))
                self.assertEqual(len(result["findings"]["candidate"]), len(result["origins"]))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    mm.show(result, None)
                self.assertIn(f"BLOCKING, {mm.ORIGINS[origin]}: classical a move g6h5", out.getvalue())
                self.assertIn("BLOCKED by a finding in the candidate", out.getvalue())

    def test_a_false_report_on_the_same_position_with_the_other_evaluator_is_new(self):
        candidate = [row("a", ALTERNATIVES, "g6h5", 1, mate=1, ev=ev) for ev in ("classical", "nnue")]
        reference = [candidate[0], row("a", ALTERNATIVES, "g6h5", 1, ev="nnue")]
        result = compare(reference, candidate, table({"g6h5": NO}))
        got = {key[0]: o for o, (kind, key, _) in zip(result["origins"], result["findings"]["candidate"]) if kind == "report"}
        self.assertEqual({"classical": "inherited", "nnue": "new"}, got)

    def test_a_wrong_line_of_the_reference_does_not_make_a_false_report_inherited(self):
        reference = [row("a", ALTERNATIVES, "f6d8", 1, mate=1, pv=["f6f8"])]
        candidate = [row("a", ALTERNATIVES, "g6h5", 1, mate=-1)]
        result = compare(reference, candidate, table({"f6d8": YES}))
        self.assertEqual(["line"], [kind for kind, _, _ in result["findings"]["reference"]])
        self.assertIn(("new", "report"), [(o, kind) for o, (kind, _, _) in zip(result["origins"], result["findings"]["candidate"])])

    def test_mate_0_and_being_mated_are_two_defects(self):
        for reference, candidate in ((0, -1), (-1, 0)):
            result = compare([row("a", ALTERNATIVES, "g6h5", 1, mate=reference)], [row("a", ALTERNATIVES, "g6h5", 1, mate=candidate)], table())
            self.assertIn(("new", "report"), [(o, kind) for o, (kind, _, _) in zip(result["origins"], result["findings"]["candidate"])])

    def test_no_move_is_not_inherited_from_an_illegal_move(self):
        crashed = row("a", ALTERNATIVES, "f6d8")
        del crashed["bestmove"]
        result = compare([row("a", ALTERNATIVES, "a1a2")], [dict(crashed, error="the engine ended")], table())
        self.assertEqual((["new"], 1), (result["origins"], mm.status(result)))

    def test_an_illegal_move_of_both_builds_is_inherited_and_blocks(self):
        illegal, legal = [row("a", ALTERNATIVES, "a1a2")], [row("a", ALTERNATIVES, "f6d8")]
        for reference, origin in ((illegal, "inherited"), (legal, "new")):
            result = compare(reference, illegal, table())
            self.assertEqual(([origin], 1), (result["origins"], mm.status(result)))

    def test_mate_0_reported_in_a_position_that_is_not_checkmate_blocks(self):
        claim = [row("a", ALTERNATIVES, "f6d8", mate=0)]
        result = compare(claim, claim, table())
        self.assertIn("reports mate 0", result["findings"]["candidate"][0][2])

    def test_a_line_that_does_not_start_with_the_returned_move_blocks(self):
        claim = [row("a", ALTERNATIVES, "f6d8", mate=1, pv=["f6f8"])]
        result = compare(claim, claim, table({"f6d8": YES}))
        self.assertEqual(1, mm.status(result))
        self.assertIn("starts with f6f8", result["findings"]["candidate"][0][2])

    def test_wrong_lines_are_told_from_truncated_ones(self):
        self.assertIsNone(mm.line_fault(row("a", ALTERNATIVES, "f6d8", mate=1)))
        self.assertIn("illegal", mm.line_fault(row("a", FIFTY.format(0), "g2b7", mate=2, pv=["g2b7", "h8h7"])))
        self.assertIn("mates after", mm.line_fault(row("a", ALTERNATIVES, "f6d8", mate=2)))
        self.assertIn("does not end in mate", mm.line_fault(row("a", ALTERNATIVES, "g6h5", mate=1)))
        self.assertEqual("truncated", mm.line_fault(row("a", FIFTY.format(0), "g2b7", mate=2)))
        self.assertIn("after a draw", mm.line_fault(row("a", FIFTY.format(98), "g2b7", mate=2,
                                                        pv=["g2b7", "h8g8", "b7g7"])))
        self.assertIsNone(mm.line_fault(row("a", MATED, "b8a8", mate=-1, pv=["b8a8", "h1h8"])))

    def test_a_missing_row_or_another_position_is_refused_and_the_order_of_the_rows_does_not_matter(self):
        a, b = row("a", ALTERNATIVES, "f6d8", 1), row("b", ROOK, "a1a8", 1)
        ask = table({"f6d8": YES, "a1a8": YES})
        for candidate in ([a], [a, row("c", ROOK, "a1a8", 1)], [a, row("b", ALTERNATIVES, "a1a8", 1)]):
            with self.assertRaises(mm.InvalidEvidence):
                compare([a, b], candidate, ask)
        self.assertEqual(compare([a, b], [a, b], ask)["evaluators"]["classical"]["primary"]["candidate"],
                         compare([a, b], [b, a], ask)["evaluators"]["classical"]["primary"]["candidate"])

    def test_one_name_for_two_positions_is_refused(self):
        items = [row("a", ALTERNATIVES, "f6d8", 1), row("a", ROOK, "a1a8", 1, ev="nnue")]
        with self.assertRaisesRegex(mm.InvalidEvidence, "two positions are called a"):
            compare(items, items, table())

    def test_rows_searched_at_different_node_limits_are_refused_and_the_limit_is_printed(self):
        ref = [dict(row("a", ALTERNATIVES, "f6d8", 1), nodes_limit=1000000)]
        ask = table({"f6d8": YES})
        for other in (10000000, None):
            with self.assertRaisesRegex(mm.InvalidEvidence, f"node limit of 1000000 .* {other} for the candidate"):
                compare(ref, [dict(ref[0], nodes_limit=other)], ask)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mm.show(compare(ref, ref, ask), None)
        self.assertIn("node limit of the rows: 1000000\n", out.getvalue())

    def test_an_unresolved_report_of_being_mated_is_unresolved_and_the_returned_moves_diagnostic_is_not(self):
        """The first proof is over every defence, the second whether the returned move is mated sooner than reported."""
        claim = [row("a", MATED, "b8c8", mate=-2)]
        proved, open_proof = mm.Verdict(1, 0), mm.Verdict(0, 0)
        for every, after, expected, listed in ((proved, NO, (0, 0, 0), None),
                                               (proved, proved, (0, 0, 0), "the opponent mates in 1"),
                                               (proved, open_proof, (0, 0, 0), "unresolved whether the opponent mates"),
                                               (open_proof, NO, (3, 0, 1), None),
                                               (open_proof, proved, (3, 0, 1), "the opponent mates in 1"),
                                               (NO, proved, (1, 1, 0), "the opponent mates in 1")):
            verdicts = {"mated": every, "any": after}
            result = compare(claim, claim, lambda queries: {q: verdicts[q.kind] for q in queries})
            self.assertEqual(expected, (mm.status(result), len(result["findings"]["candidate"]),
                                        len(result["unresolved"]["candidate"])), (every, after))
            for side in ("reference", "candidate"):
                texts = [text for _, text in result["sooner"][side]]
                self.assertEqual(0 if listed is None else 1, len(texts), (every, after))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    mm.show(result, None)
                if listed:
                    self.assertIn(listed, texts[0])
                    self.assertIn(f"MATED SOONER THAN REPORTED ({side}, diagnostic): {texts[0]}\n", out.getvalue())
                else:
                    self.assertNotIn("MATED SOONER", out.getvalue())

    def test_a_short_mate_whose_candidate_proof_is_only_unresolved_is_marked(self):
        ref = [row("open", ALTERNATIVES, "f6d8", 1), row("refuted", ROOK, "a1a8", 1)]
        cand = [row("open", ALTERNATIVES, "f6f8", 1), row("refuted", ROOK, "g1f1", 1)]
        result = compare(ref, cand, table({"f6d8": YES, "a1a8": YES, "f6f8": UNKNOWN}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mm.show(result, None)
        lines = {line.split(": ")[1]: line for line in out.getvalue().splitlines() if "SHORT MATE" in line}
        self.assertEqual({"open", "refuted"}, set(lines))
        self.assertIn("unresolved, not disproved", lines["open"])
        self.assertNotIn("unresolved", lines["refuted"])

    def test_one_undetermined_evaluator_is_enough_to_exit_unresolved(self):
        fens = [f"7k/8/5QK1/8/8/8/8/8 w - - 0 {n}" for n in range(1, 13)]
        ref = [row(str(n), fen, "f6d8", 1, ev=ev) for n, fen in enumerate(fens) for ev in ("classical", "nnue")]
        for open_one in ("classical", "nnue"):
            cand = [dict(r, bestmove="f6f7", pv=["f6f7"]) if r["eval"] == open_one else r for r in ref]
            self.assertEqual(3, mm.status(compare(ref, cand, table({"f6d8": YES, "f6f7": UNKNOWN}))), open_one)

    def test_a_label_that_is_too_low_does_not_limit_what_is_looked_for(self):
        """Labelled 1, the shortest mate is 3 and the candidate's move mates in 6: within 3 plus 4, beyond 1 plus 4."""
        def ask(queries):
            distance = {"any": 3, "f6d8": 3, "f6f8": 6}
            return {q: (lambda d: mm.Verdict(d if q.bound >= d else 0, min(d - 1, q.bound)))(
                distance["any" if q.kind == "any" else q.move]) for q in queries}
        result = compare([row("a", ALTERNATIVES, "f6d8", 1)], [row("a", ALTERNATIVES, "f6f8", 1)], ask)
        self.assertEqual((3, 3), result["shortest"]["a"])
        self.assertEqual(("shortest", "longer"), (category(result, "reference", "a"), category(result, "candidate", "a")))

    def test_a_proof_of_the_candidates_move_establishes_the_shortest_distance(self):
        result = compare([row("a", ALTERNATIVES, "f6d8", 2)], [row("a", ALTERNATIVES, "f6f8", 2)],
                         table({"f6d8": UNKNOWN, "f6f8": mm.Verdict(2, 1)}, shortest=mm.Verdict(0, 1)))
        self.assertEqual((2, 2), result["shortest"]["a"])
        self.assertEqual("shortest", category(result, "candidate", "a"))

    def test_a_short_mate_is_listed_by_the_proved_distance_not_the_label(self):
        result = compare([row("a", ALTERNATIVES, "f6d8", 5)], [row("a", ALTERNATIVES, "f6f8", 5)],
                         table({"f6d8": mm.Verdict(2, 1)}, shortest=mm.Verdict(2, 1)))
        self.assertEqual(["a"], result["evaluators"]["classical"]["short"])

    def test_every_changed_position_is_listed_and_the_others_are_not(self):
        ref = [row("same", ROOK, "a1a8", 1), row("longer", FIFTY.format(0), "g2g7", 1)]
        cand = [row("same", ROOK, "a1a8", 1), row("longer", FIFTY.format(0), "g2b7", 1)]
        result = compare(ref, cand, table({"a1a8": YES, "g2g7": YES, "g2b7": mm.Verdict(2, 1)}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mm.show(result, None)
        self.assertIn("longer, mate in 1: reference g2g7 (shortest), candidate g2b7 (longer, mates in 2)", out.getvalue())
        self.assertNotIn("same, mate in 1", out.getvalue())

    def test_a_duplicated_row_and_a_stopped_run_are_refused(self):
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp)
        line = json.dumps(row("a", ALTERNATIVES, "f6d8", 1)) + "\n"
        for name, text in (("twice", line + line), ("stopped", line + '{"stop": "total limit"}\n'), ("empty", "")):
            (temp / name).write_text(text, encoding="utf-8")
            with self.assertRaises(mm.InvalidEvidence, msg=name):
                mm.load_rows(temp / name)

    def test_a_proof_below_what_the_prover_refuted_for_the_position_is_refused(self):
        ref = [row("a", ALTERNATIVES, "f6d8", 3)]
        with self.assertRaisesRegex(mm.InvalidEvidence, "where the prover refuted"):
            compare(ref, ref, table({"f6d8": mm.Verdict(2, 1)}, shortest=mm.Verdict(3, 2)))

    def test_a_short_mate_that_the_candidate_no_longer_reports_or_solves_is_listed(self):
        ref = [row("reported", ALTERNATIVES, "f6d8", 1, mate=1), row("solved", ROOK, "a1a8", 1)]
        cand = [row("reported", ALTERNATIVES, "f6d8", 1), row("solved", ROOK, "g1f1", 1)]
        ref.append(row("long", NO_MATE_IN_4, "c8b8", 5, mate=5))        # lost too, but a mate in 5
        cand.append(row("long", NO_MATE_IN_4, "c8b8", 5))
        result = compare(ref, cand, table({"f6d8": YES, "a1a8": YES}, shortest=mm.Verdict(0, 0)))
        self.assertEqual(["reported", "solved"], result["evaluators"]["classical"]["short"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mm.show(result, None)
        self.assertIn(f"solved: position fen {ROOK} / go nodes 10000000", out.getvalue())

    def test_the_judge_is_given_the_position_after_the_move_and_a_cleared_hash_each_time(self):
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp)
        stub = temp / "judge.py"
        stub.write_text(STUB_JUDGE, encoding="utf-8")
        judge = mm.Judge(stub)
        try:
            self.assertEqual(mm.Score("cp", 350), judge(ROOK, (), "g1f1"))
            judge(ROOK, (), "a1a7")
        finally:
            judge.close()
        log = (temp / "judge.py.log").read_text(encoding="utf-8").splitlines()
        self.assertIn("setoption name Threads value 1", log)
        self.assertEqual(2, log.count("ucinewgame"))
        self.assertIn(f"position fen {ROOK} moves g1f1", log)
        self.assertIn(f"go nodes {mm.JUDGE_NODES}", log)
        self.assertRegex(judge.identity, r"^Stub judge 1, sha256 [0-9a-f]{64}, ")


class Protocol(unittest.TestCase):
    """What the protocol says about candidates that were registered before it."""

    def test_the_successors_keep_the_rules_they_were_registered_under(self):
        text = (ROOT / "docs/engineering/search-development.md").read_text(encoding="utf-8")
        section = text.split("## Tactical screen", 1)[1].split("\n## ", 1)[0]
        scope = next(p for p in section.split("\n\n") if p.startswith("This section applies from its merge on"))
        for candidate in ("#591", "#598", "#599", "#602", "#609", "#612"):
            self.assertIn(candidate, scope)
        self.assertIn("keep the rules they were registered under", scope)
        # The old rules stay readable at a fixed commit, and #608 is not among the exempt.
        self.assertRegex(scope, r"/blob/[0-9a-f]{40}/docs/engineering/search-development\.md#tactical-screen")
        self.assertNotIn("#608", scope)


class IndependentChecks(unittest.TestCase):
    """python-chess's half: the proof trees and the refutations it decides again."""

    def check(self, fen, move, proved, tree, history=""):
        return mm.check_certificate(mm.Query("move", fen, tuple(history.split()), move, proved), proved, tree)

    def test_a_proof_tree_is_accepted(self):
        self.assertIsNone(mm.check_certificate(mm.Query("mated", MATED, (), "-", 2), 2, MATED_TREE))

    def test_a_proof_tree_with_one_defender_reply_removed_is_rejected(self):
        tree = {"b8a8": MATED_TREE["b8a8"]}
        self.assertIn("legal moves", mm.check_certificate(mm.Query("mated", MATED, (), "-", 2), 2, tree))

    def test_a_proof_tree_that_ends_without_checkmate_or_runs_too_long_is_rejected(self):
        query = mm.Query("mated", MATED, (), "-", 2)
        self.assertIsNotNone(mm.check_certificate(query, 1, MATED_TREE))
        self.assertIn("legal moves", mm.check_certificate(query, 2, {"b8a8": ["h1h7", {}], "b8c8": MATED_TREE["b8c8"]}))
        self.assertIn("not checkmate", mm.check_certificate(mm.Query("mated", "7k/8/8/8/8/8/5q2/7K w - - 0 1", (),
                                                                     "-", 1), 1, {}))

    def test_a_proof_tree_with_an_illegal_mating_move_is_rejected(self):
        tree = {"b8a8": ["h1g2", {}], "b8c8": MATED_TREE["b8c8"]}
        self.assertIn("no legal mating move",
                      mm.check_certificate(mm.Query("mated", MATED, (), "-", 2), 2, tree))

    def test_a_prover_that_gives_no_answer_is_no_verdict(self):
        with self.assertRaisesRegex(mm.InvalidEvidence, "no answer"):
            self.prover()._take(mm.Query("move", ALTERNATIVES, (), "g6h5", 3), "", None)

    def test_the_drawn_line_at_halfmove_98_is_rejected_at_the_mating_side(self):
        tree = {"h8g8": ["b7g7", {}]}
        self.assertIsNone(self.check(FIFTY.format(0), "g2b7", 2, tree))
        self.assertIn("draw", self.check(FIFTY.format(98), "g2b7", 2, tree))

    def test_a_drawn_line_at_halfmove_99_is_rejected_at_the_defending_side(self):
        self.assertIn("draw", self.check(FIFTY.format(99), "g2b7", 2, {"h8g8": ["b7g7", {}]}))
        self.assertIsNone(self.check(FIFTY.format(99), "g2g7", 1, {}))      # checkmate counts before the rule
        self.assertIn("not a move", self.check(FIFTY.format(100), "g2g7", 1, {}))   # drawn before the move is chosen

    def test_a_draw_at_the_defenders_node_is_seen_when_every_reply_resets_the_clock(self):
        tree = {"c3c2": ["b7b2", {}]}
        self.assertIsNone(self.check(PAWN_REPLY.format(0), "b8b7", 2, tree))
        self.assertIn("draw", self.check(PAWN_REPLY.format(99), "b8b7", 2, tree))
        for clock, expected in ((0, True), (99, False)):
            self.assertEqual(expected, mm.decide_again(mm.Query("move", PAWN_REPLY.format(clock), (), "b8b7", 2), 2))

    def test_a_proof_tree_for_an_illegal_queried_move_is_rejected(self):
        self.assertIn("not a move", self.check(ALTERNATIVES, "a1a2", 1, {}))

    def test_a_proof_tree_is_replayed_on_the_game_history(self):
        tree = {"h3h2": ["c4h4", {}]}
        self.assertIsNone(self.check(NO_HISTORY, "e2f2", 2, tree))
        self.assertIn("draw", self.check(BEFORE_SHUFFLE, "e2f2", 2, tree, SHUFFLE))     # the mating side's node
        self.assertIn("draw", self.check(AFTER_E2F2, "e2f2", 2, tree, TWICE))           # the defender's node

    def test_python_chess_decides_the_draw_rules_by_itself(self):
        for fen, history, expected in ((FIFTY.format(0), "", True), (FIFTY.format(98), "", False),
                                       (FIFTY.format(99), "", False)):
            self.assertEqual(expected, mm.decide_again(mm.Query("move", fen, (), "g2b7", 2), 2), fen)
        for fen, history, expected in ((NO_HISTORY, "", True), (BEFORE_SHUFFLE, SHUFFLE, False),
                                       (AFTER_E2F2, TWICE, False)):
            query = mm.Query("move", fen, tuple(history.split()), "e2f2", 2)
            self.assertEqual(expected, mm.decide_again(query, 2), history)

    def prover(self):
        jar = Path(tempfile.mkdtemp()) / "reference.jar"
        jar.write_bytes(b"not a jar")
        self.addCleanup(shutil.rmtree, jar.parent)
        return mm.Prover(jar, 100)

    def test_a_false_refutation_from_the_prover_is_caught_also_beside_a_proof(self):
        with self.assertRaisesRegex(mm.InvalidEvidence, "python-chess finds a mate"):
            self.prover()._take(mm.Query("move", ALTERNATIVES, (), "f6d8", 3), "0\t3\t10\t-\n", None)
        with self.assertRaisesRegex(mm.InvalidEvidence, "python-chess finds a mate"):
            self.prover()._take(mm.Query("any", ALTERNATIVES, (), "-", 3), '2\t1\t10\t["f6d8",{}]\n', None)

    def test_a_false_proof_from_the_prover_is_caught(self):
        with self.assertRaisesRegex(mm.InvalidEvidence, "rejected"):
            self.prover()._take(mm.Query("move", ALTERNATIVES, (), "g6h5", 3), "1\t0\t10\t{}\n", None)
        # A true proof that is longer than the bound asked.
        with self.assertRaisesRegex(mm.InvalidEvidence, "rejected"):
            self.prover()._take(mm.Query("move", FIFTY.format(0), (), "g2b7", 1),
                                '2\t1\t10\t{"h8g8": ["b7g7", {}]}\n', None)

    def test_an_answer_that_contradicts_itself_or_the_bound_is_rejected(self):
        query = mm.Query("move", ALTERNATIVES, (), "f6d8", 5)       # mates at once
        for answer in ("2\t0\t10\t{}\n",            # a true proof, but not the shortest: it would read as a longer mate
                       "4\t4\t10\t{}\n", "-1\t0\t10\t{}\n", "0\t-1\t10\t-\n", "0\t9\t10\t-\n"):
            with self.subTest(answer=answer), self.assertRaisesRegex(mm.InvalidEvidence, "no such pair"):
                self.prover()._take(query, answer, None)

    def test_a_cached_verdict_is_reused_and_an_unresolved_one_needs_a_larger_budget(self):
        first = self.prover()
        first.cache = first.jar.with_name("cache.jsonl")
        decided = mm.Query("move", ALTERNATIVES, (), "g6h5", 1)
        unresolved = mm.Query("move", ALTERNATIVES, (), "g6h5", 30)
        with first.cache.open("a", encoding="utf-8") as cache:
            first._take(decided, "0\t1\t10\t-\n", cache)
            first._take(unresolved, "0\t1\t100\t-\n", cache)
        for budget, expected in ((100, []), (101, [unresolved])):
            again = mm.Prover(first.jar, budget, first.cache)
            asked = []
            again._run = asked.extend
            with contextlib.redirect_stderr(io.StringIO()):
                again.ask([decided, unresolved])
            self.assertEqual(expected, asked, budget)

    def test_a_verdict_cached_by_another_prover_is_not_read(self):
        first = self.prover()
        first.cache = first.jar.with_name("cache.jsonl")
        query = mm.Query("move", ALTERNATIVES, (), "g6h5", 1)
        with first.cache.open("a", encoding="utf-8") as cache:
            first._take(query, "0\t1\t10\t-\n", cache)
        self.assertEqual(1, len(mm.Prover(first.jar, 100, first.cache).known))
        original = mm.CHECKER
        try:
            mm.CHECKER = first.jar.with_name("other_checker.py")
            mm.CHECKER.write_text("another checker", encoding="utf-8")
            self.assertEqual({}, mm.Prover(first.jar, 100, first.cache).known)
        finally:
            mm.CHECKER = original
        first.jar.write_bytes(b"another jar")
        again = mm.Prover(first.jar, 100, first.cache)
        self.assertEqual({}, again.known)

    def test_a_cached_verdict_belongs_to_its_game_history(self):
        first = self.prover()
        first.cache = first.jar.with_name("cache.jsonl")
        plain = mm.Query("move", ALTERNATIVES, (), "g6h5", 1)
        played = plain._replace(history=("g6h5", "h8h7"))
        with first.cache.open("a", encoding="utf-8") as cache:
            first._take(played, "0\t0\t100\t-\n", cache)
        again = mm.Prover(first.jar, 100, first.cache)
        asked = []

        def run(queries):       # stands in for the Java run
            asked.extend(queries)
            again.known.update({q: (mm.Verdict(0, 0), 100) for q in queries})

        again._run = run
        with contextlib.redirect_stderr(io.StringIO()):
            again.ask([plain, played])
        self.assertEqual([plain], asked)

    def test_the_candidates_own_build_is_refused_as_the_prover(self):
        jar = self.prover().jar
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mm.main(["ref.jsonl", "cand.jsonl", "--reference-jar", str(jar), "--candidate-jar", str(jar)])
        self.assertEqual(2, code)
        self.assertIn("candidate's own build", out.getvalue())


class WithTheProver(unittest.TestCase):
    """The planted controls against the real prover."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.jar = resolve_engine_jar(None, ROOT)
            if not shutil.which("java"):
                raise FileNotFoundError("no java on the PATH")
        except (FileNotFoundError, ValueError) as exc:
            if os.environ.get("REQUIRE_JAVA_INTEGRATION") == "1":
                raise AssertionError(f"REQUIRE_JAVA_INTEGRATION=1 but the prover cannot run: {exc}") from exc
            raise unittest.SkipTest(f"the prover cannot run ({exc})")
        cls.prover = mm.Prover(cls.jar)

    def ask(self, queries):
        with contextlib.redirect_stderr(io.StringIO()):
            return self.prover.ask(queries)

    def run_on(self, *candidate, reference=None):
        return compare(reference or candidate, candidate, self.ask)

    def findings(self, *candidate):
        return [text for _, _, text in self.run_on(*candidate)["findings"]["candidate"]]

    def verdict(self, fen, move, bound, history=""):
        query = mm.Query("move", fen, tuple(history.split()), move, bound)
        return self.ask([query])[query].within(bound)

    def test_the_false_mate_distance_of_src_37_blocks_and_the_true_one_does_not(self):
        false = self.findings(row("src-37", MATE_BY_ANOTHER, "g6f8", 3, mate=3))
        self.assertEqual(1, len(false))
        self.assertIn("reports mate 3, false (the move does not mate in time, another move does)", false[0])
        self.assertEqual([], self.findings(row("src-37", MATE_BY_ANOTHER, "c6c5", 3, mate=3)))
        self.assertEqual([], self.findings(row("src-37", MATE_BY_ANOTHER, "g6f8", 3, mate=4)))

    def test_the_false_mate_distance_of_mates_670_blocks_and_the_true_one_does_not(self):
        false = self.findings(row("mates-670", NO_MATE_IN_4, "c8b8", 5, mate=4))
        self.assertIn("false (no move mates in time)", false[0])
        self.assertEqual([], self.findings(row("mates-670", NO_MATE_IN_4, "c8b8", 5, mate=5)))

    def test_a_non_mating_and_a_stalemating_move_with_a_mate_score_block(self):
        for move in ("g6h5", "f6f7"):
            found = self.findings(row("a", ALTERNATIVES, move, 1, mate=1, pv=[move]))
            self.assertTrue(any("false" in f for f in found), (move, found))

    def test_a_false_report_on_a_position_without_a_label_blocks(self):
        found = self.findings(row("a", ALTERNATIVES, "g6h5", mate=1, pv=["g6h5"]))
        self.assertTrue(any("reports mate 1, false" in f for f in found), found)

    def test_a_true_report_on_a_position_without_a_label_is_resolved(self):
        result = self.run_on(row("a", FIFTY.format(0), "g2b7", mate=2, pv=["g2b7", "h8g8", "b7g7"]))
        self.assertEqual(([], []), (result["findings"]["candidate"], result["unresolved"]["candidate"]))

    def test_a_queried_position_that_occurred_once_before_is_not_drawn(self):
        self.assertIs(True, self.verdict(ROOK, "a1a8", 1, ONCE_AGAIN))

    def test_a_draw_at_the_defenders_node_turns_the_provers_proof_into_a_refutation(self):
        self.assertIs(True, self.verdict(PAWN_REPLY.format(0), "b8b7", 2))
        self.assertIs(False, self.verdict(PAWN_REPLY.format(99), "b8b7", 2))

    def test_a_move_the_build_does_not_have_is_no_verdict_from_the_prover(self):
        with self.assertRaisesRegex(mm.InvalidEvidence, "no answer"):
            self.ask([mm.Query("move", ALTERNATIVES, (), "a1a2", 1)])

    def test_three_different_mates_in_one_are_all_shortest_and_the_stalemate_is_not(self):
        for move in ("f6d8", "f6f8", "f6g7"):
            self.assertEqual("shortest", category(self.run_on(row("a", ALTERNATIVES, move, 1)), "candidate", "a"), move)
        stale = self.run_on(row("a", ALTERNATIVES, "f6f7", 1))
        self.assertEqual("not_judged", category(stale, "candidate", "a"))

    def test_a_longer_forced_mate_is_counted_as_longer_and_not_as_shortest(self):
        result = self.run_on(row("a", FIFTY.format(0), "g2b7", 1),
                             reference=[row("a", FIFTY.format(0), "g2g7", 1)])
        self.assertEqual("longer", category(result, "candidate", "a"))
        self.assertEqual(["a"], result["evaluators"]["classical"]["primary"]["lost"])
        self.assertEqual([], result["evaluators"]["classical"]["sensitivity"][1]["lost"])

    def test_a_winning_move_without_a_mate_and_a_losing_move_are_told_apart_by_the_judge(self):
        for move, score, expected in (("g1f1", 400, "winning"), ("a1a7", -300, "not_winning")):
            result = compare([row("a", ROOK, "a1a8", 1)], [row("a", ROOK, move, 1)], self.ask,
                             lambda fen, history, played: mm.Score("cp", score))
            self.assertEqual(expected, category(result, "candidate", "a"), move)

    def test_the_fifty_move_rule_turns_a_proof_into_a_refutation_at_either_side(self):
        self.assertIs(True, self.verdict(FIFTY.format(0), "g2b7", 2))
        self.assertIs(False, self.verdict(FIFTY.format(98), "g2b7", 2))      # before the mating side's move
        self.assertIs(False, self.verdict(FIFTY.format(99), "g2b7", 2))      # before the defender's
        self.assertIs(True, self.verdict(FIFTY.format(99), "g2g7", 2))       # checkmate counts before the rule
        self.assertIs(False, self.verdict(FIFTY.format(100), "g2g7", 2))     # drawn before the move is chosen

    def test_the_game_history_turns_a_proof_into_a_refutation_at_either_side(self):
        self.assertIs(True, self.verdict(NO_HISTORY, "e2f2", 2))
        self.assertIs(False, self.verdict(BEFORE_SHUFFLE, "e2f2", 2, SHUFFLE))
        self.assertIs(False, self.verdict(AFTER_E2F2, "e2f2", 2, TWICE))

    def test_the_table_does_not_carry_a_verdict_to_another_clock(self):
        for clock, expected in ((0, True), (94, False)):
            query = mm.Query("any", CLOCK_IN_TABLE.format(clock), (), "-", 4)
            self.assertIs(expected, self.ask([query])[query].within(4), clock)

    def test_the_table_does_not_carry_a_verdict_to_another_game_history(self):
        # One solver takes many queries in turn. The placements are the same, only the game behind them differs.
        queries = {}
        for bound in range(2, 8):
            queries[mm.Query("move", BEFORE_SHUFFLE, tuple(SHUFFLE.split()), "e2f2", bound)] = False
            queries[mm.Query("move", NO_HISTORY, (), "e2f2", bound)] = True
        verdicts = self.ask(queries)
        for query, expected in queries.items():
            self.assertIs(expected, verdicts[query].within(2), query)

    def test_a_false_report_of_being_mated_blocks(self):
        false = self.findings(row("a", MATED, "b8c8", mate=-1, pv=["b8c8"]))
        self.assertIn("reports mate -1, false (a defence lasts longer)", false[0])
        self.assertEqual([], self.findings(row("a", MATED, "b8c8", mate=-2, pv=["b8c8"])))

    def test_a_returned_move_mated_sooner_than_reported_is_listed_and_passes(self):
        """b8c8 lasts two moves and b8a8 one: with b8a8 returned, "mate -2" is true, since the mate comes within 2."""
        for mate in (-2, -9):
            result = self.run_on(row("a", MATED, "b8a8", mate=mate))
            self.assertEqual((0, [], []), (mm.status(result), result["findings"]["candidate"],
                                           result["unresolved"]["candidate"]), mate)
            for side in ("reference", "candidate"):
                self.assertEqual([(("classical", "a"), f"classical a move b8a8 ({MATED}): reports mate {mate}, after the "
                                                       "returned move the opponent mates in 1")], result["sooner"][side])
        result = self.run_on(row("a", MATED, "b8c8", mate=-2))
        self.assertEqual((0, [], {"reference": [], "candidate": []}),
                         (mm.status(result), result["findings"]["candidate"], result["sooner"]))

    def test_the_game_of_a_row_reaches_the_report_check(self):
        """e2f2 mates in 2 without the game behind BEFORE_SHUFFLE, and draws with it."""
        false = self.findings(row("a", BEFORE_SHUFFLE, "e2f2", mate=2, moves=SHUFFLE))
        self.assertEqual(1, len(false), false)
        self.assertIn("reports mate 2, false", false[0])
        self.assertEqual([], self.findings(row("a", NO_HISTORY, "e2f2", mate=2)))

    def test_a_search_that_runs_out_of_budget_decides_nothing(self):
        query = mm.Query("move", NO_MATE_IN_4, (), "c8b8", 5)
        with contextlib.redirect_stderr(io.StringIO()):
            verdict = mm.Prover(self.jar, 100).ask([query])[query]
        self.assertIsNone(verdict.within(5))

    def test_the_provers_tree_with_a_reply_removed_is_rejected(self):
        trees = []
        query = mm.Query("move", MATE_BY_ANOTHER, (), "c6c5", 3)
        original = mm.check_certificate
        try:
            mm.check_certificate = lambda q, n, t: trees.append((n, t)) or original(q, n, t)
            with contextlib.redirect_stderr(io.StringIO()):
                mm.Prover(self.jar).ask([query])
        finally:
            mm.check_certificate = original
        proved, tree = trees[0]
        self.assertGreater(len(tree), 1)
        tree.pop(next(iter(tree)))
        self.assertIsNotNone(mm.check_certificate(query, proved, tree))

    def test_two_files_give_the_exit_status(self):
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp)
        planted = {"good": row("a", ALTERNATIVES, "f6d8", 1, mate=1), "lost": row("a", ALTERNATIVES, "f6f7", 1),
                   "false": row("a", ALTERNATIVES, "g6h5", 1, mate=1),
                   "deep": row("a", NO_MATE_IN_4, "c8b8", 5, mate=5), "deep-ref": row("a", NO_MATE_IN_4, "c8b8", 5),
                   "sooner": row("a", MATED, "b8a8", mate=-2)}
        for name, r in planted.items():
            (temp / f"{name}.jsonl").write_text(json.dumps(r) + "\n", encoding="utf-8")
        for reference, candidate, budget, code, text in (
                ("good", "good", None, 0, "lost 0, gained 0"), ("good", "lost", None, 0, "SHORT MATE"),
                ("good", "false", None, 1, "BLOCKING"), ("deep-ref", "deep", "100", 3, "UNRESOLVED MATE REPORT"),
                ("sooner", "sooner", None, 0, "MATED SOONER THAN REPORTED (candidate, diagnostic)")):
            argv = [str(temp / f"{reference}.jsonl"), str(temp / f"{candidate}.jsonl"), "--reference-jar", str(self.jar)]
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                got = mm.main(argv + (["--budget", budget] if budget else []))
            self.assertEqual(code, got, out.getvalue())
            self.assertIn(text, out.getvalue())


if __name__ == "__main__":
    unittest.main()
