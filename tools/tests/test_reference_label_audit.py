"""Tests for tools/reference_label_audit.py. The statistic is checked against A0's own delta_cell (same method, unit weights must
reproduce it exactly), the decision rule on constructed cells, and the whole analysis on synthetic labels with a planted effect
and with none. The labeller runs against a stub UCI engine, never a real one."""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import reference_label_audit as rla  # noqa: E402

A0 = rla.load_a0()

STUB = '''import sys
sys.stdout.reconfigure(line_buffering=True)
fen = ""
for line in sys.stdin:
    line = line.strip()
    if line == "uci":
        print("id name StubFish 1"); print("uciok")
    elif line == "isready":
        print("readyok")
    elif line.startswith("position fen "):
        fen = line[len("position fen "):]
    elif line.startswith("go depth "):
        d = int(line.split()[2])
        n = len(fen)
        print("info depth 1 score cp 5 nodes 10 pv e2e4")
        if "MATE" in fen:
            print("info depth %d score mate 3 nodes 999 pv e2e4" % d)
        else:
            print("info depth %d score cp %d nodes 1234 pv e2e4" % (d, n))
        print("bestmove e2e4")
    elif line == "quit":
        break
'''


def frame_row(i, kind="adjudicated", ply=20, to_end=None, e17=0, cluster=None, white=True):
    row ={"fen": f"4k3/8/8/8/8/8/8/4K3 {'w' if white else 'b'} - - {i} {ply // 2 + 1}", "cluster": cluster or f"s/m.pgn#game-{i}",
           "kind": kind, "ply": ply, "to_end": to_end, "e17": e17, "e30": e17 + 13}
    row["cell"] = rla.cell_of(row)
    row["key"] = rla.sample_key(row["fen"], row["cluster"])
    return row


def synthetic_frame(n_per_group=120):
    rows = []
    i = 0
    for kind in ("natural", "adjudicated"):
        for ply, to_end in ((20, None), (30, 90), (80, 10), (90, 40)):
            for e17 in (0, 150, 450):
                for _ in range(n_per_group // 3):
                    rows.append(frame_row(i, kind, ply, to_end, e17 + (i % 7) - 3))
                    i += 1
    pool = {}
    for r in rows:
        pool[r["cell"]] = pool.get(r["cell"], 0) + 1
    for r in rows:
        r["pool"] = pool[r["cell"]]
    return rows


class Cells(unittest.TestCase):
    def test_distance_balance_and_ply_boundaries(self):
        self.assertEqual(["unknown", "le20", "le20", "21to59", "21to59", "ge60"], [rla.to_end_bucket(x) for x in (None, 0, 20, 21, 59, 60)])
        self.assertEqual(["balanced", "balanced", "moderate", "moderate", "large"], [rla.balance_band(x) for x in (0, -99, 100, -299, 300)])
        self.assertEqual("natural|ge60|balanced|early", rla.cell_of({"kind": "natural", "to_end": 60, "e17": 5, "ply": 59}))
        self.assertEqual("adjudicated|unknown|large|later", rla.cell_of({"kind": "adjudicated", "to_end": None, "e17": -400, "ply": 60}))


class Selection(unittest.TestCase):
    def setUp(self):
        self.frame = synthetic_frame()

    def test_a_larger_sample_contains_the_smaller_one(self):
        small = {r["fen"] + r["cluster"] for r in rla.select(self.frame, per_cell=3)}
        big = {r["fen"] + r["cluster"] for r in rla.select(self.frame, per_cell=9)}
        self.assertTrue(small < big)

    def test_selection_does_not_depend_on_input_order(self):
        shuffled = list(self.frame)
        random.Random(1).shuffle(shuffled)
        self.assertEqual([r["key"] for r in rla.select(self.frame, per_cell=4)], [r["key"] for r in rla.select(shuffled, per_cell=4)])

    def test_every_cell_is_represented_and_small_cells_are_taken_whole(self):
        cells = {r["cell"] for r in self.frame}
        chosen = rla.select(self.frame, per_cell=1000)
        self.assertEqual(len(self.frame), len(chosen))
        self.assertEqual(cells, {r["cell"] for r in rla.select(self.frame, per_cell=1)})

    def test_probe_gives_at_least_the_requested_positions_and_is_a_prefix_of_any_larger_sample(self):
        probe = rla.select(self.frame, probe=200)
        self.assertGreaterEqual(len(probe), 200)
        self.assertLess(len(probe), 200 + len({r["cell"] for r in self.frame}))
        per_cell = len(probe) // len({r["cell"] for r in self.frame})
        later = {r["key"] for r in rla.select(self.frame, per_cell=per_cell + 5)}
        self.assertTrue({r["key"] for r in probe} <= later)

    def test_output_is_interleaved_so_a_truncated_run_has_labelled_a_smaller_per_cell_prefix(self):
        cells = {r["cell"] for r in self.frame}
        chosen = rla.select(self.frame, per_cell=5)
        first_round = chosen[:len(cells)]
        self.assertEqual(cells, {r["cell"] for r in first_round})
        self.assertEqual(len(cells), len(first_round))
        self.assertEqual({r["key"] for r in first_round}, {r["key"] for r in rla.select(self.frame, per_cell=1)})

    def test_exactly_one_size_argument(self):
        with self.assertRaises(rla.AuditError):
            rla.select(self.frame)
        with self.assertRaises(rla.AuditError):
            rla.select(self.frame, per_cell=1, probe=5)


class Statistic(unittest.TestCase):
    def synthetic(self, n=240, seed=3):
        rng = random.Random(seed)
        rows, outcomes = [], []
        for i in range(n):
            e = rng.randint(-300, 300)
            rows.append({"cluster": f"g{i // 3}", "e17": e, "e30": e + rng.choice((13, -13, 13)), "outcome": rng.choice((0.0, 0.5, 1.0))})
            outcomes.append(rows[-1]["outcome"])
        return rows, outcomes

    def test_unit_weights_reproduce_a0_delta_cell_exactly(self):
        rows, ys = self.synthetic()
        ours = rla.delta_cell_weighted(A0, rows, ys, [1.0] * len(rows), random.Random(22))
        theirs = A0.delta_cell(rows, [r["e17"] for r in rows], [r["e30"] for r in rows], random.Random(22))
        self.assertEqual(theirs, ours)

    def test_a_weight_of_two_is_the_same_as_the_position_twice(self):
        rows, ys = self.synthetic(n=60)
        doubled_rows, doubled_ys = rows + rows[:10], ys + ys[:10]
        weights = [2.0] * 10 + [1.0] * 50
        a = rla.delta_cell_weighted(A0, rows, ys, weights, random.Random(5))
        b = rla.delta_cell_weighted(A0, doubled_rows, doubled_ys, [1.0] * 70, random.Random(5))
        for key in ("K17", "K30", "mse17", "mse30", "delta"):
            self.assertAlmostEqual(a[key], b[key], places=6)

    def test_black_to_move_flips_the_score_and_mate_is_capped(self):
        w = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
        b = "4k3/8/8/8/8/8/8/4K3 b - - 0 1"
        self.assertAlmostEqual(0.5, rla.white_target(w, "0", ""))
        self.assertAlmostEqual(1 - rla.white_target(w, "130", ""), rla.white_target(b, "130", ""))
        self.assertGreater(rla.white_target(w, "", "4"), 0.999)
        self.assertLess(rla.white_target(w, "", "-4"), 0.001)
        self.assertLess(rla.white_target(b, "", "4"), 0.001)
        with self.assertRaises(rla.AuditError):
            rla.white_target(w, "", "")


def cell_stats(delta, lo, hi, positions=500):
    return {"delta": delta, "lo": lo, "hi": hi, "positions": positions, "clusters": positions}


class Decision(unittest.TestCase):
    D_A0 = 0.00088765
    QUARTER = 0.25 * D_A0

    def decide(self, overall, e1, e2):
        cells = {"all|both": overall, "E1_early_balanced|adjudicated": e1, "E2_far_from_end_balanced|adjudicated": e2}
        return rla.decide(A0, cells, self.D_A0)

    def test_overall_effect_present_applies_the_a0_rule_to_the_primary_cells(self):
        out = self.decide(cell_stats(0.0009, 0.0005, 0.0013), cell_stats(0.0016, 0.0010, 0.0022), cell_stats(0.00008, -0.0006, 0.0007))
        self.assertEqual("present", out["overall"])
        self.assertEqual("persists", out["cells"]["E1_early_balanced|adjudicated"])
        self.assertEqual("inconclusive", out["cells"]["E2_far_from_end_balanced|adjudicated"])

    def test_a_tight_interval_around_zero_in_a_primary_cell_is_absent(self):
        out = self.decide(cell_stats(0.0009, 0.0005, 0.0013), cell_stats(0.0016, 0.0010, 0.0022), cell_stats(0.00001, -0.00010, 0.00012))
        self.assertEqual("absent", out["cells"]["E2_far_from_end_balanced|adjudicated"])

    def test_no_overall_effect_with_a_tight_interval_is_absent_and_classifies_no_cell(self):
        out = self.decide(cell_stats(0.00002, -0.00010, 0.00015), cell_stats(0.0, -0.1, 0.1), cell_stats(0.0, -0.1, 0.1))
        self.assertEqual("absent", out["overall"])
        self.assertTrue(all(v.startswith("not classified") for v in out["cells"].values()))

    def test_no_overall_effect_with_a_wide_interval_is_inconclusive(self):
        out = self.decide(cell_stats(0.0001, -0.0004, 0.0006), cell_stats(0.0, -0.1, 0.1), cell_stats(0.0, -0.1, 0.1))
        self.assertEqual("inconclusive", out["overall"])

    def test_an_overall_effect_of_the_opposite_sign_to_a0_is_reversed_and_classifies_no_cell(self):
        out = self.decide(cell_stats(-0.0009, -0.0013, -0.0005), cell_stats(-0.0016, -0.0022, -0.0010), cell_stats(-0.0001, -0.0006, 0.0003))
        self.assertEqual("reversed", out["overall"])
        self.assertEqual("negative", out["overall_sign"])
        self.assertTrue(all(v.startswith("not classified") for v in out["cells"].values()))

    def test_a_small_effect_of_the_opposite_sign_is_absent_and_a_wide_one_is_inconclusive(self):
        tiny = self.decide(cell_stats(-0.0000007, -0.0000010, -0.0000004), cell_stats(0, -1, 1), cell_stats(0, -1, 1))
        self.assertEqual("absent", tiny["overall"])
        self.assertEqual("negative", tiny["overall_sign"])
        wide = self.decide(cell_stats(-0.0003, -0.0006, -0.00005), cell_stats(0, -1, 1), cell_stats(0, -1, 1))
        self.assertEqual("inconclusive", wide["overall"])

    def test_the_rule_follows_the_sign_of_a0_so_a_negative_a0_effect_persists_when_the_reference_agrees(self):
        cells = {"all|both": cell_stats(-0.0009, -0.0013, -0.0005), "E1_early_balanced|adjudicated": cell_stats(-0.0016, -0.0022, -0.0010),
                 "E2_far_from_end_balanced|adjudicated": cell_stats(-0.0001, -0.0006, 0.0003)}
        out = rla.decide(A0, cells, -self.D_A0)
        self.assertEqual("present", out["overall"])
        self.assertEqual("persists", out["cells"]["E1_early_balanced|adjudicated"])

    def test_a_primary_cell_with_too_few_positions_is_reported_as_such(self):
        cells = {"all|both": cell_stats(0.0009, 0.0005, 0.0013), "E1_early_balanced|adjudicated": {"positions": 3, "note": "too few positions"}}
        out = rla.decide(A0, cells, self.D_A0)
        self.assertTrue(out["cells"]["E1_early_balanced|adjudicated"].startswith("not computed"))


class EndToEnd(unittest.TestCase):
    """Synthetic labels. With a reference that agrees with TEMPO 17 and not with TEMPO 30 the shift must be found. With a
    reference that sits between the two evaluations symmetrically, or an evaluation that does not move, nothing must be."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.rng = random.Random(11)

    def write(self, shift, noise=0):
        rows = []
        pool = {}
        for i in range(1200):
            kind = "adjudicated" if i % 3 else "natural"
            early = i % 2 == 0
            to_end = None if i % 5 == 0 else (90 if i % 2 else 10)
            ply = 30 if early else 80
            t = self.rng.randint(-60, 60)
            row = {"fen": f"4k3/8/8/8/8/8/8/4K3 w - - {i} {ply // 2 + 1}", "cluster": f"s/m.pgn#game-{i // 2}", "kind": kind,
                   "ply": ply, "to_end": to_end, "e17": t, "e30": t + shift}
            row["cell"] = rla.cell_of(row)
            row["key"] = rla.sample_key(row["fen"], row["cluster"])
            rows.append(row)
            pool[row["cell"]] = pool.get(row["cell"], 0) + 1
        for r in rows:
            r["pool"] = pool[r["cell"]]
        sample = self.tmp / "sample.tsv"
        rla.write_tsv(sample, rla.FRAME_COLUMNS, rows)
        labels = self.tmp / "labels.tsv"
        with open(labels, "w", encoding="ascii") as fh:
            fh.write("\t".join(rla.LABEL_COLUMNS) + "\n")
            for r in rows:
                fh.write(f"{r['fen']}\t20\t{r['e17'] + (self.rng.randint(-noise, noise) if noise else 0)}\t\t1000\t10\n")
        return sample, labels

    def test_a_planted_shift_is_found_in_every_primary_cell(self):
        sample, labels = self.write(shift=13, noise=2)
        report = rla.analyze(A0, sample, labels)
        self.assertEqual("present", report["decision"]["overall"])
        self.assertEqual({"persists"}, set(report["decision"]["cells"].values()))
        self.assertGreater(report["cells"]["all|both"]["delta"], 0)

    def test_no_shift_is_absent(self):
        sample, labels = self.write(shift=0, noise=2)
        report = rla.analyze(A0, sample, labels)
        self.assertEqual("absent", report["decision"]["overall"], report["cells"]["all|both"])

    def test_partial_labels_use_the_labelled_positions_with_recomputed_weights(self):
        sample, labels = self.write(shift=13, noise=2)
        lines = labels.read_text(encoding="ascii").splitlines()
        labels.write_text("\n".join(lines[:601]) + "\n", encoding="ascii")
        report = rla.analyze(A0, sample, labels)
        self.assertEqual(600, report["positions_labelled"])
        self.assertEqual(1200, report["positions_in_sample"])

    def test_report_has_no_local_paths(self):
        sample, labels = self.write(shift=13, noise=2)
        self.assertNotIn(str(self.tmp), json.dumps(rla.analyze(A0, sample, labels)))

    def test_missing_labels_and_unlabelled_sample_fail_closed(self):
        sample, labels = self.write(shift=13)
        with self.assertRaises(rla.AuditError):
            rla.analyze(A0, sample, self.tmp / "nothing.tsv")
        labels.write_text("\t".join(rla.LABEL_COLUMNS) + "\n", encoding="ascii")
        with self.assertRaises(rla.AuditError):
            rla.analyze(A0, sample, labels)

    def test_label_file_with_a_wrong_header_is_refused(self):
        sample, labels = self.write(shift=13)
        labels.write_text("fen\tscore\n", encoding="ascii")
        with self.assertRaises(rla.AuditError):
            rla.analyze(A0, sample, labels)

    def test_size_rule_needs_more_positions_for_a_noisier_pilot(self):
        sample, labels = self.write(shift=13, noise=2)
        frame = self.tmp / "frame.tsv"
        frame.write_text(sample.read_text(encoding="ascii"), encoding="ascii")
        quiet = rla.plan_size(A0, sample, labels, frame, 1.0, 1.0)
        self.assertEqual(3600, quiet["positions_affordable_in_window"])
        noisy_labels = self.tmp / "noisy.tsv"
        lines = labels.read_text(encoding="ascii").splitlines()
        rng = random.Random(4)
        out = [lines[0]]
        for line in lines[1:]:
            p = line.split("\t")
            p[2] = str(int(p[2]) + rng.randint(-150, 150))
            out.append("\t".join(p))
        noisy_labels.write_text("\n".join(out) + "\n", encoding="ascii")
        noisy = rla.plan_size(A0, sample, noisy_labels, frame, 1.0, 1.0)
        self.assertGreater(noisy["primary_positions_needed_each"], quiet["primary_positions_needed_each"])
        self.assertTrue(noisy["underpowered"] or noisy["chosen_per_cell"] <= noisy["per_cell_needed"])

    def test_the_smaller_primary_cell_sets_the_size(self):
        rows = [frame_row(i, "adjudicated", 20, None, 0) for i in range(1000)]            # E1 only
        rows += [frame_row(1000 + i, "adjudicated", 80, 90, 0) for i in range(50)]        # E2 only
        pool = {}
        for r in rows:
            pool[r["cell"]] = pool.get(r["cell"], 0) + 1
        for r in rows:
            r["pool"] = pool[r["cell"]]
        frame = self.tmp / "f.tsv"
        rla.write_tsv(frame, rla.FRAME_COLUMNS, rows)
        rng = random.Random(2)
        labels = self.tmp / "l.tsv"
        labels.write_text("\t".join(rla.LABEL_COLUMNS) + "\n" + "".join(
            f"{r['fen']}\t20\t{rng.randint(-250, 250)}\t\t1\t1\n" for r in rows), encoding="ascii")
        plan = rla.plan_size(A0, frame, labels, frame, 1.0, 100.0)
        self.assertEqual({"E1": 1000, "E2": 50}, plan["primary_positions_at_that_per_cell"])
        self.assertGreater(plan["primary_positions_needed_each"], 50)
        self.assertTrue(plan["underpowered"])

    def test_a_cell_with_no_labelled_position_fails_closed(self):
        sample, labels = self.write(shift=13)
        sample_rows = rla.typed_frame(rla.read_tsv(sample, rla.FRAME_COLUMNS))
        one_cell = sample_rows[0]["cell"]
        keep = {r["fen"] for r in sample_rows if r["cell"] == one_cell}
        lines = labels.read_text(encoding="ascii").splitlines()
        labels.write_text("\n".join([lines[0]] + [l for l in lines[1:] if l.split("\t")[0] in keep]) + "\n", encoding="ascii")
        with self.assertRaisesRegex(rla.AuditError, "no labelled position"):
            rla.analyze(A0, sample, labels)


class Frame(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def corpus(self, specs):
        d = self.tmp / "corpus"
        d.mkdir(exist_ok=True)
        lines = []
        for fen6, uid, nat in specs:
            lines.append(json.dumps({"representative_fen6": fen6, "empirical_mean_outcome": 1.0, "natural_count": nat,
                                     "adjudicated_count": 1 - nat, "total": 1, "game_uids": [uid]}))
        (d / "validation.provenance.jsonl").write_text("\n".join(lines) + "\n", encoding="ascii")
        (d / "test.provenance.jsonl").write_text("", encoding="ascii")
        (d / "manifest.json").write_text("{}", encoding="ascii")
        return d

    def test_game_length_comes_from_the_pgn_and_an_impossible_ply_is_left_unknown(self):
        d = self.corpus([("4k3/8/8/8/8/8/8/4K3 w - - 0 10", "s/m.pgn#game-1", 0),      # ply 18 of a 100 ply game
                         ("4k3/8/8/8/8/8/8/4K3 b - - 0 70", "s/m.pgn#game-2", 1),      # ply 139 of a 100 ply game: inconsistent
                         ("4k3/8/8/8/8/8/8/4K3 w - - 0 5", "other/m.pgn#game-1", 1)])
        pgn = self.tmp / "m.pgn"
        pgn.write_text('[Event "?"]\n[PlyCount "100"]\n\n1. e4 *\n\n[Event "?"]\n[PlyCount "100"]\n\n1. e4 *\n', encoding="ascii")
        evals = self.tmp / "e.tsv"
        evals.write_text("e17\te30\n0\t13\n-250\t-237\n500\t513\n", encoding="ascii")
        rows = rla.build_frame(A0, d, evals, [("s/m.pgn", pgn)])
        self.assertEqual(["adjudicated|ge60|balanced|early", "natural|unknown|moderate|later", "natural|unknown|large|early"],
                         [r["cell"] for r in rows])
        self.assertEqual([82, None, None], [r["to_end"] for r in rows])
        self.assertEqual(1, rows[0]["pool"])

    def test_evaluation_rows_must_match_the_corpus(self):
        d = self.corpus([("4k3/8/8/8/8/8/8/4K3 w - - 0 10", "s/m.pgn#game-1", 0)])
        evals = self.tmp / "e.tsv"
        evals.write_text("e17\te30\n0\t13\n0\t13\n", encoding="ascii")
        with self.assertRaises(rla.AuditError):
            rla.build_frame(A0, d, evals, [])
        with self.assertRaises(rla.AuditError):
            rla.build_frame(A0, d, self.tmp / "missing.tsv", [])


class Labeller(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.stub = self.tmp / "stub_uci.py"
        self.stub.write_text(STUB, encoding="utf-8")
        self.sample = self.tmp / "sample.tsv"
        rows = [frame_row(i) for i in range(4)]
        for r in rows:
            r["pool"] = 4
        rows[2]["fen"] = "MATE 4k3/8/8/8/8/8/8/4K3 w - - 0 1"
        rla.write_tsv(self.sample, rla.FRAME_COLUMNS, rows)
        self.fens = [r["fen"] for r in rows]

    def test_labels_every_position_once_with_the_engine_score_and_records_the_settings(self):
        out = self.tmp / "labels.tsv"
        record = rla.label_positions(self.sample, out, self.stub, 12, 32, None)
        labels = rla.read_labels(out)
        self.assertEqual(set(self.fens), set(labels))
        self.assertEqual(str(len(self.fens[0])), labels[self.fens[0]]["cp"])
        self.assertEqual("3", labels[self.fens[2]]["mate"])
        self.assertEqual("12", labels[self.fens[0]]["depth"])
        self.assertEqual(4, record["positions_labelled_now"])
        self.assertEqual(1, record["threads"])
        self.assertTrue(record["hash_cleared_between_positions"])
        self.assertEqual("StubFish 1", record["engine_name"])
        self.assertEqual(64, len(record["engine_sha256"]))
        self.assertNotIn(str(self.tmp), json.dumps(record))

    def test_a_second_run_resumes_and_a_time_limit_stops_early(self):
        out = self.tmp / "labels.tsv"
        stopped = rla.label_positions(self.sample, out, self.stub, 12, 32, 0.0)
        self.assertTrue(stopped["stopped_at_max_seconds"])
        self.assertEqual(0, stopped["positions_labelled_now"])
        rla.label_positions(self.sample, out, self.stub, 12, 32, None)
        again = rla.label_positions(self.sample, out, self.stub, 12, 32, None)
        self.assertEqual(4, again["positions_already_labelled"])
        self.assertEqual(0, again["positions_labelled_now"])
        self.assertEqual(5, len(out.read_text(encoding="ascii").splitlines()))

    def test_the_main_entry_writes_a_run_record_next_to_the_labels(self):
        out = self.tmp / "labels.tsv"
        self.assertEqual(0, rla.main(["label", str(self.sample), str(out), "--engine", str(self.stub), "--depth", "9"]))
        self.assertEqual(1, len(json.loads(out.with_suffix(".meta.json").read_text())))
        self.assertEqual(2, rla.main(["analyze", str(self.sample), str(self.tmp / "nothing.tsv"), str(self.tmp / "r.json")]))

    def test_a_threads_option_other_than_one_is_refused_by_the_shared_driver(self):
        import uci_driver as ud
        with self.assertRaises(ValueError):
            ud.UciEngine(self.stub, options=(("Threads", "4"),))


if __name__ == "__main__":
    unittest.main()
