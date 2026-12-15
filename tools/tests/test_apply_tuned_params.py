"""apply-tuned-params.ps1 must write every scalar a tuner group tunes (#274 follow-up).

The king-safety group tunes HANGING_PENALTY and PIECE_ATTACKED_BY_PAWN_MG next to the shield, open-file and
attacker weights, but the script used to patch only the latter. A candidate built from tuned_params.txt then
played the old values while the tuner had optimised the new ones. The material group writes to PieceSquareTables,
the one owner of the production material arrays. The script runs against copies of the real engine-core and
engine-tuner sources, so the tests follow whatever the repository currently declares. They skip when no PowerShell
is installed.
"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "engine-core/src/main/java/coeusyk/game/chess/core/eval"
TUNER = ROOT / "engine-tuner/src/main/java/coeusyk/game/chess/tuner"
SCRIPT = ROOT / "tools/apply-tuned-params.ps1"
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell.exe") or shutil.which("powershell")
CORE_FILES = ("Evaluator.java", "PieceSquareTables.java", "PawnStructure.java", "KingSafety.java", "EvalParams.java")

KING_SAFETY = """## KING SAFETY
SHIELD_RANK2=11  SHIELD_RANK3=7
OPEN_FILE=23  HALF_OPEN_FILE=12
ATTACKER_WEIGHTS  N=5 B=6 R=7 Q=8
HANGING_PENALTY=26
KING_SAFETY_SCALE=97
PIECE_ATTACKED_BY_PAWN_MG=-32

## MOBILITY (MG then EG)
"""

MATERIAL = """## MATERIAL (MG, EG)
Pawn MG=100 EG=111
Knight MG=301 EG=311
Bishop MG=321 EG=331
Rook MG=501 EG=511
Queen MG=901 EG=911

## PASSED PAWNS
"""


PAWN_STRUCTURE = """## PAWN STRUCTURE
PASSED_MG indices 1-6: 1 2 3 4 5 6
PASSED_EG indices 1-6: 11 12 13 14 15 16
ISOLATED MG=21  EG=9
DOUBLED  MG=-3  EG=15

## MISC TERMS
CONNECTED_PAWN MG=5 EG=6
BACKWARD_PAWN MG=7 EG=8

## KING SAFETY
"""


SCALARS = """## MISC TERMS
TEMPO=23
BISHOP_PAIR  MG=30  EG=51
ROOK_ON_7TH  MG=1  EG=33
ROOK_OPEN_FILE  MG=49  EG=1
ROOK_SEMI_OPEN  MG=17  EG=20
KNIGHT_OUTPOST  MG=41  EG=31
CONNECTED_PAWN  MG=10  EG=5
BACKWARD_PAWN  MG=1  EG=1
ROOK_BEHIND_PASSER  MG=13  EG=5

## KING SAFETY
"""


MOBILITY = """## MOBILITY (MG then EG)
MG  N=4 B=5 R=6 Q=7
EG  N=3 B=4 R=5 Q=6

"""

# Every section the all-groups run reads, in the order the tuner writes them. The trailing KING SAFETY header of
# SCALARS is an empty second section the script never reads.
def pst_tables() -> str:
    """Twelve 8x8 tables in the layout the tuner writes (four spaces, then each value followed by a comma)."""
    out = ["## PST TABLES"]
    for piece in ("PAWN", "KNIGHT", "BISHOP", "ROOK", "QUEEN", "KING"):
        for phase in ("MG", "EG"):
            out.append(f"### {piece} {phase} PST")
            out += ["    " + "".join(f"{(row * 8 + col) % 7:5d}," for col in range(8)) for row in range(8)]
    return "\n".join(out) + "\n\n"


PST = pst_tables()
ALL_GROUPS = (MATERIAL.split("## PASSED PAWNS")[0] + PST + PAWN_STRUCTURE.split("## MISC TERMS")[0]
              + KING_SAFETY.split("## MOBILITY")[0] + MOBILITY + SCALARS)


def native(shell: str, path: Path) -> str:
    """A path the PowerShell executable understands, which under WSL is a Windows path."""
    if shell.endswith(".exe") and shutil.which("wslpath"):
        return subprocess.run(["wslpath", "-w", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    return str(path)


def read_lf(path: Path) -> str:
    """File text with line endings normalised, because the script rewrites patched files with CRLF on Windows."""
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


@unittest.skipIf(POWERSHELL is None, "PowerShell is not available")
class ApplyTunedParamsTest(unittest.TestCase):
    def run_script(self, group: str, tuned: str, work: Path, core_edit=None, lock=None):
        """Runs the script on copies of the sources; core_edit may change the copied engine-core text first and lock
        names a copied file (relative to work) that another process holds open, readable but not writable."""
        shell = POWERSHELL or ""
        core, tuner = work / "core", work / "tuner"
        core.mkdir()
        tuner.mkdir()
        for name in CORE_FILES:
            shutil.copy(CORE / name, core / name)
        shutil.copy(TUNER / "EvalParams.java", tuner / "EvalParams.java")
        if core_edit is not None:
            core_edit(core)
        self.before = {p.relative_to(work): p.read_bytes() for p in sorted(work.rglob("*.java"))}
        (work / "tuned_params.txt").write_text(tuned, encoding="ascii")
        holder = None
        if lock is not None:
            holder = subprocess.Popen(
                [shell, "-NoProfile", "-Command",
                 f"$f = [IO.File]::Open('{native(shell, work / lock)}', 'Open', 'Read', 'Read'); 'locked'; Start-Sleep 120"],
                stdout=subprocess.PIPE, text=True)
            self.assertEqual("locked", holder.stdout.readline().strip())
        try:
            result = subprocess.run(
                [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", native(shell, SCRIPT), "-Group", group,
                 "-TunedParamsFile", native(shell, work / "tuned_params.txt"),
                 "-EngineCoreSrc", native(shell, core), "-EngineTunerSrc", native(shell, tuner)],
                capture_output=True, text=True, timeout=120)
        finally:
            if holder is not None:
                holder.kill()
                holder.wait()
        return result, core

    def apply(self, group: str, tuned: str, work: Path) -> Path:
        result, core = self.run_script(group, tuned, work)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        return core

    def test_scalars_group_writes_tempo_to_the_engine_core_eval_params_the_evaluator_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = self.apply("scalars", SCALARS, Path(tmp))
            patched = read_lf(core / "EvalParams.java")
            self.assertIn("public static int TEMPO = 23;", patched)
            self.assertNotIn("public static int TEMPO = 17;", patched)
            # Evaluator reads EvalParams.TEMPO, so the script must not patch a tempo marker into it.
            self.assertIn("EvalParams.TEMPO", read_lf(core / "Evaluator.java"))

    def test_scalars_group_fails_loudly_when_the_tempo_target_is_missing(self):
        def drop_tempo(core: Path):
            path = core / "EvalParams.java"
            text = path.read_text(encoding="utf-8")
            path.write_text(re.sub(r"public static int TEMPO = -?\d+;", "public static int TEMPO_RENAMED = 17;", text),
                            encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("scalars", SCALARS, Path(tmp), drop_tempo)
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("TEMPO", result.stdout + result.stderr)

    def assert_nothing_written(self, work: Path):
        after = {p.relative_to(work): p.read_bytes() for p in sorted(work.rglob("*.java"))}
        changed = sorted(str(p) for p in self.before if self.before[p] != after.get(p))
        self.assertEqual([], changed, "a failed run must leave every source file byte-identical")

    def test_all_groups_run_writes_every_group_including_tempo_when_the_input_is_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = self.apply("all", ALL_GROUPS, Path(tmp))
            patched = read_lf(core / "EvalParams.java")
            self.assertIn("public static int TEMPO = 23;", patched)
            self.assertIn("public static int HANGING_PENALTY = 26;", patched)
            self.assertIn("public static int ISOLATED_MG = 21;", patched)
            self.assertRegex(read_lf(core / "PieceSquareTables.java"), r"MG_MATERIAL\[Piece\.Knight\]\s*=\s*301;")

    def test_all_groups_run_without_tempo_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS.replace("TEMPO=23\n", ""), Path(tmp))
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("TEMPO", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_all_groups_run_with_a_missing_tempo_target_writes_nothing(self):
        def drop_tempo(core: Path):
            path = core / "EvalParams.java"
            text = path.read_text(encoding="utf-8")
            path.write_text(re.sub(r"public static int TEMPO = -?\d+;", "public static int TEMPO_RENAMED = 17;", text),
                            encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS, Path(tmp), drop_tempo)
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("TEMPO", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_a_copy_back_that_cannot_write_a_target_leaves_every_target_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS, Path(tmp), lock="core/EvalParams.java")
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("EvalParams.java", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_a_missing_replacement_target_writes_nothing_and_names_it(self):
        for name in ("ISOLATED_MG", "HANGING_PENALTY"):
            def rename(core: Path, name=name):
                path = core / "EvalParams.java"
                text = path.read_text(encoding="utf-8")
                path.write_text(text.replace(f"public static int {name} =", f"public static int {name}_RENAMED ="),
                                encoding="utf-8")

            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                result, core = self.run_script("all", ALL_GROUPS, Path(tmp), rename)
                self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn(name, result.stdout + result.stderr)
                self.assert_nothing_written(Path(tmp))

    def test_all_groups_run_without_the_pst_section_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS.replace(PST, ""), Path(tmp))
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("PST", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_a_pst_table_that_is_not_8x8_writes_nothing(self):
        bad = PST.replace("### KNIGHT MG PST\n" + "    " + "".join(f"{col % 7:5d}," for col in range(8)) + "\n", "### KNIGHT MG PST\n", 1)
        self.assertNotEqual(PST, bad)
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS.replace(PST, bad), Path(tmp))
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("KNIGHT MG", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_passed_pawn_list_with_five_values_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS.replace("PASSED_MG indices 1-6: 1 2 3 4 5 6", "PASSED_MG indices 1-6: 1 2 3 4 5"),
                                           Path(tmp))
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("PASSED_MG", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_a_group_missing_a_required_value_writes_nothing_and_names_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("all", ALL_GROUPS.replace("Knight MG=301 EG=311\n", ""), Path(tmp))
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("Knight", result.stdout + result.stderr)
            self.assert_nothing_written(Path(tmp))

    def test_scalars_group_fails_loudly_when_tuned_params_has_no_tempo(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, core = self.run_script("scalars", SCALARS.replace("TEMPO=23\n", ""), Path(tmp))
            self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("TEMPO", result.stdout + result.stderr)

    def test_king_safety_group_writes_hanging_penalty_and_pawn_attack_scalars(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = self.apply("king-safety", KING_SAFETY, Path(tmp))
            patched = read_lf(core / "EvalParams.java")
            self.assertRegex(patched, r"public static int HANGING_PENALTY = 26;")
            self.assertRegex(patched, r"public static int PIECE_ATTACKED_BY_PAWN_MG = -32;")
            self.assertRegex(patched, r"public static int KING_SAFETY_SCALE = 97;")
            self.assertIsNone(re.search(r"HANGING_PENALTY = 40;", patched))

    def test_pawn_structure_group_writes_the_isolated_and_doubled_scalars_into_engine_core_eval_params(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = self.apply("pawn-structure", PAWN_STRUCTURE, Path(tmp))
            patched = read_lf(core / "EvalParams.java")
            for line in ("ISOLATED_MG = 21;", "ISOLATED_EG = 9;", "DOUBLED_MG = -3;", "DOUBLED_EG = 15;"):
                self.assertIn(f"public static int {line}", patched)
            # PawnStructure reads them from EvalParams now, so the script must not touch it.
            self.assertEqual(read_lf(CORE / "PawnStructure.java"), read_lf(core / "PawnStructure.java"))

    def test_material_group_writes_the_one_material_table_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = self.apply("material", MATERIAL, Path(tmp))
            patched = read_lf(core / "PieceSquareTables.java")
            expected = {"MG": {"Pawn": 100, "Knight": 301, "Bishop": 321, "Rook": 501, "Queen": 901},
                        "EG": {"Pawn": 111, "Knight": 311, "Bishop": 331, "Rook": 511, "Queen": 911}}
            for phase, values in expected.items():
                for piece, value in values.items():
                    self.assertRegex(patched, rf"{phase}_MATERIAL\[Piece\.{piece}\]\s*=\s*{value};")
            # Only those ten assignments differ from the real source.
            original = read_lf(CORE / "PieceSquareTables.java").splitlines()
            changed = [line for line, old in zip(patched.splitlines(), original) if line != old]
            self.assertEqual(len(patched.splitlines()), len(original))
            self.assertTrue(all("MATERIAL[Piece." in line for line in changed), changed)
            # The other core files are untouched by the material group (apart from line endings).
            for name in ("Evaluator.java", "EvalParams.java"):
                self.assertEqual(read_lf(CORE / name), read_lf(core / name), name)


if __name__ == "__main__":
    unittest.main()
