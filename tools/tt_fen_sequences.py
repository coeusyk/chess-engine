#!/usr/bin/env python3
"""Write FEN sequences for tools/TtWarmTableDriver.java from PGN games.

Each game becomes one block of FENs (the position before every ply, in game order), blocks separated by a blank line.
The replay is the one of tools/pgn_pipeline (the engine jar's PgnReplayer), so no PGN parser is added here.

Usage: python tt_fen_sequences.py --pgn-dir DIR [--pgn-file F ...] --engine-jar JAR --out FENS.txt
           [--min-ply 8] [--max-ply 120] [--max-games 20] [--stride 1]

--min-ply skips the opening plies, which a table does not need to remember across moves; --max-ply bounds a block.
The selection is deterministic: games in the order the pipeline discovers them, the first --max-games of them.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pgn_pipeline.archive import load_archive, resolve_engine_jar, resolve_java, run_pgn_replayer  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pgn-dir", action="append", default=[], type=Path)
    p.add_argument("--pgn-file", action="append", default=[], type=Path)
    p.add_argument("--engine-jar", type=Path, default=None)
    p.add_argument("--java", default=None)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--min-ply", type=int, default=8)
    p.add_argument("--max-ply", type=int, default=120)
    p.add_argument("--max-games", type=int, default=20)
    p.add_argument("--stride", type=int, default=1,
                   help="Keep every Nth ply from --min-ply. 2 keeps one side's turns, so two plies pass between "
                        "searches as in a game; 1 keeps every ply, an analysis-like load on the table.")
    args = p.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    jar = resolve_engine_jar(args.engine_jar, repo_root)
    java = resolve_java(args.java)
    archive = load_archive(args.pgn_dir, args.pgn_file, repo_root,
                           replay_fn=lambda path: run_pgn_replayer(path, jar, java))

    blocks = []
    for game in archive.games[: args.max_games]:
        fens = [ply.fen_before for ply in game.plies
                if args.min_ply <= ply.ply <= args.max_ply and (ply.ply - args.min_ply) % args.stride == 0]
        if fens:
            blocks.append("\n".join(fens))
    args.out.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    print(f"wrote {len(blocks)} sequences, {sum(b.count(chr(10)) + 1 for b in blocks)} positions to {args.out.name}")


if __name__ == "__main__":
    main()
