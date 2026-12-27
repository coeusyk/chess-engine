"""The screen protocol's checks on the guard. python3 verify.py OUT.json LOST.tsv ROWS.tsv RUN.jsonl...
Every reported mate is replayed: a line that is illegal or ends without mate at the reported distance is listed (a
line shorter than the distance is counted apart, the table can cut it). Mates that develop finds and the guard misses
are written to LOST.tsv to be searched again with ten times the entries."""
import json
import sys

import chess

MATE = 100_000


def check(rec):
    for _, score, _, _, pv in rec["iters"]:
        if score >= MATE - 128:
            plies, board = MATE - score, chess.Board(rec["fen"])
            moves = pv.split()
            for uci in moves[:plies]:
                move = chess.Move.from_uci(uci)
                if move not in board.legal_moves:
                    return "illegal"
                board.push(move)
            if len(moves) < plies:
                return "short"
            return "delivered" if board.is_checkmate() else "not mate"
    return None


def main():
    out, lost_path, rows_path, paths = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    rows = {line.split("\t")[0]: line for line in open(rows_path, encoding="utf-8")}
    seen, result = {}, {}
    for path in paths:
        ev = "nnue" if "nnue" in path else "classical"
        for text in open(path, encoding="utf-8"):
            rec = json.loads(text)
            verdict = check(rec)
            seen.setdefault((ev, rec["id"]), {})[rec["variant"]] = verdict
            key = f"{ev} {rec['variant']} {verdict}"
            result[key] = result.get(key, 0) + 1
            if verdict in ("illegal", "not mate"):
                print("DEFECT", ev, rec["variant"], rec["id"], verdict)
    lost = [(ev, i) for (ev, i), v in seen.items() if v.get("base") and not v.get("krfp")]
    with open(lost_path, "w", encoding="utf-8") as f:
        for ev, i in lost:
            cols = rows[i].rstrip("\n").split("\t")
            f.write("\t".join(cols[:4] + ["-", cols[5], ev]) + "\n")
    json.dump({"counts": result, "lost": lost}, open(out, "w"))
    print(json.dumps(result, sort_keys=True))


main()
