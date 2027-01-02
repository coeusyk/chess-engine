"""Exercise the workflow's actual inline code without credentials or GitHub writes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[2]
RELEASE = yaml.load((ROOT / ".github/workflows/release.yml").read_text(), Loader=yaml.BaseLoader)
CI = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)


def step(workflow, job, name):
    return next(s for s in workflow["jobs"][job]["steps"] if s["name"] == name)


def python_code(item):
    return item["run"].split("<<'PYTHON'\n", 1)[1].split("\nPYTHON", 1)[0]


PUBLISHER = python_code(step(RELEASE, "publish", "Verify bundle and create or resume the draft"))
PREPARE = python_code(step(RELEASE, "build", "Prepare versioned JAR, checksum, and source manifest"))
SCOPE = python_code(step(CI, "build-and-test", "Determine backend scope"))
JAR_CHECK = ROOT / "tools/check_uci_jar.sh"


class WorkflowContracts(unittest.TestCase):
    def test_build_tag_source_ancestry_and_versions(self):
        script = step(RELEASE, "build", "Validate tag, source, and versions")["run"]
        with tempfile.TemporaryDirectory() as directory:
            stub = Path(directory)
            git = stub / "git"
            git.write_text('''#!/bin/bash
case "$1" in
  rev-parse) if [[ "$2" == HEAD ]]; then echo "$TEST_HEAD"; else echo "$TEST_TAG"; fi ;;
  fetch) exit 0 ;;
  merge-base) exit "$TEST_ANCESTRY" ;;
  *) exit 99 ;;
esac
''')
            mvn = stub / "mvn"
            mvn.write_text('#!/bin/bash\necho "$TEST_VERSION"\n')
            git.chmod(0o700)
            mvn.chmod(0o700)
            env = dict(os.environ, PATH=f"{stub}:{os.environ['PATH']}",
                       GITHUB_REF_TYPE="tag", GITHUB_REF_NAME="v0.6.0", GITHUB_REF="refs/tags/v0.6.0",
                       GITHUB_SHA="a" * 40, GITHUB_OUTPUT=str(stub / "output"),
                       TEST_HEAD="a" * 40, TEST_TAG="a" * 40, TEST_ANCESTRY="0", TEST_VERSION="0.6.0")
            subprocess.run(["bash", "-e", "-c", script], env=env, check=True, capture_output=True)
            for key, value in (("GITHUB_REF_TYPE", "branch"), ("GITHUB_REF_NAME", "v0.6.0-rc1"),
                               ("TEST_HEAD", "b" * 40), ("TEST_TAG", "b" * 40),
                               ("TEST_ANCESTRY", "1"), ("TEST_VERSION", "0.6.0-SNAPSHOT")):
                with self.subTest(field=key):
                    result = subprocess.run(["bash", "-e", "-c", script], env=dict(env, **{key: value}), capture_output=True)
                    self.assertNotEqual(result.returncode, 0)

    def test_permissions_and_credential_isolation(self):
        self.assertEqual(RELEASE["permissions"], {})
        build, publish = RELEASE["jobs"]["build"], RELEASE["jobs"]["publish"]
        self.assertEqual(build["permissions"], {"contents": "read"})
        self.assertEqual(publish["permissions"], {"contents": "write"})
        self.assertEqual(publish["needs"], "build")
        for item in build["steps"]:
            self.assertNotIn("GH_TOKEN", item.get("env", {}))
            if item.get("uses", "").startswith("actions/checkout@"):
                self.assertEqual(item["with"]["persist-credentials"], "false")
        for item in publish["steps"]:
            self.assertNotIn("checkout", item.get("uses", ""))
            self.assertNotRegex(item.get("run", ""), r"(?m)^\s*(mvn|java|bash|sh)\s")
        download = step(RELEASE, "publish", "Download the verified release bundle")["with"]
        self.assertEqual(download["artifact-ids"], "${{ needs.build.outputs.artifact_id }}")
        self.assertNotIn("run-id", download)
        self.assertEqual(download["merge-multiple"], "true")
        self.assertEqual(download["path"], "${{ runner.temp }}/release-assets")
        publisher_env = step(RELEASE, "publish", "Verify bundle and create or resume the draft")["env"]
        for name in ("jar", "checksum", "manifest", "notes"):
            self.assertEqual(publisher_env[name.upper() + "_SHA256"],
                             "${{ needs.build.outputs." + name + "_sha256 }}")
        self.assertEqual(publisher_env["RELEASE_SHA"], "${{ github.sha }}")
        self.assertEqual(publisher_env["RELEASE_TAG"], "${{ github.ref_name }}")
        # The publish job has no checkout, so gh release upload cannot infer the repository from git.
        self.assertEqual(publisher_env["GH_REPO"], "${{ github.repository }}")

    def test_all_master_prs_have_a_check_context(self):
        self.assertIn("pull_request", CI["on"])
        self.assertEqual(CI["on"]["pull_request"], "")
        self.assertIn("build-and-test", CI["jobs"])
        self.assertNotIn("if", CI["jobs"]["build-and-test"])
        self.assertEqual(CI["on"]["push"]["paths-ignore"], ["trainer/**"])
        for item in CI["jobs"]["build-and-test"]["steps"][1:]:
            self.assertEqual(item["if"], "steps.scope.outputs.backend == 'true'")

    def test_ci_runs_the_intended_suites_once(self):
        # #273: the search-regression suite needs its Maven profile (the default surefire
        # config excludes that tag), every tools/tests file must run, and the tags the default
        # build already covers must not be re-run by separate -Dgroups steps.
        commands = [s.get("run", "") for s in CI["jobs"]["build-and-test"]["steps"]]
        mvn = [c for c in commands if "mvn" in c]
        self.assertTrue(any("-Psearch-regression" in c for c in mvn))
        for rerun in ("-Dgroups=regression", "-Dgroups=nnue-mode", "-Dgroups=nnue-golden"):
            self.assertFalse(any(rerun in c for c in mvn), rerun + " duplicates the default build")
        discover = [c for c in commands if "unittest discover" in c]
        self.assertEqual(len(discover), 1)
        self.assertNotIn(" -p ", discover[0], "tools/tests discovery must not be narrowed to one file")
        tooling = step(CI, "build-and-test", "Tooling tests (tools/tests)")
        self.assertEqual(tooling["env"]["REQUIRE_PWSH"], "1", "a missing pwsh must fail, not skip, the sprt.ps1 differential test")
        self.assertEqual(tooling["env"]["REQUIRE_PYTHON_CHESS"], "1", "a missing python-chess must fail, not skip")
        prover = [c for c in commands if "test_mate_moves.py" in c]
        self.assertEqual(len(prover), 1, "the mate prover's controls need the jar, so a second run after it is built")
        for setting in ("REQUIRE_JAVA_INTEGRATION=1 REQUIRE_PYTHON_CHESS=1", 'PYTHONPATH="$RUNNER_TEMP/workflow-checks"'):
            self.assertIn(setting, prover[0])

    def test_ci_builds_and_starts_the_jar_on_windows(self):
        job = CI["jobs"]["windows"]
        self.assertEqual(job["runs-on"], "windows-latest")
        self.assertNotIn("if", job)
        self.assertIn("mvn -B clean package -pl engine-uci -am", step(CI, "windows", "Build the jar")["run"])
        self.assertIn('for MODULE in "" "--add-modules jdk.incubator.vector"; do', step(CI, "windows", "Play two moves under a clock")["run"])

    def test_every_built_jar_is_started_plainly_and_with_the_vector_module(self):
        for workflow, job, name in ((CI, "build-and-test", "Check the jar's licence files, its network and both starts"),
                                    (CI, "windows", "Check both starts and the default evaluator"),
                                    (RELEASE, "build", "Smoke-test the UCI protocol")):
            with self.subTest(step=name):
                self.assertIn("bash tools/check_uci_jar.sh", step(workflow, job, name)["run"])
        self.assertIn('for MODULE in "" "--add-modules jdk.incubator.vector"; do', JAR_CHECK.read_text())

    def test_embedded_python_and_shell_syntax(self):
        for workflow in (RELEASE, CI):
            for job in workflow["jobs"].values():
                for item in job["steps"]:
                    if "run" not in item:
                        continue
                    subprocess.run(["bash", "-n"], input=item["run"], text=True, check=True)
                    if "<<'PYTHON'" in item["run"]:
                        compile(python_code(item), item["name"], "exec")


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "release-assets"
        self.directory.mkdir()
        self.jar = Path(self.temp.name) / "engine-uci-0.6.0.jar"
        self.jar.write_bytes(b"verified executable fixture")
        (self.directory / "release-notes.md").write_text("## [0.6.0] release\n\nValidated notes.\n")
        self.sources = Path(self.temp.name) / "third-party-sources" / "org.example"
        self.sources.mkdir(parents=True)
        (self.sources / "library-1.0-sources.jar").write_bytes(b"library sources fixture")
        self.output = Path(self.temp.name) / "outputs"
        self.env = {
            "RUNNER_TEMP": self.temp.name, "JAR": str(self.jar),
            "VERSION": "0.6.0", "TAG": "v0.6.0", "SOURCE": "a" * 40,
            "GITHUB_OUTPUT": str(self.output), "ASSET_DIR": str(self.directory),
            "RELEASE_TAG": "v0.6.0", "RELEASE_SHA": "a" * 40,
            "RELEASE_REF_TYPE": "tag", "GITHUB_REPOSITORY": "example/engine",
            "RELEASE_NAME": "Vex v0.6.0 \u2014 Example Title", "NETWORK_SHA256": NETWORK_SHA,
        }
        self.environment = patch.dict(os.environ, self.env)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        exec(PREPARE, {"__name__": "test"})
        for line in self.output.read_text().splitlines():
            key, value = line.split("=", 1)
            os.environ[key.upper()] = value
        self.code = {"__name__": "test"}
        exec(PUBLISHER, self.code)

    def anchor(self, name, key):
        os.environ[key] = hashlib.sha256((self.directory / name).read_bytes()).hexdigest()

    def test_builder_and_publisher_agree(self):
        directory, manifest, expected, notes = self.code["verify_bundle"]()
        self.assertEqual(directory, self.directory)
        self.assertEqual(manifest["source_commit"], "a" * 40)
        self.assertEqual(manifest["artifact"], "engine-uci-0.6.0.jar")
        self.assertEqual(len(expected), 5)
        self.assertIn("Validated", notes)
        with zipfile.ZipFile(self.directory / "engine-uci-0.6.0-third-party-sources.zip") as archive:
            self.assertEqual(archive.namelist(), ["org.example/library-1.0-sources.jar"])
            self.assertEqual(archive.read("org.example/library-1.0-sources.jar"), b"library sources fixture")
            self.assertTrue(all(info.create_system == 3 for info in archive.infolist()))

    def test_the_sources_zip_depends_only_on_the_sources_jars_and_is_required(self):
        zip_path = self.directory / "engine-uci-0.6.0-third-party-sources.zip"
        first = zip_path.read_bytes()
        os.utime(self.sources / "library-1.0-sources.jar", (0, 0))
        self.prepare()
        self.assertEqual(zip_path.read_bytes(), first)
        (self.sources / "library-1.0-sources.jar").unlink()
        with self.assertRaisesRegex(SystemExit, "No third-party sources"):
            self.prepare()

    def test_missing_extra_substituted_and_symlinked_files_fail(self):
        for change in ("missing", "extra", "substitute", "symlink", "directory"):
            with self.subTest(change=change):
                jar = self.directory / self.jar.name
                original = jar.read_bytes()
                extra = self.directory / "unexpected"
                if change == "missing": jar.unlink()
                if change == "extra": extra.write_bytes(b"extra")
                if change == "substitute": jar.write_bytes(b"substituted")
                if change == "symlink":
                    jar.unlink()
                    jar.symlink_to(self.jar)
                if change == "directory": extra.mkdir()
                with self.assertRaises(RuntimeError): self.code["verify_bundle"]()
                if jar.exists() or jar.is_symlink(): jar.unlink()
                jar.write_bytes(original)
                if extra.is_dir(): extra.rmdir()
                elif extra.exists(): extra.unlink()

    def test_each_transferred_file_is_bound_to_build_digest(self):
        for key, name in (("JAR", self.jar.name), ("CHECKSUM", self.jar.name + ".sha256"),
                          ("MANIFEST", "release-manifest-0.6.0.json"), ("NOTES", "release-notes.md"),
                          ("SOURCES", "engine-uci-0.6.0-third-party-sources.zip")):
            with self.subTest(file=name):
                path = self.directory / name
                old = path.read_bytes()
                path.write_bytes(old + b"substitution")
                with self.assertRaisesRegex(RuntimeError, "Build digest mismatch"):
                    self.code["verify_bundle"]()
                path.write_bytes(old)
                with patch.dict(os.environ, {key + "_SHA256": ""}):
                    with self.assertRaisesRegex(RuntimeError, "Missing build digest"):
                        self.code["verify_bundle"]()

    def test_wrong_manifest_fields_fail_even_with_matching_transfer_digest(self):
        path = self.directory / "release-manifest-0.6.0.json"
        original = path.read_text()
        for key, value in (("tag", "v0.6.1"), ("source_commit", "b" * 40), ("version", "0.6.1"),
                           ("artifact", "other.jar"), ("minimum_java_version", 17), ("sha256", "b" * 64),
                           ("network_sha256", "b" * 64)):
            with self.subTest(field=key):
                manifest = json.loads(original)
                manifest[key] = value
                path.write_text(json.dumps(manifest))
                self.anchor(path.name, "MANIFEST_SHA256")
                with self.assertRaisesRegex(RuntimeError, "Manifest does not match"):
                    self.code["verify_bundle"]()
        path.write_text(original)
        self.anchor(path.name, "MANIFEST_SHA256")

    def test_bad_checksum_and_notes_fail_even_with_matching_transfer_digest(self):
        for name, key, content in ((self.jar.name + ".sha256", "CHECKSUM_SHA256", "bad checksum"),
                                   ("release-notes.md", "NOTES_SHA256", "## [0.6.1]\n\nwrong notes")):
            with self.subTest(file=name):
                path = self.directory / name
                old = path.read_bytes()
                path.write_text(content)
                self.anchor(name, key)
                with self.assertRaises(RuntimeError): self.code["verify_bundle"]()
                path.write_bytes(old)
                self.anchor(name, key)

    def prepare(self, **env):
        with patch.dict(os.environ, env):
            exec(PREPARE, {"__name__": "test"})
        for line in self.output.read_text().splitlines():
            key, value = line.split("=", 1)
            os.environ[key.upper()] = value

    def test_the_manifest_names_the_bundled_network_and_the_publisher_holds_it(self):
        self.assertEqual(self.code["verify_bundle"]()[1]["network_sha256"], NETWORK_SHA)
        for publisher, error in (("b" * 64, "Manifest does not match"), ("", "Invalid network"), ("short", "Invalid network")):
            with self.subTest(publisher=publisher), patch.dict(os.environ, {"NETWORK_SHA256": publisher}):
                with self.assertRaisesRegex(RuntimeError, error): self.code["verify_bundle"]()
        with patch.dict(os.environ):
            del os.environ["NETWORK_SHA256"]
            with self.assertRaises(KeyError): self.prepare()

    def test_wrong_event_tag_or_source_fails(self):
        for key, value in (("RELEASE_REF_TYPE", "branch"), ("RELEASE_TAG", "v0.6.0-rc1"),
                           ("RELEASE_TAG", "v00.6.0"), ("RELEASE_SHA", "short")):
            with patch.dict(os.environ, {key: value}):
                with self.assertRaises(RuntimeError): self.code["verify_bundle"]()

    def github(self, digest_supported=True):
        fixture = FakeGitHub(self.directory, digest_supported)
        self.code["api"] = fixture.api
        return fixture

    def publish(self, fixture):
        with patch.object(subprocess, "run", fixture.upload):
            self.code["publish"](*self.code["verify_bundle"]())

    def test_new_draft_checks_api_content_digests(self):
        remote = self.github()
        self.publish(remote)
        self.assertTrue(remote.release["draft"])
        self.assertEqual(sorted(remote.assets), ["engine-uci-0.6.0-third-party-sources.zip", "engine-uci-0.6.0.jar",
                                                 "engine-uci-0.6.0.jar.sha256", "release-manifest-0.6.0.json"])
        self.assertEqual(remote.downloads, 0)
        self.assertEqual(remote.release["name"], "Vex v0.6.0 \u2014 Example Title")

    def test_a_release_name_for_another_tag_or_without_a_title_is_refused(self):
        for name in ("Vex v0.5.0 \u2014 Example Title", "Vex v0.6.0 \u2014 ", "Vex Chess Engine v0.6.0", ""):
            with self.subTest(name=name), patch.dict(os.environ, {"RELEASE_NAME": name}):
                remote = self.github()
                with self.assertRaisesRegex(RuntimeError, "Invalid release name"): self.publish(remote)
                self.assertEqual(remote.mutations, 0)

    def test_missing_api_digest_downloads_and_hashes_bytes(self):
        remote = self.github(False)
        self.publish(remote)
        self.assertEqual(remote.downloads, 4)

    def test_partial_upload_can_be_retried(self):
        remote = self.github()
        remote.fail_upload = 2
        with self.assertRaises(subprocess.CalledProcessError): self.publish(remote)
        self.assertTrue(remote.release["draft"])
        self.assertEqual(list(remote.assets), ["release-manifest-0.6.0.json"])  # the manifest goes first
        remote.fail_upload = None
        self.publish(remote)
        self.assertEqual(len(remote.assets), 4)
        self.publish(remote)  # Complete-draft retry verifies the old source manifest.

    def test_published_release_api_failure_and_tag_mismatch_prevent_mutation(self):
        for case in ("published", "api-error", "wrong-tag", "unexpected", "wrong-manifest", "duplicate"):
            with self.subTest(case=case):
                remote = self.github()
                if case == "published": remote.release = {"id": 1, "tag_name": "v0.6.0", "draft": False}
                if case == "api-error": remote.error = True
                if case == "wrong-tag": remote.source = "b" * 40
                if case == "unexpected":
                    remote.release = {"id": 1, "tag_name": "v0.6.0", "draft": True}
                    remote.add("unexpected.jar", b"other")
                if case == "wrong-manifest":
                    remote.release = {"id": 1, "tag_name": "v0.6.0", "draft": True}
                    remote.add("release-manifest-0.6.0.json", b'{"source_commit":"wrong"}')
                if case == "duplicate":
                    remote.release = {"id": 1, "tag_name": "v0.6.0", "draft": True}
                    remote.duplicate = True
                with self.assertRaises((RuntimeError, subprocess.CalledProcessError)): self.publish(remote)
                self.assertEqual(remote.mutations, 0)

    def test_a_draft_of_another_network_or_without_a_manifest_is_not_resumed(self):
        other = json.loads((self.directory / "release-manifest-0.6.0.json").read_text())
        other["network_sha256"] = "b" * 64
        for case in ("another network", "assets without a manifest"):
            with self.subTest(case=case):
                remote = self.github()
                remote.release = {"id": 1, "tag_name": "v0.6.0", "draft": True}
                if case == "another network":
                    remote.add("release-manifest-0.6.0.json", json.dumps(other).encode())
                else:
                    remote.add("engine-uci-0.6.0.jar", b"a jar of unknown provenance")
                with self.assertRaisesRegex(RuntimeError, "different source provenance|no manifest"): self.publish(remote)
                self.assertEqual(remote.mutations, 0)

    def test_annotated_tag_is_peeled(self):
        remote = self.github()
        remote.annotated = True
        self.publish(remote)

    def test_remote_hash_mismatch_fails_with_and_without_api_digest(self):
        for supported in (True, False):
            with self.subTest(digest_supported=supported):
                remote = self.github(supported)
                remote.corrupt = True
                with self.assertRaisesRegex(RuntimeError, "digest mismatch"): self.publish(remote)

    def test_missing_extra_and_incomplete_remote_assets_fail(self):
        for fault in ("missing", "extra", "size", "state"):
            with self.subTest(fault=fault):
                remote = self.github()
                remote.asset_fault = fault
                with self.assertRaises(RuntimeError): self.publish(remote)

    def test_changed_draft_tag_and_mid_run_tag_movement_fail(self):
        remote = self.github()
        remote.move_tag_after_first_upload = True
        with self.assertRaisesRegex(RuntimeError, "Remote tag"): self.publish(remote)
        self.assertEqual(remote.uploads, 1)
        remote.release["tag_name"] = "v0.6.1"
        with self.assertRaisesRegex(RuntimeError, "Draft tag mismatch"):
            self.code["require_draft"]("repos/example/engine", 1, "v0.6.0")

    def test_publishing_during_a_retry_is_rejected(self):
        remote = self.github()
        remote.publish_after_first_upload = True
        with self.assertRaisesRegex(RuntimeError, "published release"): self.publish(remote)
        self.assertEqual(remote.uploads, 1)


NETWORK = b"network fixture"
NETWORK_SHA = hashlib.sha256(NETWORK).hexdigest()
CLASSES = ("coeusyk/game/chess/uci/UciApplication.class", "coeusyk/game/chess/core/search/Searcher.class")
LICENCES = ("META-INF/LICENSE", "META-INF/NOTICE", "META-INF/licenses/SLF4J-MIT.txt",
            "META-INF/licenses/Fathom-MIT.txt")
BUNDLED = {"nnue/empyrean-1.nnue": NETWORK}  # GPL-3.0 like the jar: META-INF/LICENSE and NOTICE cover it
# Answers a UCI session the way the engine does. TEST_ENGINE names the one thing that is wrong with it.
FAKE_JAVA = r'''input="$(cat)"
default=NNUE; [[ "$TEST_ENGINE" == classical-default ]] && default=Classical
echo "option name EvalType type combo default $default var Classical var NNUE"
echo uciok
network() {
  echo "info string NNUE network loaded: vex-own-1"
  echo "info string NNUE network sha256 ${TEST_SHA} (bundled)"
  [[ "$*" == *--add-modules* || "$TEST_ENGINE" == silent-without-module ]] || echo "info string NNUE runs without the vector module and is slower"
}
if grep -q 'EvalType value Classical' <<< "$input"; then
  [[ "$TEST_ENGINE" != classical-loads-network ]] || network "$@"
  [[ "$TEST_ENGINE" != no-classical ]] || exit 2
else
  case "$TEST_ENGINE" in
    no-network) echo "info string NNUE network unavailable: EvalType is NNUE"; exit 2 ;;
    silent-fallback|classical-default) ;;
    plain-falls-back) [[ "$*" != *--add-modules* ]] || network "$@" ;;
    *) network "$@" ;;
  esac
fi
echo readyok
[[ "$TEST_ENGINE" == no-move ]] || echo "bestmove e2e4"'''


class NetworkReleaseTests(unittest.TestCase):
    """The network of a release: its pinned hash, the build, the jar check and the starts of the jar."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp)
        self.bin = self.temp / "bin"
        self.bin.mkdir()
        self.output = self.temp / "outputs"
        self.stub("sleep", "exit 0")  # the UCI sessions wait for a real engine's search; the fake answers at once

    def stub(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o700)

    def run_step(self, workflow, job, name, **env):
        self.output.unlink(missing_ok=True)
        environment = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", RUNNER_TEMP=str(self.temp),
                           GITHUB_OUTPUT=str(self.output), **env)
        return subprocess.run(["bash", "-e", "-c", step(workflow, job, name)["run"]], env=environment, cwd=self.temp,
                              capture_output=True, text=True)

    def jar(self, *names, extra=None):
        path = self.temp / "engine-uci/target/engine-uci-0.6.0.jar"
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\nMain-Class: coeusyk.game.chess.uci.UciApplication\r\n")
            for name in names:
                archive.writestr(name, b"x")
            for name, data in (extra or {}).items():
                archive.writestr(name, data)
        return path

    def extract_notes(self, card):
        (self.temp / "CHANGELOG.md").write_text("## [0.6.0] - 2026-01-01\n\n- one\n- two\n")
        cards = self.temp / "docs/releases"
        cards.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(self.temp / "release-assets", ignore_errors=True)
        if card is not None:
            (cards / "v0.6.0-card.json").write_text(json.dumps(card))
        return self.run_step(RELEASE, "build", "Extract release notes from CHANGELOG.md", VERSION="0.6.0")

    def test_the_release_is_named_from_its_card_in_the_form_used_since_v0_7_0(self):
        result = self.extract_notes({"title": "Empyrean I Neural Evaluator"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("release_name=Vex v0.6.0 \u2014 Empyrean I Neural Evaluator\n", self.output.read_text(encoding="utf-8"))

    def test_a_missing_card_or_an_unusable_title_fails_the_build(self):
        for card in (None, {}, {"title": ""}, {"title": " padded "}, {"title": "x" * 28}, {"title": "caf\u00e9"}):
            with self.subTest(card=card):
                self.assertNotEqual(self.extract_notes(card).returncode, 0)

    def collect_sources(self, shaded, named, **env):
        """Runs the sources step with a build log listing `shaded` and a jar whose metadata names `named`."""
        props = lambda g, a, v: f"#Generated\r\nversion={v}\r\ngroupId={g}\r\nartifactId={a}\r\n"
        jar = self.jar(extra={f"META-INF/maven/{g}/{a}/pom.properties": props(g, a, v) for g, a, v in named})
        (self.temp / "build.log").write_text("".join(
            f"[INFO] Including {g}:{a}:jar:{v} in the shaded jar.\r\n" for g, a, v in shaded * 2))
        self.stub("mvn", 'if [[ "$*" == *project.groupId* ]]; then printf coeusyk.spring; exit 0; fi\n'
                         'echo "$@" >> "$RUNNER_TEMP/mvn-args"\n'
                         'for a in "$@"; do case $a in -Dartifact=*) art=${a#-Dartifact=};; -DoutputDirectory=*) out=${a#-DoutputDirectory=};; esac; done\n'
                         'IFS=: read -r g a v t c <<< "$art"\n[[ -n "$TEST_NO_SOURCES" ]] || printf "$g" > "$out/$a-$v-sources.jar"')
        shutil.rmtree(self.temp / "third-party-sources", ignore_errors=True)
        (self.temp / "mvn-args").unlink(missing_ok=True)
        return self.run_step(RELEASE, "build", "Collect the shaded libraries' sources", JAR=str(jar), **env)

    def test_the_sources_of_every_shaded_third_party_library_are_collected_with_strict_checksums(self):
        own = ("coeusyk.spring", "engine-core", "0.6.0")
        slf4j = ("org.slf4j", "slf4j-api", "2.0.16")
        core = ("ch.qos.logback", "logback-core", "1.4.14")
        result = self.collect_sources([own, slf4j, core], [own, slf4j, core])
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = (self.temp / "mvn-args").read_text().splitlines()
        self.assertEqual(sorted(calls), sorted(
            f"-B -q -C dependency:copy -Dartifact={g}:{a}:{v}:jar:sources -DoutputDirectory={self.temp}/third-party-sources/{g}"
            for g, a, v in (slf4j, core)))
        self.assertEqual(sorted(p.relative_to(self.temp / "third-party-sources").as_posix()
                                for p in (self.temp / "third-party-sources").rglob("*.jar")),
                         ["ch.qos.logback/logback-core-1.4.14-sources.jar", "org.slf4j/slf4j-api-2.0.16-sources.jar"])
        self.assertNotEqual(self.collect_sources([own, slf4j, core], [own, slf4j, core], TEST_NO_SOURCES="1").returncode, 0)

    def test_a_shaded_library_missing_from_the_jar_metadata_or_the_build_log_fails(self):
        own = ("coeusyk.spring", "engine-core", "0.6.0")
        slf4j = ("org.slf4j", "slf4j-api", "2.0.16")
        classic = ("ch.qos.logback", "logback-classic", "1.4.14")
        core = ("ch.qos.logback", "logback-core", "1.4.14")
        stripped = self.collect_sources([own, slf4j, classic, core], [own, slf4j, core])
        self.assertNotEqual(stripped.returncode, 0)
        self.assertIn("differ", stripped.stderr)
        unlogged = self.collect_sources([own, slf4j], [own, slf4j, core])
        self.assertNotEqual(unlogged.returncode, 0)
        self.assertNotEqual(self.collect_sources([own], [own]).returncode, 0)
        self.assertNotEqual(self.collect_sources([], [own, slf4j]).returncode, 0)

    def test_two_groups_with_the_same_artifact_and_version_keep_separate_sources(self):
        a = ("org.one", "util", "1.0")
        b = ("org.two", "util", "1.0")
        result = self.collect_sources([a, b], [a, b])
        self.assertEqual(result.returncode, 0, result.stderr)
        root = self.temp / "third-party-sources"
        self.assertEqual((root / "org.one/util-1.0-sources.jar").read_text(), "org.one")
        self.assertEqual((root / "org.two/util-1.0-sources.jar").read_text(), "org.two")

    def test_no_release_can_be_built_without_the_default_evaluators_network(self):
        self.assertEqual(RELEASE["on"]["workflow_dispatch"], "")
        self.assertNotIn("inputs.", json.dumps(RELEASE))

    def test_the_pinned_hash_comes_from_the_build_and_has_to_be_one(self):
        self.stub("mvn", 'echo "$TEST_POM_SHA"')
        read = "Read the pinned hash of the network"
        result = self.run_step(RELEASE, "build", read, TEST_POM_SHA=NETWORK_SHA)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text(), f"sha256={NETWORK_SHA}\n")
        for pom in ("null object or invalid expression", ""):
            with self.subTest(pom=pom):
                self.assertNotEqual(self.run_step(RELEASE, "build", read, TEST_POM_SHA=pom).returncode, 0)

    def test_the_network_comes_from_the_tagged_source_and_no_secret(self):
        names = [s["name"] for job in RELEASE["jobs"].values() for s in job["steps"]]
        self.assertNotIn("Fetch the Empyrean I network", names)
        self.assertNotIn("secrets.", json.dumps(RELEASE))

    def test_the_pinned_hash_reaches_every_step_and_the_publisher(self):
        build = RELEASE["jobs"]["build"]
        selected = "${{ steps.network.outputs.sha256 }}"
        self.assertEqual(build["outputs"]["network_sha256"], selected)
        for name in ("Verify the exact UCI executable JAR", "Smoke-test the UCI protocol", "Prepare versioned JAR, checksum, and source manifest"):
            with self.subTest(step=name):
                self.assertEqual(step(RELEASE, "build", name)["env"]["NETWORK_SHA256"], selected)
        publisher = step(RELEASE, "publish", "Verify bundle and create or resume the draft")["env"]
        self.assertEqual(publisher["NETWORK_SHA256"], "${{ needs.build.outputs.network_sha256 }}")

    def test_a_failed_build_fails_the_step_although_its_log_is_kept(self):
        for command, passes in (('echo "$@"', True), ('echo "[ERROR] BUILD FAILURE"; exit 1', False)):
            with self.subTest(passes=passes):
                self.stub("mvn", command)
                result = self.run_step(RELEASE, "build", "Build and verify all modules")
                self.assertEqual(result.returncode == 0, passes)
                self.assertIn("-B clean verify" if passes else "BUILD FAILURE", (self.temp / "build.log").read_text())

    def test_the_jar_check_requires_the_licences_and_exactly_the_pinned_network(self):
        check = "Verify the exact UCI executable JAR"
        cases = (
            ("complete", (*CLASSES, *LICENCES), BUNDLED, True),
            ("without NOTICE", (*CLASSES, *LICENCES[:1], *LICENCES[2:]), BUNDLED, False),
            ("without a network", (*CLASSES, *LICENCES), None, False),
            ("other bytes", (*CLASSES, *LICENCES), dict(BUNDLED, **{"nnue/empyrean-1.nnue": b"other"}), False),
            ("a leftover MIT licence", (*CLASSES, *LICENCES), dict(BUNDLED, **{"nnue/Empyrean-1-MIT.txt": b"MIT"}), False),
            ("another file", (*CLASSES, *LICENCES), dict(BUNDLED, **{"nnue/other.nnue": b"x"}), False),
        )
        for label, names, extra, passes in cases:
            with self.subTest(case=label):
                self.jar(*names, extra=extra)
                result = self.run_step(RELEASE, "build", check, VERSION="0.6.0", NETWORK_SHA256=NETWORK_SHA)
                self.assertEqual(result.returncode == 0, passes, result.stderr)

    def start_the_jar(self, engine, sha=NETWORK_SHA):
        """Runs the real check as the release does, against an engine with the named fault."""
        self.stub("java", FAKE_JAVA)
        self.stub("timeout", 'shift; exec "$@"')
        (self.temp / "tools").mkdir(exist_ok=True)
        shutil.copy(JAR_CHECK, self.temp / "tools")
        return self.run_step(RELEASE, "build", "Smoke-test the UCI protocol", JAR=str(self.jar(*CLASSES)),
                             TEST_ENGINE=engine, TEST_SHA=sha, NETWORK_SHA256=NETWORK_SHA)

    def test_the_jar_has_to_play_the_pinned_network_by_default_in_both_starts_and_classical_on_request(self):
        result = self.start_the_jar("right")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("ok: java "), 2)
        for engine in ("classical-default", "no-network", "silent-fallback", "plain-falls-back", "silent-without-module",
                       "classical-loads-network", "no-classical", "no-move"):
            with self.subTest(engine=engine):
                self.assertNotEqual(self.start_the_jar(engine).returncode, 0)
        self.assertNotEqual(self.start_the_jar("right", sha="b" * 64).returncode, 0)

    def test_ci_checks_the_licences_and_the_network_of_the_jar(self):
        check = "Check the jar's licence files, its network and both starts"
        self.stub("mvn", 'echo "$TEST_POM_SHA"')
        folder = self.temp / "networks/empyrean-1"
        folder.mkdir(parents=True)
        (folder / "empyrean-1.nnue").write_bytes(NETWORK)
        (folder / "SHA256SUMS").write_text(f"{NETWORK_SHA}  empyrean-1.nnue\n")
        (self.temp / "tools").mkdir()
        (self.temp / "tools/check_uci_jar.sh").write_text('[[ "$2" == "$TEST_POM_SHA" ]]\n')
        for label, names, extra, passes in (
                ("complete", (*CLASSES, *LICENCES), BUNDLED, True),
                ("a licence is missing", (*CLASSES, *LICENCES[1:]), BUNDLED, False),
                ("no network", (*CLASSES, *LICENCES), None, False),
                ("another network", (*CLASSES, *LICENCES), {"nnue/empyrean-1.nnue": b"other"}, False)):
            with self.subTest(case=label):
                self.jar(*names, extra=extra)
                result = self.run_step(CI, "build-and-test", check, TEST_POM_SHA=NETWORK_SHA)
                self.assertEqual(result.returncode == 0, passes, result.stdout + result.stderr)

    def test_ci_checks_that_packaging_refuses_a_missing_or_wrong_network(self):
        check = "Check that no jar is built without its network"
        # The stub packages nothing without the flag that it is asked about, so a step that loses a case fails here.
        self.stub("mvn", 'for a in "$@"; do [[ $a == -Dvex.networkDir=* ]] && dir=${a#*=}; [[ $a == -Dmaven.resources.skip=true ]] && dir=skipped; done\n'
                         'echo "${dir##*/}" >> "$RUNNER_TEMP/asked"\n'
                         'if [[ -z $dir ]]; then echo "the stub was asked for an ordinary build"; exit 1; fi\n'
                         'if [[ -f $dir/empyrean-1.nnue ]]; then echo "[ERROR] $dir/empyrean-1.nnue is not the network the jar must carry"\n'
                         'else echo "[ERROR] $dir/empyrean-1.nnue does not exist, so the jar would carry no network"; fi\n'
                         'exit "$TEST_MVN_STATUS"')
        for status, passes in (("1", True), ("0", False)):
            with self.subTest(mvn=status):
                result = self.run_step(CI, "build-and-test", check, TEST_MVN_STATUS=status)
                self.assertEqual(result.returncode == 0, passes, result.stdout + result.stderr)
                if passes:
                    asked = next(self.temp.rglob("asked")).read_text().split()
                    self.assertEqual(["no-network", "wrong-network", "skipped"], asked)


class FakeGitHub:
    def __init__(self, directory, digest_supported):
        self.directory, self.digest_supported = directory, digest_supported
        self.release = None
        self.assets, self.bytes = {}, {}
        self.source = "a" * 40
        self.downloads = self.mutations = self.uploads = 0
        self.fail_upload = None
        self.error = self.annotated = self.corrupt = self.duplicate = False
        self.publish_after_first_upload = False
        self.move_tag_after_first_upload = False
        self.asset_fault = None

    def add(self, name, data):
        identity = max(self.bytes, default=0) + 1
        self.assets[name] = {"id": identity, "name": name, "state": "uploaded", "size": len(data),
                             "digest": "sha256:" + hashlib.sha256(data).hexdigest() if self.digest_supported else None}
        self.bytes[identity] = data

    def api(self, path, method="GET", body=None, binary=False):
        if self.error: raise subprocess.CalledProcessError(1, "gh api")
        if "/git/ref/tags/" in path:
            return {"object": {"type": "tag" if self.annotated else "commit", "sha": self.source}}
        if "/git/tags/" in path: return {"object": {"type": "commit", "sha": self.source}}
        if "/releases/assets/" in path:
            self.downloads += 1
            data = self.bytes[int(path.rsplit("/", 1)[1])]
            return b"corrupt" if self.corrupt else data
        if "/releases/1/assets?" in path:
            result = list(self.assets.values())
            if self.asset_fault == "missing": result = result[:-1]
            if self.asset_fault == "extra": result = result + [{"name": "extra"}]
            if self.asset_fault == "size": result = [dict(a, size=0) for a in result]
            if self.asset_fault == "state": result = [dict(a, state="starter") for a in result]
            if self.corrupt and self.digest_supported:
                result = [dict(a, digest="sha256:" + "b" * 64) for a in result]
            return result
        if path.endswith("/releases/1"):
            if method == "PATCH": self.mutations += 1
            return self.release
        if "/releases?" in path:
            return [self.release] * (2 if self.duplicate else 1) if self.release else []
        if path.endswith("/releases") and method == "POST":
            self.mutations += 1
            self.release = dict(body, id=1)
            return self.release
        raise AssertionError((path, method))

    def upload(self, command, check):
        self.uploads += 1
        if self.uploads == self.fail_upload: raise subprocess.CalledProcessError(1, command)
        assert command[:3] == ["gh", "release", "upload"] and check
        path = Path(command[4])
        self.mutations += 1
        self.add(path.name, path.read_bytes())
        if self.publish_after_first_upload: self.release["draft"] = False
        if self.move_tag_after_first_upload: self.source = "b" * 40


class ScopeTests(unittest.TestCase):
    def scope(self, base, files, count=None):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "outputs"
            env = {"EVENT_NAME": "pull_request", "BASE_REF": base, "PR_NUMBER": "1",
                   "GITHUB_REPOSITORY": "example/engine", "GITHUB_OUTPUT": str(output)}
            count = len(files) if count is None else count
            with patch.dict(os.environ, env), patch.object(subprocess, "check_output", side_effect=[
                json.dumps({"changed_files": count}).encode(), json.dumps([files]).encode()
            ]) as get:
                exec(SCOPE, {"__name__": "test"})
                if base == "master": get.assert_not_called()
            return output.read_text().strip()

    def test_master_trainer_only_always_runs_backend(self):
        self.assertEqual(self.scope("master", [{"filename": "trainer/train.py"}]), "backend=true")

    def test_feature_trainer_only_skips_expensive_backend_work(self):
        self.assertEqual(self.scope("develop", [{"filename": "trainer/train.py"}]), "backend=false")

    def test_mixed_changes_and_renames_run_backend(self):
        for file in ({"filename": "engine-core/pom.xml"},
                     {"filename": "trainer/moved.py", "previous_filename": "engine-core/moved.py"}):
            self.assertEqual(self.scope("develop", [file]), "backend=true")

    def test_incomplete_inventory_fails_closed_and_large_pr_runs_backend(self):
        with self.assertRaisesRegex(RuntimeError, "Incomplete"): self.scope("develop", [], count=2)
        self.assertEqual(self.scope("develop", [], count=3001), "backend=true")


if __name__ == "__main__":
    unittest.main()
