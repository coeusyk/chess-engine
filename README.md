# ![Vex: an independently engineered chess engine, written in Java.](docs/assets/readme/vex-hero.svg)

Vex is an independently developed Java 21 chess engine with its own move generator, search, Classical evaluation, and neural network inference. You can play or analyze with it through a UCI chess GUI, or build on the separate Spring Boot API. The repository also includes the tools used to tune evaluation, train networks, and run controlled engine matches.

[Build and run](#build-and-run) | [Use over UCI](#use-vex-over-uci) | [Evaluators](#choose-an-evaluator) | [Empyrean I](#empyrean-i) | [Architecture](#how-the-pieces-fit) | [Validation](#how-vex-is-validated) | [Limits](#current-limits) | [Releases](https://github.com/coeusyk/chess-engine/releases)

## Build and run

Install a **JDK 21** and **Apache Maven**, then run from the repository root. The [parent POM](pom.xml) sets the Java target, and the [UCI POM](engine-uci/pom.xml) packages a runnable JAR with its dependencies.

**Linux**

```bash
mvn -pl engine-uci -am package -DskipTests
java -jar engine-uci/target/engine-uci-0.10.0.jar
```

**Windows PowerShell**

```powershell
mvn -pl engine-uci -am package -DskipTests
java -jar .\engine-uci\target\engine-uci-0.10.0.jar
```

These JAR paths apply to the current development version. For the published `0.9.0` release, use `engine-uci-0.9.0.jar` from the [release assets](https://github.com/coeusyk/chess-engine/releases/tag/v0.9.0). The release jar carries Empyrean I. It still plays Classical unless `EvalType` is set to `NNUE`.

### Use Vex over UCI

In a GUI such as Cute Chess, register `java` as the program and `-jar "/absolute/path/to/engine-uci-0.10.0.jar"` as its arguments. At a terminal, type these commands into the running engine:

```text
uci
isready
position startpos moves e2e4 e7e5
go depth 6
```

Wait for `uciok` after `uci` and `readyok` after `isready`. The search can emit `info` lines with its score, depth and principal variation, then returns `bestmove`. Try `go nodes 10000` for a work limit, `go movetime 1000` for a one-second request, or `go infinite` followed by `stop`. Send `quit` to exit. The engine also accepts clock controls, `searchmoves`, and pondering commands. `go mate` is not implemented.

Send `uci` for the full option list. `Hash` sizes the transposition table, `MultiPV` requests multiple candidate lines, `Threads` enables Lazy SMP above one thread when cores are available, and `MoveOverhead` reserves time for move delivery. The optional Polyglot opening book and online Syzygy probing are disabled by default. `SyzygyPath` names the folders with local Syzygy files (`.rtbw` and `.rtbz`), which Vex does not ship.

The figure at the top of this page is one such search: `position startpos`, then `go depth 14` with one thread and `Hash` 64, from the v0.9.0 release jar. For each depth from 2 to 14 it plots the nodes searched to complete that depth on a logarithmic scale (24 at depth 2, 282,969 at depth 14) and the move preferred, which changes from d4 to e3, Nc3 and e4 before returning to d4. The line in blue is the principal variation at depth 14: 1.d4 Nf6 2.Nf3 d5 3.Nc3 e6 4.e3 Nc6 5.a3 Bd6 6.Bd3 O-O 7.O-O a6. Its `info` lines are recorded in [`docs/assets/readme/search-trace.json`](docs/assets/readme/search-trace.json).

## Engine highlights

- **Search.** Iterative deepening, principal variation search, transposition tables, aspiration windows, selective pruning, and search extensions.
- **Two evaluators.** Classical is the default. NNUE is optional and runs Empyrean I, the first network trained by this project, or another compatible Vex network. Both share the same search core.
- **JVM-native performance.** Bitboards, magic-bitboard sliding attacks, packed moves, incremental state updates, and optional Java Vector API acceleration for NNUE.
- **Parallel search.** Lazy SMP uses private board and search state for each worker and a shared transposition table.
- **Training and tuning.** A PyTorch NNUE pipeline and an offline Java optimizer for Classical evaluation.
- **Reproducible experiments.** Fixed-depth and fixed-node searches, regression suites, cross-language inference checks, profiling, and paired SPRT strength tests.
- **Interfaces.** Standard UCI for chess GUIs and a separate Spring Boot API for game state and analysis.

These highlights describe `develop`. The published [v0.9.0 release](https://github.com/coeusyk/chess-engine/releases/tag/v0.9.0) documents the features available in that build.

Vex implements established chess-programming techniques independently. See the [engine architecture overview](docs/architecture/ENGINE_OVERVIEW.md) for a walkthrough of how it selects a move.

## Choose an evaluator

- **Classical** is the default and works without external files. It scores material, placement, pawn structure, king safety, and other positional features, with different weights by game phase.
- **NNUE** is optional. It runs a Vex-format `.nnue` network with an integer forward pass: Empyrean I, or another compatible file. Add the Java Vector API module with `java --add-modules jdk.incubator.vector -jar <path-to-jar>` to enable vector processing on supported hardware. A scalar implementation is available.

An explicit NNUE request always fails closed: if the network named in `EvalFile` (or `--eval-file`) cannot be loaded, Vex reports the reason and exits with status 2 before any search, and it never plays Classical in its place. `StrictNnue` is still accepted so existing launchers keep working, and it no longer changes this; it only adds the same exit for an unknown `EvalType` value. Stockfish is an optional labeling and diagnostic reference for offline work. Playing or analyzing with Vex does not require it.

## Empyrean I

![How Empyrean I evaluates a position: the position, its 21 active inputs among 768, the two 256-value views, and the evaluation of +12.32 pawns for white.](docs/assets/readme/empyrean-forward.svg)

Empyrean I is the first neural network trained by this project and Vex's optional NNUE evaluator since v0.9.0. It has 768 inputs for each side, a 256-wide accumulator per side and one output (768 -> 256 x 2 -> 1), and was trained with the bullet trainer on evaluations from the Lichess evaluations database. The [network page](docs/architecture/research/nnue/empyrean-1.md) records its identity, training and costs.

The figure follows the network from a position to a score. The position is from game 3 of the match against Classical, before 27.Rh7+, with white to move. Each of the 768 inputs records that a piece of one type and colour stands on one square. The twelve small boards show where each kind of piece stands, and 21 inputs are on, one for each piece on the board.

Both accumulators read all 21 inputs. White's view reads the board as it stands. Black's view reads the same pieces with the board turned around and the colours swapped, so that each side sees its own pieces as "ours". Each view adds the learned weights of the active inputs into 256 values and clips them to the range 0 to 255; most of them are 0. A weighted sum of the two views gives the evaluation, +12.32 pawns for white. That is the score the engine itself reports for this position, and [`docs/architecture/empyrean/forward_pass.py`](docs/architecture/empyrean/forward_pass.py), which computes the figure from the released network, refuses any other.

During search a move changes only a few inputs, so the engine updates the two accumulators move by move instead of recomputing them.

### Use Empyrean I

Empyrean I is in [`networks/empyrean-1/`](networks/empyrean-1/README.md), with the float weights it was quantised from. A plain build leaves it out. A jar built with it carries the file as `nnue/empyrean-1.nnue`, under the jar's GPL-3.0 and `NOTICE`, and the build refuses any file whose SHA-256 is not `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`. From the repository root (the folder must be an absolute path):

```bash
mvn -pl engine-uci -am package -DskipTests -Dvex.networkDir="$PWD/networks/empyrean-1"
```

With such a jar, `EvalType` alone selects the network. Set it before `isready`:

```text
setoption name EvalType value NNUE
isready
```

The engine then prints `info string NNUE network loaded: vex-own-1`, the name stored inside the file, and the file's SHA-256 followed by `(bundled)`. To run another network, also set `EvalFile` to its absolute path. A jar built without `-Dvex.networkDir` has no network, so there `EvalType=NNUE` needs `EvalFile`.

### What Empyrean I costs

Empyrean I is an option, and Classical stays the default, because the network failed two of its registered qualification gates. The figures below were measured on the qualified jar and are explained in the [adoption recommendation](docs/engineering/investigations/2026-12-20-empyrean-1-adoption-recommendation.md).

- **Strength.** It scored 164 wins, 14 draws and 22 losses against Classical in 200 games at 20+0.2 on the same jar (+308 Elo, self-play). Against two other engines at 10+0.1 it scored 0.42 points per game more than v0.8.1's Classical. These are one-thread matches at short time controls, not a rating.
- **Missed mates.** It misses some short forced mates that Classical finds. In one recorded position its move gives up a forced mate in 3: Stockfish 19 scores the position after it 0.00 at depth 55. In another, Classical finds a mate in 2 and the network's move keeps only a mate in 5. Prefer Classical for mate finding and puzzle analysis.
- **Memory.** Each engine process uses about 53 MiB more at its peak, measured at `Hash` 64 with one thread. Every process that runs the network pays it, so a tournament or match with several engine processes at once pays it several times. On a machine with little free memory, use Classical or run fewer processes at once.
- **Speed.** It searches about 0.86 times as many nodes per second as Classical.
- **Failure.** A failed explicit request ends the engine with status 2 and never plays Classical in its place. A GUI shows that as the engine stopping, with the reason in an `info string` line.

## How the pieces fit

The UCI adapter builds a board from a position and its moves. The searcher explores legal replies at increasing depths, reuses positions and best-move hints from its transposition table, and calls Classical or NNUE to score positions that need a static evaluation. At a tactical leaf, quiescence search extends forcing play before trusting that score. The optional Lazy SMP helpers search separate board copies and share transposition-table information. The main search owns the returned move.

| Path | Role |
| --- | --- |
| [`engine-core`](engine-core/) | Chess rules, bitboard move generation, search, Classical evaluation and NNUE inference |
| [`engine-uci`](engine-uci/pom.xml) | Runnable UCI engine, search lifecycle, optional book and online tablebase adapter, benchmark entry points |
| [`chess-engine-api`](chess-engine-api/pom.xml) | Optional Spring Boot REST endpoints for game state and position analysis |
| [`engine-tuner`](engine-tuner/pom.xml) | Offline Texel tuning and validation of Classical evaluation parameters |
| [`trainer`](trainer/README.md) | Python data preparation, PyTorch training, checkpointing, quantization and export |
| [`tools`](tools/) and [`bench`](bench/) | Match orchestration, fixed-work benchmarks, diagnostics, and position corpora |

The [engine architecture overview](docs/architecture/ENGINE_OVERVIEW.md) follows one move through the system and links to the implementation. See the [NNUE and trainer architecture](docs/architecture/NNUE_TRAINER_ARCHITECTURE.md) and [architecture decisions](docs/adr/) for the design and wire contracts.

## How Vex is validated

Run the Java regression suite with `mvn clean test`. The [Backend CI workflow](.github/workflows/ci.yml) adds tooling tests, search regressions, and throughput checks on GitHub-hosted Ubuntu. The [Trainer CI workflow](.github/workflows/trainer-ci.yml) covers datasets, training and export, and Python-to-Java parity. The Java suite checks perft counts, legal play, state restoration, evaluation symmetry, NNUE parity, and UCI search behavior.

Correctness tests, fixed-depth or fixed-node performance checks, and playing-strength matches answer different questions. The [Phase 21 closure](docs/architecture/research/phase21-closure.md) records a paired Classical strength test and separate fixed-depth measurements, with the baseline, time control, and runner details. The [WSL2 qualification record](docs/engineering/investigations/2026-11-24-wsl2-operational-qualification.md) explains why throughput comparisons need a controlled host and matching configuration. A nodes-per-second figure or an outcome against one revision does not establish an absolute rating.

## Current limits

- Classical remains the default. Empyrean I is the first network with measured gains over Classical, and it is optional with the costs listed above. Its strength has been measured only with one thread and at short time controls. The decision for Empyrean I is final: it stays optional ([#537](https://github.com/coeusyk/chess-engine/issues/537)). A later network would need its own decision, under the [Synapse initiative](https://github.com/coeusyk/chess-engine/issues/405). The [NNUE strength assessment](docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md) explains why the earlier parity claim for older networks was withdrawn.
- Fixed-node searches at one thread are repeatable under identical fixed-work conditions and starting state. With active Lazy SMP helpers, the budget caps aggregate work and scheduling can change the result.
- NNUE training, net qualification, and Classical parameter tuning are offline workflows. Improvements on held-out labels or a benchmark need separate evidence before they support a playing-strength claim.

## Licence

Vex is distributed under the GNU General Public License, version 3 ([LICENSE](LICENSE)). The UCI jar also contains SLF4J (MIT, text in [licenses/](licenses/)) and Logback, whose copy in the jar is distributed under the GPL-3.0 as section 3 of its LGPL 2.1 allows. [NOTICE](NOTICE) lists both with their sources. The Empyrean I network (`empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`) is Copyright (c) 2026 Yash Karecha (coeusyk) and is distributed under the GNU General Public License, version 3, like Vex. The network, the float weights it was quantised from and the programs that trained it are part of this repository, and [NOTICE](NOTICE) lists them with the pinned data and trainer. Each release also carries the sources jars of SLF4J and Logback as `engine-uci-<version>-third-party-sources.zip`.

The artwork on this page and on the release pages is drawn by [`tools/readme_art.py`](tools/readme_art.py) and [`tools/release_card.py`](tools/release_card.py) from committed records, with lettering outlined from the Archivo and Gloock fonts (SIL Open Font License 1.1). Their authors and licences are in [`tools/release_card_assets/`](tools/release_card_assets/README.md) and [NOTICE](NOTICE).
