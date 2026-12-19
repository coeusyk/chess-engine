"""Tests for tools/evaluator_check.py. Nothing here launches an engine or Cute Chess.

The identity check replays each Vex side's first-move search and compares the printed score with the PGN. A replay only
reproduces a score under the settings the game was played with, so the check takes those settings from the match's own
argument manifest, and its preflight refuses to run when the replay would differ. On 2026-12-19 a copied check replayed at
Hash 16 against a match played at Hash 64 and failed for that reason alone.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("evaluator_check_under_test", ROOT / "tools/evaluator_check.py")


def vex(name, *options):
    return ["-engine", f"name={name}", "cmd=JAVA", "arg=--add-modules", "arg=jdk.incubator.vector", "arg=-jar",
            "arg=RUN\\vex.jar", "proto=uci", *[f"option.{o}" for o in options]]


COMMON = ("Threads=1", "Hash=64", "PawnHashSize=1", "MultiPV=1", "Contempt=0", "OwnBook=false", "SyzygyOnline=false")
INTERNAL = {"Executable": "cutechess-cli", "Arguments": [
    *vex("NEW", *COMMON, "EvalType=NNUE", "EvalFile=RUN\\net.nnue", "StrictNnue=true"),
    *vex("OLD", *COMMON, "EvalType=Classical"),
    "-each", "tc=20+0.2", "-games", "200", "-repeat", "-concurrency", "6", "-srand", "20261222"]}
EXTERNAL = {"Executable": "cutechess-cli", "Arguments": [
    *vex("Vex", "Hash=64", "Threads=1", "EvalType=NNUE", "StrictNnue=true", "OwnBook=false", "SyzygyOnline=false"),
    "-engine", "name=chess22k-1.14", "cmd=JAVA", "arg=-jar", "arg=EXT\\chess22k-1.14.jar", "dir=EXT", "proto=uci",
    "option.Hash=64", "option.Threads=1",
    "-each", "tc=10+0.1", "-games", "100", "-repeat", "-srand", "176428391"]}
CARBALLO = {"Executable": "cutechess-cli", "Arguments": [
    *vex("Vex", "Hash=64", "Threads=1", "EvalType=NNUE", "StrictNnue=true", "OwnBook=false", "SyzygyOnline=false"),
    "-engine", "name=carballo-1.8", "cmd=JAVA", "arg=-jar", "arg=EXT\\carballo-1.8.jar", "dir=EXT", "proto=uci",
    "option.Hash=64", "option.OwnBook=false",
    "-each", "tc=10+0.1", "-games", "100", "-repeat", "-srand", "208731649"]}


def fixed_hash_16(options, evaluator, network):
    """The replay of the check copied into the 2026-12-19 match folder: its own fixed Hash 16."""
    replay = check.replay_options(options, evaluator, network)
    replay["Hash"] = "16"
    return replay


class Manifest(unittest.TestCase):
    def test_each_vex_side_and_its_options_come_from_the_manifest(self):
        sides = check.vex_sides(INTERNAL)
        self.assertEqual(sorted(sides), ["NEW", "OLD"])
        self.assertEqual(sides["NEW"]["Hash"], "64")
        self.assertEqual(sides["NEW"]["EvalType"], "NNUE")
        self.assertEqual(sides["OLD"]["EvalType"], "Classical")

    def test_an_external_java_engine_is_not_a_vex_side(self):
        self.assertEqual(sorted(check.vex_sides(EXTERNAL)), ["Vex"])
        self.assertEqual(sorted(check.vex_sides(CARBALLO)), ["Vex"])

    def test_options_after_each_apply_to_every_engine(self):
        manifest = {"Arguments": [*vex("Vex", "EvalType=NNUE"), "-each", "option.Hash=32", "tc=1+0.01"]}
        self.assertEqual(check.vex_sides(manifest)["Vex"]["Hash"], "32")

    def test_the_replay_starts_the_engine_with_the_match_command_and_jvm_arguments(self):
        block = check.engines(INTERNAL)["NEW"]
        self.assertEqual([block["cmd"], *block["args"]], ["JAVA", "--add-modules", "jdk.incubator.vector", "-jar", "RUN\\vex.jar"])


class Replay(unittest.TestCase):
    def test_both_replays_use_the_match_hash_and_switch_only_the_evaluator(self):
        new = check.vex_sides(INTERNAL)["NEW"]
        network = check.replay_options(new, "nnue", "local.nnue")
        classical = check.replay_options(new, "classical", "local.nnue")
        for replay in (network, classical):
            self.assertEqual(replay["Hash"], "64")
            self.assertEqual(replay["Threads"], "1")
            self.assertEqual(replay["PawnHashSize"], "1")
        self.assertEqual((network["EvalType"], network["EvalFile"], network["StrictNnue"]), ("NNUE", "local.nnue", "true"))
        self.assertEqual(classical["EvalType"], "Classical")
        self.assertNotIn("EvalFile", classical)
        self.assertNotIn("StrictNnue", classical)

    def test_without_a_network_file_the_network_replay_uses_the_bundled_one(self):
        replay = check.replay_options(check.vex_sides(EXTERNAL)["Vex"], "nnue", None)
        self.assertEqual(replay["EvalType"], "NNUE")
        self.assertNotIn("EvalFile", replay)

    def test_a_hash_difference_between_match_and_replay_is_reported(self):
        self.assertEqual(check.disagreements({"Hash": "64", "Threads": "1"}, {"Hash": "16", "Threads": "1"}),
                         ["Hash: match 64, replay 16"])

    def test_the_evaluator_options_are_not_compared(self):
        self.assertEqual(check.disagreements({"Hash": "64", "EvalType": "NNUE"}, {"Hash": "64", "EvalType": "Classical"}), [])


class Preflight(unittest.TestCase):
    def test_a_replay_with_another_hash_is_refused_before_any_game(self):
        errors = check.preflight(INTERNAL, network="local.nnue", replay=fixed_hash_16)
        self.assertTrue(errors)
        self.assertTrue(all("Hash: match 64, replay 16" in e for e in errors), errors)
        self.assertEqual({e.split()[0] for e in errors}, {"NEW", "OLD"})

    def test_the_replay_derived_from_the_manifest_passes(self):
        self.assertEqual(check.preflight(INTERNAL, network="local.nnue"), [])
        self.assertEqual(check.preflight(EXTERNAL, network=None), [])
        self.assertEqual(check.preflight(CARBALLO, network=None), [])  # Carballo has no Threads option, and is not checked

    def test_a_vex_side_without_hash_or_threads_is_refused(self):
        manifest = {"Arguments": vex("Vex", "EvalType=NNUE", "StrictNnue=true")}
        errors = check.preflight(manifest, network=None)
        self.assertIn("Vex: the manifest sets no Hash, so a replay cannot be held to it", errors)
        self.assertIn("Vex: the manifest sets no Threads, so a replay cannot be held to it", errors)

    def test_a_manifest_without_a_vex_side_is_refused(self):
        manifest = {"Arguments": ["-engine", "name=a", "cmd=JAVA", "arg=-jar", "arg=a.jar", "proto=uci", "option.Hash=64"]}
        self.assertEqual(check.preflight(manifest, network=None),
                         ["no Vex side (an engine given Vex's EvalType option) in the manifest"])

    def test_a_side_with_an_evalfile_replays_that_file_by_default(self):
        self.assertEqual(check.replay_options(check.vex_sides(INTERNAL)["NEW"], "nnue")["EvalFile"], "RUN\\net.nnue")
        self.assertEqual(check.preflight(INTERNAL, network=None), [])

    def test_an_option_set_both_per_engine_and_under_each_is_refused(self):
        manifest = {"Arguments": [*vex("Vex", "Hash=64", "Threads=1"), "-each", "option.Hash=16"]}
        self.assertEqual(check.preflight(manifest, network=None), ["Vex: option Hash is set both for the engine and under -each"])


class Verdict(unittest.TestCase):
    def test_the_own_evaluator_needs_90_percent_and_the_other_at_most_20(self):
        own = {"NEW": "nnue", "OLD": "classical"}
        passing = {"NEW": {"searches": 100, "nnue": 90, "classical": 20}, "OLD": {"searches": 100, "classical": 95, "nnue": 3}}
        self.assertTrue(check.passes(passing, own))
        failing = {"NEW": {"searches": 100, "nnue": 9, "classical": 3}, "OLD": {"searches": 100, "classical": 13, "nnue": 2}}
        self.assertFalse(check.passes(failing, own))
        self.assertFalse(check.passes({"NEW": {"searches": 0, "nnue": 0, "classical": 0}}, {"NEW": "nnue"}))


class FirstMoves(unittest.TestCase):
    def test_only_games_a_vex_side_starts_are_sampled(self):
        pgn = ('[Event "?"]\n[White "Vex"]\n[Black "chess22k-1.14"]\n[FEN "8/8/8/8/8/8/8/K6k w - - 0 1"]\n\n'
               '1. Kb1 {+0.25/12 0.5s} Kg1 {-0.10/11 0.4s} 1-0\n\n'
               '[Event "?"]\n[White "chess22k-1.14"]\n[Black "Vex"]\n[FEN "8/8/8/8/8/8/8/K6k w - - 0 1"]\n\n'
               '1. Kb1 {+0.30/13 0.5s} Kg1 {-1.50/9 0.4s} 0-1\n')
        self.assertEqual(check.first_moves(pgn, {"Vex"}), [("Vex", "8/8/8/8/8/8/8/K6k w - - 0 1", 25, 12)])


if __name__ == "__main__":
    unittest.main()
