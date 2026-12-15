"""Offline #414 tests. No engine or match process."""
import json
import sys
import tempfile
from unittest.mock import patch
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import external_assessment as a

OPP = "chess22k-1.14"
FEN = '8/8/8/8/8/8/1K6/7k w - - 0 1'


def pair(reason="White mates", termination="normal"):
    pgn = f"""[Event "?"]
[White "Vex"]
[Black "{OPP}"]
[Result "1-0"]
[Termination "{termination}"]
[FEN "{FEN}"]

1-0

[Event "?"]
[White "{OPP}"]
[Black "Vex"]
[Result "0-1"]
[FEN "{FEN}"]

0-1
"""
    log = f"""Finished game 2 ({OPP} vs Vex): 0-1 {{Black mates}}
Finished game 1 (Vex vs {OPP}): 1-0 {{{reason}}}
Score of Vex vs {OPP}: 2 - 0 - 0  [1.000] 2
Finished match
"""
    return log, pgn


class Audit(unittest.TestCase):
    def test_both_colours_and_opponent_flag_stay_in_primary(self):
        r = a.audit(*pair("Black loses on time", "time forfeit"), OPP, 2)
        self.assertTrue(r["valid"], r)
        self.assertEqual((r["wins"], r["score"], r["pairs"]), (2, 1, 1))
        self.assertEqual(r["without_opponent_flags"], {"games": 1, "score": 1, "broken_pairs": 1})
        self.assertEqual(r["exceptions"][0]["loser"], OPP)

    def test_vex_flag(self):
        log, pgn = pair("Black loses on time", "time forfeit")
        swap = lambda s: s.replace("Vex", "TEMP").replace(OPP, "Vex").replace("TEMP", OPP)
        r = a.audit(swap(log), swap(pgn), OPP, 2)
        self.assertFalse(r["valid"])
        self.assertEqual(r["exceptions"][0]["loser"], "Vex")

    def test_abnormal(self):
        for reason, term in [("Black makes an illegal move", "rules infraction"),
                             ("Black disconnects", "abandoned"), ("White wins by adjudication", "adjudication")]:
            with self.subTest(term=term):
                r = a.audit(*pair(reason, term), OPP, 2)
                self.assertFalse(r["valid"])
                self.assertIn(term, str(r))

    def test_missing_pair_wrong_name_or_count(self):
        log, pgn = pair()
        self.assertFalse(a.audit(log, pgn.replace(FEN, FEN.replace(" w ", " b "), 1), OPP, 2)["valid"])
        self.assertFalse(a.audit(log, pgn, "NEW", 2)["valid"])
        self.assertFalse(a.audit(log, pgn, OPP, 100)["valid"])

    def test_two_pair_interval_and_flag_sensitivity(self):
        log, pgn = pair("Black loses on time", "time forfeit")
        extra = pgn.replace(FEN, FEN.replace(" w ", " b ")).replace("time forfeit", "normal")
        extra = extra.replace("1-0", "1/2-1/2").replace("0-1", "1/2-1/2")
        log = log.split("Score")[0] + f"""Finished game 3 (Vex vs {OPP}): 1/2-1/2 {{Draw by stalemate}}
Finished game 4 ({OPP} vs Vex): 1/2-1/2 {{Draw by stalemate}}
Score of Vex vs {OPP}: 2 - 0 - 2  [0.750] 4
Finished match
"""
        r = a.audit(log, pgn + "\n" + extra, OPP, 4)
        self.assertTrue(r["valid"], r)
        self.assertEqual(r["score"], .75)
        self.assertEqual(r["score_95"], [.26, 1])
        self.assertEqual(r["without_opponent_flags"]["score"], 2/3)


def loss(scores, black=False):
    plies = [SimpleNamespace(ply=i+1, uci=f"move{i}", fen_before="fen " + ("b" if (i%2)^black else "w"),
                             score_kind="mate" if cp == "mate" else "cp", score_val=3 if cp == "mate" else cp,
                             depth=12, time_s=.2, piece_count=28) for i, cp in enumerate(scores)]
    return SimpleNamespace(white=OPP if black else "Vex", black="Vex" if black else OPP, game_index=1,
                           start_fen=FEN, plies=plies, annotation_perspective="verified_mover_at_ply",
                           source_sha256="abc", result="1-0" if black else "0-1")


class Screening(unittest.TestCase):
    def test_black_and_history_before_decision(self):
        r = a.screen(loss([5, 100, -49, 150, -90, 151, -200, 160], True))
        self.assertEqual(r["screen"], "unseen")
        self.assertEqual(r["moves"], ["move0", "move1"])
        self.assertEqual((r["played"], r["ply"], r["phase"]), ("move2", 3, "opening"))
        self.assertEqual(a.screen(loss([-50, 150]*3))["screen"], "seen")

    def test_unusable_scores(self):
        for value in (None, "mate", 32726):
            self.assertEqual(a.screen(loss([0, 150, 0, value, 0, 150]))["screen"], "unresolved")
            self.assertEqual(a.screen(loss([value, 150, 0, 150, 0, 150]))["screen"], "unresolved")
        self.assertEqual(a.screen(loss([0, 150]*3), suspect=True)["screen"], "unresolved")

    def test_order_independent_balanced_cap_and_distinct_openings(self):
        base = a.screen(loss([0, 150]*3))
        rows = [dict(base, opponent=opp, game=i, start_fen=f"{i//2} w - - 0 1")
                for opp in (OPP, "stockfish-4") for i in range(80)]
        chosen = a.select(rows + [dict(base, screen="seen")])
        self.assertEqual(chosen, a.select(rows[::-1]))
        self.assertEqual(len(chosen), 30)
        self.assertEqual(len({r["start_fen"] for r in chosen}), 30)
        self.assertEqual(sum(r["opponent"] == OPP for r in chosen), 15)


class Archive(unittest.TestCase):
    def test_registered_stage_and_tampering(self):
        config = a.external_match.load_config()
        engine = a.external_match.find_engine(config, OPP)
        digest = a.archive.sha256_file
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pgn, log, prov = root/"a.pgn", root/"a.log", root/"a.json"
            jar = root/"vex.jar"
            jar.write_bytes(b"wrong release")
            with self.assertRaises(a.external_match.LauncherError):
                a.external_match.verify_pin("Vex", jar, config["vex"]["sha256"])
            lines, games = [], []
            for i in range(50):
                first, second = pair()[0].splitlines()[:2]
                lines.extend([first.replace("game 2", f"game {2*i+2}"), second.replace("game 1", f"game {2*i+1}")])
                games.append(pair()[1].replace(FEN, f"position{i} w - - 0 1"))
            pgn.write_text("\n".join(games))
            log.write_text("\n".join(lines + [f"Score of Vex vs {OPP}: 100 - 0 - 0  [1.000] 100", "Finished match"]))
            manifest = root/"a.postprocess"/"manifest.json"
            manifest.parent.mkdir()
            manifest.write_text(json.dumps(dict(inputs=[dict(sha256=digest(pgn), quarantined=False)])))
            record = dict(schema=a.external_match.SCHEMA, authoritative=True, exit_code=0, pin_recheck=dict(ok=True),
                          config_sha256=digest(a.external_match.CONFIG), external_engine=dict(id=OPP),
                          engines=dict(new=dict(sha256=config["vex"]["sha256"]), old=dict(sha256=engine["sha256"])),
                          parameters=dict(seed=1, games=100, tc="10+0.1", concurrency=6, threads_per_engine=1),
                          completion=dict(state="COMPLETE_CAP", complete_pairs=50),
                          opening_book=dict(sha256=a.BOOK_SHA256), postprocess=dict(ok=True, manifest_sha256=digest(manifest)))
            prov.write_text(json.dumps(record))
            with patch.object(a.archive, "run_pgn_replayer", return_value=("", "")):
                r = a.stage(pgn, log, prov, jar, config)
                self.assertTrue(r["valid"], r)
                self.assertIn("Incomplete replay", r["diagnostic_error"])
            failed = dict(record, postprocess=dict(ok=False, error="timeout"))
            prov.write_text(json.dumps(failed))
            r = a.stage(pgn, log, prov, jar, config)
            self.assertTrue(r["valid"], r)
            self.assertEqual(r["pairs"], 50)
            self.assertIn("timeout", r["diagnostic_error"])
            self.assertNotIn("positions", r)
            prov.write_text(json.dumps(record))
            pgn.write_text(pgn.read_text()+"\n")
            self.assertFalse(a.stage(pgn, log, prov, jar, config)["valid"])
            record["authoritative"] = False
            prov.write_text(json.dumps(record))
            self.assertIn("Provenance", str(a.stage(pgn, log, prov, jar, config)["reasons"]))
