"""Run one jar + JVM option variant on matetrack mate positions and count how often it reaches the true mate distance.

    python tools/rfp_variant_eval.py JAR OUT_JSON POOL_EPD MOVETIME_MS STRIDE "JVM OPTS" [OFFSET]

Reads `bm #N` positions (every STRIDEth of each N in 3..6, starting at OFFSET, the same selection as
rfp_mate_suite.py --bm), searches each for MOVETIME_MS and records the final score and nodes. No other engine is run,
so a variant can be compared with earlier results of the same sample. OFFSET other than 0 gives a holdout sample.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rfp_mate_suite as base  # noqa: E402


class Eng(base.Engine):
    """base.Engine with extra JVM options instead of the on/off RFP switch."""

    def __init__(self, jar, jvm):
        cmd = ["java", "--add-modules", "jdk.incubator.vector"] + jvm + ["-jar", jar]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci")
        self.wait("uciok")
        self.send("setoption name Hash value 16")
        self.send("isready")
        self.wait("readyok")


def main():
    jar, out, pool, movetime, stride, jvm = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6].split()
    offset = int(sys.argv[7]) if len(sys.argv) > 7 else 0
    entries = base.read_bm_pool([pool], 3, 6, stride, offset)
    eng = Eng(jar, jvm)
    rows, hit, anym = [], 0, 0
    t0 = time.time()
    for e in entries:
        r = eng.search(e["fen"], 0, movetime)
        ok = r["kind"] == "mate" and r["value"] == e["scan_mate"]
        hit += ok
        anym += r["kind"] == "mate" and (r["value"] or 0) > 0
        rows.append({"fen": e["fen"], "truth": e["scan_mate"], "kind": r["kind"], "value": r["value"], "nodes": r["nodes"], "ok": ok})
    eng.close()
    summary = {"jar": Path(jar).name, "jvm": " ".join(jvm), "movetime_ms": movetime, "offset": offset, "positions": len(entries),
               "reached_true_distance": hit, "found_any_mate": anym, "elapsed_s": round(time.time() - t0)}
    Path(out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
