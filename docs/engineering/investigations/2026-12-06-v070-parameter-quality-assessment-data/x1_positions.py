"""Build the X1 diagnostic position set (Phase 23) from the saved manual game PGNs, with complete move histories.

Every row is a position with Vex to move, taken from the game replay (so the history is the real one, from the start
position), plus the move Vex actually played. Nothing here searches.

    python x1_positions.py --pgn-dir <dir with the five PGNs> --engine-jar <jar> --java <java> --out x1-positions.tsv

Run from the repository root. The selection below is the one in the assessment (section 8, X1): the Lolli game (moves 5, 6,
7, 9, 10), the Stockfish 4 attack game (moves 7 to 24), the Stockfish 4 rook endgame (moves 29, 39 to 43) and a small
representative selection from the third Chess22k game (moves 26, 29, 32, 35, 37).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, "tools")
from pgn_pipeline.archive import fen4_of, load_archive, run_pgn_replayer  # noqa: E402

# (group, file name, Vex colour, move numbers)
SELECTION = [
    ("lolli", "1750_black_classical.txt", "b", [5, 6, 7, 9, 10]),
    ("sf4_attack", "1826_white_classical.txt", "w", list(range(7, 25))),
    ("sf4_rook", "1849_black_classical.txt", "b", [29, 39, 40, 41, 42, 43]),
    ("c22k_g3", "1807_white_classical.txt", "w", [26, 29, 32, 35, 37]),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pgn-dir", action="append", required=True, help="Repeat for each folder that holds some of the PGNs.")
    ap.add_argument("--engine-jar", required=True)
    ap.add_argument("--java", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = ["id\tgroup\tgame\tmove\tfen\tuci_history\tplayed_uci\tplayed_san\tvex_score_cp\tvex_depth\topp_reply_uci\topp_reply_score_cp\topp_reply_depth"]
    for group, name, colour, moves in SELECTION:
        path = next(Path(d) / name for d in args.pgn_dir if (Path(d) / name).is_file())
        result = load_archive([], [path], path.parent,
                              replay_fn=lambda p: run_pgn_replayer(p, Path(args.engine_jar), args.java, 600),
                              include_quarantined=True)
        game = result.games[0]
        plies = game.plies
        for move in moves:
            index = 2 * (move - 1) + (0 if colour == "w" else 1)
            ply = plies[index]
            history = " ".join(p.uci for p in plies[:index])
            nxt = plies[index + 1] if index + 1 < len(plies) else None
            side = ply.fen_before.split()[1]
            assert side == colour, (name, move, side)
            rows.append("\t".join([
                f"{group}-m{move}", group, name.split("_")[0], str(move), ply.fen_before, history, ply.uci, ply.san,
                "" if ply.score_val is None else str(ply.score_val), "" if ply.depth is None else str(ply.depth),
                nxt.uci if nxt else "", "" if not nxt or nxt.score_val is None else str(nxt.score_val),
                "" if not nxt or nxt.depth is None else str(nxt.depth)]))
    Path(args.out).write_text("\n".join(rows) + "\n", encoding="ascii")
    print(len(rows) - 1, "positions")


if __name__ == "__main__":
    main()
