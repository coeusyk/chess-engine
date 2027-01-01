"""Tests for tools/external_match.py (Phase 23). Nothing here launches an engine or Cute Chess."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ext = load("external_match_under_test", ROOT / "tools/external_match.py")
LauncherError = ext.LauncherError
CONFIG = ext.load_config()
ENGINE = ext.find_engine(CONFIG, "stockfish-19")


def no_probe(block, options):
    """A probe that finds every arm startable and reports the Empyrean pin: no test here starts an engine."""
    return ext.evaluator_check.Probed(None, CONFIG["vex_profiles"]["empyrean-1-v8"]["network_sha256"])


def built(engine=ENGINE, config=CONFIG, **override):
    kw = dict(root="/ext", java="java", vex_jar="/w/vex.jar", games=200, seed=7, tc="5+0.05", concurrency=6,
              pgn_out="/w/m.pgn", openings_file="/w/book.epd")
    kw.update(override)
    return ext.build_arguments(config, engine, **kw)


class Config(unittest.TestCase):
    def test_every_engine_is_pinned_and_sends_only_advertised_non_limiting_options(self):
        for engine in CONFIG["engines"]:
            self.assertRegex(engine["sha256"], r"^[0-9a-f]{64}$", engine["id"])
            ext.check_options(CONFIG, engine)
            self.assertNotIn("UCI_LimitStrength", engine["options"])

    def test_the_vex_baseline_is_the_published_release_asset(self):
        self.assertEqual(CONFIG["vex"]["sha256"], "360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843")
        self.assertEqual(CONFIG["vex"]["source_commit"], "fbae1780acc37cccb623664b17d49f3275d31392")
        self.assertEqual(CONFIG["vex"]["version"], "0.8.1")
        self.assertEqual(CONFIG["vex"]["artifact"], "engine-uci-0.8.1.jar")
        self.assertEqual(CONFIG["vex"]["source"], "published GitHub release v0.8.1")

    def test_ids_are_unique(self):
        ids = [e["id"] for e in CONFIG["engines"]]
        self.assertEqual(len(ids), len(set(ids)))


class Guard(unittest.TestCase):
    def test_a_strength_limiting_option_is_refused_even_if_advertised(self):
        engine = copy.deepcopy(ENGINE)
        engine["options"]["UCI_LimitStrength"] = True
        with self.assertRaisesRegex(LauncherError, "limit strength"):
            built(engine=engine)

    def test_an_unadvertised_option_is_refused(self):
        engine = copy.deepcopy(ENGINE)
        engine["options"]["Hash2"] = 1
        with self.assertRaisesRegex(LauncherError, "not advertised"):
            built(engine=engine)


class GuardVariants(unittest.TestCase):
    def test_case_and_spacing_variants_of_a_banned_option_are_refused(self):
        for variant in ("UCI_Limitstrength", "uci_elo", " Skill   Level ", "NODESTIME"):
            engine = copy.deepcopy(ENGINE)
            engine["uci_options"].append(variant)
            engine["options"][variant] = 1
            with self.assertRaisesRegex(LauncherError, "limit strength", msg=variant):
                ext.check_options(CONFIG, engine)

    def test_the_vex_side_is_guarded_too(self):
        config = copy.deepcopy(CONFIG)
        config["vex"]["options"]["Skill Level"] = 5
        with self.assertRaisesRegex(LauncherError, "Vex: option Skill Level"):
            ext.check_options(config, ENGINE)

    def test_threads_and_hash_must_match_the_match_values(self):
        for name, value in (("Threads", 2), ("Hash", 256)):
            engine = copy.deepcopy(ENGINE)
            engine["options"][name] = value
            with self.assertRaisesRegex(LauncherError, "requires"):
                ext.check_options(CONFIG, engine)
        config = copy.deepcopy(CONFIG)
        config["vex"]["options"]["threads"] = 8
        with self.assertRaisesRegex(LauncherError, "Vex: option threads"):
            ext.check_options(config, ENGINE)

    def test_an_id_must_be_one_word_and_not_vex(self):
        for bad in ("stockfish 19", "Vex", "vex", "a/b", ""):
            engine = copy.deepcopy(ENGINE)
            engine["id"] = bad
            with self.assertRaisesRegex(LauncherError, "must be one word"):
                ext.check_options(CONFIG, engine)


class Launch(unittest.TestCase):
    def test_every_engines_launch_starts_its_pinned_artifact(self):
        for engine in CONFIG["engines"]:
            ext.check_launch_starts_artifact(engine, "/ext", "java")

    def test_a_launch_that_starts_another_file_is_refused(self):
        engine = copy.deepcopy(ext.find_engine(CONFIG, "carballo-1.8"))
        engine["launch"]["args"] = ["-jar", "{root}/carballo-1.8/other.jar"]
        with self.assertRaisesRegex(LauncherError, "does not start the pinned artifact"):
            ext.check_launch_starts_artifact(engine, "/ext", "java")

    def test_a_relative_argument_resolves_against_the_engine_directory(self):
        engine = ext.find_engine(CONFIG, "bagatur-5.5c")
        ext.check_launch_starts_artifact(engine, "/ext", "java")
        moved = copy.deepcopy(engine)
        moved["launch"]["dir"] = "{root}/elsewhere"
        with self.assertRaises(LauncherError):
            ext.check_launch_starts_artifact(moved, "/ext", "java")


class Outputs(unittest.TestCase):
    def test_an_output_may_not_be_a_verified_input_or_another_output(self):
        with self.assertRaisesRegex(LauncherError, "also an input"):
            ext.refuse_aliases(["/w/log.txt", "/w/vex.jar"], ["/w/vex.jar"])
        with self.assertRaisesRegex(LauncherError, "all be different"):
            ext.refuse_aliases(["/w/a", "/w/a"], [])
        ext.refuse_aliases(["/w/a", "/w/b"], ["/w/c"])

    def test_the_pgn_players_come_from_its_headers(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text('[White "Vex"]\n[Black "stockfish-19"]\n\n1. e4 *\n[White "stockfish-19"]\n[Black "Vex"]\n', encoding="utf-8")
            self.assertEqual(ext.pgn_players(str(pgn)), {"Vex", "stockfish-19"})
            self.assertEqual(ext.pgn_players(str(Path(tmp) / "missing.pgn")), set())


class Gates(unittest.TestCase):
    def test_a_running_cute_chess_or_low_memory_refuses_the_launch(self):
        with self.assertRaisesRegex(LauncherError, "already running"):
            ext.refuse_if_busy(8192, free=lambda: 20000, running=lambda: True)
        with self.assertRaisesRegex(LauncherError, "below the 8192 MiB gate"):
            ext.refuse_if_busy(8192, free=lambda: 8000, running=lambda: False)
        ext.refuse_if_busy(8192, free=lambda: 8192, running=lambda: False)

    def test_the_memory_floor_is_in_the_config(self):
        self.assertEqual(CONFIG["match"]["min_free_memory_mib"], 8192)


class Arguments(unittest.TestCase):
    def test_a_fixed_count_paired_match_with_no_adjudication_and_no_sprt(self):
        args = built()
        for forbidden in ("-sprt", "-resign", "-draw", "-book"):
            self.assertNotIn(forbidden, args)
        for required in ("-repeat", "-recover", "-srand"):
            self.assertIn(required, args)
        self.assertEqual(args[args.index("-games") + 1], "200")
        self.assertEqual(args[-2:], ["-srand", "7"])

    def test_one_thread_64_mb_and_the_engine_launch_come_from_the_config(self):
        args = built()
        self.assertEqual(args.count("option.Threads=1"), 2)
        self.assertEqual(args.count("option.Hash=64"), 2)
        self.assertIn("name=stockfish-19", args)
        self.assertTrue(all(" " not in a for a in args if a.startswith("name=")))  # the validator needs \S+ names
        self.assertTrue(any(a.startswith("cmd=") and a.endswith("stockfish-windows-x86-64-universal.exe") for a in args))

    def test_check_options_are_lowercase_booleans(self):
        args = built(engine=ext.find_engine(CONFIG, "carballo-1.8"))
        self.assertIn("option.OwnBook=false", args)
        self.assertIn("option.Hash=64", args)
        self.assertNotIn("option.Threads=1", args[args.index("name=carballo-1.8"):])

    def test_the_opening_order_is_random_unless_a_frozen_file_is_played_in_its_own_order(self):
        base = ["--engine", "stockfish-4", "--vex", "v.jar", "--games", "2", "--seed", "1", "--log-path", "l", "--pgn-path", "p", "--provenance-path", "r"]
        self.assertEqual(ext.parse_args(base).opening_order, "random")
        self.assertEqual(ext.parse_args(base + ["--opening-order", "sequential"]).opening_order, "sequential")
        self.assertIn("order=random", built())
        self.assertIn("order=sequential", built(opening_order="sequential"))

    def test_the_chosen_opening_order_reaches_the_arguments_and_the_record(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "book.epd").write_text("8/8/8/8/8/8/8/K1k5 w - - 0 1\n")
            (root / "v.jar").write_text("")
            argv = ["--engine", "stockfish-4", "--vex", str(root / "v.jar"), "--games", "2", "--seed", "1", "--openings-file", str(root / "book.epd"),
                    "--opening-order", "sequential", "--log-path", str(root / "l"), "--pgn-path", str(root / "p"), "--provenance-path", str(root / "r.json"),
                    "--argument-manifest-path", str(root / "a.json"), "--prepare-only"]
            nothing = {"verify_pin": lambda *a: None, "refuse_unverifiable": lambda *a: None, "check_launch_starts_artifact": lambda *a: None}
            with mock.patch.multiple(ext, **nothing), mock.patch.multiple(
                    ext.sprt_linux, locate_cutechess=lambda env: "cutechess", java_command=lambda env: "java", first_line_of=lambda cmd: "x",
                    build_provenance=lambda **kw: {"parameters": kw["parameters"], "platform": {"wsl": True}, "engines": {"new": {}, "old": {}}}):
                self.assertEqual(ext.run(argv, {CONFIG["root_env"]: folder}), 0)
            self.assertIn("order=sequential", json.loads((root / "a.json").read_text())["Arguments"])
            self.assertEqual(json.loads((root / "r.json").read_text())["parameters"]["opening_order"], "sequential")

    def test_an_unknown_engine_names_the_known_ones(self):
        with self.assertRaisesRegex(LauncherError, "stockfish-19"):
            ext.find_engine(CONFIG, "nope")


class VexProfiles(unittest.TestCase):
    def test_without_a_profile_vex_is_the_published_classical_baseline(self):
        self.assertIs(ext.select_vex(CONFIG, None), CONFIG["vex"])
        self.assertIn("option.EvalType=Classical", built())

    def test_the_empyrean_profile_plays_the_bundled_network_strictly_under_the_same_match_values(self):
        config = ext.with_vex(CONFIG, "empyrean-1-v8")
        self.assertEqual(config["vex"]["sha256"], "aa49aa650b5d753ad3b372685d6fc31da8f99ffc885f5dec90ed0eab6eda0c71")
        self.assertEqual(config["vex"]["source_commit"], "e5db07c7289506002ce59486c43006277ab71f1d")
        args = built(config=config)
        vex_side = args[:args.index("name=stockfish-19")]
        for token in ("option.EvalType=NNUE", "option.StrictNnue=true", "option.Hash=64", "option.Threads=1"):
            self.assertIn(token, vex_side)
        self.assertFalse(any(a.startswith("option.EvalFile=") for a in vex_side))  # the network bundled in the jar
        self.assertIs(CONFIG["vex"], ext.select_vex(CONFIG, None))  # the shared config is not changed

    def test_the_v0100_profiles_are_one_released_jar_with_three_evaluators_and_differ_in_nothing_else(self):
        sides = {name: ext.with_vex(CONFIG, name)["vex"] for name in ("v0.10.0-classical", "v0.10.0-empyrean-1", "v0.10.0-h512-s8-a")}
        self.assertEqual({v["sha256"] for v in sides.values()}, {"c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c"})
        self.assertEqual({v["source_commit"] for v in sides.values()}, {"6f3edc0646d6a135f6de2bc9c64c24a968e891a1"})
        evaluator = {name: {k: v["options"].get(k) for k in ("EvalType", "StrictNnue", "EvalFile")} for name, v in sides.items()}
        self.assertEqual(list(evaluator.values()), [
            {"EvalType": "Classical", "StrictNnue": None, "EvalFile": None}, {"EvalType": "NNUE", "StrictNnue": True, "EvalFile": None},
            {"EvalType": "NNUE", "StrictNnue": True, "EvalFile": "h512_s8_a.nnue"}])  # beside the jar, which is the engine's working directory
        rest = [{k: v for k, v in side["options"].items() if k not in ("EvalType", "StrictNnue", "EvalFile")} for side in sides.values()]
        self.assertTrue(rest[0] == rest[1] == rest[2])
        self.assertEqual([side.get("network_sha256") for side in sides.values()], [
            None, "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748", "31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585"])

    def test_an_unknown_profile_names_the_known_ones(self):
        with self.assertRaisesRegex(LauncherError, "empyrean-1-v8"):
            ext.with_vex(CONFIG, "nope")

    def test_every_built_match_passes_the_identity_check_preflight(self):
        for config in (CONFIG, ext.with_vex(CONFIG, "empyrean-1-v8")):
            for engine in CONFIG["engines"]:  # chess22k and Carballo are Java jars too, and must not count as Vex
                manifest = {"Arguments": built(engine=engine, config=config)}
                pin = config["vex"].get("network_sha256")
                self.assertEqual(ext.evaluator_check.preflight(manifest, None, probe=no_probe, network_sha256=pin), [], engine["id"])
                self.assertEqual(sorted(ext.evaluator_check.vex_sides(manifest)), ["Vex"], engine["id"])

    def test_a_launch_whose_identity_replay_would_differ_is_refused_before_any_game(self):
        def hash_16(options, evaluator, network):
            return {**ext.evaluator_check.replay_options(options, evaluator, network), "Hash": "16"}
        config = ext.with_vex(CONFIG, "empyrean-1-v8")
        with self.assertRaisesRegex(LauncherError, "Hash: match 64, replay 16"):
            ext.refuse_unverifiable(built(config=config), config["vex"], replay=hash_16, probe=no_probe)

    def test_a_launch_whose_own_arm_cannot_start_is_refused_before_any_game(self):
        def own_arm_exits(block, options):
            return ext.evaluator_check.Probed("exited before readyok", None) if options["EvalType"] == "Classical" else no_probe(block, options)
        with self.assertRaisesRegex(LauncherError, "Vex classical replay: exited before readyok"):
            ext.refuse_unverifiable(built(), CONFIG["vex"], probe=own_arm_exits)

    def test_the_classical_baseline_is_not_refused_when_its_network_arm_cannot_start(self):
        def network_arm_exits(block, options):
            return ext.evaluator_check.Probed("exited before readyok", None, True) if options["EvalType"] == "NNUE" else no_probe(block, options)
        ext.refuse_unverifiable(built(), CONFIG["vex"], probe=network_arm_exits)

    def test_the_empyrean_profile_pins_its_network_and_passes_the_pin_to_the_check(self):
        config = ext.with_vex(CONFIG, "empyrean-1-v8")
        self.assertEqual(config["vex"]["network_sha256"], "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748")
        self.assertNotIn("network_sha256", CONFIG["vex"])
        ext.refuse_unverifiable(built(config=config), config["vex"], probe=no_probe)

    def test_a_launch_whose_network_differs_from_the_pin_is_refused_before_any_game(self):
        config = ext.with_vex(CONFIG, "empyrean-1-v8")
        other = ext.evaluator_check.Probed(None, "f" * 64)
        with self.assertRaisesRegex(LauncherError, "f{64}"):
            ext.refuse_unverifiable(built(config=config), config["vex"], probe=lambda b, o: other)

    def test_an_nnue_profile_without_a_pin_is_refused_before_any_game(self):
        profile = {k: v for k, v in CONFIG["vex_profiles"]["empyrean-1-v8"].items() if k != "network_sha256"}
        config = ext.with_vex({**CONFIG, "vex_profiles": {"unpinned": profile}}, "unpinned")
        with self.assertRaisesRegex(LauncherError, "network_sha256"):
            ext.refuse_unverifiable(built(config=config), config["vex"], probe=no_probe)

    def test_the_vex_side_is_started_from_an_explicit_working_directory_and_command(self):
        args = built()
        vex_side = args[:args.index("name=stockfish-19")]
        self.assertIn("dir=/w", vex_side)  # the folder of the Vex jar
        self.assertTrue(any(a.startswith("cmd=") for a in vex_side))

    def test_a_match_is_refused_while_a_jvm_option_variable_is_set(self):
        ext.refuse_jvm_environment({"PATH": "/usr/bin"})
        for name in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"):
            with self.assertRaisesRegex(LauncherError, name):
                ext.refuse_jvm_environment({"PATH": "/usr/bin", name: "-Xmx1g"})


if __name__ == "__main__":
    unittest.main()
