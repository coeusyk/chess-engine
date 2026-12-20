# External endgame and mating-pattern data sources: verification report

Date read for every URL below: 2026-12-20. All fetches were read-only (dataset cards, README files, licence files, API metadata, datasets-server `size` / `first-rows` / `rows` JSON, one 64 KiB tail range of a parquet file for its footer, one live call to the Lichess tablebase API). No dataset file larger than 5 MB was downloaded.

Conventions: "VERIFIED" means read directly from the cited URL. "INFERENCE" means derived by reading code or samples, not stated by the source. "NOT VERIFIED" means it could not be confirmed.

## 0. Summary table

| Lead | Exists | Where | Declared licence | Rows (verified) | Labels | Verdict in one line |
|---|---|---|---|---|---|---|
| "chess.endgames" | Yes, but NOT on Hugging Face | GitHub repo IgorRigolon/chess.endgames, plus a 1.4 GB parquet on Google Cloud Storage and a 1.39 GB GitHub release zip | MIT (repo licence file) | 76.2M FEN rows, 66.7M unique FENs (README claim, not recounted) | Syzygy WDL (-2..2, white perspective) for 3-5 man positions from real Lichess games, June 2025 only | Real, but the dataset is derived from Lichess games, so overlap with the Lichess evaluations dataset is likely; piece-count filter has a bug (section 1) |
| avewright/endgame-dataset | Yes | Hugging Face | MIT | 300,017 (size endpoint) | Stockfish 19 MultiPV soft targets, 100,000 nodes, 6 to 13 pieces | NOT tablebase labelled. Engine labels, engine self-play positions, no FEN column |
| "chess-soft-syzygy" | Yes: avewright/chess-soft-syzygy | Hugging Face | MIT | 498,401 (size endpoint) | Syzygy WDL and DTZ for 3-5 piece positions | Tablebase labelled, but provenance of positions undocumented and some columns look inconsistent (section 3) |
| Lichess puzzle database | Yes | database.lichess.org and HF Lichess/chess-puzzles | CC0 | 6,217,718 (site, updated 2026-12-02); 6,157,341 (HF, updated 2026-10-07) | Themes incl. mateIn1..mateIn5 | Solid, official, FEN is before the opponent's move |
| Syzygy tablebases | Yes | syzygy-tables.info and mirrors | No data licence statement found | 3-5 man: 145 tables, 939.0 MiB; 6 man: 365 tables, 149.2 GiB | WDL and DTZ (not DTM) | Correct tool for generated positions; DTZ is not distance to mate |
| Lichess tablebase API | Yes | tablebase.lichess.ovh | Server code AGPL-3.0; no separate data terms found | n/a | WDL category, DTZ, and a DTM field | Single request at a time; do not use for bulk labelling |

## 1. "chess.endgames" (66.7 million tablebase-labelled positions)

Identifier and URLs
- It is NOT a Hugging Face dataset. Searches of the Hugging Face datasets API for "chess.endgames", "endgames", "chess-endgames" and "tablebase" returned no repo with this name or this size (https://huggingface.co/api/datasets?search=chess.endgames, ?search=endgames, ?search=tablebase). VERIFIED.
- It is a GitHub repository: https://github.com/IgorRigolon/chess.endgames (description "Evaluate how tablebase positions go in practice", created 2025-07-18, last push 2025-08-12; https://api.github.com/repos/IgorRigolon/chess.endgames). VERIFIED.
- Data files named by the README (https://raw.githubusercontent.com/IgorRigolon/chess.endgames/HEAD/README.md): a GitHub release tagged `data` (single asset `data.zip`, 1,391,781,610 bytes; https://api.github.com/repos/IgorRigolon/chess.endgames/releases), a Google Cloud Storage object https://storage.googleapis.com/chess_endgames/chess_endgames_2025-06.parquet (HTTP 200, x-goog-stored-content-length 1,403,288,476 bytes, last-modified 2025-08-09; HEAD request), and a BigQuery table. All VERIFIED as existing; contents not downloaded.

Licence
- Repo licence file: "MIT License / Copyright (c) 2025 IgorRigolon" (https://raw.githubusercontent.com/IgorRigolon/chess.endgames/HEAD/LICENSE; GitHub API reports spdx MIT). VERIFIED.
- The README does not state a separate licence for the data. The underlying games come from the Lichess database (CC0 per https://database.lichess.org/, see section 4) and the labels from Syzygy tablebases. Whether the MIT notice covers the parquet is NOT stated; treat as MIT or less restrictive. INFERENCE.

Provenance and method (README, scripts/process_database.R, scripts/get_tablebase.R, scripts/pgn_to_fen.R, scripts/read_pgn.R, all at https://raw.githubusercontent.com/IgorRigolon/chess.endgames/HEAD/...)
- README quotes: "Out of over 91 million games analyzed, 4.76 million of them reached a tablebase position (3-4-5 piece tablebase). That amounts to 76.2 million tablebase FENs, out of which 66.7 million are unique." VERIFIED as a claim of the README. So 66.7M is the unique-FEN count; the file itself has up to 76.2M rows, so duplicates are probably still present in the parquet. The duplicate status of the parquet is NOT VERIFIED.
- Source games: only the Lichess standard rated games of June 2025 ("Limitations: Only used the games played in June 2025"). VERIFIED.
- Labeller: python-chess Syzygy `probe_wdl` on a local 3-4-5 piece Syzygy set (`get_tablebase_eval` calls `tablebase$probe_wdl(board)`). No DTZ and no DTM are stored. VERIFIED.
- Sign convention: `eval * (2 * white_to_move - 1)`, so eval is stored from WHITE's perspective, values -2, -1, 0, 1, 2 (python-chess returns side-to-move relative values; see section 5 for semantics). VERIFIED from code. The `result` column is the real game result as +1/0/-1 (white perspective).
- Games with a rating gap of 200 or more were dropped; only the average rating binned to 100 is stored; `time_control` is one of UltraBullet, Bullet, Blitz, Rapid, Classical. Games need at least 27 capture markers to be considered. VERIFIED from code.

Schema
- Parquet footer was read via a 64 KiB tail range request. Column names found: `id`, `fens`, `termination`, `result`, `eval`, `avg_elo`, `time_control`, plus material counts `white_queen`, `black_queen`, `white_rook`, `black_rook`, `white_knight`, `black_knight`, `white_bishop`, `black_bishop`, `white_pawn`, `black_pawn`, `white_material`, `black_material`, and `white_king`-style piece counts are not confirmed. Column types were not decoded. The row count in the footer was not parsed. PARTIALLY VERIFIED.
- `fens` is a full six-field python-chess FEN (`board.fen()`), so it includes side to move, castling (always "-" because positions with castling rights are removed), en passant square, halfmove clock and fullmove number. VERIFIED from code. There is no first-rows endpoint because it is not on Hugging Face, so no sample rows were seen. NOT VERIFIED on data.

Quality concerns
1. Piece-count filter bug (INFERENCE from code, not checked on data). `is_tablebase` counts occurrences of the letters `p|r|n|b|q|k|P|R|N|B|Q|K` in the WHOLE FEN string, not only the board field. For black to move the side-to-move letter `b` is counted as an extra piece, and an en passant square on file b (for example `b3`) adds one more. A 5-piece position with black to move therefore counts as 6 and is excluded. Effect: 5-piece positions are probably biased towards white to move; 3 and 4 piece positions are unaffected except an ep-square edge case.
2. Consecutive positions of the same game are all kept (every ply once a tablebase position is reached), so the rows are strongly correlated within a game; the `id` column identifies the game. Splits must be by `id`.
3. Duplicates: 76.2M rows against 66.7M unique FENs by the README's own count. Deduplicate on FEN before use.
4. 50-move handling: the labeller `probe_wdl` assumes the position was reached directly after a capture or pawn move (python-chess docs, section 5), while the stored FEN keeps the real halfmove clock. Labels near the 50-move limit can disagree with the real clock. Cursed wins and blessed losses (+-1) are labelled under the zero-clock assumption.
5. Piece range 3 to 5 pieces (kings included) only; `0 < pieces <= 5` check in code. 6 and 7 piece tablebases were not used (README "Limitations").
6. Only one month of games; the README says "Data and graph are not colorblind: symmetric positions for black/white are not considered the same".
7. The file is 1.4 GB, so it cannot be sampled cheaply here.

Overlap risk
- With Lichess/chess-position-evaluations: HIGH, INFERENCE. The positions are real positions from Lichess games. The Lichess evaluations dataset holds positions evaluated by users on the Lichess analysis board and by Lichess analysis ("Produced by, and for, the Lichess analysis board", https://database.lichess.org/ ; card https://huggingface.co/datasets/Lichess/chess-position-evaluations/raw/main/README.md). Common 3-5 piece endings (KPK, KRPKR and similar) can occur in both. The evaluations dataset stores FEN without the move counters ("only contains pieces, active color, castling rights, and en passant square"), so a join key is the first four FEN fields. Actual overlap was NOT measured.
- With the Lichess puzzle database: low to moderate. Puzzles are drawn from analysed Lichess games, but few have 5 or fewer pieces. NOT measured.

## 2. avewright/endgame-dataset (300,017 Stockfish-labelled positions)

Identifier and URL: https://huggingface.co/datasets/avewright/endgame-dataset . VERIFIED to exist, public, not gated (https://huggingface.co/api/datasets/avewright/endgame-dataset: private false, gated false, created 2026-09-13, last modified 2026-09-13, 456 downloads).

Licence: front matter reads `license: mit` (https://huggingface.co/datasets/avewright/endgame-dataset/raw/main/README.md). VERIFIED. No further terms.

Provenance (card and teacher.json / endgame.json / stats.json in the repo)
- Card quote: "6-13 piece positions with official Stockfish 19 MultiPV soft targets. SF vs SF games start from Lichess ECO, fast-forward (capture-biased) until the piece window, then label." "Keep only boards with 6 <= n_pieces <= 13", "Stop the game below 6 pieces (Syzygy territory)", "`split=1` is a ~5% holdout. Honor `split`." VERIFIED.
- Teacher: Stockfish 19, network file `nn-1a298aa575a0.nnue`, `Threads=1`, label search "100,000 nodes / MultiPV=8 / tau=120", `UCI_ShowWDL=true`; `SyzygyPath` empty in teacher.json options sample, so tablebases were NOT used for the labels (teacher.json). VERIFIED.
- So this is NOT tablebase labelled. The 300,017 figure is correct (size endpoint) but the label type differs from the lead's description ("Stockfish-labelled" was the correct part of the lead).
- stats.json: accepted 299,982, rejected dup 678.

Schema (first-rows endpoint, https://datasets-server.huggingface.co/first-rows?dataset=avewright/endgame-dataset&config=default&split=train , 26 columns)
- `board_array` int8[64] (piece codes; no FEN column), `turn` int8, `castling` int8, `ep_square` int8 (-1 for none), `move_idx` int64 (index into a 1,968-move compact vocabulary), `cp` int32, `mate` int32, `soft_indices` int64[8], `soft_probs` float32[8], `label_depth` int16, `phase`, `source`, `cache_name`, `wdl` float32[3], `soft_cps` int32[8], `soft_mates` int32[8], `nodes` int32, `policy_mask`, `tau`, `nodes_budget`, `game_id` int64, `ply` int16, `split`, `origin`, `flags`, `bound_skipped`. VERIFIED.
- Label semantics: card says "`cp` / `mate` / `wdl`: White-absolute". `wdl` is a 3-vector, probably [white win, draw, black win] (INFERENCE from sample rows: [1,0,0], [0,0,1], [0.004,0.992,0.004]). 600 sampled rows: `mate` nonzero in 181, cp in -1508..1421, label depth 7..245, nodes 490..100,185.
- Side to move: `turn` 0 or 1 appears in both signs of `wdl` and `mate`, consistent with white-absolute labels, but which value of `turn` means white is NOT stated in the card. NOT VERIFIED.
- Piece-code mapping is not documented. Sampled kings show codes 6 and 12, suggesting 1..6 white P,N,B,R,Q,K and 7..12 black. INFERENCE.

Size: 21,406,375 bytes of parquet, 300,017 rows, one split "train" with a `split` column inside (https://datasets-server.huggingface.co/size?dataset=avewright/endgame-dataset). VERIFIED.

Sample check (600 rows from six offsets via the `rows` endpoint): piece counts 6..12 seen, castling nonzero in only 3, ep never set, all 600 boards unique, about 10 positions per game_id within a slice (so positions share games), 3 of 600 rows have `split=1`. These are samples, not full-dataset statistics.

Quality concerns: positions come from engine self-play, so the distribution is not human play; positions of one self-play game are correlated (`game_id`); no FEN and no halfmove clock, so 50-move state is absent (all positions would be treated as clock zero); 6 to 13 pieces overlaps only partly with the endgame range the team probably cares about; labels are 100k-node Stockfish scores, with noise and with mate scores for forced lines; the `wdl` here is an engine-derived probability, not a tablebase result.

Overlap: positions are from Stockfish-vs-Stockfish games started from Lichess ECO opening lines, not from Lichess games, so exact-position overlap with the Lichess evaluations dataset should be low except in shared opening lines. INFERENCE, not measured.

## 3. avewright/chess-soft-syzygy (498,401 tablebase-labelled positions)

Identifier and URL: https://huggingface.co/datasets/avewright/chess-soft-syzygy . VERIFIED (public, not gated, created 2026-07-15, 47 downloads; https://huggingface.co/api/datasets/avewright/chess-soft-syzygy). The lead's name "chess-soft-syzygy" resolves to this repo; searches for "soft-syzygy" returned only it.

Licence: front matter `license: mit`. VERIFIED.

Provenance (card, https://huggingface.co/datasets/avewright/chess-soft-syzygy/raw/main/README.md)
- Quote: "Perfect <=5-piece endgame positions labeled via Syzygy WDL (soft top-8 moves). Compatible with ChessTransformer soft-cache training (compact move vocab)." Columns listed: "`wdl` - position WDL from STM (-2..2)", "`dtz` - distance-to-zero (signed)", `label_depth` = 999, `source` = 2, `phase` = 2, `n_pieces` 3 to 5, "`ply` - estimated ply". VERIFIED.
- How the positions were generated or sampled (random legal positions? positions from games?) is NOT stated. NOT VERIFIED. The card gives no tablebase source, no software and no checksum info.
- `report.json` in the repo: n 498,401; `n_pieces` {3: 143,170, 4: 199,376, 5: 155,855}; `mate_nonzero` 287,831; `wdl_hist` {-2: 137,587, -1: 150, 0: 210,345, 1: 78, 2: 150,241}. VERIFIED. Cursed wins and blessed losses together are 228 rows (0.05 percent).

Schema (first-rows, 17 columns): `board_array` int8[64], `turn`, `castling`, `ep_square`, `move_idx` int64, `cp` int32, `mate` int32, `soft_indices` int64[8], `soft_probs` float32[8], `label_depth` int16, `phase`, `source`, `n_pieces` int8, `ply` int16, `wdl` int8, `dtz` int16, `cache_name` string. No FEN column and no halfmove clock. VERIFIED.

Size: 9,714,531 bytes parquet, 498,401 rows, 1 split (https://datasets-server.huggingface.co/size?dataset=avewright/chess-soft-syzygy). VERIFIED.

Sample check (500 rows from five offsets via `rows`; sample only)
- All 500 boards unique; castling 0 and ep -1 everywhere (matches "no castling rights in tablebases").
- `wdl`/`cp` pairing: when `wdl` is 0, `cp` is -400, 0 or +400 (89 of 500 rows have cp = 400 with wdl 0 in the sample; the first four rows of the dataset all show cp 400, mate 0, wdl 0, dtz 0). A tablebase draw with cp 400 is semantically odd. The card does not explain it. Possibly cp is a heuristic or material-based placeholder for draws. NOT VERIFIED; do not use `cp` from this dataset as an evaluation.
- When `wdl` is +-2, `cp` is 0 and `mate` is a small signed number (1 to 29 in the sample) that moves with the sign of the side to move's result. The card never says whether `mate` is a distance to mate from a tablebase, an engine, or a heuristic. For a KQ vs K position in the sample, mate 4 coincided with dtz 9, which is plausible for either quantity. The source of `mate` is NOT VERIFIED. If it is a true DTM it would come from a source other than Syzygy (Syzygy does not contain DTM; see section 5).
- `ply` takes values like 0, 1, 89, 92, 95 in the sample, so it is not a real game ply ("estimated ply").
- `turn`: 256 of one value, 244 of the other, so both sides to move occur. Which value is white is NOT documented.

Quality concerns: undocumented position provenance; 29 percent of rows are 3-piece (K plus one piece vs K, trivially solved); 50-move counter absent (probing assumes zero); `cp` and `mate` semantics unclear; label_depth 999 is a marker, not a search depth; no FEN so conversion from `board_array` needs the undocumented piece-code table; WDL is from the side to move per the card.

Overlap: unknown generation method, so overlap with the Lichess evaluations dataset and the puzzle database cannot be assessed. If positions were generated, overlap is probably low and limited to very small material (3 to 5 pieces). INFERENCE.

## 4. Lichess puzzle database

URLs: https://database.lichess.org/#puzzles ; file https://database.lichess.org/lichess_db_puzzle.csv.zst ; mirror https://huggingface.co/datasets/Lichess/chess-puzzles . VERIFIED.

Licence: "Database exports are released under the Creative Commons CC0 license. Use them for research, commercial purpose, publication, anything you like. You can download, modify and redistribute them, without asking for permission." (https://database.lichess.org/). The Hugging Face card front matter is `license: cc0-1.0`. VERIFIED. (Broadcast games on the same page are CC BY-SA 4.0, which does not apply to puzzles.)

Counts and size
- database.lichess.org: "6,217,718 chess puzzles, rated, and tagged", file last updated 2026-12-02; `lichess_db_puzzle.csv.zst` is 311,006,374 bytes (HEAD, last-modified 2026-12-01). VERIFIED.
- Hugging Face card: "6,157,341 puzzles", "last updated on October 7th, 2026"; size endpoint 6,157,341 rows, 884,570,255 bytes parquet (https://datasets-server.huggingface.co/size?dataset=Lichess/chess-puzzles). The mirror is therefore about 60,000 puzzles behind the site. VERIFIED.

Schema
- CSV fields on the site: `PuzzleId,FEN,Moves,Rating,RatingDeviation,Popularity,NbPlays,Themes,GameUrl,OpeningTags,DailyDate` (Themes and OpeningTags space separated; DailyDate is a Unix timestamp in milliseconds, set only for puzzles featured as the daily puzzle). VERIFIED.
- Hugging Face columns: `PuzzleId`, `GameId`, `FEN`, `Moves`, `Rating` (uint16), `RatingDeviation`, `Popularity` (int8), `NbPlays`, `Themes` (list of strings), `OpeningTags` (list; null for 80 percent of rows per the statistics endpoint), no `DailyDate`. First-rows sample: `PuzzleId 0000H, FEN r4rk1/pp3ppp/8/2bqp2b/3N4/P2Bn2P/1PPN1P2/R1BQ1RK1 w - - 1 15, Moves d1h5 d5g2, Rating 1554, Themes [mate, mateIn1, middlegame, oneMove]`. VERIFIED.
- Mate and endgame themes in lila's theme file (https://raw.githubusercontent.com/lichess-org/lila/master/translation/source/puzzleTheme.xml): `mate`, `mateIn1`, `mateIn2`, `mateIn3`, `mateIn4`, `mateIn5`, plus named mates such as `backRankMate`, `anastasiaMate`, `arabianMate`, `bodenMate`, `dovetailMate`, `hookMate`, `killBoxMate`, and `endgame`, `pawnEndgame`, `rookEndgame`, `bishopEndgame`, `knightEndgame`, `queenEndgame`, `queenRookEndgame`. VERIFIED (names matched in the file; the complete list was not printed).

Convention (quote from https://database.lichess.org/): "Moves are in UCI format." "All player moves of the solution are 'only moves'... An exception is made for mates in one: there can be several. Any move that checkmates should win the puzzle." "FEN is the position before the opponent makes their move. The position to present to the player is after applying the first move to that FEN. The second move is the beginning of the solution." VERIFIED. Practical consequence: the position the solver faces is FEN plus `Moves[0]`; the first move belongs to the opponent.

Provenance: "Generating these chess puzzles took more than 100 years of CPU time. We went through 600,000,000 analysed games from the Lichess database, and re-analyzed interesting positions with Stockfish NNUE at 40 meganodes." The tag assignment is automatic ("automatically tagged"). VERIFIED.

Quality and overlap concerns
- Puzzle themes are labels about tactics, not evaluations; a training label would have to come from elsewhere (for example the Stockfish evaluation at the solved position, or the `mateInN` theme as a mate-distance hint).
- The same game can produce several puzzles; `GameUrl` / `GameId` should be used to split. INFERENCE from the schema.
- Puzzle starting positions come from Lichess games, which are also the source population of the Lichess evaluations. Overlap with Lichess/chess-position-evaluations is plausible for positions that were also analysed by users. Not measured. The evaluations dataset keys on four-field FENs, the puzzle FEN has six fields, so truncate before joining.
- Puzzle positions are often highly tactical (one-move-from-mate) positions, so a static evaluation label from search is noisy; this is the reason the team might still want them.

## 5. Syzygy tablebases for generated legal positions

### Availability and sizes (https://syzygy-tables.info/ ; same numbers in https://www.chessprogramming.org/Syzygy_Bases)
| Pieces | Tables | WDL | DTZ | Total |
|---|---|---|---|---|
| 3-5 | 145 | 378.1 MiB | 560.9 MiB | 939.0 MiB |
| 6 | 365 | 67.8 GiB | 81.4 GiB | 149.2 GiB |
| 7 | 1001 | 8.5 TiB | 8.3 TiB | 16.7 TiB |
(The Chess Programming Wiki page lists the 3-5 DTZ size as 561.9 MiB, which differs by 1 MiB from syzygy-tables.info; the syzygy-tables.info figure is used above.) Mirrors named on the page: tablebase.sesse.net and tablebase.lichess.ovh. VERIFIED. 8-piece: Lichess announced a partial 8-piece tablebase (title in search results at https://lichess.org/@/Lichess/blog/op1-partial-8-piece-tablebase-available/1ptPBDpC; not read in detail, size quoted as 63 TiB by a search snippet; NOT VERIFIED).

Licence of the table files: no explicit data licence found in the pages read. The generator `syzygy1/tb` is GPL-2.0 (https://api.github.com/repos/syzygy1/tb); that governs the generator, not necessarily the data. NOT VERIFIED for the data files.

### Probing libraries
- python-chess `chess.syzygy` (https://python-chess.readthedocs.io/en/latest/syzygy.html, docs for version 2.0.0): `open_tablebase`, `Tablebase.probe_wdl`, `Tablebase.probe_dtz`. Library licence GPL-3.0 (https://api.github.com/repos/niklasf/python-chess). Docs state "Positions with castling rights are not included." and "Generally probing requires tablebase files for the specific material composition, as well as material compositions transitively reachable by captures and promotions. This is important because 6-piece and 5-piece... files are often distributed separately, but are both required for 6-piece positions." and "Both DTZ and WDL tables are required in order to probe for DTZ." VERIFIED.
- Fathom (C, MIT licence; https://github.com/jdart1/Fathom): `tb_probe_wdl` and root DTZ probing (`tb_probe_root`); stand-alone command prints "Win, Draw, Loss, CursedWin, BlessedLoss" and the DTZ value in plies. VERIFIED.
- Lichess tablebase server `lila-tablebase`, built on shakmaty-syzygy, AGPL-3.0 (https://raw.githubusercontent.com/lichess-org/lila-tablebase/master/README.md). VERIFIED.

### What the values mean
- WDL under the 50-move rule, from the side to move. python-chess `probe_wdl` returns (quoting the docs): "Returns 2 if the side to move is winning, 0 if the position is a draw and -2 if the side to move is losing. Returns 1 in case of a cursed win and -1 in case of a blessed loss. Mate can be forced but the position can be drawn due to the fifty-move rule." The probe works "assuming the position has been reached directly after a capture or pawn move", that is, the halfmove clock is treated as zero. VERIFIED.
- Cursed win (+1): the side to move can force a win in the absolute sense, but it would need more than 50 moves without a capture or pawn move, so under the 50-move rule it is a draw if played optimally by the defender. Blessed loss (-1): the mirror image for the losing side. If training treats the labels as pure win/draw/loss, the +-1 values need a decision (map to draw, or to a small advantage). In Syzygy 3-5 piece sets they are rare (0.05 percent of avewright/chess-soft-syzygy rows), but they are not rare in 6 and 7 piece endings (INFERENCE).
- DTZ is distance to zeroing, NOT distance to mate. It counts plies until the next move that resets the halfmove clock (a capture or a pawn move) in a line that keeps the result, under 50-move accounting (called DTZ50''). python-chess docs: "Probes DTZ tables for DTZ50'' information with rounding." The value table is: WDL 2 corresponds to 1 <= n <= 100 (unconditional win with the clock at zero, zeroing move forceable in n plies); WDL 1 corresponds to n > 100 (win, but a draw under the 50-move rule); 0 is a draw; WDL -1 corresponds to n < -100; WDL -2 corresponds to -100 <= n <= -1. "The return value can be off by one" because of rounding, and rounding "is never used for endgame phases where it would change the game theoretical outcome". A DTZ of 1 can be a position that is a mate in many moves (a pawn push that zeroes the clock). VERIFIED against the docs. The Chess Programming Wiki also notes that "WDL has full data for two sides but DTZ50 omitted data of one side to save space", so the DTZ table is not symmetric in its stored data; probing at the game root (the library handles the lookup) is therefore a library concern, not a data concern for the user.
- Syzygy files do not contain DTM (depth to mate). Anything labelled "mate in N" from Syzygy alone is wrong; it needs a DTM source.

### What a DTM source would need
- Gaviota tablebases (Miguel Ballicora): "a depth to mate endgame tablebase", WDL and DTM, up to 5 pieces; Chess Programming Wiki quotes the probing code as open source "along with the tablebase files licensed under the MIT license" and "5-men sizes below 7 GB" with compression (https://www.chessprogramming.org/Gaviota_Tablebases). python-chess exposes `chess.gaviota` with `probe_dtm` and `probe_wdl` for up to 5 pieces (https://python-chess.readthedocs.io/en/latest/gaviota.html). The libgtb probing repository https://github.com/michiguel/Gaviota-Tablebases reports licence "NOASSERTION" in the GitHub API (no standard SPDX id found), so the licence of the probing code should be read from the repo before shipping it. The download location and checksums of the Gaviota files were NOT verified here.
- Nalimov tablebases (DTM, up to 6 pieces) are also on Hugging Face as jromanghf/nalimov-tablebases, front matter `license: cc0-1.0` (search listing at https://huggingface.co/api/datasets?search=tablebase); the size endpoint returns "No (supported) data files found", so it is a raw file repository; contents and size NOT read. NOT VERIFIED beyond existence and the declared licence.
- Lichess tablebase API: its JSON includes `dtm` ("depth to mate or null if unknown") next to `dtz`, `precise_dtz`, `dtc` and a `category` string (README above). One live call with `fen=4k3/6KP/8/8/8/8/7p/8_w_-_-_0_1` returned `dtz` 1, `dtm` 17, `category` "win" and per-move `dtm` values. VERIFIED for that single position. Whether `dtm` is filled for every 3-7 piece position was not checked. The values come from the server's own tables and the exact method for DTM is NOT stated in the README.

### Lichess tablebase API: terms and limits
- Endpoint `GET https://tablebase.lichess.ovh/standard?fen=...` (underscores allowed in the FEN), also `/standard/mainline`, `/atomic`, `/antichess`; 404 "if not a tablebase position or required tables not present" (lila-tablebase README). The response headers on the call made were `cache-control: max-age=1209600` and `access-control-allow-origin: *`. VERIFIED.
- No separate terms of service for the tablebase host were found. The general Lichess API page says: "All requests are rate limited using various strategies, to ensure the API remains responsive for everyone. Only make one request at a time. If you receive an HTTP response with a 429 status... In most cases, waiting one minute before retrying will be sufficient" and "Requests missing an appropriate User-Agent header may be rejected or rate limited." (https://raw.githubusercontent.com/lichess-org/api/master/doc/specs/lichess-api.yaml). A search result indicates staff said the usual API rules apply to the web tablebase (https://lichess.org/forum/lichess-feedback/does-the-web-tablebase-api-throttle , NOT read in full). No published per-second quota for the tablebase host was found. NOT VERIFIED.
- Recommendation (INFERENCE): do not bulk-label millions of positions through the public API. Use local 3-5 piece files (939 MiB) via python-chess or Fathom, and use the API only for spot checks.

## 6. Overlap and leakage summary (all INFERENCE unless stated)

| Source | Position origin | Overlap with Lichess evaluations dataset | Overlap with puzzle DB |
|---|---|---|---|
| chess.endgames | Real Lichess games, June 2025, 3-5 pieces | Likely at the position level for common endings; join on first four FEN fields | Low |
| avewright/endgame-dataset | Stockfish self-play from Lichess ECO openings, 6-13 pieces | Low (not human games) | Low |
| avewright/chess-soft-syzygy | Undocumented, 3-5 pieces | Unknown | Unknown |
| Puzzle DB | Real Lichess games, tactical moments | Moderate possible, not measured | n/a |
| Generated positions probed with Syzygy | Chosen by the team | Controllable (filter by FEN against the evaluations file) | Controllable |

The Lichess evaluations dataset itself: 416,442,401 positions stored as 1,003,347,246 de-normalised rows (Hugging Face card and size endpoint), 44,069,249,584 bytes of parquet, fields `fen`, `line`, `depth`, `knodes`, `cp`, `mate`; the site reports 418,731,891 positions as of 2026-12-02. The card is at https://huggingface.co/datasets/Lichess/chess-position-evaluations . VERIFIED.

## 7. Could not be verified

- The exact content, row count, column types and duplicate share of the chess.endgames parquet (only the footer's column names and the README claims were read).
- Whether the MIT licence of chess.endgames explicitly covers the data files.
- How avewright/chess-soft-syzygy positions were generated; the meaning of its `cp` and `mate` columns; which `turn` value is white in either avewright dataset; the piece-code table of `board_array`.
- A licence statement for the Syzygy table files themselves.
- Tablebase-specific usage terms and numeric rate limits of tablebase.lichess.ovh.
- Gaviota file download location and exact sizes beyond the Chess Programming Wiki statement; the licence of the libgtb probing code.
- The Lichess 8-piece partial tablebase details.
- Measured overlap between any of these sources and the Lichess evaluations dataset or the puzzle database. A measurement would need the position sets themselves (the evaluations dataset is 44 GB).
