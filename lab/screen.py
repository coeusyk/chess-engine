"""Which screened positions are late, and the Stockfish line of each.
   python3 screen.py ROWS_OUT.tsv SUMMARY.json SCREEN.jsonl...

Class A: the answer at 1,000,000 entries is wrong and the move is found within 10,000,000. Class B: found within
1,000,000 but not before 100,000 entries, at a depth of at least the solution length in plies plus 4. Quiet: the move
at the full budget differs from the move at 1,000,000. A mate is found by the first completed iteration with a mate
score for the side to move, a move from the first iteration after which every later one has a solution move."""
import hashlib
import json
import sys

import chess
import chess.engine

MATE = 100_000 - 128


def found(rec, sols):
    """(entries, depth) of the discovery, or None."""
    iters = rec["iters"]
    if rec["kind"] == "mate":
        for d, score, _, entries, _ in iters:
            if score >= MATE:
                return entries, d
        return None
    if rec["best"] not in sols:
        return None
    first = None
    for d, _, move, entries, _ in iters:
        if move in sols:
            first = first or (entries, d)
        else:
            first = None
    return first


def answer_at(rec, limit):
    """Score and move of the last completed iteration within the limit."""
    last = None
    for _, score, move, entries, _ in rec["iters"]:
        if entries <= limit:
            last = score, move
    return last


def main():
    rows_out, summary_out, paths = sys.argv[1], sys.argv[2], sys.argv[3:]
    ev = None
    out, summary = [], []
    sf = chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish")
    sf.configure({"Hash": 64})
    for path in paths:
        ev = "nnue" if "nnue" in path else "classical"
        for text in open(path, encoding="utf-8"):
            rec = json.loads(text)
            quiet, mate = rec["kind"] == "quiet", rec["kind"] == "mate"
            early = answer_at(rec, 1_000_000)
            sols = [rec["best"]] if quiet else rec["bm"].split()
            f = found(rec, sols)
            ok_early = early is not None and (early[0] >= MATE if mate else early[1] in sols)
            mate_n = None
            cls = None
            if quiet:
                if not ok_early and f:
                    cls = "quiet"
            elif f:
                if not ok_early and f[0] <= 10_000_000:
                    cls = "A"
                elif ok_early and f[0] >= 100_000 and mate:
                    cls = "B"  # depth condition applied below, when the mate length is known
            s = {"id": rec["id"], "eval": ev, "kind": rec["kind"], "found": f, "early": early, "class": cls}
            summary.append(s)
            if not cls:
                continue
            board = chess.Board(rec["fen"])
            move = chess.Move.from_uci(rec["best"])
            info = sf.analyse(board, chess.engine.Limit(nodes=3_000_000), root_moves=[move], game=object())
            score = info["score"].relative
            s["sf"] = str(score)
            line = [m.uci() for m in info.get("pv", [])]
            if quiet:
                other = chess.Move.from_uci(early[1])
                alt = sf.analyse(board, chess.engine.Limit(nodes=3_000_000), root_moves=[other], game=object())
                s["sf_early"] = str(alt["score"].relative)
                s["sf_gain"] = score.score(mate_score=10_000) - alt["score"].relative.score(mate_score=10_000)
                s["early_move"] = early[1]
                line = rec["iters"][-1][4].split()[:9]  # the line Vex came to believe
            elif mate:
                mate_n = score.mate()
                if not (mate_n and mate_n > 0):
                    s["class"] = "no-sf-mate"
                    continue
                plies = 2 * mate_n - 1
                if cls == "B" and f[1] < plies + 4:
                    s["class"] = None
                    continue
                s["plies"] = plies
                line = line[:plies]
            else:
                line = line[:9]
            s["line"] = line
            key = hashlib.sha256(rec["fen"].encode()).hexdigest()
            out.append("\t".join([rec["id"], rec["fen"], rec["kind"], " ".join(sols), " ".join(line) or "-",
                                  ev, s["class"], key[:16], str(int(key[-1], 16) % 2)]))
    sf.quit()
    open(rows_out, "w").write("".join(r + "\n" for r in out))
    json.dump(summary, open(summary_out, "w"))
    count = {}
    for s in summary:
        count[(s["eval"], s["kind"], s["class"], bool(s["found"]))] = count.get(
            (s["eval"], s["kind"], s["class"], bool(s["found"])), 0) + 1
    for k, v in sorted(count.items(), key=str):
        print("eval kind class found", k, v)


if __name__ == "__main__":
    main()
