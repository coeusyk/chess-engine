# Ten manual games with Vex against an adjustable engine, 2300 to 3200

Vex won all ten games, five as White and five as Black, against the opponent at the 2300, 2500, 2700, 2900 and 3200 settings. Every game ended in checkmate delivered by Vex, which the PGN movetext shows directly (the last move carries `#`), with no resignation, draw or adjudication. This is informal play. Ten games from one session say nothing about Elo, and the rating labels are settings I chose, not measured strength.

One distinction runs through this note. The results and the move sequences are facts of the games. Every evaluation number below is something Vex reported about its own position. No independent engine has looked at these games, so none of the numbers say how accurate Vex's evaluations were or how well either side actually played.

## What was played

The build was `vex-2ac3edc.jar`, develop `2ac3edc`, SHA-256 `b7ab30224b391d2873c635c2f538875ee763c78c60847c6691710616e5e4d4a8`, run through the Classical launcher (`vex-classical.bat`, which runs `vex-current.jar`, a copy of that jar). It includes late move pruning, the stability scale correction, the safe partial root result and the quiescence promotion delta fix. It does not include the #278 evaluation corrections, so the later shelter correction (#387) is not in these games. The games were played on 2026-12-05 in Cute Chess, with the moves for the opponent entered by hand from the opponent's own interface.

Vex's time control in the PGN headers is `15/move`, so a fixed 15 seconds per move. (Note of 2026-12-26: this build could answer a fixed time early once its best move was stable, the defect corrected with #590. In the ten PGNs, 72 of 445 Vex moves without a mate score and over 1 second took 14 seconds or less, the shortest 11. Results and reported depths stand.) The opponent side is recorded as `inf`, because its moves were relayed by hand. The headers do not record Threads, Hash, Contempt or any other UCI option, and there is no UCI transcript, so those settings are unverified. The previous manual session (`2026-11-27-manual-chesscom-games.md`) had the same gap.

The opponent's identity is only partly established. The PGN headers name the human relay account in the opponent seat and nothing else. The folder names the games were saved under carry a suffix per level (`komodo19`, `komodo21`, `komodo23`, `komodo24` and `komodo25` for 2300 to 3200 in order), and the owner describes the opponent as the Chess.com adjustable engine. I have not verified from the games which engine that is. The ratings below are the settings the owner picked.

## The games

Everything in the score columns is Vex's own reported search score, in pawns from Vex's side, taken from the engine comments in the PGN. Depth is the depth Vex reported. None of it was checked by another engine.

| Setting | Vex colour | Result | Plies | Duration | Opening | First Vex score of +1.00 (Vex move) | Lowest Vex score | Last Vex scores before the mate |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | --- |
| 2300 | White | 1-0, mate | 89 | 15:09 | Modern defense (A40) | 13 | +0.20 | M17 at move 39, mate 45.Bxf5 |
| 2300 | Black | 0-1, mate | 104 | 15:42 | Reti Opening (A06) | 14 | -0.25 | +29.01 at the end |
| 2500 | White | 1-0, mate | 69 | 35:13 | Vienna, Max Lange defense (C25) | 16 | -0.13 | +21.88, then M7 and mate |
| 2500 | Black | 0-1, mate | 104 | 15:57 | Ruy Lopez (C88) | 21 | -0.41 | M7, M5, M3 |
| 2700 | White | 1-0, mate | 81 | 12:26 | Dresden Opening (C44) | 15 | -0.04 | +8.00, then M11 and mate |
| 2700 | Black | 0-1, mate | 112 | 17:39 | Philidor (C41) | 21 | -0.50 | +24.84, M5, mate |
| 2900 | White | 1-0, mate | 125 | 18:09 | Vienna (C26) | 9 | +0.20 | M17, M15, M7 |
| 2900 | Black | 0-1, mate | 122 | 30:07 | English (A22) | 20 | -0.35 | M13, M7, mate |
| 3200 | White | 1-0, mate | 99 | 23:35 | Queen's Gambit declined (D15) | 15 | -0.03 | M7, M3, mate |
| 3200 | Black | 0-1, mate | 168 | 33:31 | English (A30) | 30 | -0.25 | +18.99, then mate |

Game duration includes the time the opponent moves took to relay, so it is not Vex thinking time. The 2500 White game ran 35 minutes because one relayed opponent move took 1,494 seconds, which is not engine time either. Some of Vex's moves carry no engine annotation, so any count of annotated moves is a little below the real number of Vex moves.

## What the engine reported

Vex's reported score never went below -0.50 in any of the ten games. As White the lowest was -0.13, and as Black the lowest were -0.25 to -0.50 (I did not check at which move). Vex first reported +1.00 at its own move 9 to 16 as White and 14 to 30 as Black. The slowest was the 3200 Black game, where the first +1.00 came at move 30 and the game ran to 168 plies. That game also has the largest single-move drop in Vex's reported score, 2.24 pawns, and I did not look at which move that was. The next largest was 1.08 in the 2900 White game, and every other game stayed below 0.80 per move.

These numbers describe what Vex believed, and a belief is not evidence about the position. A search score is only as good as the evaluation behind it, and this evaluation is not independently validated. A line that Vex scored at +3.00 could be level, and a sharp swing in its score could be a correction or a miscalibration. The games were also won, so there is a selection effect: I would expect an engine's own scores to look steady in games it ends up winning, whether or not they were accurate. Reading the scores as "the opponent never had an edge" or "Vex played accurately" is not supported by anything here. What is supported is the results, the move sequences, and what Vex reported while playing them.

Search depth at 15 seconds a move had a median of 20 to 22 in every game, as reported by Vex. The recorded minimum depths of 1 and 2 come from forced or mate-scored moves. Mean time per annotated Vex move was 13.2 to 14.7 seconds. Between one and four moves per game were answered in 1 second or less, usually once a forced mate was found. The 2300 Black game had none. That is consistent with Vex stopping early on mate scores, which the earlier manual session already described. In the earlier session this early stop sat next to missed conversions, including a threefold repetition from a position Vex scored as winning. Nothing like that ended any of these ten games, and I did not test whether the persistent table matters, because #287 is not part of this build.

Relayed opponent moves took a median of 4.2 to 4.6 seconds in every game. That is mostly the time to read the move off one interface and type it into another, so it should not be read as the opponent's clock use.

## Preserved files

The ten games are in [2026-12-05-manual-games/games](2026-12-05-manual-games/games), named by the opponent setting and Vex's colour. They are sanitized reproductions of the original game files, not the originals, and they follow the 2026-11-27 precedent for what gets removed. The relay account name in the opponent seat is replaced by `Operator for <setting> setting`, and the `GameStartTime` and `GameEndTime` headers are deleted. Everything else is unchanged. I compared each copy with its original byte for byte after the edit: the movetext, every engine comment with its score, depth and time, the result, and all remaining headers are identical, and the only differences are those three header lines per file. The `Date` header (the day, without a time) and `GameDuration` stay.

The originals stay untouched in the local play folder, as `vs_<setting>_<engine suffix>/<colour>_classical.txt`, which is not part of the repository. Their hashes are listed so the reproductions can be tied to them.

| File | SHA-256 of the sanitized reproduction in the repository | SHA-256 of the local original |
| --- | --- | --- |
| 2300_white.pgn | `55b425c9325d9033207c15ead2cef2d751951082ff25ffbafd1db093aef2c040` | `2c392f2e5a49a3af5012580713097f7391cb89728f0343edbc6f63a95db0fad7` |
| 2300_black.pgn | `a8277ff59c1c65a69ebf93522c572f65e6e7d7fa64639a1c0ef57e8eae647247` | `b41df6470ffdca239b7222863145cb1c2cf1117c0b64c1aa38d1ac029449512e` |
| 2500_white.pgn | `f84e561a7fcf6ac6a0a26fb52e53081b21f2668a7b1d3224c1e49bad5e7022c0` | `a6c6e0410798b5396fe82093544c1a0fe7a1574a696e9e876f7f09632229f93a` |
| 2500_black.pgn | `7b194ee46cd9225d96887850e6497a6cf5a61798131aacee8b6c27371d23535c` | `9b1e1368f8c20198d1a9635d89b8ed6a62b5e2e063c65bd32fd684d3fd34fbb8` |
| 2700_white.pgn | `6f092ab8661a56a7900fa5d8b6858bbfa69a189a957175b4593cdde11b8f9099` | `4a7394d0c02d905430047d83a1cc89c4a554506dcfb90d4abd75914c3fb38467` |
| 2700_black.pgn | `f9367e5397cb3887b79a474d46a95542ef73086a0b3e972191799d96d4371af0` | `daa0f5ac4abe3d418340ee084f3174b5d280b8059cd6c5a900a2592f59e4bd7f` |
| 2900_white.pgn | `fd14325669e084aa750bb3cf3a378817351d7492877d995d2411bf55b0d0b3e7` | `72044b2c84385d4cf8c67578a07f2566f48b0ab34fca00de3955c2359a12b0ff` |
| 2900_black.pgn | `cec7d9c68305e719d372078c034cfe83a40e4f6a43888c107027b9fdefcc0cf4` | `9e74457fcd967e77b2e571e57c2970ada34c0de7f7f6a3012ce7ca076ed041b1` |
| 3200_white.pgn | `5a820466c22aaa160e58d04d0d4b3763faabb9bab9433b742e51fa3a0fc57935` | `8cc4c401d96a03e426094eacff76947aa5f25c56072191f18850b3355fab6a12` |
| 3200_black.pgn | `dfe4e2c7fedc4f412f05e5c6387fe3b2a39ed4021cd44e9d9177734d89d17536` | `10626253857d1153e8c065386801eda2762e84ce1123cf4aba6259d34e7e62e5` |

The figures above were read from the PGN headers and annotations by a short parsing script run on the originals. The script is not kept, because it only counts and prints, and no engine was run to produce anything here.

## What this does not establish

It is not a rating. Ten games with every result a win say nothing useful about strength, the opponent's settings were not calibrated against any rating list, and one human relayed every move. It does not compare builds either. It does not say how accurate Vex's evaluations or move choices were, because no independent analysis has been run on these games. If that is wanted later, running Stockfish over the ten games and comparing its scores with Vex's reported ones is the check that would answer it, and it has not been started. The release comparison against v0.6.0 is the planned measurement of cumulative strength and has not run.
