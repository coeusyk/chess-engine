"""Static score before and after a capture that enters an ending slice E hands to Classical.

For random legal positions of each material class, with the winning side W to move, every legal capture by W that
enters a covered ending (a bare king against mating material, or KPK) and leaves W's material safe (the defender has
no capture and is not stalemated) is scored twice with the evaluator the search uses: before, the network's score of
the position from W's side; after, minus the score of the position after the capture (the defender to move), so also
from W's side. An inversion is after < before: statically, the search sees the capture as worse than the position it
leaves. For KPK, only captures into a won KPK (Classical's exact table, score above 0) are compared.

Usage: python transitions.py ENGINE.jar NETWORK.nnue OUT_DIR [per_class]
"""
import json
import random
import statistics
import subprocess
import sys
from pathlib import Path

import chess

CLASSES = {  # name: (W pieces, defender pieces); W is White
    "KQ-KR": ("Q", "r"), "KQ-KQ": ("Q", "q"), "KQ-KP": ("Q", "p"), "KQ-KN": ("Q", "n"),
    "KR-KR": ("R", "r"), "KR-KP": ("R", "p"), "KR-KN": ("R", "n"), "KR-KB": ("R", "b"),
    "KBN-KP": ("BN", "p"), "KBB-KP": ("BB", "p"),
    "KP-KP": ("P", "p"), "KP-KN": ("P", "n"), "KP-KB": ("P", "b"),
}
SEED = 20261219
COVERED = {"KQK", "KRK", "KBNK", "KBBK", "KPK"}


def random_position(rng, w, d):
    while True:
        board = chess.Board(None)
        squares = rng.sample(range(64), 2 + len(w) + len(d))
        board.set_piece_at(squares[0], chess.Piece(chess.KING, chess.WHITE))
        board.set_piece_at(squares[1], chess.Piece(chess.KING, chess.BLACK))
        ok = True
        for sq, sym in zip(squares[2:], w + d):
            piece = chess.Piece.from_symbol(sym)
            if piece.piece_type == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False
            board.set_piece_at(sq, piece)
        board.turn = chess.WHITE
        if ok and board.is_valid():
            return board


def ending(board):
    """Name of the covered ending after the capture, or None."""
    w = sorted(chess.piece_symbol(p.piece_type).upper() for p in board.piece_map().values()
               if p.color == chess.WHITE and p.piece_type != chess.KING)
    b = [p for p in board.piece_map().values() if p.color == chess.BLACK and p.piece_type != chess.KING]
    if b:
        return None
    key = "K" + "".join(w) + "K"
    if key == "KBBK":
        bishops = board.pieces(chess.BISHOP, chess.WHITE)
        colours = {(chess.square_file(s) + chess.square_rank(s)) % 2 for s in bishops}
        return key if len(colours) == 2 else None
    if key == "KBNK":
        return key
    return key if key in COVERED else None


def main():
    jar, net, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    per = int(sys.argv[4]) if len(sys.argv) > 4 else 3000
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    pairs = []
    for name, (w, d) in CLASSES.items():
        seen = 0
        while seen < per:
            board = random_position(rng, w, d)
            for move in board.legal_moves:
                if not board.is_capture(move):
                    continue
                after = board.copy()
                after.push(move)
                kind = ending(after)
                if kind is None or after.is_stalemate():
                    continue
                if any(after.is_capture(m) for m in after.legal_moves):
                    continue
                pairs.append({"class": name, "ending": kind, "before": board.fen(), "after": after.fen(),
                              "move": move.uci()})
            seen += 1
    fens = [p["before"] for p in pairs] + [p["after"] for p in pairs]
    (out / "fens.txt").write_text("\n".join(fens) + "\n", encoding="ascii")
    scores = subprocess.run(["java", "--add-modules", "jdk.incubator.vector", "-cp", jar,
                             str(Path(__file__).with_name("EvalFens.java")), net],
                            input="\n".join(fens) + "\n", capture_output=True, text=True, check=True).stdout.split()
    n = len(pairs)
    assert len(scores) == 2 * n, (len(scores), 2 * n)
    for i, p in enumerate(pairs):
        p["before_score"] = int(scores[i])
        p["after_score"] = -int(scores[n + i])
    with open(out / "pairs.jsonl", "w", encoding="ascii") as f:
        for p in pairs:
            f.write(json.dumps(p) + "\n")
    summary = {"seed": SEED, "positions_per_class": per, "classes": {}}
    for name in CLASSES:
        rows = [p for p in pairs if p["class"] == name]
        compared = [p for p in rows if not (p["ending"] == "KPK" and p["after_score"] <= 0)]
        drawn_kpk = len(rows) - len(compared)
        gaps = [p["after_score"] - p["before_score"] for p in compared]
        inv = [g for g in gaps if g < 0]
        summary["classes"][name] = {
            "captures": len(rows), "compared": len(compared), "kpk_draws_not_compared": drawn_kpk,
            "inversions": len(inv),
            "median_before": statistics.median(p["before_score"] for p in compared) if compared else None,
            "median_after": statistics.median(p["after_score"] for p in compared) if compared else None,
            "gap_p10": sorted(gaps)[len(gaps) // 10] if gaps else None,
            "gap_median": statistics.median(gaps) if gaps else None,
            "worst_gap": min(gaps) if gaps else None,
        }
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="ascii")
    print(json.dumps(summary["classes"], indent=1))


if __name__ == "__main__":
    main()
