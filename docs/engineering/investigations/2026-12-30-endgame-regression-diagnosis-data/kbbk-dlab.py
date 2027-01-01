"""lab.py with diagnostic properties and, for quality, a fixed position file. Same commands as lab.py.

DIAG="cont.clear=true,cont.ply=1"  adds -Ddiag.cont.clear=true -Ddiag.cont.ply=1 to the engine.
FENS=path                          quality and many read their start positions from this file.
"""
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lab

extra = tuple(f"-Ddiag.{p}" for p in os.environ.get("DIAG", "").split(",") if p)
plain = lab.engine
lab.engine = lambda jar, off="", net=False: plain(jar, off, net, extra)
if os.environ.get("FENS"):
    fens = Path(os.environ["FENS"]).read_text(encoding="ascii").split("\n")
    lab.positions = lambda name, n, seed, least: [f for f in fens if f][:n]
if os.environ.get("TTCLEAR"):  # an empty transposition table before every search, the histories stay
    search = lab.ea.Engine.search

    def cleared(self, *args, **kwargs):
        self.uci.send("setoption name Hash value 64")
        return search(self, *args, **kwargs)

    lab.ea.Engine.search = cleared
lab.main()
