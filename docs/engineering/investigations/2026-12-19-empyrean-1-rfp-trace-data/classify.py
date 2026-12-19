"""Apply revision 3's preregistered classification to every reverse futility exit in a traced subtree.

    python classify.py ID FEN CLASSICAL_DEPTH TRACE OFF_TRACE ENGINE_JAR NETWORK STOCKFISH > out.tsv

A cut is causal when (1) it lies in an iteration at or beyond Classical's mate depth, (2) Stockfish 19 at depth 18
reports a forced mate for the mating side (white, the root side) in the cut node's position, and (3) in the trace with
reverse futility off, the same node in the same iteration returns a mate score, or a node below it does.
Mechanism: calibration when the network's static evaluation clears beta + margin and Classical's static evaluation of
the same position does not; shared when both clear it; other otherwise. Nothing here runs a search.
"""
import re
import subprocess
import sys

import chess
import chess.engine

LINE = re.compile(r"^T it=(\d+) pass=(\d+) ply=(\d+) path=(\S*) (.*)$")
KV = re.compile(r"(\w+)=(-?\w+)")
MATE_FLOOR = 100000 - 300


def nodes(path):
    out = []
    for line in open(path):
        m = LINE.match(line)
        if m:
            it, ps, ply, p, rest = m.groups()
            out.append((int(it), int(ps), int(ply), p, dict(KV.findall(rest)), rest))
    return out


def board_after(fen, path):
    b = chess.Board(fen)
    for mv in filter(None, path.split("-")):
        b.push(chess.Move.null() if mv == "null" else chess.Move.from_uci(mv))
    return b


def mate_scores(entries):
    """True if any exit recorded for these trace entries carries a mate score."""
    for _, _, _, _, kv, _ in entries:
        for key in ("score", "q", "return"):
            if key in kv and kv[key].lstrip("-").isdigit() and abs(int(kv[key])) >= MATE_FLOOR:
                return True
    return False


def main():
    pid, fen, cdepth, trace, off, jar, net, sf = sys.argv[1:9]
    cuts = [n for n in nodes(trace) if "exit" in n[4] and n[4]["exit"] == "RFP"]
    offn = nodes(off)
    fens = [board_after(fen, n[3]).fen() for n in cuts]
    ev = subprocess.run(["java", "--add-modules", "jdk.incubator.vector", "-cp", jar, "BothEvals.java", net],
                        input="\n".join(fens) + "\n", capture_output=True, text=True, check=True).stdout.split("\n")
    exact = sf.startswith("exact:")
    if exact:
        # Stockfish cannot load positions with impossible material counts (mates-438 has eight white bishops and
        # three pawns), so the short-mates investigation's exact check is used: can white still mate within the
        # root mate's remaining plies from this node?
        sys.path.insert(0, sys.argv[9])
        from attribute import make_on_track
        on_track = make_on_track(fen, int(sf[6:]))
    else:
        engine = chess.engine.SimpleEngine.popen_uci(sf)
        engine.configure({"Threads": 1, "Hash": 64})
    verdict = {}
    print("id\tit\tpass\tply\tpath\tstm\tdepth\talpha\tbeta\tse\traw\tmargin\tclear\tclassical\tclassical_clear"
          "\tsf\tin_range\tsf_mate\toff_mate\tcausal\tmechanism")
    for (it, ps, ply, p, kv, _), f, e in zip(cuts, fens, ev):
        if exact:
            w = "exact"
            sf_mate = on_track(tuple(filter(None, p.split("-"))))
        else:
            if f not in verdict:
                info = engine.analyse(chess.Board(f), chess.engine.Limit(depth=18))
                verdict[f] = info["score"].white()
            w = verdict[f]
            sf_mate = w.is_mate() and w.mate() > 0
        same = [n for n in offn if n[0] == it and n[3] == p]
        below = [n for n in offn if n[0] == it and n[3].startswith(p + "-")]
        off_mate = mate_scores(same) or mate_scores(below)
        in_range = it >= int(cdepth)
        beta, se, margin = int(kv["b"]), int(kv["se"]), int(kv["margin"])
        classical, network = (int(x) for x in e.split("\t"))
        clear = se - margin - beta
        cclear = classical - margin - beta
        causal = in_range and sf_mate and off_mate
        mech = "" if not causal else ("calibration" if clear >= 0 > cclear else "shared" if cclear >= 0 else "other")
        print(f"{pid}\t{it}\t{ps}\t{ply}\t{p}\t{'w' if board_after(fen, p).turn else 'b'}\t{kv['ed']}\t{kv['a']}"
              f"\t{beta}\t{se}\t{kv['raw']}\t{margin}\t{clear}\t{classical}\t{cclear}\t{w}\t{int(in_range)}"
              f"\t{int(sf_mate)}\t{int(off_mate)}\t{int(causal)}\t{mech}")
    if not exact:
        engine.quit()


if __name__ == "__main__":
    main()
