"""Write build-stamped copies of informal, hand-played games so their Vex build stays known.

Layout, inside the play folder: one folder per build, named by its short commit, holding a `build.json` and one folder
per session of games (for example `games/8e697e2/2026-12-07_vs_Kosteniuk/`). Cute Chess saves each game there as usual.
This script writes `<name>.stamped.pgn` beside every finished game and never changes the saved file. The copy carries
the build and engine settings from `build.json` as PGN tags, marks the game as informal, and names the opponent.

    python tools/stamp_manual_games.py <play folder>/games/8e697e2

`build.json` fields used here: `build.commit`, `build.jar_sha256`, `engine_options` (EvalType, Threads, Hash,
MoveOverhead) and optional `games.<session folder>` entries with `opponent`, `conditions`, `provenance` and
`engine_options` (options changed in the game dialog for that session). A session
folder without an entry takes its opponent from the folder name after `vs_`. The pipeline's `recover_engine_revisions`
reads the same `build.json`.
"""
import json
import sys
from pathlib import Path

INFORMAL = "informal bot game, not strength evidence"


def _tag(name, value):
    return f'[{name} "{str(value).replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"]'


def _headers(lines):
    out = {}
    for line in lines:
        if line.startswith("[") and '"' in line:
            key, _, rest = line[1:].partition(" ")
            out[key] = rest.rsplit('"', 1)[0].lstrip('"')
    return out


def _games(text):
    """Split a PGN text into games: each game is its header lines plus its movetext lines."""
    games, current, in_moves = [], [], False
    for line in text.splitlines():
        if line.startswith("[") and in_moves:
            games.append(current)
            current, in_moves = [], False
        if line.strip() and not line.startswith("["):
            in_moves = True
        current.append(line)
    if any(l.strip() for l in current):
        games.append(current)
    return games


def stamp(text, build, session):
    """Return the stamped PGN text, or None when the file holds no finished game with Vex as a player."""
    out, stamped = [], 0
    for game in _games(text):
        head = [l for l in game if l.startswith("[")]
        body = [l for l in game if not l.startswith("[")]
        h = _headers(head)
        vex_side = "White" if h.get("White") == "Vex" else "Black" if h.get("Black") == "Vex" else None
        if vex_side is None or h.get("Result", "*") == "*" or not any(l.strip() for l in body):
            continue
        # Options changed in the Cute Chess game dialog for one session override the build's defaults.
        opts = {**build.get("engine_options", {}), **session.get("engine_options", {})}
        extra = [
            _tag("VexSide", vex_side),
            _tag("VexCommit", build["build"]["commit"]),
            _tag("VexJarSha256", build["build"]["jar_sha256"]),
            _tag("VexEvaluator", opts.get("EvalType", "?")),
            _tag("VexThreads", opts.get("Threads", "?")),
            _tag("VexHash", opts.get("Hash", "?")),
            _tag("VexMoveOverhead", opts.get("MoveOverhead", "?")),
            _tag("GameKind", INFORMAL),
            _tag("Opponent", session.get("opponent", "?")),
        ]
        if session.get("conditions"):
            extra.append(_tag("Conditions", session["conditions"]))
        if session.get("provenance"):
            extra.append(_tag("VexProvenance", session["provenance"]))
        known = {l.split(" ", 1)[0] for l in head}
        out += head + [t for t in extra if t.split(" ", 1)[0] not in known] + body
        if out[-1].strip():
            out.append("")
        stamped += 1
    return "\n".join(out) + "\n" if stamped else None


def main(build_dir):
    build_dir = Path(build_dir)
    build = json.loads((build_dir / "build.json").read_text(encoding="utf-8"))
    written = 0
    for session_dir in sorted(p for p in build_dir.iterdir() if p.is_dir()):
        session = dict(build.get("games", {}).get(session_dir.name, {}))
        session.setdefault("opponent", session_dir.name.split("vs_", 1)[1] if "vs_" in session_dir.name else "?")
        for f in sorted(session_dir.iterdir()):
            if not f.is_file() or f.suffix not in (".txt", ".pgn") or f.name.endswith(".stamped.pgn"):
                continue
            result = stamp(f.read_text(encoding="utf-8-sig", errors="replace"), build, session)
            target = f.with_name(f.stem + ".stamped.pgn")
            if result is None:
                print(f"skipped (no finished game with Vex): {session_dir.name}/{f.name}")
                continue
            target.write_text(result, encoding="utf-8")
            written += 1
            print(f"stamped: {session_dir.name}/{target.name}")
    print(f"{written} file(s) stamped")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: stamp_manual_games.py <build folder containing build.json>")
    main(sys.argv[1])
