# Vex

Vex is an independently developed Java 21 chess engine with its own move generator, search, Classical evaluation, and neural network inference. You can play or analyze with it through a UCI chess GUI, or build on the separate Spring Boot API. The repository also includes the tools used to tune evaluation, train networks, and run controlled engine matches.

## Engine highlights

- **Search.** Iterative deepening, principal variation search, transposition tables, aspiration windows, selective pruning, and search extensions.
- **Two evaluators.** The default Classical evaluator and experimental NNUE share the same search core. NNUE loads a compatible Vex network.
- **JVM-native performance.** Bitboards, magic-bitboard sliding attacks, packed moves, incremental state updates, and optional Java Vector API acceleration for NNUE.
- **Parallel search.** Lazy SMP uses private board and search state for each worker and a shared transposition table.
- **Training and tuning.** A PyTorch NNUE pipeline and an offline Java optimizer for Classical evaluation.
- **Reproducible experiments.** Fixed-depth and fixed-node searches, regression suites, cross-language inference checks, profiling, and paired SPRT strength tests.
- **Interfaces.** Standard UCI for chess GUIs and a separate Spring Boot API for game state and analysis.

These highlights describe `develop`. The published [v0.8.1 release](https://github.com/coeusyk/chess-engine/releases/tag/v0.8.1) documents the features available in that build.

Vex implements established chess-programming techniques independently. See the [engine architecture overview](docs/architecture/ENGINE_OVERVIEW.md) for a walkthrough of how it selects a move.

## Build and run

Install a **JDK 21** and **Apache Maven**, then run from the repository root. The [parent POM](pom.xml) sets the Java target, and the [UCI POM](engine-uci/pom.xml) packages a runnable JAR with its dependencies.

**Linux**

```bash
mvn -pl engine-uci -am package -DskipTests
java -jar engine-uci/target/engine-uci-0.8.1.jar
```

**Windows PowerShell**

```powershell
mvn -pl engine-uci -am package -DskipTests
java -jar .\engine-uci\target\engine-uci-0.8.1.jar
```

These JAR paths apply to the current development version. For the published `0.8.1` release, use `engine-uci-0.8.1.jar` from the [release assets](https://github.com/coeusyk/chess-engine/releases/tag/v0.8.1).

### Use Vex over UCI

In a GUI such as Cute Chess, register `java` as the program and `-jar "/absolute/path/to/engine-uci-0.8.1.jar"` as its arguments. At a terminal, type these commands into the running engine:

```text
uci
isready
position startpos moves e2e4 e7e5
go depth 6
```

Wait for `uciok` after `uci` and `readyok` after `isready`. The search can emit `info` lines with its score, depth and principal variation, then returns `bestmove`. Try `go nodes 10000` for a work limit, `go movetime 1000` for a one-second request, or `go infinite` followed by `stop`. Send `quit` to exit. The engine also accepts clock controls, `searchmoves`, and pondering commands. `go mate` is not implemented.

Send `uci` for the full option list. `Hash` sizes the transposition table, `MultiPV` requests multiple candidate lines, `Threads` enables Lazy SMP above one thread when cores are available, and `MoveOverhead` reserves time for move delivery. The optional Polyglot opening book and online Syzygy probing are disabled by default.

### Choose an evaluator

- **Classical** is the default and works without external files. It scores material, placement, pawn structure, king safety, and other positional features, with different weights by game phase.
- **NNUE** uses a compatible Vex-format `.nnue` file and an integer forward pass. Add the Java Vector API module with `java --add-modules jdk.incubator.vector -jar <path-to-jar>` to enable vector processing on supported hardware. A scalar implementation is available.

For a session that must use NNUE, set these options before `isready`:

```text
setoption name EvalFile value /absolute/path/to/network.nnue
setoption name EvalType value NNUE
setoption name StrictNnue value true
isready
```

An explicit NNUE request always fails closed: if the network named in `EvalFile` (or `--eval-file`) cannot be loaded, Vex reports the reason and exits with status 2 before any search, and it never plays Classical in its place. `StrictNnue` is still accepted so existing launchers keep working, and it no longer changes this; it only adds the same exit for an unknown `EvalType` value. A successful load reports the network UUID. Stockfish is an optional labeling and diagnostic reference for offline work. Playing or analyzing with Vex does not require it.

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

- Classical remains the default. The [NNUE strength assessment](docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md) explains why the historical parity claim was withdrawn. Vex has no established competitive NNUE network.
- Fixed-node searches at one thread are repeatable under identical fixed-work conditions and starting state. With active Lazy SMP helpers, the budget caps aggregate work and scheduling can change the result.
- NNUE training, net qualification, and Classical parameter tuning are offline workflows. Improvements on held-out labels or a benchmark need separate evidence before they support a playing-strength claim.
