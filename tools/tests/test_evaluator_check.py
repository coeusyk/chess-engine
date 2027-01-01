"""Tests for tools/evaluator_check.py. Nothing here launches a JVM, a real engine or Cute Chess.

The identity check replays each Vex side's first-move search and compares the printed score with the PGN. A replay only
reproduces a score under the settings the game was played with, so the check takes those settings from the match's own
argument manifest, and its preflight refuses to run when the replay would differ. On 2026-12-19 a copied check replayed at
Hash 16 against a match played at Hash 64 and failed for that reason alone.

Engine processes in these tests are a tiny fake UCI engine, a Python script written to a temporary folder.
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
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


check = load("evaluator_check_under_test", ROOT / "tools/evaluator_check.py")


def vex(name, *options):
    return ["-engine", f"name={name}", "cmd=JAVA", "arg=--add-modules", "arg=jdk.incubator.vector", "arg=-jar",
            "arg=RUN\\vex.jar", "dir=/run/vex", "proto=uci", *[f"option.{o}" for o in options]]


PIN = "0123456789abcdef" * 4  # the network identity the tests pin; the fake engines report it too
OTHER_PIN = "fedcba9876543210" * 4


def no_probe(block, options):
    """A probe that finds every arm startable, so that a test of the settings does not start an engine."""
    return check.Probed(None, PIN)


def pf(manifest, network=None, **kw):
    """preflight() with the pinned network identity, which every NNUE side needs."""
    kw.setdefault("network_sha256", PIN)
    return check.preflight(manifest, network, **kw)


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

    def test_launch_settings_under_each_reach_every_engine(self):
        manifest = {"Arguments": ["-engine", "name=Vex", "proto=uci", "option.EvalType=NNUE",
                                  "-each", "cmd=JAVA", "dir=/shared", "arg=-Xmx512m", "tc=1+0.01"]}
        block = check.engines(manifest)["Vex"]
        self.assertEqual((block["cmd"], block["dir"], block["args"]), ("JAVA", "/shared", ["-Xmx512m"]))

    def test_a_launch_setting_given_both_for_the_engine_and_under_each_is_refused(self):
        manifest = {"Arguments": ["-engine", "name=Vex", "dir=/a", "option.EvalType=NNUE", "-each", "dir=/b"]}
        with self.assertRaisesRegex(ValueError, "dir is set both for the engine and under -each"):
            check.engines(manifest)

    def test_two_engines_with_one_name_are_refused(self):
        manifest = {"Arguments": [*vex("Vex", "EvalType=NNUE"), *vex("Vex", "EvalType=Classical")]}
        self.assertEqual(pf(manifest, None, probe=no_probe), ["engine name Vex is used twice"])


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

    def test_the_evaluator_type_is_not_compared(self):
        self.assertEqual(check.disagreements({"Hash": "64", "EvalType": "NNUE"}, {"Hash": "64", "EvalType": "Classical"}), [])

    def test_an_option_only_the_replay_sends_is_a_disagreement(self):
        self.assertEqual(check.disagreements({"Hash": "64"}, {"Hash": "64", "Ponder": "true"}),
                         ["Ponder: match (not set), replay true"])

    def test_an_option_only_the_match_sets_is_a_disagreement(self):
        self.assertEqual(check.disagreements({"Hash": "64", "Contempt": "0"}, {"Hash": "64"}),
                         ["Contempt: match 0, replay (not sent)"])

    def test_option_names_are_compared_ignoring_case(self):
        self.assertEqual(check.disagreements({"Hash": "64", "EvalType": "NNUE"}, {"HASH": "64", "evaltype": "NNUE"}), [])

    def test_a_lower_case_evaltype_is_replaced_not_sent_beside_the_new_one(self):
        replay = check.replay_options({"hash": "64", "evaltype": "NNUE", "evalfile": "a.nnue", "strictnnue": "true"}, "classical")
        self.assertEqual(replay, {"hash": "64", "EvalType": "Classical"})


class Preflight(unittest.TestCase):
    def test_a_replay_with_another_hash_is_refused_before_any_game(self):
        errors = pf(INTERNAL, network=None, replay=fixed_hash_16, probe=no_probe)
        self.assertTrue(errors)
        self.assertTrue(all("Hash: match 64, replay 16" in e for e in errors), errors)
        self.assertEqual({e.split()[0] for e in errors}, {"NEW", "OLD"})

    def test_the_replay_derived_from_the_manifest_passes(self):
        self.assertEqual(pf(INTERNAL, network=None, probe=no_probe), [])
        self.assertEqual(pf(EXTERNAL, network=None, probe=no_probe), [])
        self.assertEqual(pf(CARBALLO, network=None, probe=no_probe), [])  # Carballo has no Threads option, and is not checked

    def test_a_vex_side_without_hash_or_threads_is_refused(self):
        manifest = {"Arguments": vex("Vex", "EvalType=NNUE", "StrictNnue=true")}
        errors = pf(manifest, network=None, probe=no_probe)
        self.assertIn("Vex: the manifest sets no Hash, so a replay cannot be held to it", errors)
        self.assertIn("Vex: the manifest sets no Threads, so a replay cannot be held to it", errors)

    def test_a_manifest_without_a_vex_side_is_refused(self):
        manifest = {"Arguments": ["-engine", "name=a", "cmd=JAVA", "arg=-jar", "arg=a.jar", "proto=uci", "option.Hash=64"]}
        self.assertEqual(pf(manifest, network=None, probe=no_probe),
                         ["no Vex side (an engine given Vex's EvalType option) in the manifest"])

    def test_a_side_with_an_evalfile_replays_that_file_by_default(self):
        self.assertEqual(check.replay_options(check.vex_sides(INTERNAL)["NEW"], "nnue")["EvalFile"], "RUN\\net.nnue")
        self.assertEqual(pf(INTERNAL, network=None, probe=no_probe), [])

    def test_an_option_set_both_per_engine_and_under_each_is_refused(self):
        manifest = {"Arguments": [*vex("Vex", "Hash=64", "Threads=1"), "-each", "option.Hash=16"]}
        self.assertEqual(pf(manifest, network=None, probe=no_probe),
                         ["Vex: option Hash is set both for the engine and under -each"])

    # Item 1: both directions, names ignoring case.
    def test_an_option_the_replay_adds_is_refused(self):
        def adds_ponder(options, evaluator, network):
            return {**check.replay_options(options, evaluator, network), "Ponder": "true"}
        errors = pf(INTERNAL, None, replay=adds_ponder, probe=no_probe)
        self.assertTrue(errors)
        self.assertTrue(all("Ponder: match (not set), replay true" in e for e in errors), errors)

    def test_an_option_the_replay_drops_is_refused(self):
        def drops_contempt(options, evaluator, network):
            return {k: v for k, v in check.replay_options(options, evaluator, network).items() if k != "Contempt"}
        errors = pf(INTERNAL, None, replay=drops_contempt, probe=no_probe)
        self.assertEqual({e.split()[0] for e in errors}, {"NEW", "OLD"})
        self.assertTrue(all("Contempt: match 0, replay (not sent)" in e for e in errors), errors)

    def test_option_names_in_another_case_are_the_same_option(self):
        manifest = {"Arguments": vex("Vex", "hash=64", "THREADS=1", "evaltype=NNUE", "STRICTNNUE=true")}
        self.assertEqual(pf(manifest, None, probe=no_probe), [])

        def shouting(options, evaluator, network):
            return {k.upper(): v for k, v in check.replay_options(options, evaluator, network).items()}
        self.assertEqual(pf(INTERNAL, None, replay=shouting, probe=no_probe), [])

    # Item 2: the network of the side's own evaluator is compared.
    def test_a_network_that_differs_from_the_own_arm_evalfile_is_refused(self):
        errors = pf(INTERNAL, network="local.nnue", probe=no_probe)
        self.assertEqual(errors, ["NEW nnue replay: EvalFile: match RUN\\net.nnue, replay local.nnue"])

    def test_a_network_for_a_match_that_bundles_its_network_is_refused(self):
        errors = pf(EXTERNAL, network="other.nnue", probe=no_probe)
        self.assertEqual(errors, ["Vex nnue replay: EvalFile: match (not set), replay other.nnue"])

    def test_a_network_is_allowed_for_the_arm_that_is_not_the_sides_own(self):
        manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=Classical")}
        self.assertEqual(pf(manifest, network="local.nnue", probe=no_probe), [])

    # Item 3: launch settings.
    def test_a_vex_side_without_a_working_directory_is_refused(self):
        manifest = {"Arguments": ["-engine", "name=Vex", "cmd=JAVA", "arg=-jar", "arg=v.jar", "proto=uci",
                                  "option.Hash=64", "option.Threads=1", "option.EvalType=NNUE"]}
        errors = pf(manifest, None, probe=no_probe)
        self.assertEqual(errors, ["Vex: the manifest names no working directory (dir=), so the replay would start in the caller's directory"])

    def test_a_vex_side_without_a_command_is_refused(self):
        manifest = {"Arguments": ["-engine", "name=Vex", "dir=/run/vex", "proto=uci",
                                  "option.Hash=64", "option.Threads=1", "option.EvalType=NNUE"]}
        errors = pf(manifest, None, probe=no_probe)
        self.assertEqual(errors, ["Vex: the manifest names no command (cmd=), so the replay could not start the engine the match did"])

    def test_launch_settings_given_under_each_count_as_explicit(self):
        manifest = {"Arguments": ["-engine", "name=Vex", "proto=uci", "option.Hash=64", "option.Threads=1", "option.EvalType=NNUE",
                                  "-each", "cmd=JAVA", "dir=/run/vex"]}
        self.assertEqual(pf(manifest, None, probe=no_probe), [])

    def test_a_relative_working_directory_is_refused(self):
        manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=NNUE")}
        manifest["Arguments"][manifest["Arguments"].index("dir=/run/vex")] = "dir=vex"
        errors = pf(manifest, None, probe=no_probe)
        self.assertEqual(len(errors), 1)
        self.assertIn("not an absolute path", errors[0])

    # Item 4: every Vex side.
    def test_a_second_vex_side_with_a_lower_case_evaltype_is_checked_too(self):
        manifest = {"Arguments": [*vex("A", "Hash=64", "Threads=1", "EvalType=Classical"),
                                  *vex("B", "hash=64", "threads=1", "evaltype=NNUE", "StrictNnue=true")]}
        self.assertEqual(sorted(check.vex_sides(manifest)), ["A", "B"])
        errors = pf(manifest, None, replay=fixed_hash_16, probe=no_probe)
        self.assertEqual({e.split()[0] for e in errors}, {"A", "B"})

    # Item 5: every arm is started once.
    def test_every_arm_of_every_vex_side_is_probed_once(self):
        probed = []

        def record(block, options):
            probed.append((block["dir"], options["EvalType"]))
            return no_probe(block, options)
        self.assertEqual(pf(INTERNAL, None, probe=record), [])
        self.assertEqual(sorted(probed), [("/run/vex", "Classical")] * 2 + [("/run/vex", "NNUE")] * 2)

    def test_an_own_arm_that_cannot_start_is_refused_and_named(self):
        def exits(evaluator):
            return lambda block, options: check.Probed("exited before readyok", None) if options["EvalType"] == evaluator else no_probe(block, options)
        classical = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=Classical")}
        nnue = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=NNUE")}
        self.assertEqual(pf(classical, None, probe=exits("Classical")), ["Vex classical replay: exited before readyok"])
        self.assertEqual(pf(nnue, None, probe=exits("NNUE")), ["Vex nnue replay: exited before readyok"])

    def test_the_contrast_arm_of_an_nnue_side_must_start(self):
        manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=NNUE")}
        refused = pf(manifest, None, probe=lambda b, o: check.Probed("exited before readyok", None) if o["EvalType"] == "Classical" else no_probe(b, o))
        self.assertEqual(refused, ["Vex classical replay: exited before readyok"])

    def test_the_network_arm_of_a_classical_side_may_be_unavailable_and_is_recorded(self):
        manifest = {"Arguments": [*vex("A", "Hash=64", "Threads=1", "EvalType=Classical"), *vex("B", "Hash=64", "Threads=1", "EvalType=Classical")]}
        found = {}
        probe = lambda b, o: check.Probed("the engine exited with code 2 without answering readyok", None, True) if o["EvalType"] == "NNUE" else no_probe(b, o)
        self.assertEqual(pf(manifest, None, probe=probe, found=found), [])
        self.assertEqual(found["contrast_unavailable"], {s: "the engine exited with code 2 without answering readyok" for s in "AB"})
        self.assertEqual(found["network_sha256"], {})

    def test_a_network_arm_that_hangs_or_cannot_start_on_a_classical_side_is_still_refused(self):
        manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=Classical")}
        for reason in ("no readyok within 60 s", "cannot start: [Errno 2] No such file or directory"):
            found = {}
            probe = lambda b, o: check.Probed(reason, None) if o["EvalType"] == "NNUE" else no_probe(b, o)
            self.assertEqual(pf(manifest, None, probe=probe, found=found), [f"Vex nnue replay: {reason}"])
            self.assertEqual(found["contrast_unavailable"], {})

    def test_a_padded_nnue_evaltype_is_still_nnue_and_is_held_to_the_pin(self):
        manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=NNUE ")}
        self.assertEqual(check.own_evaluator(check.vex_sides(manifest)["Vex"]), "nnue")
        errors = pf(manifest, None, probe=lambda b, o: check.Probed(None, OTHER_PIN))
        self.assertEqual(len(errors), 1)
        self.assertIn(OTHER_PIN, errors[0])
        self.assertEqual(pf(manifest, None, probe=no_probe), [])
        self.assertEqual(len(check.preflight(manifest, None, probe=no_probe)), 1)  # and needs a pin

    def test_an_evaltype_that_is_neither_classical_nor_nnue_is_refused(self):
        for value in ("Hybrid", "", "  "):
            manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", f"EvalType={value}")}
            errors = pf(manifest, None, probe=no_probe)
            self.assertEqual(len(errors), 1, value)
            self.assertIn("neither Classical nor NNUE", errors[0])

    def test_a_network_arm_that_ended_with_status_0_without_readyok_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "engine.py"
            script.write_text(FAKE_ENGINE, encoding="utf-8")
            manifest = {"Arguments": ["-engine", "name=Vex", f"cmd={sys.executable}", f"arg={script}", "arg=quiet_nnue",
                                      f"dir={tmp}", "proto=uci", "option.Hash=64", "option.Threads=1", "option.EvalType=Classical"]}
            found = {}
            errors = check.preflight(manifest, None, found=found)
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("Vex nnue replay: "), errors)
        self.assertEqual(found["contrast_unavailable"], {})

    def test_the_network_arm_of_a_classical_side_that_starts_is_used(self):
        found = {}
        manifest = {"Arguments": vex("Vex", "Hash=64", "Threads=1", "EvalType=Classical")}
        self.assertEqual(pf(manifest, None, probe=no_probe, found=found), [])
        self.assertEqual(found["contrast_unavailable"], {})

    # The network an NNUE side loads is pinned by its SHA-256.
    def test_an_nnue_side_without_a_pinned_network_is_refused_and_named(self):
        errors = check.preflight(INTERNAL, None, probe=no_probe)
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("NEW: "), errors)
        self.assertIn("network_sha256", errors[0])

    def test_no_engine_is_started_for_an_nnue_side_without_a_pin(self):
        def never(block, options):
            raise AssertionError("an engine was started")
        self.assertTrue(check.preflight(INTERNAL, None, probe=never))

    def test_a_malformed_pin_is_refused(self):
        for bad in ("abc", PIN[:-1], PIN + "0", "g" * 64, ""):
            errors = check.preflight(INTERNAL, None, probe=no_probe, network_sha256=bad)
            self.assertEqual(len(errors), 1, bad)
            self.assertIn("64 hexadecimal digits", errors[0])

    def test_a_pin_in_capitals_is_accepted(self):
        self.assertEqual(check.preflight(INTERNAL, None, probe=no_probe, network_sha256=PIN.upper()), [])

    def test_an_nnue_side_that_reports_another_network_is_refused_naming_both_hashes(self):
        errors = pf(INTERNAL, None, probe=lambda b, o: check.Probed(None, OTHER_PIN))
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("NEW nnue replay: "), errors)
        self.assertIn(PIN, errors[0])
        self.assertIn(OTHER_PIN, errors[0])

    def test_an_nnue_side_that_reports_no_network_identity_is_refused(self):
        errors = pf(INTERNAL, None, probe=lambda b, o: check.Probed(None, None))
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("NEW nnue replay: "), errors)
        self.assertIn("no network identity", errors[0])

    def test_the_hash_each_nnue_own_arm_reported_is_recorded(self):
        found = {}
        self.assertEqual(pf(INTERNAL, None, probe=no_probe, found=found), [])
        self.assertEqual(found["network_sha256"], {"NEW": PIN})

    def test_an_arm_that_ends_before_readyok_is_refused_even_when_it_reported_a_hash(self):
        errors = pf(INTERNAL, None, probe=lambda b, o: check.Probed("exited before readyok", PIN, True))
        self.assertIn("NEW nnue replay: exited before readyok", errors)
        self.assertEqual(len(errors), 3, errors)  # NEW's two arms and OLD's classical arm; no hash comparison on top

    def test_no_engine_is_started_for_a_manifest_that_is_already_refused(self):
        def never(block, options):
            raise AssertionError("an engine was started")
        self.assertTrue(pf(INTERNAL, None, replay=fixed_hash_16, probe=never))

    def test_a_classical_match_on_a_jar_without_a_usable_network_passes_with_the_contrast_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "engine.py"
            script.write_text(FAKE_ENGINE, encoding="utf-8")
            manifest = {"Arguments": ["-engine", "name=Vex", f"cmd={sys.executable}", f"arg={script}", "arg=needs_network",
                                      f"dir={tmp}", "proto=uci", "option.Hash=64", "option.Threads=1", "option.EvalType=Classical"]}
            found = {}
            self.assertEqual(check.preflight(manifest, None, found=found), [])
        self.assertEqual(list(found["contrast_unavailable"]), ["Vex"])
        self.assertIn("readyok", found["contrast_unavailable"]["Vex"])

    def test_an_nnue_match_on_a_jar_whose_network_is_missing_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "engine.py"
            script.write_text(FAKE_ENGINE, encoding="utf-8")
            manifest = {"Arguments": ["-engine", "name=Vex", f"cmd={sys.executable}", f"arg={script}", "arg=needs_network",
                                      f"dir={tmp}", "proto=uci", "option.Hash=64", "option.Threads=1", "option.EvalType=NNUE"]}
            errors = check.preflight(manifest, None, network_sha256=PIN)
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("Vex nnue replay: "), errors)


FAKE_ENGINE = '''
import os, sys, time
mode = sys.argv[1]
if mode == "exits":
    sys.exit(3)
for line in sys.stdin:
    words = line.split()
    if not words:
        continue
    if words[0] == "uci":
        print("uciok", flush=True)
    elif words[0] == "setoption" and mode in ("sha", "sha_bundled") and words[-1] == "NNUE":
        print("info string NNUE network loaded: empyrean.nnue", flush=True)
        print("info string NNUE network sha256 " + "0123456789abcdef" * 4 + (" (bundled)" if mode == "sha_bundled" else ""), flush=True)
    elif words[:5] == ["setoption", "name", "EvalType", "value", "NNUE"] and mode == "quiet_nnue":
        mode = "mute"  # answers every other command, but never readyok once the network is selected
    elif words[0] == "setoption" and mode == "sha_short":
        print("info string NNUE network sha256 0123", flush=True)
    elif words[:5] == ["setoption", "name", "EvalType", "value", "NNUE"] and mode == "needs_network":
        sys.exit(1)
    elif words[0] == "isready":
        if mode == "hangs":
            time.sleep(60)
        if mode != "mute":
            print("readyok", flush=True)
        if mode == "sha_after":
            print("info string NNUE network sha256 " + "0123456789abcdef" * 4, flush=True)
    elif words[0] == "go":
        depth = words[2]
        if mode == "multipv":
            print(f"info depth {depth} multipv 1 score cp 31", flush=True)
            print(f"info depth {depth} multipv 2 score cp 18", flush=True)
        elif mode == "multipv_second_last":
            print(f"info depth {depth} multipv 2 score cp 18", flush=True)
            print(f"info depth {depth} score cp 31", flush=True)
            print(f"info depth {depth} multipv 2 score cp 12", flush=True)
        elif mode == "mate":
            print(f"info depth {depth} score mate 5", flush=True)
        else:
            leaked = sum(k in os.environ for k in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"))
            print(f"info depth {depth} score cp {leaked}", flush=True)
        print("bestmove e2e4", flush=True)
    elif words[0] == "quit":
        break
'''
INITIAL = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"


class FakeEngine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.script = Path(self.tmp.name) / "engine.py"
        self.script.write_text(FAKE_ENGINE, encoding="utf-8")

    def block(self, mode):
        return {"cmd": sys.executable, "args": [str(self.script), mode], "dir": self.tmp.name, "options": {}}

    def scores(self, mode):
        return check.search(self.block(mode), {"Hash": "64"}, [("Vex", INITIAL, ("cp", 0), 3)])

    def test_an_engine_that_answers_readyok_is_started(self):
        self.assertEqual(check.probe(self.block("ok"), {"Hash": "64"}), check.Probed(None, None))

    def test_an_engine_that_exits_at_once_is_not_startable(self):
        self.assertIn("readyok", check.probe(self.block("exits"), {}).reason)

    def test_an_engine_that_never_answers_readyok_is_not_startable(self):
        self.assertIn("readyok", check.probe(self.block("mute"), {}).reason)

    def test_an_engine_that_stops_answering_is_given_up_after_the_timeout(self):
        self.assertIn("within", check.probe(self.block("hangs"), {}, timeout=1).reason)

    def test_a_command_that_does_not_exist_is_not_startable(self):
        self.assertIn("cannot start", check.probe({"cmd": "no-such-engine-here", "args": [], "dir": self.tmp.name}, {}).reason)

    def test_a_digest_printed_after_readyok_is_not_the_identity(self):
        self.assertEqual(check.probe(self.block("sha_after"), {}), check.Probed(None, None))

    def test_only_a_process_that_ended_on_its_own_with_a_failing_status_counts_as_exited(self):
        self.assertTrue(check.probe(self.block("exits"), {}).exited)  # status 3
        self.assertFalse(check.probe(self.block("mute"), {}).exited)  # obeyed quit, status 0
        self.assertFalse(check.probe(self.block("hangs"), {}, timeout=1).exited)
        self.assertFalse(check.probe({"cmd": "no-such-engine-here", "args": [], "dir": self.tmp.name}, {}).exited)
        self.assertFalse(check.probe(self.block("ok"), {}).exited)

    def test_the_reported_network_hash_is_read_with_and_without_the_bundled_suffix(self):
        for mode in ("sha", "sha_bundled"):
            self.assertEqual(check.probe(self.block(mode), {"EvalType": "NNUE"}), check.Probed(None, PIN), mode)

    def test_a_line_that_is_not_a_sha256_is_no_network_identity(self):
        self.assertEqual(check.probe(self.block("sha_short"), {"EvalType": "NNUE"}), check.Probed(None, None))

    def test_the_replay_process_does_not_inherit_jvm_option_variables(self):
        leaking = {"JAVA_TOOL_OPTIONS": "-Xmx1m", "_JAVA_OPTIONS": "-Xmx1m", "JDK_JAVA_OPTIONS": "-Xmx1m"}
        with mock.patch.dict(os.environ, leaking):
            self.assertEqual(self.scores("ok"), [("cp", 0)])

    # Item 10.
    def test_only_the_principal_variation_score_is_taken(self):
        self.assertEqual(self.scores("multipv"), [("cp", 31)])

    def test_a_line_without_multipv_counts_as_the_principal_variation(self):
        self.assertEqual(self.scores("multipv_second_last"), [("cp", 31)])

    # Item 7.
    def test_a_mate_score_of_the_replay_is_read_as_a_mate_score(self):
        self.assertEqual(self.scores("mate"), [("mate", 5)])


def game(white, black, movetext, fen=None):
    tags = ['[Event "t"]', f'[White "{white}"]', f'[Black "{black}"]'] + ([f'[FEN "{fen}"]'] if fen else [])
    return "\n".join(tags) + "\n\n" + movetext + "\n\n"


class Verdict(unittest.TestCase):
    def test_the_own_evaluator_needs_90_percent_and_the_other_at_most_20(self):
        own = {"NEW": "nnue", "OLD": "classical"}
        passing = {"NEW": {"searches": 100, "nnue": 90, "classical": 20}, "OLD": {"searches": 100, "classical": 95, "nnue": 3}}
        self.assertTrue(check.passes(passing, own))
        failing = {"NEW": {"searches": 100, "nnue": 9, "classical": 3}, "OLD": {"searches": 100, "classical": 13, "nnue": 2}}
        self.assertFalse(check.passes(failing, own))
        self.assertFalse(check.passes({"NEW": {"searches": 0, "nnue": 0, "classical": 0}}, {"NEW": "nnue"}))

    def test_a_side_whose_contrast_is_unavailable_passes_on_its_own_evaluator_alone(self):
        def side(own):
            return {"searches": 100, "unverifiable": 0, "classical": own, "nnue": None, "contrast_unavailable": "no network"}
        self.assertTrue(check.passes({"Vex": side(90)}, {"Vex": "classical"}))
        self.assertFalse(check.passes({"Vex": side(89)}, {"Vex": "classical"}))
        self.assertFalse(check.passes({"Vex": {**side(0), "searches": 0}}, {"Vex": "classical"}))

    def test_a_side_with_an_unavailable_contrast_does_not_relax_another_side(self):
        results = {"A": {"searches": 100, "classical": 95, "nnue": None, "contrast_unavailable": "no network"},
                   "B": {"searches": 100, "nnue": 95, "classical": 30}}
        self.assertFalse(check.passes(results, {"A": "classical", "B": "nnue"}))


class FirstMoves(unittest.TestCase):
    def test_only_games_a_vex_side_starts_are_sampled(self):
        pgn = ('[Event "?"]\n[White "Vex"]\n[Black "chess22k-1.14"]\n[FEN "8/8/8/8/8/8/8/K6k w - - 0 1"]\n\n'
               '1. Kb1 {+0.25/12 0.5s} Kg1 {-0.10/11 0.4s} 1-0\n\n'
               '[Event "?"]\n[White "chess22k-1.14"]\n[Black "Vex"]\n[FEN "8/8/8/8/8/8/8/K6k w - - 0 1"]\n\n'
               '1. Kb1 {+0.30/13 0.5s} Kg1 {-1.50/9 0.4s} 0-1\n')
        self.assertEqual(check.first_moves(pgn, {"Vex"}), [("Vex", "8/8/8/8/8/8/8/K6k w - - 0 1", ("cp", 25), 12)])

    # Item 6.
    def test_a_mate_score_on_the_first_move_does_not_borrow_the_opponents_next_score(self):
        pgn = game("Vex", "Other", "1. e4 {+M5/13 0.1s} e5 {+0.25/12 0.1s} 1-0", INITIAL)
        self.assertEqual(check.first_moves(pgn, {"Vex"}), [("Vex", INITIAL, ("mate", 5), 13)])

    def test_the_score_is_on_the_black_first_move_when_the_position_has_black_to_move(self):
        pgn = game("Other", "Vex", "1... e5 {-0.40/9 0.2s} 2. Nf3 {+0.10/9 0.2s} 0-1", AFTER_E4)
        self.assertEqual(check.first_moves(pgn, {"Vex"}), [("Vex", AFTER_E4, ("cp", -40), 9)])

    def test_a_vex_side_that_does_not_have_the_move_in_the_start_position_is_not_sampled(self):
        pgn = game("Other", "Vex", "1. e4 {+0.30/9 0.2s} e5 {+0.25/12 0.1s} 1-0", INITIAL)
        self.assertEqual(check.first_moves(pgn, {"Vex"}), [])

    # Item 7.
    def test_mate_scores_are_read_with_and_without_a_depth_suffix(self):
        with_depth = game("Vex", "Other", "1. e4 {-M3/7 0.1s} e5 {+0.25/12 0.1s}", INITIAL)
        without = game("Vex", "Other", "1. e4 {-M3 0.1s} e5 {+0.25/12 0.1s}", INITIAL)
        self.assertEqual(check.first_moves(with_depth, {"Vex"}), [("Vex", INITIAL, ("mate", -3), 7)])
        self.assertEqual(check.first_moves(without, {"Vex"}), [("Vex", INITIAL, ("mate", -3), None)])

    # Item 8.
    def test_a_game_without_a_fen_tag_starts_from_the_initial_position(self):
        pgn = game("Vex", "Other", "1. e4 {+0.30/9 0.2s} e5 {+0.25/12 0.1s} 1-0")
        self.assertEqual(check.first_moves(pgn, {"Vex"}), [("Vex", INITIAL, ("cp", 30), 9)])

    # Item 9.
    def test_a_game_with_no_usable_score_is_kept_as_unverifiable(self):
        pgn = (game("Vex", "Other", "1. e4 {+0.30/9 0.2s} e5 {+0.25/12 0.1s}", INITIAL)
               + game("Vex", "Other", "1. d4 {book} d5 {+0.25/12 0.1s}", INITIAL)
               + game("Vex", "Other", "1. c4 c5", INITIAL)
               + game("Vex", "Other", "1-0", INITIAL))
        rows = check.first_moves(pgn, {"Vex"})
        self.assertEqual([r[2:] for r in rows], [(("cp", 30), 9), (None, None), (None, None), (None, None)])

    def test_unverifiable_games_stay_in_the_denominator_of_the_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "engine.py"
            script.write_text(FAKE_ENGINE, encoding="utf-8")
            manifest = Path(tmp) / "args.json"
            manifest.write_text(json.dumps({"Arguments": [
                "-engine", "name=Vex", f"cmd={sys.executable}", f"arg={script}", "arg=ok", f"dir={tmp}", "proto=uci",
                "option.Hash=64", "option.Threads=1", "option.EvalType=Classical"]}), encoding="utf-8")
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text(game("Vex", "Other", "1. e4 {+0.00/3 0.2s} e5", INITIAL)
                           + game("Vex", "Other", "1. d4 {book} d5", INITIAL), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check.main(["--manifest", str(manifest), "--pgn", str(pgn)])
        report = json.loads(out.getvalue()[out.getvalue().index("{"):out.getvalue().rindex("}") + 1])
        self.assertEqual(report["results"]["Vex"], {"searches": 2, "unverifiable": 1, "classical": 1, "nnue": 1})
        self.assertEqual(code, 1)  # one of two games reproduced, which is below 90 percent

    def run_main(self, mode, evaltype, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "engine.py"
            script.write_text(FAKE_ENGINE, encoding="utf-8")
            manifest = Path(tmp) / "args.json"
            manifest.write_text(json.dumps({"Arguments": [
                "-engine", "name=Vex", f"cmd={sys.executable}", f"arg={script}", f"arg={mode}", f"dir={tmp}", "proto=uci",
                "option.Hash=64", "option.Threads=1", f"option.EvalType={evaltype}"]}), encoding="utf-8")
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text(game("Vex", "Other", "1. e4 {+0.00/3 0.2s} e5", INITIAL), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check.main(["--manifest", str(manifest), "--pgn", str(pgn), *extra])
        return code, out.getvalue()

    def test_a_classical_side_without_a_network_is_checked_on_its_own_evaluator_and_reports_the_contrast_unavailable(self):
        code, text = self.run_main("needs_network", "Classical")
        report = json.loads(text[text.index("{"):text.rindex("}") + 1])
        self.assertEqual(code, 0)
        self.assertEqual(report["results"]["Vex"]["classical"], 1)
        self.assertIsNone(report["results"]["Vex"]["nnue"])
        self.assertIn("readyok", report["results"]["Vex"]["contrast_unavailable"])

    def test_an_nnue_side_is_refused_without_a_pin_and_prints_the_reported_hash_with_one(self):
        code, text = self.run_main("needs_network", "Classical", "--preflight-only")
        self.assertEqual(code, 0)
        self.assertRegex(text, r"Vex network arm unavailable: .*readyok")
        code, text = self.run_main("sha", "NNUE")
        self.assertEqual(code, 2)
        self.assertIn("network_sha256", text)
        code, text = self.run_main("sha_bundled", "NNUE", "--network-sha256", PIN.upper(), "--preflight-only")
        self.assertEqual(code, 0)
        self.assertIn(PIN, text)


TWO_NNUE = {"Executable": "cutechess-cli", "Arguments": [
    *vex("NEW", *COMMON, "EvalType=NNUE", "EvalFile=RUN\\cand.nnue", "StrictNnue=true"),
    *vex("OLD", *COMMON, "EvalType=NNUE", "EvalFile=RUN\\base.nnue", "StrictNnue=true"),
    "-each", "tc=5+0.05", "-games", "10000", "-repeat", "-concurrency", "6", "-srand", "2026122101"]}


def digest_for_evalfile(block, options):
    """A probe that reports PIN for cand.nnue and OTHER_PIN for base.nnue."""
    evalfile = options.get("EvalFile")
    if evalfile == "RUN\\cand.nnue":
        return check.Probed(None, PIN)
    if evalfile == "RUN\\base.nnue":
        return check.Probed(None, OTHER_PIN)
    return check.Probed("unexpected EvalFile", None)


class TwoNetworks(unittest.TestCase):
    def test_two_networks_are_pinned_per_side(self):
        found = {}
        errors = check.preflight(TWO_NNUE, None, probe=digest_for_evalfile,
                                 network_sha256={"NEW": PIN, "OLD": OTHER_PIN}, found=found)
        self.assertEqual(errors, [])
        self.assertEqual(found["network_sha256"], {"NEW": PIN, "OLD": OTHER_PIN})
        self.assertEqual(found["contrast_unavailable"], {})

    def test_swapped_networks_are_refused(self):
        def swapped(block, options):
            evalfile = options.get("EvalFile")
            if evalfile == "RUN\\cand.nnue":
                return check.Probed(None, OTHER_PIN)
            if evalfile == "RUN\\base.nnue":
                return check.Probed(None, PIN)
            return check.Probed("unexpected EvalFile", None)
        errors = check.preflight(TWO_NNUE, None, probe=swapped,
                                 network_sha256={"NEW": PIN, "OLD": OTHER_PIN})
        own_errors = [e for e in errors if "nnue replay:" in e]
        self.assertEqual(len(own_errors), 2, errors)
        for err in own_errors:
            self.assertIn(PIN, err)
            self.assertIn(OTHER_PIN, err)

    def test_two_networks_need_two_pins(self):
        errors = check.preflight(TWO_NNUE, None, probe=digest_for_evalfile, network_sha256=PIN)
        self.assertTrue(errors)
        self.assertTrue(any("SIDE=HEX" in e for e in errors), errors)

    def test_same_network_on_both_sides_is_refused(self):
        errors = check.preflight(TWO_NNUE, None, probe=no_probe,
                                 network_sha256={"NEW": PIN, "OLD": PIN})
        self.assertTrue(errors)
        self.assertTrue(any("same" in e.lower() or "equal" in e.lower() for e in errors), errors)

    def test_opponent_network_is_the_contrast(self):
        probed = []

        def record(block, options):
            probed.append((block["name"], options["EvalFile"]))
            return digest_for_evalfile(block, options)
        self.assertEqual(check.preflight(TWO_NNUE, None, probe=record,
                                         network_sha256={"NEW": PIN, "OLD": OTHER_PIN}), [])
        self.assertEqual(sorted(probed), [("NEW", "RUN\\base.nnue"), ("NEW", "RUN\\cand.nnue"),
                                          ("OLD", "RUN\\base.nnue"), ("OLD", "RUN\\cand.nnue")])
        own = {"NEW": "nnue", "OLD": "nnue"}
        passing = {"NEW": {"searches": 100, "nnue": 90, "opponent": 20},
                   "OLD": {"searches": 100, "nnue": 95, "opponent": 5}}
        self.assertTrue(check.passes(passing, own))
        for bad_new in ({"searches": 100, "nnue": 95, "opponent": 60},
                        {"searches": 100, "nnue": 95, "opponent": 21},
                        {"searches": 100, "nnue": 89, "opponent": 0},
                        {"searches": 0, "nnue": 0, "opponent": 0},
                        {"searches": 100, "nnue": 95, "opponent": 60, "contrast_unavailable": "ignored"}):
            self.assertFalse(check.passes({"NEW": bad_new, "OLD": passing["OLD"]}, own), bad_new)

    def test_two_nnue_edge_refusals(self):
        self.assertTrue(any("--network" in e for e in check.preflight(
            TWO_NNUE, "extra.nnue", probe=digest_for_evalfile, network_sha256={"NEW": PIN, "OLD": OTHER_PIN})))
        self.assertTrue(any("not an NNUE side" in e for e in check.preflight(
            TWO_NNUE, None, probe=digest_for_evalfile, network_sha256={"NEW": PIN, "OLD": OTHER_PIN, "BOGUS": PIN})))
        self.assertTrue(any("SIDE=HEX" in e for e in check.preflight(
            TWO_NNUE, None, probe=digest_for_evalfile, network_sha256={"NEW": PIN})))
        self.assertTrue(any("64 hexadecimal" in e for e in check.preflight(
            TWO_NNUE, None, probe=digest_for_evalfile, network_sha256={"NEW": "bad", "OLD": OTHER_PIN})))
        no_file = {"Arguments": [*vex("NEW", *COMMON, "EvalType=NNUE", "StrictNnue=true"),
                                 *vex("OLD", *COMMON, "EvalType=NNUE", "StrictNnue=true")]}
        errs = check.preflight(no_file, None, probe=no_probe, network_sha256=PIN)
        self.assertFalse(any("same EvalFile" in e for e in errs), errs)
        self.assertEqual(sum("require an explicit EvalFile" in e for e in errs), 2, errs)
        same_file = {"Arguments": [*vex("NEW", *COMMON, "EvalType=NNUE", "EvalFile=RUN\\same.nnue", "StrictNnue=true"),
                                   *vex("OLD", *COMMON, "EvalType=NNUE", "EvalFile=RUN\\same.nnue", "StrictNnue=true")]}
        same_errs = check.preflight(same_file, None, probe=no_probe, network_sha256=PIN)
        self.assertEqual(sum("same EvalFile" in e for e in same_errs), 1, same_errs)

    def test_opponent_arm_must_start_and_match_its_pin(self):
        def opp_exits(block, options):
            if options["EvalFile"] == "RUN\\base.nnue" and block["name"] == "NEW":
                return check.Probed("the engine exited with code 2 without answering readyok", None, True)
            return digest_for_evalfile(block, options)
        found = {}
        errors = check.preflight(TWO_NNUE, None, probe=opp_exits,
                                 network_sha256={"NEW": PIN, "OLD": OTHER_PIN}, found=found)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("opponent", errors[0])
        self.assertEqual(found["contrast_unavailable"], {})

        wrong = "aaaaaaaaaaaaaaaa" * 4

        def opp_wrong_hash(block, options):
            if options["EvalFile"] == "RUN\\base.nnue" and block["name"] == "NEW":
                return check.Probed(None, wrong)
            return digest_for_evalfile(block, options)
        errors = check.preflight(TWO_NNUE, None, probe=opp_wrong_hash,
                                 network_sha256={"NEW": PIN, "OLD": OTHER_PIN})
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("opponent", errors[0])
        self.assertIn(wrong, errors[0])
        self.assertIn(OTHER_PIN, errors[0])

    def test_cli_accepts_per_side_pins_and_replays_opponent_contrast(self):
        fake = '''
import sys
evalfile = ""
for line in sys.stdin:
    words = line.split()
    if not words:
        continue
    if words[0] == "uci":
        print("uciok", flush=True)
    elif words[:4] == ["setoption", "name", "EvalFile", "value"]:
        evalfile = words[4]
        digest = "0123456789abcdef" * 4 if evalfile.endswith("cand.nnue") else "fedcba9876543210" * 4
        print(f"info string NNUE network sha256 {digest}", flush=True)
    elif words[0] == "isready":
        print("readyok", flush=True)
    elif words[0] == "go":
        score = 42 if evalfile.endswith("cand.nnue") else -17
        print(f"info depth {words[2]} score cp {score}", flush=True)
        print("bestmove e2e4", flush=True)
    elif words[0] == "quit":
        break
'''
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "engine.py"
            script.write_text(fake, encoding="utf-8")
            cand = str(Path(tmp) / "cand.nnue")
            base = str(Path(tmp) / "base.nnue")
            def side(name, path):
                return ["-engine", f"name={name}", f"cmd={sys.executable}", f"arg={script}", f"dir={tmp}",
                        "proto=uci", "option.Hash=16", "option.Threads=1", "option.EvalType=NNUE",
                        f"option.EvalFile={path}", "option.StrictNnue=true"]
            manifest = Path(tmp) / "args.json"
            manifest.write_text(json.dumps({"Arguments": [*side("NEW", cand), *side("OLD", base)]}), encoding="utf-8")
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text(game("NEW", "OLD", "1. e4 {+0.42/3 0.1s} e5", INITIAL)
                           + game("OLD", "NEW", "1. e4 {-0.17/3 0.1s} e5", INITIAL), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check.main(["--manifest", str(manifest), "--pgn", str(pgn),
                                   "--network-sha256", f"NEW={PIN}", "--network-sha256", f"OLD={OTHER_PIN}"])
            self.assertEqual(code, 0, out.getvalue())
            report = json.loads(out.getvalue()[out.getvalue().index("{"):out.getvalue().rindex("}") + 1])
            self.assertEqual(report["results"]["NEW"], {"searches": 1, "unverifiable": 0, "nnue": 1, "opponent": 0})
            self.assertEqual(report["results"]["OLD"], {"searches": 1, "unverifiable": 0, "nnue": 1, "opponent": 0})
            out2 = io.StringIO()
            with contextlib.redirect_stdout(out2):
                code2 = check.main(["--manifest", str(manifest), "--pgn", str(pgn), "--preflight-only",
                                    "--network-sha256", f"NEW={PIN}", "--network-sha256", f"OLD={PIN}"])
            self.assertEqual(code2, 2)
            out3 = io.StringIO()
            with contextlib.redirect_stdout(out3):
                code3 = check.main(["--manifest", str(manifest), "--pgn", str(pgn), "--preflight-only",
                                    "--network-sha256", f"NEW={PIN}", "--network-sha256", OTHER_PIN])
            self.assertEqual(code3, 2)


if __name__ == "__main__":
    unittest.main()
