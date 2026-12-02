"""apply-tuned-params.ps1 must write every scalar the tuner's king-safety group tunes (#274 follow-up).

The king-safety group tunes HANGING_PENALTY and PIECE_ATTACKED_BY_PAWN_MG next to the shield, open-file and
attacker weights, but the script used to patch only the latter. A candidate built from tuned_params.txt then
played the old values while the tuner had optimised the new ones. The script runs against copies of the real
engine-core and engine-tuner sources, so the test follows whatever the repository currently declares.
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

TUNED = """## KING SAFETY
SHIELD_RANK2=11  SHIELD_RANK3=7
OPEN_FILE=23  HALF_OPEN_FILE=12
ATTACKER_WEIGHTS  N=5 B=6 R=7 Q=8
HANGING_PENALTY=26
KING_SAFETY_SCALE=97
PIECE_ATTACKED_BY_PAWN_MG=-32

## MOBILITY (MG then EG)
"""


def native(shell: str, path: Path) -> str:
    """A path the PowerShell executable understands, which under WSL is a Windows path."""
    if shell.endswith(".exe") and shutil.which("wslpath"):
        return subprocess.run(["wslpath", "-w", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    return str(path)


@unittest.skipIf(POWERSHELL is None, "PowerShell is not available")
class ApplyTunedParamsTest(unittest.TestCase):
    def test_king_safety_group_writes_hanging_penalty_and_pawn_attack_scalars(self):
        shell = POWERSHELL or ""
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            core, tuner = work / "core", work / "tuner"
            core.mkdir()
            tuner.mkdir()
            for name in ("Evaluator.java", "PieceSquareTables.java", "PawnStructure.java", "KingSafety.java",
                         "EvalParams.java"):
                shutil.copy(CORE / name, core / name)
            shutil.copy(TUNER / "EvalParams.java", tuner / "EvalParams.java")
            (work / "tuned_params.txt").write_text(TUNED, encoding="ascii")

            result = subprocess.run(
                [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", native(shell, SCRIPT),
                 "-Group", "king-safety", "-TunedParamsFile", native(shell, work / "tuned_params.txt"),
                 "-EngineCoreSrc", native(shell, core), "-EngineTunerSrc", native(shell, tuner)],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)

            patched = (core / "EvalParams.java").read_text(encoding="utf-8")
            self.assertRegex(patched, r"public static int HANGING_PENALTY = 26;")
            self.assertRegex(patched, r"public static int PIECE_ATTACKED_BY_PAWN_MG = -32;")
            self.assertRegex(patched, r"public static int KING_SAFETY_SCALE = 97;")
            self.assertIsNone(re.search(r"HANGING_PENALTY = 40;", patched))


if __name__ == "__main__":
    unittest.main()
