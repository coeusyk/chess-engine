"""Build the ladder data-ablation arm B dataset: the Lichess ladder stream with the non-quiet rows removed after the holdout block.

Needs python-chess, which the trainer does not depend on. Run from trainer/:

    uv run --no-project --with chess python scripts/ablation_quiet_filter.py outputs/datasets/stage1-lichess-ladder-1p3m outputs/datasets/ladder-quiet-filtered

The first SKIP_ROWS + HOLDOUT_ROWS rows (150,000) are copied unchanged, so the common clean holdout of ladder_corrected_labels.py is byte for byte
the same and `train-arm` on the new directory takes its training rows from the filtered part. From row 150,000 on a row is kept only when
its label is not a mate score, the mover is not in check, and the mover has no winning capture or promotion (a capture wins when the victim
is worth more than the attacker or nothing defends the victim's square). That is a proxy for "standing pat would be wrong", not a full SEE.
Rows are kept in stream order, so arm A (the first 100,000 unique rows) and arm B differ only by this filter and by how far into the stream
the rows reach.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import chess

SKIP_ROWS, HOLDOUT_ROWS = 100_000, 50_000
VALUE = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}


def is_quiet(board: chess.Board) -> bool:
    if board.is_check():
        return False
    for move in board.legal_moves:
        if move.promotion:
            return False
        if board.is_capture(move):
            victim = board.piece_at(move.to_square)
            victim_value = VALUE[victim.piece_type] if victim else 100
            if victim_value > VALUE[board.piece_at(move.from_square).piece_type] or not board.attackers(not board.turn, move.to_square):
                return False
    return True


def keep(line: str) -> bool:
    """A row `fen,cp,mate`: kept when it carries no mate label and its position is quiet."""
    fen, _cp, mate = line.rstrip("\r\n").rsplit(",", 2)
    if mate != "":
        return False
    return is_quiet(chess.Board(fen))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("target", type=Path)
    ap.add_argument("--filtered-rows", type=int, default=130_000, help="how many quiet rows to write after the holdout block")
    args = ap.parse_args(argv)
    if args.target.exists():
        raise SystemExit(f"{args.target} already exists; refusing to overwrite")
    args.target.mkdir(parents=True)
    head, kept, scanned = 0, 0, 0
    digest = hashlib.sha256()
    # newline="" keeps the source's line endings (CRLF) so the copied holdout block is byte for byte the same
    with open(args.source / "stage1.csv", encoding="ascii", newline="") as src, open(args.target / "stage1.csv", "w", encoding="ascii", newline="") as out:
        for line in src:
            if head < SKIP_ROWS + HOLDOUT_ROWS:
                head += 1
            else:
                scanned += 1
                if not keep(line):
                    continue
                kept += 1
            out.write(line)
            digest.update(line.encode("ascii"))
            if kept >= args.filtered_rows:
                break
    manifest = json.loads((args.source / "manifest.json").read_text(encoding="ascii"))
    manifest.update({"dataset_identifier": manifest["dataset_identifier"] + "-quiet-filtered-ablation-b", "position_count": head + kept,
                     "output_sha256": digest.hexdigest(),
                     "filter": {"first_unfiltered_rows": head, "removed": "mate labels, mover in check, winning capture or promotion",
                                "rows_scanned_after_block": scanned, "rows_kept_after_block": kept}})
    (args.target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="ascii")
    print(json.dumps(manifest["filter"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
