# Vex — CCRL Submission Guide

## Engine Information

| Field          | Value                                                              |
|----------------|--------------------------------------------------------------------|
| Engine name    | Vex                                                                |
| Author         | Yash Karecha (coeusyk)                                             |
| Repository     | Public, https://github.com/coeusyk/chess-engine (GPL-3.0)          |
| Language       | Java 21+                                                           |
| Architecture   | Bitboard, Negamax + Alpha-Beta, PVS, aspiration windows, Lazy SMP |
| Evaluation     | From v0.11.0 on the neural network Empyrean I, inside the release JAR. Up to v0.10.0 hand-crafted (HCE), tapered mid/endgame, Texel-tuned parameters. Both versions offer the other evaluator through `EvalType` |
| Tablebases     | Local Syzygy files at the root only, off by default. No probing inside the search. Optional online probe at the root, off by default |

---

## Submission Artifact

The submission artifact is the fat (shaded) JAR produced by `engine-uci`:

```
engine-uci/target/engine-uci-<version>.jar
```

This JAR has no external runtime dependencies. It runs directly with:

```
java -jar engine-uci-<version>.jar
```

**Requirements:** Java 21 or later. No Maven, no classpath setup.

**For CCRL testers:** The repository is public. Release JARs are on
https://github.com/coeusyk/chess-engine/releases. A tester needs only the JAR and
Java 21 or later.

**On the avx2 requirement:** CCRL prefers avx2-compiled native executables. Vex is
a JVM-based engine and does not compile to a native binary. The JVM will use
available SIMD/avx2 hardware automatically at run time via JIT. No special build
step is required by the tester.

---

## UCI Options

The engine advertises the following options via the `uci` command. Options relevant to
the tester are listed first.

| Option name        | Type   | Default | Min | Max   | Notes                                                                     |
|--------------------|--------|---------|-----|-------|---------------------------------------------------------------------------|
| `Hash`             | spin   | 64      | 1   | 65536 | Transposition table size in MiB. Set to ≥ 128 MiB for long TC games.     |
| `Threads`          | spin   | 1       | 1   | 512   | Search thread count (Lazy SMP). 1–2 threads recommended for CCRL testing. |
| `SyzygyPath`       | string | (empty) |     |       | Folders with local Syzygy files, separated by `;` on Windows and `:` elsewhere. Used for the moves at the root only, not inside the search. Empty means no tables. |
| `SyzygyOnline`     | check  | false   |     |       | Ask the Lichess tablebase service at the root, up to 5 pieces. Needs network access. Keep it off for rating games. |
| `SyzygyProbeDepth` | spin   | 1       | 0   | 100   | Applies to probes inside the search, which Vex does not make. No effect at present. |
| `Syzygy50MoveRule` | check  | true    |     |       | With tables, local or online, count cursed wins and blessed losses as draws. |
| `Ponder`           | check  | false   | —   | —     | Enable pondering.                                                          |
| `OwnBook`          | check  | false   | —   | —     | Use the built-in Polyglot opening book.                                    |
| `BookFile`         | string | Performance.bin | — | —  | Path to a custom Polyglot book file.                                      |
| `MoveOverhead`     | spin   | 30      | 0   | 5000  | Safety buffer subtracted from time allocation in milliseconds.             |
| `MultiPV`          | spin   | 1       | 1   | 500   | Number of principal variations reported.                                   |
| `PawnHashSize`     | spin   | 1       | 1   | 256   | Pawn hash table size in MiB.                                               |

### Recommended CCRL settings

```
setoption name Hash value 128
setoption name Threads value 1
```

These settings use the evaluator that the jar starts with, and no tablebases. Up to v0.10.0 that is Classical. From v0.11.0 on it is the neural network Empyrean I, which runs about twice as fast when Java is started with `--add-modules jdk.incubator.vector`. `EvalType` selects one explicitly. To give the engine local Syzygy files, set `SyzygyPath`. A tablebase setting in the GUI alone only affects the adjudication by the GUI.

---

## Recommended Time Control

v0.10.0 was qualified in self-play against v0.9.0 at **5+0.05** and **20+0.2**, on one
thread. Those matches compare two versions of Vex and give no CCRL rating. Longer
controls and repeating controls such as 40 moves in a fixed time are supported and were
not part of that qualification. A control with an increment is recommended, because games
without one can be lost on time when the GUI or the host adds delay.

---

## Known Limitations

### Local tablebases at the root only

With `SyzygyPath` set, a position on the board that the files hold is played without giving its result away: only moves of the best rank under the fifty-move rule are searched, and the search chooses among them. The tables are not probed inside the search, so an ending is not recognised before it is on the board, and the score shown is that of the search. Files for 3 to 5 pieces were tested. Files for 6 and 7 pieces were not, files of 2 GiB or more are skipped, and the checksum of a file is not read. No match was played with tables.

Bishop and knight against a lone king is the hardest elementary mate and takes up to 33 moves with best play. The engine evaluates it as winning on material, but without tables it has not mated within the fifty-move rule in any of 40 tested starts.

### Online tablebase probe

With `SyzygyOnline` set to true the engine asks the Lichess service for positions of up to 5 pieces at the root and plays the returned move. There are no probes inside the search. If the service does not answer or has no result for the position, the engine searches normally. When `SyzygyPath` has tables, they are used and the service is not asked. The option is off by default and is not meant for rating games.

### Maximum search depth

The engine enforces a hard cap of 127 plies. This cap is never reached in
practical play at any standard time control.

---

## Pre-Submission Verification

Run the automated checklist before submitting:

```powershell
cd <repo>/chess-engine
.\tools\pre_submission_check.ps1
```

The script:
1. Locates the fat JAR in `engine-uci/target/`.
2. Sends `uci` to the JAR and verifies `uciok` is in the response.
3. Sends `isready` and verifies `readyok`.
4. Runs `bench` twice at depth 13 and asserts the node count lines are identical.
5. Prints **PASS** or **FAIL** for each check.

---

## Changelog Summary (Phase 11 additions relevant to CCRL)

- **Syzygy in-check guard (#124):** added in phase 11. The current code has no such
  guard, and the online probe at the root also runs when the side to move is in check.
- **KQK / KRK repetition draw fix (#125):** MopUp evaluation gradient doubled;
  draw contempt added (`CONTEMPT_THRESHOLD = 300 cp`, `DRAW_CONTEMPT = 20 cp`).
  Repetition and 50-move draws now return a penalty for the winning side, so the
  engine avoids cycling in won KQ vs K and KR vs K endgames.
- **KBN vs K probe verification (#126):** 4-piece positions are within the
  5-piece limit of the online probe. Since v0.10.0 local files are read at the root (#626).

---

## Where to Submit

Post a new topic in the **CCRL Public Forum**:

> **URL:** http://kirill-kryukov.com/chess/discussion-board/viewforum.php?f=7

For submission instructions, see the pinned post:

> **"How to get your engine tested for CCRL":**
> http://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=11975

Required information (per Graham Banks, CCRL — exact fields from t=11975):
1. Engine name and version number
2. Estimated strength
3. Author name and nationality
4. Open source or closed source
5. Homepage (if any)
6. For closed source: credit all third-party code used
7. Executable files (avx2 preferred). For Java engines: the fat JAR + run command.
   The CCRL tester must have Java 21+ installed.

**On open/closed source:** The engine is open source under the GNU General Public
License v3.0. It is built from original source code only, with no proprietary chess
code. One part is a translation of third-party open-source code: the Syzygy decoder comes
from Fathom (MIT licence, notice in `NOTICE` and inside the JAR). The release JAR also
contains SLF4J and Logback. JUnit and Spring Boot are used for the tests and the separate REST module.

### Forum Post Template for Vex 0.10.0

_(A draft. Nothing has been submitted for this version.)_

**Title:** Vex 0.10.0 (Java, open source)

**Body:**

```
Engine:            Vex 0.10.0
Author:            Yash Karecha (coeusyk), India
Open source:       Yes (GPL-3.0)
Homepage:          https://github.com/coeusyk/chess-engine
Download:          https://github.com/coeusyk/chess-engine/releases
Run command:       java -jar engine-uci-0.10.0.jar  (requires Java 21+)
Estimated strength No CCRL estimate. No rating on the CCRL scale was measured.
Settings:          Hash 128 MiB, 1 thread
Architecture:      Bitboard, Negamax/PVS, aspiration windows, Lazy SMP
Tablebases:        Optional local Syzygy files at the root (SyzygyPath), off by default.
                   No probing inside the search.
Evaluation:        HCE tapered mid/endgame, Texel-tuned (default). Optional network
                   Empyrean I with EvalType=NNUE, to be tested as a separate entry.
Note:              Java engine — JVM handles SIMD/avx2 at run time via JIT.
                   Tester needs Java 21 or later.
```

### Submission record

| Version | Submitted   | Forum thread |
|---------|-------------|----------------------------------------------------|
| 0.5.4   | 2026-04-08  | http://kirill-kryukov.com/chess/discussion-board/viewforum.php?f=7 |
| 0.5.5   | (pending)   | — |
| 0.10.0  | not submitted | — |

- **Forum:** http://kirill-kryukov.com/chess/discussion-board/viewforum.php?f=7
- **Instructions post:** http://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=11975
