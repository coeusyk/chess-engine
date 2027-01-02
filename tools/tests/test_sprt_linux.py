"""Contract tests for tools/sprt_linux.py against the existing SPRT execution contract in tools/sprt.ps1.

Nothing here launches an engine match. The only subprocess that reaches cutechess is a fake shell
script that prints a few lines and exits, used to check log tee-ing and exit-code handling.

Three layers check that the Linux launcher builds what sprt.ps1 builds:

1. a golden argument list written by hand from reading sprt.ps1;
2. a static parse of sprt.ps1's own argument-building statements, compared token for token with
   the Python builder, so an edit to either side that is not mirrored fails here without pwsh;
3. a differential run of the real `sprt.ps1 -PrepareOnly`, which needs pwsh. It is skipped when
   pwsh is absent, except when REQUIRE_PWSH=1 (set in CI), where a missing pwsh is a failure
   instead of a silent skip.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.tests.test_nnue_preflight import FAKE_ENGINE, FULL_OPTIONS, UUID

ROOT = Path(__file__).resolve().parents[2]
PS1 = ROOT / "tools/sprt.ps1"
SPEC = importlib.util.spec_from_file_location("sprt_linux", ROOT / "tools/sprt_linux.py")
assert SPEC is not None and SPEC.loader is not None
sprt_linux = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sprt_linux)

PWSH = shutil.which("pwsh")


def fake_executable(path, body="exit 0"):
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class Workspace:
    """A temp directory with dummy jars, a book and a stub cutechess, all absolute paths."""

    def __init__(self, test):
        self.dir = Path(tempfile.mkdtemp(prefix="sprt-linux-test-")).resolve()
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.new = self.dir / "cand.jar"
        self.old = self.dir / "base.jar"
        self.new.write_bytes(b"candidate-jar")
        self.old.write_bytes(b"baseline-jar")
        self.book = self.dir / "book.epd"
        self.book.write_text("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -\n")
        self.cutechess = fake_executable(self.dir / "cutechess-cli")
        # a directory with spaces, so every case also covers whitespace in the output paths
        self.log = self.dir / "out dir" / "match.log"
        self.pgn = self.dir / "out dir" / "match.pgn"
        self.env = {"CUTECHESS": str(self.cutechess)}

    def argv(self, *extra, book=True, paths=True):
        argv = ["--new", str(self.new), "--old", str(self.old)]
        if book:
            argv += ["--openings-file", str(self.book)]
        if paths:
            argv += ["--log-path", str(self.log), "--pgn-path", str(self.pgn)]
        return argv + list(extra)

    def nnue_fixture(self):
        net = self.dir / "candidate réseau.nnue"
        net.write_bytes(b"network")
        engine = self.dir / "engine.py"
        engine.write_text("import sys\nif '-version' in sys.argv: sys.exit(0)\n" + FAKE_ENGINE, encoding="utf-8")
        home = self.dir / "fake jdk"
        (home / "bin").mkdir(parents=True)
        for java in ("java", "java.exe"):
            fake_executable(home / "bin" / java, f'exec "{sys.executable}" "{engine}" "$@"')
        env = {"JAVA": str(home), "FAKE_OPTIONS": ",".join(FULL_OPTIONS), "FAKE_UUID": UUID}
        return net, hashlib.sha256(net.read_bytes()).hexdigest(), env

    def stub_run(self, fixture, exit_code=0):
        """A stub cutechess that prints a recorded log, writes the matching PGN where -pgnout points, and exits."""
        folder = Path(__file__).resolve().parent / "fixtures" / "match_validation"
        fake_executable(self.cutechess, f'cat "{folder / (fixture + ".log.txt")}"\n'
                                        f'cp "{folder / (fixture + ".pgn")}" "{self.pgn}"\nexit {exit_code}')

    def prepare(self, *extra, **kw):
        manifest = self.dir / "prepared.json"
        code = sprt_linux.run(self.argv("--prepare-only", "--argument-manifest-path", str(manifest), *extra, **kw),
                              env=self.env)
        assert code == 0
        return json.loads(manifest.read_text())


class NumberFormatting(unittest.TestCase):
    def test_numbers_print_like_powershell_with_15_significant_digits(self):
        for value, text in ((0, "0"), (10.0, "10"), (0.05, "0.05"), (-2.5, "-2.5"), (7.5, "7.5"),
                            (0.05 / 3, "0.0166666666666667"), (1e-05, "1E-05"), (1.5e-07, "1.5E-07"),
                            (0.0001, "0.0001"), (50, "50"), (999999999999999.0, "999999999999999")):
            self.assertEqual(sprt_linux.ps_number(value), text, value)

    def test_numbers_outside_the_supported_range_are_refused_not_formatted_differently(self):
        # The exponent form starts at 1e15; that boundary is not covered by the differential test, so it is refused.
        for value in (1e15, 1e16, -1e15):
            with self.assertRaisesRegex(sprt_linux.LauncherError, "supported range"):
                sprt_linux.ps_number(value)

    def test_non_finite_numbers_are_refused(self):
        for value in (float("nan"), float("inf")):
            with self.assertRaises(sprt_linux.LauncherError):
                sprt_linux.ps_number(value)

    def test_max_games_follows_the_ps1_rule(self):
        for max_games, min_games, expected in ((0, 0, 20000), (500, 0, 500), (0, 500, 20000),
                                               (0, 30000, 30000), (100, 30000, 100)):
            self.assertEqual(sprt_linux.max_games_for(max_games, min_games), expected)


class ArgumentArray(unittest.TestCase):
    def test_golden_argument_list_for_the_frozen_266_shape(self):
        # Written by hand from sprt.ps1 lines 198-222 for the #266 run: elo0 0, elo1 10, alpha =
        # beta = 0.05, TC 5+0.05, concurrency 6, one thread, 20000 games, random order.
        opts = ["Hash=16", "EvalType=Classical"]
        actual = sprt_linux.build_arguments(
            "java", "/w/cand.jar", "/w/base.jar", "5+0.05", 20000, 0.0, 10.0, 0.05, 0.05, 6, 1,
            opts, opts, "/w/match.pgn", "/w/book.epd", "random")
        engine = lambda name, jar: ["-engine", f"name={name}", "cmd=java", "arg=--add-modules",
                                    "arg=jdk.incubator.vector", "arg=-jar", f"arg={jar}", "proto=uci",
                                    "option.Threads=1", "option.Hash=16", "option.EvalType=Classical"]
        self.assertEqual(actual, engine("NEW", "/w/cand.jar") + engine("OLD", "/w/base.jar") + [
            "-each", "tc=5+0.05", "-games", "20000", "-repeat", "-recover",
            "-resign", "movecount=5", "score=400", "-draw", "movenumber=40", "movecount=8", "score=10",
            "-sprt", "elo0=0", "elo1=10", "alpha=0.05", "beta=0.05",
            "-concurrency", "6", "-ratinginterval", "10", "-pgnout", "/w/match.pgn",
            "-openings", "file=/w/book.epd", "format=epd", "order=random", "plies=4"])

    def test_no_openings_group_without_a_book(self):
        args = sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None, "random")
        self.assertNotIn("-openings", args)
        self.assertEqual(args[-2:], ["-pgnout", "p"])

    def test_builder_equals_the_argument_statements_in_sprt_ps1(self):
        """Parses the `$ccArgs` statements out of sprt.ps1 and compares them token for token."""
        text = PS1.read_text(encoding="utf-8")
        values = {"$Java": "JAVA", "$EngineThreads": "THREADS", "$($NewResolved.Path)": "NEWJAR",
                  "$($OldResolved.Path)": "OLDJAR", "$TC": "TCX", "$maxGames": "777", "$Elo0": "1.5",
                  "$Elo1": "2.5", "$alpha": "0.025", "$beta": "0.0125", "$Concurrency": "9",
                  "$PgnOut": "PGN", "$OpeningsFile": "BOOK", "$OpeningOrder": "ORDER"}

        def tokens(block):
            found = []
            for match in re.finditer(r'"((?:[^"`]|`.)*)"|(\$newOptionArgs|\$oldOptionArgs|\$newJvmArgTokens|\$oldJvmArgTokens|\$newEngineDirArgs|\$oldEngineDirArgs|\$resignArgs)|(\$PgnOut)', block):
                if match.group(2):
                    found.append("<" + match.group(2)[1:] + ">")
                    continue
                token = match.group(1) if match.group(1) is not None else match.group(3)
                for name in sorted(values, key=len, reverse=True):
                    token = token.replace(name, values[name])
                found.append(token)
            return found

        start = text.index("$ccArgs = @(")
        end = text.index("if ($openingsArgs.Count -gt 0)", start)
        body = tokens(text[start:end])
        openings_match = re.search(r'\$openingsArgs = @\((\s*"-openings".*?)\)', text, re.S)
        self.assertIsNotNone(openings_match, "sprt.ps1 no longer builds an -openings group the way this test parses it")
        openings = openings_match.group(1)
        expected = body + tokens(openings)

        new_opts, old_opts = ["NA=1"], ["OB=2"]
        new_dir, old_dir = os.path.abspath("new engine dir"), os.path.abspath("old engine dir")
        built = sprt_linux.build_arguments("JAVA", "NEWJAR", "OLDJAR", "TCX", 777, 1.5, 2.5, 0.025, 0.0125, 9, "THREADS",
                                           new_opts, old_opts, "PGN", "BOOK", "ORDER",
                                           new_jvm_args=["-Dvex.off=lmr"], old_jvm_args=["-Dvex.test=1"],
                                           new_engine_dir=new_dir, old_engine_dir=old_dir)
        # sprt.ps1 splices the per-engine option, directory and JVM argument arrays in as variables; mirror that in `built`
        built = [t for t in built]
        spliced = []
        for token in expected:
            if token == "<newOptionArgs>":
                spliced += ["option.NA=1"]
            elif token == "<oldOptionArgs>":
                spliced += ["option.OB=2"]
            elif token == "<newJvmArgTokens>":
                spliced += ["arg=-Dvex.off=lmr"]
            elif token == "<oldJvmArgTokens>":
                spliced += ["arg=-Dvex.test=1"]
            elif token == "<newEngineDirArgs>":
                spliced += [f"dir={new_dir}"]
            elif token == "<oldEngineDirArgs>":
                spliced += [f"dir={old_dir}"]
            elif token == "<resignArgs>":
                spliced += ["-resign", "movecount=5", "score=400"]
            else:
                spliced.append(token)
        self.assertEqual(built, spliced)

    def test_jvm_args_are_opt_in_and_sit_between_add_modules_and_jar(self):
        plain = sprt_linux.build_arguments("java", "a.jar", "b.jar", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None, "random")
        explicit_empty = sprt_linux.build_arguments("java", "a.jar", "b.jar", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p",
                                                    None, "random", None, [], [])
        self.assertEqual(plain, explicit_empty)
        armed = sprt_linux.build_arguments("java", "a.jar", "b.jar", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None,
                                           "random", None, ["-Dvex.off=lmp,lmr"], [])
        new_engine = armed[:armed.index("name=OLD") - 1]
        self.assertEqual(new_engine[3:8], ["arg=--add-modules", "arg=jdk.incubator.vector", "arg=-Dvex.off=lmp,lmr",
                                           "arg=-jar", "arg=a.jar"])
        # The baseline side stays untouched, so the two engines differ in nothing but the property.
        self.assertEqual([t for t in armed if t.startswith("arg=-D")], ["arg=-Dvex.off=lmp,lmr"])
        self.assertEqual([t for t in armed if t != "arg=-Dvex.off=lmp,lmr"], plain)

    def test_a_jvm_argument_that_is_not_a_system_property_is_refused(self):
        for bad in ("-Xmx9g", "-Dvex.off", "vex.off=lmr", "-Dvex.off=lmp lmr", "-D=x", "-Dvex.off=", "-D=",
                    "-Dvex.off=lmp\tlmr", "-Dvex.off=lmp\n", "-Dvex.off=lmp\r\n", "-D vex.off=lmp", "-Dvex.off =lmp",
                    "-dvex.off=lmp", ""):
            with self.subTest(bad=bad), self.assertRaises(sprt_linux.LauncherError):
                sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None,
                                           "random", None, [bad], [])
        # the old side is checked as well
        with self.assertRaises(sprt_linux.LauncherError):
            sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None,
                                       "random", None, [], ["-Dvex.off="])

    def test_a_property_value_may_contain_commas_and_equals_signs(self):
        built = sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None,
                                           "random", None, ["-Dvex.off=rfp,nmp", "-Dx.y=a=b"], [])
        self.assertIn("arg=-Dvex.off=rfp,nmp", built)
        self.assertIn("arg=-Dx.y=a=b", built)

    def test_sprt_ps1_applies_the_same_rule_as_the_builder(self):
        """sprt.ps1 cannot run here without pwsh, so its check is pinned statically: case sensitive, non-empty name and
        value, no whitespace, and the whole string anchored with \\z (a `$` anchor lets a trailing newline through)."""
        text = PS1.read_text(encoding="utf-8")
        self.assertIn(r"-cnotmatch '^-D[^=\s]+=\S+\z'", text)
        self.assertIn("foreach ($jvmArg in @($NewJvmArgs) + @($OldJvmArgs))", text)

    def test_sprt_ps1_appends_twosided_resign_only_when_switched_on(self):
        text = PS1.read_text(encoding="utf-8")
        self.assertRegex(text, r"\[switch\]\$ResignTwoSided")
        self.assertIn('$resignArgs = @("-resign", "movecount=5", "score=400")', text)
        self.assertIn('if ($ResignTwoSided) { $resignArgs += "twosided=true" }', text)

    def test_sprt_ps1_emits_engine_dir_only_when_supplied(self):
        text = PS1.read_text(encoding="utf-8")
        self.assertRegex(text, r"\[string\]\$NewEngineDir = \"\"")
        self.assertRegex(text, r"\[string\]\$OldEngineDir = \"\"")
        self.assertIn("function Resolve-EngineDir", text)
        self.assertIn('$newEngineDirArgs = if ($newEngineDirResolved) { @("dir=$newEngineDirResolved") } else { @() }', text)
        self.assertIn('$oldEngineDirArgs = if ($oldEngineDirResolved) { @("dir=$oldEngineDirResolved") } else { @() }', text)
        self.assertIn("$ccArgs += $newEngineDirArgs", text)
        self.assertIn("$ccArgs += $oldEngineDirArgs", text)


class JvmArgumentWiring(unittest.TestCase):
    """Goes through parse_args and run(), because a swap of the NEW and OLD arguments at the build_arguments call in
    run() is invisible to the tests of the builder."""

    def test_the_new_property_reaches_the_new_engine_only_and_the_provenance_agrees(self):
        ws = Workspace(self)
        manifest, provenance = ws.dir / "m.json", ws.dir / "provenance.json"
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"), contextlib.redirect_stdout(io.StringIO()):
            code = sprt_linux.run(ws.argv("--prepare-only", "--argument-manifest-path", str(manifest),
                                          "--provenance-path", str(provenance),
                                          "--new-jvm-arg=-Dvex.off=lmr", "--old-jvm-arg=-Dvex.test=1"), env=ws.env)
        self.assertEqual(0, code)
        args = json.loads(manifest.read_text())["Arguments"]
        second_engine = args.index("-engine", 1)
        new_side, old_side = args[:second_engine], args[second_engine:args.index("-each")]
        self.assertIn("name=NEW", new_side)
        self.assertIn("name=OLD", old_side)
        self.assertEqual(["arg=-Dvex.off=lmr"], [t for t in new_side if t.startswith("arg=-D")])
        self.assertEqual(["arg=-Dvex.test=1"], [t for t in old_side if t.startswith("arg=-D")])
        self.assertLess(new_side.index("arg=-Dvex.off=lmr"), new_side.index("arg=-jar"))
        self.assertEqual("arg=" + str(ws.new), new_side[new_side.index("arg=-jar") + 1])
        parameters = json.loads(provenance.read_text())["parameters"]
        self.assertEqual(["-Dvex.off=lmr"], parameters["new_jvm_args"])
        self.assertEqual(["-Dvex.test=1"], parameters["old_jvm_args"])

    def test_without_jvm_arguments_the_provenance_has_no_such_keys_and_no_token_is_added(self):
        ws = Workspace(self)
        manifest, provenance = ws.dir / "m.json", ws.dir / "provenance.json"
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"), contextlib.redirect_stdout(io.StringIO()):
            sprt_linux.run(ws.argv("--prepare-only", "--argument-manifest-path", str(manifest),
                                   "--provenance-path", str(provenance)), env=ws.env)
        args = json.loads(manifest.read_text())["Arguments"]
        self.assertEqual([], [t for t in args if t.startswith("arg=-D")])
        parameters = json.loads(provenance.read_text())["parameters"]
        self.assertNotIn("new_jvm_args", parameters)
        self.assertNotIn("old_jvm_args", parameters)


class OptInMatchOptions(unittest.TestCase):
    """Two-sided resign adjudication (#403) and parameter override files on an SPRT (#480). Both are opt-in: without them
    the argument array, the manifest and the provenance of every existing run keep their exact form."""

    PLAIN = ("java", "/w/a.jar", "/w/b.jar", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", None, "random")

    def test_two_sided_resign_adds_one_token_after_the_resign_score_and_nothing_else(self):
        plain = sprt_linux.build_arguments(*self.PLAIN)
        self.assertEqual(plain, sprt_linux.build_arguments(*self.PLAIN, resign_twosided=False))
        armed = sprt_linux.build_arguments(*self.PLAIN, resign_twosided=True)
        at = armed.index("-resign")
        self.assertEqual(["-resign", "movecount=5", "score=400", "twosided=true", "-draw"], armed[at:at + 5])
        self.assertEqual(plain, [t for t in armed if t != "twosided=true"])

    def test_override_files_follow_the_jar_of_their_side_as_absolute_paths(self):
        plain = sprt_linux.build_arguments(*self.PLAIN)
        armed = sprt_linux.build_arguments(*self.PLAIN, new_param_overrides="vec.txt")
        new_side = armed[:armed.index("name=OLD") - 1]
        at = new_side.index("arg=/w/a.jar")
        self.assertEqual(["arg=--param-overrides", "arg=" + os.path.abspath("vec.txt")], new_side[at + 1:at + 3])
        self.assertEqual(plain, [t for t in armed if t not in ("arg=--param-overrides", "arg=" + os.path.abspath("vec.txt"))])
        both = sprt_linux.build_arguments(*self.PLAIN, new_param_overrides="n.txt", old_param_overrides="o.txt")
        old_side = both[both.index("name=OLD") - 1:both.index("-each")]
        self.assertEqual(["arg=/w/b.jar", "arg=--param-overrides", "arg=" + os.path.abspath("o.txt")],
                         old_side[old_side.index("arg=/w/b.jar"):old_side.index("arg=/w/b.jar") + 3])

    def run_prepare(self, ws, *extra, expected=None):
        manifest, provenance = ws.dir / "m.json", ws.dir / "provenance.json"
        argv = ws.argv("--prepare-only", "--argument-manifest-path", str(manifest), "--provenance-path", str(provenance),
                       *extra, *(["--expected-argument-manifest-path", str(expected)] if expected else []))
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"), contextlib.redirect_stdout(io.StringIO()):
            code = sprt_linux.run(argv, env=ws.env)
        return code, json.loads(manifest.read_text()), json.loads(provenance.read_text())

    def test_without_the_options_the_manifest_and_provenance_keep_their_form(self):
        ws = Workspace(self)
        code, manifest, provenance = self.run_prepare(ws)
        self.assertEqual(0, code)
        self.assertEqual({"Executable", "Arguments"}, set(manifest))
        self.assertNotIn("twosided=true", manifest["Arguments"])
        self.assertNotIn("resign_twosided", provenance["parameters"])
        self.assertNotIn("param_overrides", provenance)

    def test_the_resign_flag_reaches_the_arguments_and_the_provenance(self):
        ws = Workspace(self)
        code, manifest, provenance = self.run_prepare(ws, "--resign-twosided")
        self.assertEqual(0, code)
        self.assertIn("twosided=true", manifest["Arguments"])
        self.assertIs(True, provenance["parameters"]["resign_twosided"])

    def test_an_override_file_is_echo_checked_hashed_in_the_manifest_and_recorded(self):
        ws = Workspace(self)
        vector = ws.dir / "vector.txt"
        vector.write_text("RFP_MARGIN=86\n")
        echoed = {"new": {"applied": {"RFP_MARGIN": 86}, "file_sha256": sprt_linux.file_sha256(vector)}}
        with mock.patch.object(sprt_linux, "verify_param_overrides", return_value=echoed) as check:
            code, manifest, provenance = self.run_prepare(ws, "--new-param-overrides", str(vector))
        self.assertEqual(0, code)
        self.assertEqual({0: str(vector)}, check.call_args.args[1])
        self.assertEqual({"new": sprt_linux.file_sha256(vector)}, manifest["ParamOverrides"])
        self.assertEqual(echoed, provenance["param_overrides"])

    def test_a_changed_override_file_under_the_same_path_is_refused_against_the_prepared_manifest(self):
        ws = Workspace(self)
        vector = ws.dir / "vector.txt"
        vector.write_text("RFP_MARGIN=86\n")
        with mock.patch.object(sprt_linux, "verify_param_overrides", return_value={}):
            self.run_prepare(ws, "--new-param-overrides", str(vector))
            prepared = ws.dir / "prepared.json"
            prepared.write_text((ws.dir / "m.json").read_text())
            vector.write_text("RFP_MARGIN=87\n")
            with self.assertRaisesRegex(sprt_linux.LauncherError, "override files differ"):
                self.run_prepare(ws, "--new-param-overrides", str(vector), expected=prepared)

    def test_a_missing_override_file_is_refused(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "override file not found"):
            self.run_prepare(ws, "--new-param-overrides", str(ws.dir / "absent.txt"))

    def test_engine_dirs_propagate_redact_in_provenance_and_stay_optional(self):
        ws = Workspace(self)
        code, plain_manifest, plain_prov = self.run_prepare(ws)
        self.assertEqual(0, code)
        self.assertEqual([], [t for t in plain_manifest["Arguments"] if t.startswith("dir=")])
        self.assertNotIn("new_engine_dir", plain_prov["parameters"])
        self.assertNotIn("old_engine_dir", plain_prov["parameters"])

        new_dir = ws.dir / "new engine dir"
        old_dir = ws.dir / "old engine dir"
        new_dir.mkdir()
        old_dir.mkdir()
        code, manifest, prov = self.run_prepare(ws, "--new-engine-dir", str(new_dir), "--old-engine-dir", str(old_dir))
        self.assertEqual(0, code)
        args = manifest["Arguments"]
        second_engine = args.index("-engine", 1)
        new_side, old_side = args[:second_engine], args[second_engine:args.index("-each")]
        self.assertEqual(new_side[new_side.index("proto=uci") - 1], f"dir={new_dir}")
        self.assertEqual(old_side[old_side.index("proto=uci") - 1], f"dir={old_dir}")
        self.assertEqual(prov["parameters"]["new_engine_dir"], "<path omitted: new engine dir>")
        self.assertEqual(prov["parameters"]["old_engine_dir"], "<path omitted: old engine dir>")
        self.assertNotIn(str(ws.dir), json.dumps(prov))

        # one side only leaves the other side untouched
        code, one_manifest, one_prov = self.run_prepare(ws, "--new-engine-dir", str(new_dir))
        self.assertEqual(0, code)
        self.assertEqual([t for t in one_manifest["Arguments"] if t.startswith("dir=")], [f"dir={new_dir}"])
        self.assertNotIn("old_engine_dir", one_prov["parameters"])

    def test_empty_or_missing_engine_dir_is_refused(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "cannot be empty"):
            self.run_prepare(ws, "--new-engine-dir", "  ")
        with self.assertRaisesRegex(sprt_linux.LauncherError, "cannot be empty"):
            self.run_prepare(ws, "--new-engine-dir", "")
        with self.assertRaisesRegex(sprt_linux.LauncherError, "working directory not found"):
            self.run_prepare(ws, "--old-engine-dir", str(ws.dir / "no such dir"))
        with self.assertRaisesRegex(sprt_linux.LauncherError, "working directory not found"):
            self.run_prepare(ws, "--old-engine-dir", str(ws.new))
        with self.assertRaisesRegex(sprt_linux.LauncherError, "cannot be empty"):
            sprt_linux.build_arguments("java", str(ws.new), str(ws.old), "5+0.05", 10, 0, 10, 0.05, 0.05, 1, 1,
                                       [], [], str(ws.pgn), str(ws.book), "random", new_engine_dir="  ")

    def test_evaluator_check_accepts_manifest_with_engine_dirs_and_refuses_without(self):
        spec = importlib.util.spec_from_file_location("ec_dir_test", ROOT / "tools/evaluator_check.py")
        ec = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ec)
        ws = Workspace(self)
        eng_dir = ws.dir / "run dir"
        eng_dir.mkdir()
        pin_a, pin_b = "1" * 64, "2" * 64
        opts_a = ["Hash=16", "EvalType=NNUE", "StrictNnue=true", f"EvalFile={eng_dir / 'a.nnue'}"]
        opts_b = ["Hash=16", "EvalType=NNUE", "StrictNnue=true", f"EvalFile={eng_dir / 'b.nnue'}"]
        probe = lambda b, o: ec.Probed(None, pin_a if o["EvalFile"].endswith("a.nnue") else pin_b)
        without = {"Arguments": sprt_linux.build_arguments(
            "java", str(ws.new), str(ws.old), "5+0.05", 100, 0, 10, 0.025, 0.025, 1, 1, opts_a, opts_b,
            str(ws.pgn), str(ws.book), "random")}
        errs_without = ec.preflight(without, None, probe=probe, network_sha256={"NEW": pin_a, "OLD": pin_b})
        self.assertEqual(sum("dir=" in e for e in errs_without), 2, errs_without)
        with_dirs = {"Arguments": sprt_linux.build_arguments(
            "java", str(ws.new), str(ws.old), "5+0.05", 100, 0, 10, 0.025, 0.025, 1, 1, opts_a, opts_b,
            str(ws.pgn), str(ws.book), "random", new_engine_dir=str(eng_dir), old_engine_dir=str(eng_dir))}
        found = {}
        self.assertEqual(ec.preflight(with_dirs, None, probe=probe,
                                      network_sha256={"NEW": pin_a, "OLD": pin_b}, found=found), [])
        self.assertEqual(found["network_sha256"], {"NEW": pin_a, "OLD": pin_b})


class LauncherBehaviour(unittest.TestCase):
    def test_match_validation_is_registered_in_sys_modules_when_loaded(self):
        # dataclasses looks its module up in sys.modules. A loader that does not register the module it executes
        # fails at the first @dataclass on Python 3.12+ on Windows, after a match has already finished, so the
        # run cannot be classified. Mocking the loader elsewhere in this file hid that, hence the direct check.
        saved = sys.modules.pop("match_validation", None)
        try:
            module = sprt_linux.load_match_validation()
            self.assertIs(sys.modules.get("match_validation"), module)
            self.assertTrue(hasattr(module, "classify_files"))
        finally:
            sys.modules.pop("match_validation", None)
            if saved is not None:
                sys.modules["match_validation"] = saved

    def test_nnue_without_pins_refuses_to_prepare(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "needs --new-nnue-uuid"):
            ws.prepare("--new-option", "EvalType=NNUE")
        self.assertFalse((ws.dir / "prepared.json").exists())

    def test_one_side_naming_classical_is_refused_when_the_other_jar_starts_with_nnue(self):
        ws = Workspace(self)
        _, _, env = ws.nnue_fixture()
        ws.env.update(env)
        for default, side in (("NNUE", "old"), ("NNUE", "new"), ("Classical", "old")):
            other = "new" if side == "old" else "old"
            with self.subTest(default=default, unnamed=side), mock.patch.dict(os.environ, {**env, "FAKE_DEFAULT": default}):
                if default == "Classical":
                    ws.prepare(f"--{other}-option", "EvalType=Classical")
                else:
                    with self.assertRaisesRegex(sprt_linux.LauncherError, f"{side} engine.*loaded the network"):
                        ws.prepare(f"--{other}-option", "EvalType=Classical")

    def test_strict_inputs_need_both_evaluators_and_always_start_the_engines(self):
        both = ("--new-option", "EvalType=Classical", "--old-option", "EvalType=Classical")
        for options in ((), both[:2], both[2:]):
            with self.subTest(options=options), self.assertRaisesRegex(sprt_linux.LauncherError, "side names no evaluator"):
                Workspace(self).prepare("--strict-inputs", *options)
        ws = Workspace(self)
        env = ws.nnue_fixture()[2]
        ws.env.update(env)
        with mock.patch.dict(os.environ, env):
            ws.prepare("--strict-inputs", *both)
            record = json.loads(Path(str(ws.log) + ".provenance.json").read_text())["nnue_preflight"]
            self.assertEqual([None, None], [record[side]["uuid_reported"] for side in ("new", "old")])

    def test_a_match_without_a_named_evaluator_says_so(self):
        for options, warned in (((), True), (("--new-option", "EvalType=Classical", "--old-option", "EvalType=Classical"), False)):
            with self.subTest(options=options), contextlib.redirect_stderr(io.StringIO()) as err:
                Workspace(self).prepare(*options)
                self.assertEqual(warned, "neither side names EvalType" in err.getvalue())

    def test_old_nnue_prepares_with_the_effective_options_and_pin(self):
        ws = Workspace(self)
        net, sha, env = ws.nnue_fixture()
        ws.env.update(env)
        with mock.patch.dict(os.environ, env), mock.patch.object(sprt_linux, "stream_cutechess") as launch:
            manifest = ws.prepare("--old-option", "EvalType=NNUE", "--old-option", f"EvalFile={net}",
                                  "--old-option", "StrictNnue=true", "--old-nnue-uuid", UUID,
                                  "--old-nnue-sha256", sha)
        launch.assert_not_called()
        self.assertIn(f"option.EvalFile={net}", manifest["Arguments"])
        record = json.loads(Path(str(ws.log) + ".provenance.json").read_text())
        self.assertIsNone(record["nnue_preflight"]["new"]["nnue_sha256"])
        old = record["nnue_preflight"]["old"]
        self.assertEqual(old["uuid_reported"], UUID)
        self.assertEqual(old["nnue_sha256"], sha)
        self.assertEqual(old["provenance"], "unverified-manifest-absent")
        self.assertIn("Threads=1", old["options"])
        self.assertNotIn(str(ws.dir), json.dumps(record["nnue_preflight"]))

    def test_nnue_provenance_cannot_overwrite_the_network(self):
        ws = Workspace(self)
        net, sha, env = ws.nnue_fixture()
        ws.env.update(env)
        with mock.patch.dict(os.environ, env), mock.patch.object(sprt_linux, "stream_cutechess") as launch:
            with self.assertRaisesRegex(sprt_linux.LauncherError, "refusing to overwrite an input"):
                sprt_linux.run(ws.argv("--new-option", "EvalType=NNUE", "--new-option", f"EvalFile={net}",
                                        "--new-option", "StrictNnue=true", "--new-nnue-uuid", UUID,
                                        "--new-nnue-sha256", sha, "--provenance-path", str(net)), env=ws.env)
        launch.assert_not_called()
        self.assertEqual(net.read_bytes(), b"network")

    def test_nnue_manifest_cannot_overwrite_the_completion_validator(self):
        ws = Workspace(self)
        net, sha, env = ws.nnue_fixture()
        ws.env.update(env)
        shutil.copyfile(ROOT / "tools/nnue_preflight.py", ws.dir / "nnue_preflight.py")
        validator = ws.dir / "match_validation.py"
        validator.write_text("# completion validator")
        with mock.patch.dict(os.environ, env), mock.patch.object(sprt_linux, "SCRIPT_DIR", ws.dir):
            with self.assertRaisesRegex(sprt_linux.LauncherError, "completion validator"):
                ws.prepare("--new-option", "EvalType=NNUE", "--new-option", f"EvalFile={net}",
                           "--new-option", "StrictNnue=true", "--new-nnue-uuid", UUID,
                           "--new-nnue-sha256", sha, "--provenance-path", str(validator))
        self.assertEqual(validator.read_text(), "# completion validator")

    def test_changed_jar_is_refused_before_launch(self):
        ws = Workspace(self)
        net, sha, env = ws.nnue_fixture()
        ws.env.update(env)
        write_json = sprt_linux.write_json

        def replace_jar_after_record(path, record):
            write_json(path, record)
            ws.new.write_bytes(b"different JAR")

        with mock.patch.dict(os.environ, env), mock.patch.object(sprt_linux, "stream_cutechess") as launch, \
             mock.patch.object(sprt_linux, "write_json", side_effect=replace_jar_after_record):
            with self.assertRaisesRegex(sprt_linux.LauncherError, "JAR file changed since it was verified"):
                sprt_linux.run(ws.argv("--new-option", "EvalType=NNUE", "--new-option", f"EvalFile={net}",
                                        "--new-option", "StrictNnue=true", "--new-nnue-uuid", UUID,
                                        "--new-nnue-sha256", sha), env=ws.env)
        launch.assert_not_called()

    def test_network_changed_during_sprt_invalidates_the_result(self):
        ws = Workspace(self)
        net, sha, env = ws.nnue_fixture()
        ws.env.update(env)

        def replace_network_during_run(*args):
            net.write_bytes(b"different network")
            return 0

        options = ("--new-option", "EvalType=NNUE", "--new-option", f"EvalFile={net}",
                   "--new-option", "StrictNnue=true", "--new-nnue-uuid", UUID, "--new-nnue-sha256", sha)
        complete = type("Verdict", (), {
            "success": True, "state": "COMPLETE", "games": 2, "abandoned": 0,
            "unterminated": 0, "complete_pairs": 1, "reasons": [], "notes": [],
            "describe": lambda self: "complete",
        })()
        validator = type("Validator", (), {"classify_files": lambda *args, **kwargs: complete})
        with mock.patch.dict(os.environ, env), \
             mock.patch.object(sprt_linux, "stream_cutechess", side_effect=replace_network_during_run), \
             mock.patch.object(sprt_linux, "load_match_validation", return_value=validator):
            with self.assertRaisesRegex(sprt_linux.LauncherError, "identity changed during the run"):
                sprt_linux.run(ws.argv("--provenance-path", str(ws.dir / "prov.json"), *options), env=ws.env)
        record = json.loads((ws.dir / "prov.json").read_text())
        self.assertFalse(record["nnue_inputs_unchanged_after_run"])

    def test_manifest_has_the_ps1_shape(self):
        ws = Workspace(self)
        manifest = ws.prepare()
        self.assertEqual(set(manifest), {"Executable", "Arguments"})
        self.assertEqual(manifest["Executable"], str(ws.cutechess))
        self.assertIn("-sprt", manifest["Arguments"])
        self.assertFalse(ws.log.exists(), "prepare-only must not start a run")

    def test_prepare_only_requires_a_manifest_path(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "requires"):
            sprt_linux.run(ws.argv("--prepare-only"), env=ws.env)

    def test_expected_manifest_is_accepted_when_equal_and_refused_when_not(self):
        ws = Workspace(self)
        ws.prepare()
        prepared = ws.dir / "prepared.json"
        base = ws.argv("--prepare-only", "--argument-manifest-path", str(ws.dir / "again.json"))
        self.assertEqual(sprt_linux.run(base + ["--expected-argument-manifest-path", str(prepared)], env=ws.env), 0)
        changed = ws.argv("--tc", "9+0.09", "--prepare-only", "--argument-manifest-path", str(ws.dir / "again.json"))
        with self.assertRaisesRegex(sprt_linux.LauncherError, "differ from the prepared manifest"):
            sprt_linux.run(changed + ["--expected-argument-manifest-path", str(prepared)], env=ws.env)

    def test_missing_explicit_book_is_refused(self):
        ws = Workspace(self)
        ws.book.unlink()
        with self.assertRaisesRegex(sprt_linux.LauncherError, "Opening book not found"):
            ws.prepare()

    def test_no_book_at_all_fails_closed_unless_startpos_is_allowed(self):
        ws = Workspace(self)
        with mock.patch.object(sprt_linux, "DEFAULT_BOOK", ws.dir / "absent.epd"):
            with self.assertRaisesRegex(sprt_linux.LauncherError, "No opening book"):
                ws.prepare(book=False)
            manifest = ws.prepare("--allow-startpos", book=False)
        self.assertNotIn("-openings", manifest["Arguments"])

    def test_an_empty_book_value_is_replaced_by_the_default_book_like_sprt_ps1(self):
        ws = Workspace(self)
        with mock.patch.object(sprt_linux, "DEFAULT_BOOK", ws.book):
            manifest = ws.prepare("--openings-file", "", book=False)
        self.assertIn(f"file={ws.book}", manifest["Arguments"])
        with mock.patch.object(sprt_linux, "DEFAULT_BOOK", ws.dir / "absent.epd"):
            with self.assertRaisesRegex(sprt_linux.LauncherError, "Opening book not found"):
                ws.prepare("--openings-file", "", book=False)

    def test_wildcard_jar_paths_are_not_expanded(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "New engine JAR not found"):
            sprt_linux.run(["--new", str(ws.dir / "*.jar"), "--old", str(ws.old), "--openings-file", str(ws.book),
                            "--log-path", str(ws.log), "--pgn-path", str(ws.pgn)], env=ws.env)

    def test_default_book_is_picked_up_when_present(self):
        ws = Workspace(self)
        with mock.patch.object(sprt_linux, "DEFAULT_BOOK", ws.book):
            manifest = ws.prepare(book=False)
        self.assertIn(f"file={ws.book}", manifest["Arguments"])

    def test_log_and_pgn_paths_must_come_together_and_differ(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "together"):
            sprt_linux.run(ws.argv("--log-path", str(ws.log), paths=False), env=ws.env)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "different files"):
            sprt_linux.run(ws.argv("--log-path", str(ws.log), "--pgn-path", str(ws.log), paths=False), env=ws.env)

    def test_missing_cutechess_and_missing_jars_are_refused(self):
        ws = Workspace(self)
        with self.assertRaisesRegex(sprt_linux.LauncherError, "cutechess-cli not found"):
            sprt_linux.run(ws.argv(), env={"CUTECHESS": str(ws.dir / "nope")})
        ws.old.unlink()
        with self.assertRaisesRegex(sprt_linux.LauncherError, "Old engine JAR not found"):
            sprt_linux.run(ws.argv(), env=ws.env)

    def test_java_location_follows_java_then_java_home(self):
        self.assertEqual(sprt_linux.java_command({}), "java")
        self.assertEqual(sprt_linux.java_command({"JAVA_HOME": "/jdk"}), "/jdk/bin/java")
        self.assertEqual(sprt_linux.java_command({"JAVA": "/a", "JAVA_HOME": "/b"}), "/a/bin/java")

    def test_run_tees_output_to_the_log_and_propagates_the_exit_code(self):
        ws = Workspace(self)
        ws.stub_run("boundary-real")
        with mock.patch.dict(os.environ, ws.env):
            self.assertEqual(sprt_linux.main(ws.argv()), 0)
        fixture = (Path(__file__).resolve().parent / "fixtures/match_validation/boundary-real.log.txt").read_text()
        self.assertEqual(ws.log.read_text().splitlines(), fixture.splitlines())

        fake_executable(ws.cutechess, 'echo "engine stalled"; exit 3')
        with mock.patch.dict(os.environ, ws.env):
            self.assertEqual(sprt_linux.main(ws.argv()), 1)
        self.assertEqual(ws.log.read_text().splitlines(), ["engine stalled"], "evidence is retained on failure")

    def test_importing_the_module_does_not_run_anything(self):
        self.assertTrue(callable(sprt_linux.main))


class Provenance(unittest.TestCase):
    def run_with_provenance(self, ws, extra=()):
        path = ws.dir / "provenance.json"
        with mock.patch.object(sprt_linux, "first_line_of", side_effect=lambda cmd: "line-of-" + Path(cmd[0]).name):
            sprt_linux.run(ws.argv("--prepare-only", "--argument-manifest-path", str(ws.dir / "m.json"),
                                   "--provenance-path", str(path), *extra), env=ws.env)
        return json.loads(path.read_text()), path

    def test_record_identifies_inputs_arguments_and_host(self):
        ws = Workspace(self)
        record, _ = self.run_with_provenance(ws, ["--new-option", "Hash=16"])

        self.assertEqual(record["schema"], "sprt-linux-provenance/1")
        self.assertEqual(record["engines"]["new"], {"file": "cand.jar", "sha256": hashlib.sha256(b"candidate-jar").hexdigest()})
        self.assertEqual(record["engines"]["old"]["sha256"], hashlib.sha256(b"baseline-jar").hexdigest())
        self.assertEqual(record["opening_book"]["sha256"], hashlib.sha256(ws.book.read_bytes()).hexdigest())
        manifest = json.loads((ws.dir / "m.json").read_text())
        self.assertEqual(record["argument_array_sha256"], sprt_linux.arguments_sha256(manifest["Arguments"]))
        self.assertEqual(record["parameters"]["new_options"], ["Hash=16"])
        self.assertEqual(record["java_version_line"], "line-of-java")
        self.assertEqual(record["cutechess_version_line"], "line-of-cutechess-cli")
        self.assertEqual(record["launcher"]["sha256"], hashlib.sha256((ROOT / "tools/sprt_linux.py").read_bytes()).hexdigest())
        for key in ("cpu_count", "mem_total_kb", "swap_total_kb", "loadavg", "pressure_cpu", "pressure_memory"):
            self.assertIn(key, record["host"])
        self.assertIsNone(record["finished_utc"])

    def test_path_valued_engine_options_are_redacted_in_the_record(self):
        ws = Workspace(self)
        record, path = self.run_with_provenance(ws, [
            "--new-option", "BookFile=/home/someone/books/book.bin", "--new-option", "EvalType=Classical",
            "--old-option", "BookFile=C:\\Users\\someone\\book.bin", "--old-option", "SyzygyPath=",
            "--old-option", "EvalType=Classical"])
        self.assertEqual(record["parameters"]["new_options"],
                         ["BookFile=<path omitted: book.bin>", "EvalType=Classical"])
        self.assertEqual(record["parameters"]["old_options"], ["BookFile=<path omitted: book.bin>", "SyzygyPath=", "EvalType=Classical"])
        self.assertNotIn("someone", path.read_text())
        # the argument manifest, like sprt.ps1's, still carries the real values
        manifest = json.loads((ws.dir / "m.json").read_text())
        self.assertIn("option.BookFile=/home/someone/books/book.bin", manifest["Arguments"])

    def test_record_off_native_windows_is_not_authoritative_and_has_no_absolute_paths(self):
        ws = Workspace(self)
        with mock.patch.object(sprt_linux.platform, "system", return_value="Linux"):
            record, path = self.run_with_provenance(ws)
        self.assertIs(record["authoritative"], False)
        self.assertIn("not qualified", record["authoritative_reason"])
        self.assertNotIn(str(ws.dir), path.read_text())
        self.assertNotRegex(path.read_text(), r'"/(home|mnt|tmp|Users)/')

    def test_authoritative_follows_the_platform_native_windows_only(self):
        # The 2026-12-09 cumulative SPRT ran this launcher on native Windows and was recorded as not
        # authoritative by a constant. The record now says what the platform was.
        jar = ROOT / "tools/sprt_linux.py"
        common = dict(launcher_path=jar, new_jar=jar, old_jar=jar, opening_book=None, parameters={}, arguments=[],
                      java_line=None, cutechess_line=None, host={}, launcher_git_commit=None, started_utc="t")
        cases = [("Windows", False, True), ("Windows", True, False), ("Linux", True, False), ("Linux", False, False)]
        for system, wsl, expected in cases:
            with self.subTest(system=system, wsl=wsl), \
                    mock.patch.object(sprt_linux.platform, "system", return_value=system):
                record = sprt_linux.build_provenance(wsl=wsl, **common)
                self.assertIs(record["authoritative"], expected)
                self.assertEqual(record["platform"]["system"], system)
                self.assertEqual(record["authoritative_reason"],
                                 sprt_linux.NATIVE_WINDOWS_REASON if expected else sprt_linux.AUTHORITATIVE_REASON)

    def test_wsl_detection_uses_the_kernel_string_or_the_distro_variable(self):
        self.assertTrue(sprt_linux.is_wsl(lambda _path: "Linux version 6.1 microsoft-standard-WSL2", {}))
        self.assertTrue(sprt_linux.is_wsl(lambda _path: "Linux version 6.1 generic", {"WSL_DISTRO_NAME": "Ubuntu"}))
        self.assertFalse(sprt_linux.is_wsl(lambda _path: "Linux version 6.1 generic", {}))

    def test_host_record_parses_meminfo_and_keeps_pressure_text_raw(self):
        files = {"/proc/meminfo": "MemTotal:       16000000 kB\nSwapTotal:      0 kB\n",
                 "/proc/loadavg": "0.10 0.20 0.30 1/200 999\n",
                 "/proc/pressure/cpu": "some avg10=1.00 avg60=0.50 avg300=0.10 total=123\n"}
        host = sprt_linux.collect_host(lambda p: files.get(p))
        self.assertEqual((host["mem_total_kb"], host["swap_total_kb"]), (16000000, 0))
        self.assertEqual(host["loadavg"], "0.10 0.20 0.30 1/200 999")
        self.assertTrue(host["pressure_cpu"].startswith("some avg10=1.00"))
        self.assertIsNone(host["pressure_memory"])

    def test_finished_fields_are_filled_after_a_run(self):
        ws = Workspace(self)
        ws.stub_run("boundary-real")
        path = ws.dir / "provenance.json"
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"):
            sprt_linux.run(ws.argv("--provenance-path", str(path)), env=ws.env)
        record = json.loads(path.read_text())
        self.assertEqual(record["exit_code"], 0)
        self.assertRegex(record["finished_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(record["completion"]["state"], "COMPLETE_BOUNDARY")


class CompletionIntegrity(unittest.TestCase):
    """#319: exit code 0 is not completion, and a non-zero exit is failure whatever the artifacts say."""

    def run_main(self, ws, *extra):
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, ws.env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sprt_linux.main(ws.argv(*extra))
        return code, out.getvalue(), err.getvalue()

    def test_an_interrupted_run_that_exits_zero_is_not_reported_complete(self):
        ws = Workspace(self)
        ws.stub_run("interrupted-296-tail", exit_code=0)
        code, out, err = self.run_main(ws)
        self.assertEqual(1, code)
        self.assertNotIn("SPRT complete", out)
        self.assertIn("INTERRUPTED", out)
        self.assertIn("did not complete", err)
        self.assertTrue(ws.log.is_file() and ws.pgn.is_file(), "evidence is retained")

    def test_a_completed_run_still_prints_sprt_complete(self):
        ws = Workspace(self)
        ws.stub_run("boundary-real")
        code, out, _ = self.run_main(ws)
        self.assertEqual(0, code)
        self.assertIn("SPRT complete", out)

    def test_a_non_zero_exit_fails_even_when_the_artifacts_look_complete(self):
        ws = Workspace(self)
        ws.stub_run("boundary-real", exit_code=3)
        code, out, err = self.run_main(ws)
        self.assertEqual(1, code)
        self.assertNotIn("SPRT complete", out)
        self.assertIn("exited with code 3", err)

    def test_a_non_zero_exit_fails_even_if_the_validator_would_pass_it(self):
        ws = Workspace(self)
        ws.stub_run("boundary-real", exit_code=2)
        always_ok = mock.Mock()
        always_ok.classify_files.return_value = mock.Mock(success=True, state="COMPLETE_BOUNDARY", describe=lambda: "ok")
        with mock.patch.object(sprt_linux, "load_match_validation", return_value=always_ok):
            code, out, _ = self.run_main(ws)
        self.assertEqual(1, code)
        self.assertNotIn("SPRT complete", out)
        always_ok.classify_files.assert_not_called()

    def test_a_missing_pgn_is_not_a_completed_run(self):
        ws = Workspace(self)
        fake_executable(ws.cutechess, 'echo "Finished match"; exit 0')
        code, out, _ = self.run_main(ws)
        self.assertEqual(1, code)
        self.assertNotIn("SPRT complete", out)

    def test_the_completion_state_is_recorded_in_the_provenance_of_a_failed_run(self):
        ws = Workspace(self)
        ws.stub_run("interrupted-296-tail")
        path = ws.dir / "provenance.json"
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"):
            code, _, _ = self.run_main(ws, "--provenance-path", str(path))
        self.assertEqual(1, code)
        record = json.loads(path.read_text())
        self.assertEqual("INTERRUPTED", record["completion"]["state"])
        self.assertEqual((6, 4), (record["completion"]["abandoned"], record["completion"]["unterminated"]))


class OptInSeed(unittest.TestCase):
    def test_no_seed_means_no_srand_and_the_arguments_are_unchanged(self):
        base = sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", "book", "random")
        self.assertNotIn("-srand", base)
        self.assertEqual(base, sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p",
                                                          "book", "random", None))

    def test_a_seed_adds_exactly_srand_at_the_end(self):
        base = sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", "book", "random")
        seeded = sprt_linux.build_arguments("java", "a", "b", "1+0", 10, 0, 10, 0.05, 0.05, 1, 1, [], [], "p", "book",
                                            "random", 260258)
        self.assertEqual(base + ["-srand", "260258"], seeded)

    def test_the_seed_is_in_the_manifest_and_the_provenance_only_when_given(self):
        ws = Workspace(self)
        plain = ws.prepare()
        self.assertNotIn("-srand", plain["Arguments"])
        seeded = ws.prepare("--seed", "7")
        self.assertEqual(["-srand", "7"], seeded["Arguments"][-2:])
        path = ws.dir / "provenance.json"
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"):
            sprt_linux.run(ws.argv("--prepare-only", "--argument-manifest-path", str(ws.dir / "m2.json"),
                                   "--provenance-path", str(path), "--seed", "7"), env=ws.env)
        self.assertEqual(7, json.loads(path.read_text())["parameters"]["seed"])

    def test_sprt_ps1_appends_srand_only_when_a_seed_is_given(self):
        text = PS1.read_text(encoding="utf-8")
        self.assertRegex(text, r"\[long\]\s+\$Seed = -1")
        self.assertRegex(text, r'if \(\$Seed -ge 0\) \{\s+\$ccArgs \+= @\("-srand", "\$Seed"\)')


class SprtPs1CompletionCheck(unittest.TestCase):
    """sprt.ps1 cannot run here without pwsh, so its completion check is pinned statically (the validator itself
    is tested in test_match_validation.py)."""

    def test_the_validator_and_python_are_required_before_launch_and_used_after_the_exit_code_check(self):
        text = PS1.read_text(encoding="utf-8")
        launch = text.index("if ($PrepareOnly) { return }")
        precheck = text.index("Cannot validate completion", launch)
        run = text.index("& $Cutechess @ccArgs", launch)
        self.assertLess(precheck, run, "the availability check must come before the match is launched")
        exit_check = text.index("if ($nativeExitCode -ne 0)", run)
        validation = text.index("& $python.Source $validator", exit_check)
        done = text.index('Write-Host "SPRT complete', validation)
        self.assertLess(exit_check, validation)
        self.assertLess(validation, done)
        self.assertRegex(text[validation:done], r"\$LASTEXITCODE -ne 0\) \{ throw")


def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


@unittest.skipUnless(PWSH or os.environ.get("REQUIRE_PWSH") == "1", "pwsh not installed")
class DifferentialAgainstSprtPs1(unittest.TestCase):
    """Runs the real sprt.ps1 -PrepareOnly and the Linux launcher on the same inputs and compares the
    argument manifests. Needs pwsh 7; in CI REQUIRE_PWSH=1 makes its absence a failure."""

    CASES = {
        "defaults": ([], ["--tc", "60+0.6"]),
        "frozen-266": (["-Elo0", "0", "-Elo1", "10", "-Alpha", "0.05", "-Beta", "0.05", "-BonferroniM", "1",
                        "-MinGames", "0", "-MaxGames", "20000", "-TC", "5+0.05", "-Concurrency", "6",
                        "-EngineThreads", "1", "-OpeningOrder", "random"],
                       ["--elo0", "0", "--elo1", "10", "--alpha", "0.05", "--beta", "0.05", "--bonferroni-m", "1",
                        "--min-games", "0", "--max-games", "20000", "--tc", "5+0.05", "--concurrency", "6",
                        "--engine-threads", "1", "--opening-order", "random"]),
        "bonferroni-and-options": (
            ["-BonferroniM", "3", "-Elo0", "-2.5", "-Elo1", "7.5", "-EngineThreads", "2", "-OpeningOrder", "sequential",
             "-NewOptions", "'Hash=64','MultiPV=1'", "-OldOptions", "'Hash=128'"],
            ["--bonferroni-m", "3", "--elo0", "-2.5", "--elo1", "7.5", "--engine-threads", "2",
             "--opening-order", "sequential", "--new-option", "Hash=64", "--new-option", "MultiPV=1",
             "--old-option", "Hash=128"]),
        "small-and-large-doubles": (["-Alpha", "0.00001", "-Elo0", "-0.0001", "-Elo1", "999999999999999"],
                                    ["--alpha", "0.00001", "--elo0", "-0.0001", "--elo1", "999999999999999"]),
        "min-games-raises-the-cap": (["-MinGames", "30000"], ["--min-games", "30000"]),
        "min-games-below-default": (["-MinGames", "500"], ["--min-games", "500"]),
        "opt-in-seed": (["-Seed", "260258"], ["--seed", "260258"]),
    }

    def setUp(self):
        self.assertIsNotNone(PWSH, "REQUIRE_PWSH=1 but pwsh is not installed")
        self.ws = Workspace(self)
        self.runner = self.ws.dir / PS1.name
        shutil.copyfile(PS1, self.runner)

    def strict(self, *extra):
        """The arguments and the environment of a strict run: named evaluators and engines that answer the preflight."""
        if not hasattr(self, "strict_env"):
            self.strict_env = self.ws.nnue_fixture()[2]
        for folder in {self.ws.dir, self.runner.parent}:
            for script in ("nnue_preflight.py", "match_validation.py"):
                shutil.copyfile(ROOT / "tools" / script, folder / script)
        return (["-StrictInputs", "-NewOptions", "'EvalType=Classical'", "-OldOptions", "'EvalType=Classical'", *extra],
                {"extra_env": self.strict_env})

    def ps_manifest(self, ps_extra, manifest_name="ps.json", expected=None, book=True, extra_env=None, prepare=True):
        ws = self.ws
        manifest = ws.dir / manifest_name
        parts = ["&", ps_quote(self.runner), "-New", ps_quote(ws.new), "-Old", ps_quote(ws.old), "-Tag", "x",
                 "-LogPath", ps_quote(ws.log), "-PgnPath", ps_quote(ws.pgn),
                 *(["-PrepareOnly"] if prepare else []), "-ArgumentManifestPath", ps_quote(manifest)] + ps_extra
        if book:
            parts += ["-OpeningsFile", ps_quote(ws.book)]
        if expected:
            parts += ["-ExpectedArgumentManifestPath", ps_quote(expected)]
        env = dict(os.environ, CUTECHESS=str(ws.cutechess))
        env.pop("JAVA", None)
        env.pop("JAVA_HOME", None)
        env.update(extra_env or {})
        done = subprocess.run([str(PWSH), "-NoProfile", "-Command", " ".join(parts)], cwd=ROOT, env=env,
                              capture_output=True, text=True)
        return done, manifest

    def linux_manifest(self, extra, name="linux.json"):
        manifest = self.ws.dir / name
        argv = self.ws.argv("--prepare-only", "--argument-manifest-path", str(manifest), *extra)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JAVA", None)
            os.environ.pop("JAVA_HOME", None)
            sprt_linux.run(argv, env={"CUTECHESS": str(self.ws.cutechess)})
        return manifest

    @staticmethod
    def load(path):
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))

    def test_argument_manifests_are_identical(self):
        for name, (ps_extra, linux_extra) in self.CASES.items():
            with self.subTest(case=name):
                done, ps_path = self.ps_manifest(ps_extra, f"ps-{name}.json")
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                linux_path = self.linux_manifest(linux_extra, f"linux-{name}.json")
                ps, linux = self.load(ps_path), self.load(linux_path)
                self.assertEqual(ps["Executable"], linux["Executable"])
                self.assertEqual(ps["Arguments"], linux["Arguments"])

    def test_no_vector_module_takes_the_module_from_both_engines_and_nothing_else(self):
        manifests = {}
        for name, extra in (("with", []), ("without", ["-NoVectorModule"])):
            done, path = self.ps_manifest(extra, f"ps-{name}.json")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            manifests[name] = self.load(path)["Arguments"]
        module = ["arg=--add-modules", "arg=jdk.incubator.vector"]
        self.assertEqual([t for t in manifests["with"] if t in module], module * 2)
        self.assertEqual(manifests["without"], [t for t in manifests["with"] if t not in module])

    def test_powershell_nnue_uses_the_exact_arguments_and_rejects_bad_pins(self):
        ws = self.ws
        shutil.copyfile(ROOT / "tools/nnue_preflight.py", ws.dir / "nnue_preflight.py")
        net, sha, env = ws.nnue_fixture()
        options = ["-NewOptions", ",".join(map(ps_quote, ("EvalType=NNUE", f"EvalFile={net}", "StrictNnue=true"))),
                   "-NewNnueUuid", ps_quote(UUID), "-NewNnueSha256"]
        bad, rejected = self.ps_manifest(options + [ps_quote("0" * 64)], "rejected.json", extra_env=env)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("differs from the pin", bad.stderr + bad.stdout)
        self.assertFalse(rejected.exists())
        self.assertFalse(Path(str(ws.log) + ".provenance.json").exists())

        done, prepared = self.ps_manifest(options + [ps_quote(sha)], extra_env=env)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn(f"option.EvalFile={net}", self.load(prepared)["Arguments"])
        record = self.load(str(ws.log) + ".provenance.json")["nnue_preflight"]
        self.assertEqual(record["new"]["nnue_sha256"], sha)
        self.assertEqual(record["new"]["uuid_reported"], UUID)
        self.assertIsNone(record["old"]["nnue_sha256"])
        self.assertFalse(ws.log.exists(), "prepare-only must not launch Cute Chess")

    def test_powershell_post_run_recheck_rejects_mid_run_network_change(self):
        ws = self.ws
        shutil.copyfile(ROOT / "tools/nnue_preflight.py", ws.dir / "nnue_preflight.py")
        shutil.copyfile(ROOT / "tools/match_validation.py", ws.dir / "match_validation.py")
        net, sha, env = ws.nnue_fixture()
        fake_executable(ws.cutechess, f'printf "tampered" > "{net}"\nexit 0')
        ws.log.parent.mkdir(parents=True, exist_ok=True)
        options = ["-NewOptions", ",".join(map(ps_quote, ("EvalType=NNUE", f"EvalFile={net}", "StrictNnue=true"))),
                   "-NewNnueUuid", ps_quote(UUID), "-NewNnueSha256", ps_quote(sha)]
        parts = ["&", ps_quote(self.runner), "-New", ps_quote(ws.new), "-Old", ps_quote(ws.old), "-Tag", "x",
                 "-LogPath", ps_quote(ws.log), "-PgnPath", ps_quote(ws.pgn),
                 "-OpeningsFile", ps_quote(ws.book)] + options
        run_env = dict(os.environ, CUTECHESS=str(ws.cutechess), **env)
        done = subprocess.run([str(PWSH), "-NoProfile", "-Command", " ".join(parts)], cwd=ROOT, env=run_env,
                              capture_output=True, text=True)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("NNUE identity changed during the run", done.stderr + done.stdout)
        record = self.load(str(ws.log) + ".provenance.json")
        self.assertFalse(record["nnue_inputs_unchanged_after_run"])
        self.assertIn("nnue_identity_error", record)

    def test_native_strict_inputs_require_a_book_or_an_explicit_startpos_choice(self):
        legacy, legacy_path = self.ps_manifest([], "legacy.json", book=False)
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertNotIn("-openings", self.load(legacy_path)["Arguments"])
        arguments, env = self.strict()
        missing, rejected_path = self.ps_manifest(arguments, "missing.json", book=False, **env)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("No opening book", missing.stderr)
        self.assertFalse(rejected_path.exists())
        shutil.copyfile(self.ws.book, self.ws.dir / "noob_3moves.epd")
        allowed, allowed_path = self.ps_manifest(arguments + ["-AllowStartpos"], "allowed.json", book=False, **env)
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertNotIn("-openings", self.load(allowed_path)["Arguments"])
        conflict, _ = self.ps_manifest(arguments + ["-AllowStartpos"], "conflict.json", **env)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn("cannot be combined", conflict.stderr)
        strict, strict_path = self.ps_manifest(arguments, "strict.json", **env)
        ordinary, ordinary_path = self.ps_manifest(arguments[1:], "ordinary.json", **env)
        self.assertEqual(strict.returncode, 0, strict.stderr)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual(self.load(strict_path), self.load(ordinary_path))

    def test_native_strict_inputs_need_both_evaluators_and_check_them(self):
        arguments, env = self.strict()
        for label, given in (("New", ["-StrictInputs", "-OldOptions", "'EvalType=Classical'"]),
                             ("Old", ["-StrictInputs", "-NewOptions", "'EvalType=Classical'"])):
            done, path = self.ps_manifest(given, f"{label}.json", **env)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn(f"The {label} side names no evaluator", done.stderr)
            self.assertFalse(path.exists())
        done, _ = self.ps_manifest(arguments, "both.json", **env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual({"new", "old"}, set(self.load(str(self.ws.log) + ".provenance.json")["nnue_preflight"]))

    def test_native_one_named_side_is_checked_and_no_named_side_warns(self):
        arguments, env = self.strict()
        env = {"extra_env": {**env["extra_env"], "FAKE_DEFAULT": "NNUE"}}
        done, _ = self.ps_manifest(["-NewOptions", "'EvalType=Classical'"], "one.json", **env)
        self.assertEqual(done.returncode, 0, "preparing starts no engine: " + done.stderr)
        done, _ = self.ps_manifest(["-NewOptions", "'EvalType=Classical'"], "one.json", prepare=False, **env)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("loaded the network", done.stderr + done.stdout)
        done, _ = self.ps_manifest([], "none.json", **env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Neither side names EvalType", done.stderr + done.stdout)

    def test_native_strict_inputs_reject_a_misleading_minimum(self):
        arguments, env = self.strict("-MinGames", "100")
        done, path = self.ps_manifest(arguments, "minimum.json", **env)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("-MaxGames", done.stderr)
        self.assertFalse(path.exists())

    def test_native_strict_inputs_keep_a_literal_opening_book_path(self):
        literal_book = self.ws.dir / "openings [stage].epd"
        self.ws.book.rename(literal_book)
        self.ws.book = literal_book
        arguments, env = self.strict()
        done, path = self.ps_manifest(arguments, "literal-book.json", **env)
        self.assertEqual(done.returncode, 0, done.stderr)
        args = self.load(path)["Arguments"]
        self.assertEqual(args[args.index("-openings") + 1], f"file={literal_book}")

        bracketed_dir = self.ws.dir / "runner [stage]"
        bracketed_dir.mkdir()
        self.runner = bracketed_dir / PS1.name
        shutil.copyfile(PS1, self.runner)
        default_book = bracketed_dir / "noob_3moves.epd"
        shutil.copyfile(literal_book, default_book)
        arguments, env = self.strict()
        done, path = self.ps_manifest(arguments, "default-book.json", book=False, **env)
        self.assertEqual(done.returncode, 0, done.stderr)
        args = self.load(path)["Arguments"]
        self.assertEqual(args[args.index("-openings") + 1], f"file={default_book}")

    def test_release_log_watcher_drains_the_last_unterminated_line_after_exit(self):
        common = ps_quote(ROOT / "tools/release-strength-sprt-common.ps1")
        command = f"""$ErrorActionPreference = 'Stop'
. {common}
$bytes = [Text.Encoding]::UTF8.GetBytes("Final score`r`nFinished match")
$reader = [IO.StreamReader]::new([IO.MemoryStream]::new($bytes))
$child = [pscustomobject]@{{ HasExited = $true }}
$child | Add-Member -MemberType ScriptMethod -Name WaitForExit -Value {{}}
try {{ Watch-ReleaseSprtLog $reader $child }} finally {{ $reader.Dispose() }}
"""
        done = subprocess.run([str(PWSH), "-NoProfile", "-Command", command], cwd=ROOT,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.splitlines(), ["Final score", "Finished match"])

    def test_each_launcher_accepts_the_others_manifest_and_refuses_a_changed_one(self):
        done, ps_path = self.ps_manifest([], "ps.json")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        linux_path = self.linux_manifest([], "linux.json")

        # Linux launcher accepts the manifest sprt.ps1 wrote
        extra = ["--expected-argument-manifest-path", str(ps_path)]
        self.linux_manifest(extra, "linux-checked.json")
        # sprt.ps1 accepts the manifest the Linux launcher wrote
        done, _ = self.ps_manifest([], "ps-checked.json", expected=str(linux_path))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

        # and each refuses when the arguments differ
        with self.assertRaises(sprt_linux.LauncherError):
            self.linux_manifest(["--tc", "1+0.01", "--expected-argument-manifest-path", str(ps_path)], "x.json")
        done, _ = self.ps_manifest(["-TC", "'1+0.01'"], "ps-bad.json", expected=str(linux_path))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("differ from the prepared manifest", done.stdout + done.stderr)

    def test_resign_twosided_matches_sprt_ps1(self):
        plain_done, plain_ps_path = self.ps_manifest([], "ps-plain-resign.json")
        self.assertEqual(plain_done.returncode, 0, plain_done.stdout + plain_done.stderr)
        plain_linux_path = self.linux_manifest([], "linux-plain-resign.json")
        self.assertEqual(self.load(plain_ps_path)["Arguments"], self.load(plain_linux_path)["Arguments"])
        self.assertNotIn("twosided=true", self.load(plain_ps_path)["Arguments"])

        done, ps_path = self.ps_manifest(["-ResignTwoSided"], "ps-twosided.json")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        linux_path = self.linux_manifest(["--resign-twosided"], "linux-twosided.json")
        self.assertEqual(self.load(ps_path)["Executable"], self.load(linux_path)["Executable"])
        self.assertEqual(self.load(ps_path)["Arguments"], self.load(linux_path)["Arguments"])
        args = self.load(ps_path)["Arguments"]
        at = args.index("-resign")
        self.assertEqual(args[at:at + 4], ["-resign", "movecount=5", "score=400", "twosided=true"])

    def test_engine_dirs_with_spaces_match_sprt_ps1(self):
        new_dir = self.ws.dir / "new engine dir"
        old_dir = self.ws.dir / "old engine dir"
        new_dir.mkdir()
        old_dir.mkdir()
        done, ps_path = self.ps_manifest(
            ["-NewEngineDir", ps_quote(str(new_dir) + os.sep), "-OldEngineDir", ps_quote(old_dir)], "ps-dirs.json")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        linux_path = self.linux_manifest(
            ["--new-engine-dir", str(new_dir) + os.sep, "--old-engine-dir", str(old_dir)], "linux-dirs.json")
        self.assertEqual(self.load(ps_path)["Executable"], self.load(linux_path)["Executable"])
        self.assertEqual(self.load(ps_path)["Arguments"], self.load(linux_path)["Arguments"])
        args = self.load(ps_path)["Arguments"]
        self.assertEqual([t for t in args if t.startswith("dir=")], [f"dir={new_dir}", f"dir={old_dir}"])
        one_done, one_ps = self.ps_manifest(["-NewEngineDir", ps_quote(new_dir)], "ps-one-dir.json")
        self.assertEqual(one_done.returncode, 0, one_done.stdout + one_done.stderr)
        self.assertEqual([t for t in self.load(one_ps)["Arguments"] if t.startswith("dir=")], [f"dir={new_dir}"])
        bad, _ = self.ps_manifest(["-NewEngineDir", ps_quote(self.ws.dir / "absent dir")], "ps-bad-dir.json")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("working directory not found", bad.stdout + bad.stderr)
        file_bad, _ = self.ps_manifest(["-NewEngineDir", ps_quote(self.ws.new)], "ps-file-dir.json")
        self.assertNotEqual(file_bad.returncode, 0)
        self.assertIn("working directory not found", file_bad.stdout + file_bad.stderr)
        empty, _ = self.ps_manifest(["-NewEngineDir", "'  '"], "ps-empty-dir.json")
        self.assertNotEqual(empty.returncode, 0)
        self.assertIn("cannot be empty", empty.stdout + empty.stderr)


class FrozenFilesAreUntouched(unittest.TestCase):
    def test_the_linux_launcher_adds_no_dependency_on_the_windows_one(self):
        source = (ROOT / "tools/sprt_linux.py").read_text(encoding="utf-8")
        self.assertNotIn("subprocess.run([\"pwsh\"", source)
        self.assertNotRegex(source, r"[A-Za-z]:\\\\(Users|Tools|Windows)|/home/|/mnt/|/Users/")


if __name__ == "__main__":
    unittest.main()
