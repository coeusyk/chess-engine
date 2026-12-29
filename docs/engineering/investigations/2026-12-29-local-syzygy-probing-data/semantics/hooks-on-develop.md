# Syzygy hooks: integration semantics

Vex develop 7b347c2b. All file:line references are to that tree. Stockfish 2d917461, Fathom c9c6fef0,
python-chess 19255be4, lichess lila-tablebase 66cf731a. Abbreviations:

- S = engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java
- U = engine-uci/src/main/java/coeusyk/game/chess/uci/UciApplication.java
- O = engine-uci/src/main/java/coeusyk/game/chess/uci/syzygy/OnlineSyzygyProber.java
- SF = official-stockfish_Stockfish/src
- W = @WORK@/work/a-semantics

## 0. State of the hooks

- Only one real prober exists: OnlineSyzygyProber (lichess). It is root only (O: allowsInteriorProbing false).
- SyzygyPath is stored and never read (U:81, U:652). Issue #524.
- Searcher.syzygy50MoveRule is stored and never read (S:305-306).
- Lazy SMP helpers are built without a prober (U:1143-1160). Main searcher gets it only if syzygyOnline (U:1254-1258).
- TB_WIN_SCORE = MATE_SCORE - 2*MAX_PLY = 99744 (S:69). Mate range starts at 99872. wdlToScore is flat (S:2841-2850).

## 1. How to reproduce

Files (all under W):
- scripts/oracle.py: python-chess oracle over shared/tb/men34. stdio mode for the Java stub, http mode mimics lichess
  (category depends on clock, castling gives "unknown", lila sort order).
- java/Repro.java: stub SyzygyProber (piece limit 4) plus scenarios. java/Launch.java: shipped UCI loop with the
  shipped OnlineSyzygyProber pointed at the local server (reflection). scripts/drive.py: timed UCI driver.
- proto/: scratch copy of Searcher with the required interior conditions (proto/searcher-conditions.patch). Not in the repo.

Build and run:

    cd <worktree> && mvn -q -pl engine-core,engine-uci -am package -DskipTests
    CP=.:<worktree>/engine-uci/target/engine-uci-0.9.0.jar
    javac -d W/java/out -cp $CP W/java/Repro.java W/java/Launch.java
    cd W/java/out
    java -cp $CP Repro one "<fen>" <depth>
    java -cp $CP Repro selfplay "<fen>" 5 <wdl|full|none> 120
    python -I W/scripts/oracle.py <tbdir> http 18765
    python3 W/scripts/drive.py java -cp $CP Launch http://127.0.0.1:18765/standard   # UCI commands on stdin

## 2. Interior probe (S:1528-1540). Latent: no shipped prober reaches it.

It checks only availability, allowsInteriorProbing, depth and piece count, then returns wdlToScore at once.

### 2.1 Won games become draws (critical)

Self-play, Vex (depth 5, WDL-only stub) against a DTZ-optimal python-chess defender:

    8/8/8/4k3/8/8/8/R3K3 w - - 0 1
      mode=wdl   all moves score 99744 -> DRAW by threefold repetition after 78 plies
      mode=none                        -> MATE after 41 plies
      mode=full (root DTZ)             -> MATE after 27 plies
    4k3/8/8/8/8/4K3/4P3/8 w - - 0 1
      mode=wdl   -> DRAW by threefold after 10 plies
      mode=none  -> MATE after 17 plies
    8/2k5/8/8/8/8/3PK3/8 w - - 0 1
      mode=wdl   -> DRAW by threefold after 16 plies
      mode=none  -> MATE after 21 plies

Cause: the probe fires at every node whatever the clock, so every winning move scores exactly +99744. Nothing prefers
progress. Stockfish probes only when rule50 == 0 (SF search.cpp:163-169) and scores VALUE_TB - ply (171-181).

With the prototype (clock == 0, no castling, ply-adjusted score, TT ply adjust for the TB range) the three cases are
MATE after 41, 31 and 23 plies.

### 2.2 Mates are hidden (high)

The probe runs before move generation, at PV nodes too, so a checkmated node returns "TB loss", not mate.

    fen                                   no prober              WDL-only interior, depth 6
    5R2/8/8/8/1K6/8/8/k7 w - - 0 1        b4b3 mate 2 (99997)    b4c4 99744
    8/8/7R/8/8/6K1/8/5k2 w - - 0 1        h6e6 mate 2            g3f4 99744
    2K5/k7/8/8/8/8/8/5R2 w - - 0 1        f1f6 mate 2            c8c7 99744

Mate in 1 is still found, only because depth 1 has no check extension (S:2386-2391) and iterative deepening stops there.
Stockfish keeps searching a PV node with the TB value as a bound (SF search.cpp:1070-1080) and returns early only when
the bound cuts (1061-1068).

### 2.3 False wins near the fifty-move limit (high)

    8/8/8/8/8/4k3/8/Q3K3 w - - 98 80      Fathom: CursedWin, DTZ 11
      no prober, depth 4    score 0
      WDL-only interior     score 99744 (max clock probed 99)
    8/8/8/8/8/4k3/8/R3K3 w - - 96 80      DTZ 21, same result (0 against 99744)

Fathom's tb_probe_wdl returns FAILED for rule50 != 0 or castling != 0 (Fathom src/tbprobe.h). python-chess documents
that probe_wdl assumes a position reached right after a capture or pawn move (chess/syzygy.py:1676-1682).

### 2.4 Other missing conditions (code read)

- Castling: no check in the hook. Fathom fails such a probe; python-chess raises (syzygy.py:1582-1583). A port of the
  Fathom impl function would skip the guard and answer for the wrong position.
- Cursed win / blessed loss: WDLResult has only WIN, DRAW, LOSS; the 50-move option is not read by Searcher. Stockfish:
  with the rule, +-1 becomes an exact 0 +- 2; without it, a win or loss (SF search.cpp:171-181).
- En passant: the prober must pass the ep square. python-chess:
  8/8/4k3/pP6/4K3/8/8/8 w - a6 is wdl 2, without ep 0. 8/k7/8/Pp6/8/8/7K/8 w - b6 is wdl 0, without ep -2.
- Bound type: the win is a lower bound and the loss an upper bound; Vex ignores alpha and beta.
- Depth rule: Stockfish ignores probeDepth below the full piece limit (search.cpp:166-167); Vex applies it always.
  getPieceLimit defaults to 5 and there is no SyzygyProbeLimit option. A local prober must report its largest table.
- No TT store of the result (Stockfish stores with depth + 6, search.cpp:1063-1065).
- TB draws return 0, not contemptScore.
- tbhits are not counted or printed.

## 3. Root probe (S:1251-1262). Shipped behaviour with SyzygyOnline true.

It returns one move with a flat score and a one-move PV at every iteration.

### 3.1 go mate never ends (high)

    position fen 7k/8/6K1/8/8/8/1R6/8 w - - 0 1 ; go mate 1
      TB on : 127 info lines "score cp 99744 pv b2b8", no bestmove until "stop"
      TB off: "score mate 1", bestmove b2b8 immediately

99744 is not a mate score (S:1061), and UCI holds an unproven go mate (U:1293). Also: no mate score in go depth,
no ponder move.

### 3.2 Unknown category plays a move with no search (high)

lichess gives no DTZ for positions with castling rights (lila-tablebase src/tablebases.rs, SyzygyError::Castling -> None)
so category is "unknown" (src/response.rs). O parses that as an invalid WDL but a valid DTZResult (O:184), and the root
takes it with score 0 (S:1256-1260, wdlToScore(null) = 0). lila sorts unknown children captures first.

    r3k3/r7/8/8/8/8/8/Q3K3 w q - 0 1 ; go depth 6
      TB on : score cp 0 pv a1a7 ; bestmove a1a7      (Qxa7 Rxa7 leaves wdl -2, DTZ -28 for White)
      TB off: bestmove a1h8 after a real search

Verified against my mimic of lila, not the live service.

### 3.3 Cache ignores the halfmove clock (medium)

O:160-167 keys on four FEN fields; the request sends the full FEN and lila's category depends on the clock.

    same session: clock 0  -> cp 99744 ; then 8/8/8/8/8/4k3/8/Q3K3 w - - 99 80 -> cp 99744 (cached, no request)
    fresh session at clock 99 -> cp 0

### 3.4 Game history is ignored (high)

    position fen 8/8/2Q5/4k3/8/8/8/4K3 b - - 0 1 moves e5f5 c6c1 f5e5 c1c6 e5f5 c6c1 f5e5 ; go depth 6
      TB on : score cp 99744, bestmove c1c6  -> completes a threefold (python-chess is_repetition(3))
      TB off: bestmove c1c5 (20 winning moves to unseen positions exist)

Stockfish zeroes the DTZ of a repeating root move and downgrades wins when a position has already repeated
(SF syzygy/tbprobe.cpp root_probe: has_repeated, is_repetition(1), dtz + cnt50 <= 99 && !rep).

### 3.5 The request ignores the clock budget (medium)

Server delayed 3 s: "go movetime 200" returns bestmove after 3.2 s. HTTP timeout is 5 s (O:27).

### 3.6 MultiPV (low to medium)

Line 1 is the TB move; lines 2+ skip the probe (S:1253) and search normally.

    7k/8/6K1/8/8/8/1R6/8, MultiPV 2: depth 3 -> multipv 1 score cp 99744 pv b2b8 ; multipv 2 score mate 2

### 3.7 Other root cases

- searchmoves without the DTZ move: falls through to normal search (S:1257-1261). Fine.
- ponder, infinite, depth: all iterations finish at once; held until stop or ponderhit. No ponder move.
- WDL files only: probeDTZ is invalid, so root-only gives nothing; with interior probing it is section 2.1.
- Cursed win at root: with clock passed to the server the category covers it, except for the cache (3.3).
  A local root probe must use the clock itself (Fathom tb_probe_root takes rule50).
- Contempt: a TB draw is 0.
- UCI score: +-99744 prints as "score cp", never as mate (U:1541-1551). A GUI shows +997 pawns. Stockfish prints
  cp +-(20000 - plies) (SF uci.cpp:566-574).

## 4. TT and search interaction

- Flat +-99744 needs no TT ply adjustment today (scoreToTT touches only the mate range, S:2494-2508). With ply-adjusted
  TB scores, scoreToTT and scoreFromTT must use TB_WIN_SCORE - MAX_PLY, and so must isExactRootScore (S:1408-1410,
  currently abs < TB_WIN_SCORE, which would accept 99743 as an exact centipawn score).
- A stored TB score must not be trusted across the 50-move horizon. Vex already skips deep entries near clock 100
  (fiftyMoveSensitive). Stockfish downgrades in value_from_tt (SF search.cpp:1975-2006).
- applyTtBound refuses mate-range cutoffs because of repetition history (S around 2525-2546); TB scores are trusted.
- Guards: reverse futility and late-quiet-on-static know the TB window. Null move, futility, razoring and LMP check only
  the mate window. Stockfish does not try null move against a TB-loss beta (search.cpp:1121).
- Correction history learns from TB (and mate) scores; clamped to +-32 cp (S:1989-1995). Low.
- Aspiration: works with flat scores (window centres on the TB value).
- Eval range: NNUE format >= 2 is clamped to +-30000 (NnueEvaluator SCORE_BOUND). Version 1 is unclamped. No realistic
  overlap with 99616+.
- Qsearch never probes (S:1501 returns before the probe). Same as Stockfish.

## 5. Evaluators

The TB return comes before any evaluate call and sits inside the caller's onMake/onUnmake, so it is evaluator
independent. Kpk (exact KPK, +400 bonus) agrees in sign with WDL. NNUE classicalOwns endings (KPK, bare king) still use
Classical at leaves. Section 2 runs used Classical (the UCI default, U:60). NNUE was not run.

## 6. Concurrency and lifecycle

- Helpers: no prober (U:1143-1160) but a shared TT, and the TT cutoff precedes the probe (S:1522 before 1528). With a
  local interior prober, helper entries without TB knowledge can stand in for probes. A scan of 24 four-man positions
  showed no changed root score, so the effect is unproven.
- If helpers get a prober, they also reach the root probe. Fathom: tb_probe_wdl is thread safe, tb_probe_root is not.
- OnlineSyzygyProber uses concurrent maps and one HttpClient. Fine.
- Shutdown: quit waits at most 2 s, then closes the prober (U:395-401). For a memory-mapped local prober, unmapping under
  a live worker is unsafe; close only after the worker has finished, or never at exit.
- SyzygyOnline false drains the search then closes (U:653-659). Syzygy50MoveRule takes effect at the next go.
- A future SyzygyPath handler must drain the search before swapping tables and clear the TT (and quiet histories), as
  the evaluator change does (U:1076-1085). Today no TB value reaches the TT, because the root never stores.

## 7. Required semantics (minimal)

Any probe:
1. Skip when castling rights exist. Pass the ep square. Respect the largest table size.
2. An unknown or failed result is "no result": never a move, never a 0.

Root:
3. Rank all legal root moves with DTZ, using the halfmove clock and whether the game has repeated (Stockfish root_probe).
4. Restrict the root move list to the best rank and then search it normally. Report the TB score only for the line.
   This keeps mate scores, go mate, PV, ponder, MultiPV, searchmoves and time control working.
5. Without DTZ, rank by WDL (repetition and 50-move aware); do not claim progress.
6. Probes must be local and bounded in time, or abortable. Caches must key on everything the answer depends on.

Interior (only with all of these):
7. Probe only when halfmove clock == 0.
8. Win = lower bound TB - ply, loss = upper bound -(TB - ply); cut only when the bound cuts; at PV nodes continue the
   search under that bound. Cursed/blessed = 0 (+-2) with the 50-move rule, win/loss without it.
9. Ply adjust the TB range in scoreToTT/scoreFromTT; move every "is this a TB score" test to TB - MAX_PLY
   (isExactRootScore in particular). Store the probe result in the TT.
10. Depth limit applies only at the maximum piece count.
11. WDL probing thread safe; give helpers the same prober, or their TT entries undo it.

## 8. Root only, or root plus interior

Recommendation: ship root probing first (items 1-6) and leave interior probing off (allowsInteriorProbing false for the
new local prober) until items 7-11 are implemented and tested, as a separate change with its own SPRT.
Reason: the interior hook as written makes won KRvK and KPvK positions into draws, and hides mates. Root ranking is where
the 50-move and repetition rules are decided and is small to verify. Interior probing is what helps before the root is in
table range; its strength value for Vex is UNVERIFIED (not measured here).

## 9. Test plan (values from python-chess, or Fathom where noted)

| id | position / commands | expected |
|----|---------------------|----------|
| A | 8/8/8/8/8/4k3/8/Q3K3 w - - 98 80 | Fathom CursedWin DTZ 11: no TB-win score; depth 4 score 0 |
| B | 8/8/8/8/8/4k3/8/Q3K3 w - - 0 80 | wdl 2 dtz 11; root move among Fathom WinningMoves, never Qd4 (it only draws) |
| C | 5R2/8/8/8/1K6/8/8/k7 w | wdl 2 dtz 3; mate 2, b4b3 |
| C2 | 8/8/7R/8/8/6K1/8/5k2 w | wdl 2 dtz 3; mate 2, h6e6 |
| C3 | 2K5/k7/8/8/8/8/8/5R2 w | wdl 2 dtz 3; mate 2, f1f6 |
| D | 7k/8/6K1/8/8/8/1R6/8 w, go mate 1 | score mate 1, bestmove b2b8 without stop |
| D2 | k7/8/1K6/8/8/8/8/7R w, go mate 1 | score mate 1, bestmove h1h8 |
| E | 8/8/8/4k3/8/8/8/R3K3 w (dtz 27), 4k3/8/8/8/8/4K3/4P3/8 w (dtz 5), 8/2k5/8/8/8/8/3PK3/8 w (dtz 7) | self-play against DTZ defence ends in mate, DTZ and WDL-only |
| F | 8/8/4k3/4n3/8/8/8/R3K3 w ; 8/8/8/5k2/8/8/4P3/4K3 w | wdl 0; score 0 |
| G | 8/8/4k3/pP6/4K3/8/8/8 w - a6 ; 8/k7/8/Pp6/8/8/7K/8 w - b6 | wdl 2 ; wdl 0 (0 and -2 if ep is dropped) |
| H | r3k3/8/8/8/8/8/8/Q3K3 w q ; r3k3/r7/8/8/8/8/8/Q3K3 w q | no probe; second must not play a1a7 |
| I | history in 3.4 | bestmove is not c1c6 |
| J | A's placement at clock 0 then 99 in one session | second is not a TB win |
| K | slow prober, go movetime 200 | bestmove within budget |
| L | D with MultiPV 2 | line 1 not worse than line 2 |
| M | SyzygyPath changed, cleared, and quit during search | no stale scores, no crash, no probe after close |
| N | cursed win / blessed loss (KNNvKP) with the option on and off | needs 5-man tables, not available here: values UNVERIFIED |

Also a randomized differential test: for random legal 3-4 man positions compare the Java prober's WDL and DTZ with
python-chess, including ep positions and both sides to move.
