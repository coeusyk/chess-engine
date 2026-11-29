"""Tests for tools/uci_driver.py (#181)."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import uci_driver as ud  # noqa: E402


STUB = """import sys
last_pos = ""
seen_cmds = []
for line in sys.stdin:
    line = line.strip()
    seen_cmds.append(line)
    if line == "uci":
        print("id name StubSF\\nuciok", flush=True)
    elif line == "isready":
        print("readyok", flush=True)
    elif line.startswith("position "):
        last_pos = line
    elif line.startswith("go "):
        if "moves e2e4" in last_pos:
            print("info depth 12 score cp -35 nodes 100 pv c7c5 e2e4\\nbestmove c7c5", flush=True)
        else:
            print("info depth 12 score cp 20 lowerbound nodes 50 pv d2d4", flush=True)
            print("info depth 12 score cp 42 nodes 120 pv e2e4 c7c5\\nbestmove e2e4", flush=True)
    elif line == "quit":
        break
"""


class UciDriverTest(unittest.TestCase):
    def test_ignores_bound_lines_and_supports_full_move_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "stub_uci.py"
            stub.write_text(STUB, encoding="utf-8")
            cfg = ud.StockfishLabelConfig(engine_path=stub, depth=12, options=(("Hash", "16"),))
            self.assertEqual(cfg.effective_options(), (("Threads", "1"), ("Hash", "16")))
            with ud.UciEngine(stub, options=(("Hash", "16"),)) as eng:
                eng.start()
                self.assertEqual(eng.uci_id_name, "StubSF")
                self.assertEqual(len(eng.engine_binary_sha256), 64)
                r1 = eng.evaluate("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", cfg)
                r2 = eng.evaluate("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", cfg, moves=("e2e4",))
            self.assertEqual(r1.eval_cp, 42)
            self.assertEqual(r1.bestmove, "e2e4")
            self.assertEqual(r1.pv, ("e2e4", "c7c5"))
            self.assertEqual(r2.eval_cp, -35)
            self.assertEqual(r2.bestmove, "c7c5")

    def test_rejects_threads_override(self):
        with self.assertRaises(ValueError):
            ud.StockfishLabelConfig(engine_path=Path("stockfish"), depth=8, options=(("Threads", "4"),))
        with self.assertRaises(ValueError):
            ud.UciEngine(Path("stockfish"), options=(("Threads", "2"),))
