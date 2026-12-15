import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import stratified_error_report as sr  # noqa: E402


def prov_row(fen4, kind, uid, outcome):
    nat, adj = (1, 0) if kind == "natural" else (0, 1) if kind == "adjudicated" else (1, 1)
    return {"fen4": fen4, "natural_count": nat, "adjudicated_count": adj, "total": nat + adj,
            "game_uids": [uid], "empirical_mean_outcome": outcome}


class StratifiedReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = pathlib.Path(self.tmp.name)
        # 6 games of 2 positions each: 3 natural (draws), 3 adjudicated (white wins). Column "good" scores the adjudicated
        # positions as +400 (better for a white win), column "same" repeats the baseline.
        self.prov, self.tsv = d / "p.jsonl", d / "e.tsv"
        rows, evals = [], []
        for g in range(6):
            kind = "natural" if g < 3 else "adjudicated"
            outcome = 0.5 if kind == "natural" else 1.0
            for j in range(2):
                fen4 = "8/8/8/8/8/8/8/%d w KQ -" % (g * 2 + j)  # only the key matters here, not a legal position
                rows.append(prov_row(fen4, kind, "g%d" % g, outcome))
                good = 0 if kind == "natural" else 400
                evals.append("%s\t%s\t0\t%d\t0" % (sr.key_of(fen4), outcome, good))
        self.prov.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="ascii")
        self.tsv.write_text("key\toutcome\tbase\tgood\tsame\n" + "\n".join(evals) + "\n", encoding="ascii")

    def run_report(self, **extra):
        out = pathlib.Path(self.tmp.name) / "r.json"
        argv = ["report", "--provenance", str(self.prov), "--evals", str(self.tsv), "--baseline", "base", "--k", "1.0",
                "--boot", "200", "--out", str(out)]
        with contextlib.redirect_stdout(io.StringIO()):
            sr.main(argv)
        return json.loads(out.read_text())

    def test_key_sorts_castling(self):
        self.assertEqual(sr.key_of("8/8 w qKkQ - 0 1"), "8/8 w KQkq -")

    def test_strata_mse_and_pairing(self):
        rep = self.run_report()["schemes"]["frozen_k"]
        self.assertEqual((rep["natural"]["positions"], rep["natural"]["games"]), (6, 3))
        self.assertEqual((rep["adjudicated"]["positions"], rep["adjudicated"]["games"]), (6, 3))
        self.assertAlmostEqual(rep["natural"]["columns"]["base"]["mse"], 0.0)
        self.assertAlmostEqual(rep["adjudicated"]["columns"]["base"]["mse"], 0.25)
        good = rep["adjudicated"]["columns"]["good"]
        self.assertAlmostEqual(good["mse"], (1.0 - sr.sigmoid(400, 1.0)) ** 2)
        self.assertLess(good["diff_hi"], 0.0)  # better in every resample: interval wholly below zero
        same = rep["all"]["columns"]["same"]
        self.assertEqual((same["diff_to_baseline"], same["diff_lo"], same["diff_hi"]), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(rep["natural"]["columns"]["good"]["diff_to_baseline"], 0.0)

    def test_second_table_with_a_k_per_stratum(self):
        self.assertEqual(list(self.run_report()["schemes"]), ["frozen_k"])
        out = pathlib.Path(self.tmp.name) / "r2.json"
        with contextlib.redirect_stdout(io.StringIO()):
            sr.main(["report", "--provenance", str(self.prov), "--evals", str(self.tsv), "--baseline", "base", "--k", "1.0",
                     "--k-strata", "natural=0.5,adjudicated=2.0", "--boot", "50", "--out", str(out)])
        schemes = json.loads(out.read_text())["schemes"]
        self.assertEqual(schemes["per_stratum_k"]["adjudicated"]["k"], 2.0)
        self.assertEqual(schemes["per_stratum_k"]["natural"]["k"], 0.5)

    def test_missing_provenance_is_an_error(self):
        names, data = sr.load_evals(self.tsv)
        with self.assertRaises(SystemExit):
            sr.join({}, data)

    def test_counts(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sr.main(["counts", "--provenance", str(self.prov)])
        c = json.loads(buf.getvalue())
        self.assertEqual((c["all"]["positions"], c["natural"]["positions"], c["adjudicated"]["games_by_first_uid"]), (12, 6, 3))


if __name__ == "__main__":
    unittest.main()
