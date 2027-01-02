# ![Vex: an independently engineered chess engine, written in Java.](docs/assets/readme/vex-hero.svg)

<sub>The figure is a real search of the starting position: nodes per depth and the preferred move ([raw output](docs/assets/readme/search-trace.json)).</sub>

Vex is a UCI chess engine written in Java, with its own search, a neural network trained by this project and a hand-written evaluation.

**[Download Vex v0.10.0](https://github.com/coeusyk/chess-engine/releases/tag/v0.10.0)** | [Quick start](#quick-start) | [Evaluators](#empyrean-i-or-classical) | [Documentation](#documentation)

## Quick start

You need Java 21 and `engine-uci-0.10.0.jar` from the release. In a chess GUI, add a UCI engine with the program `java` and these arguments:

```text
-jar "/absolute/path/to/engine-uci-0.10.0.jar"
```

Or try it in a terminal. Start `java -jar engine-uci-0.10.0.jar`, then type:

```text
uci
isready
position startpos
go movetime 1000
```

Vex answers with its analysis and a `bestmove`. `uci` lists every option, such as `Hash`, `Threads` and `MultiPV`.

**Development version.** With JDK 21 and Maven, from the repository root:

```bash
mvn -pl engine-uci -am package -DskipTests
java -jar engine-uci/target/engine-uci-0.10.0.jar
```

The build puts [Empyrean I](networks/empyrean-1/README.md) into the jar and checks it.

## What it does

- **Search:** iterative deepening with principal variation search, a transposition table and selective pruning, on one or more threads.
- **Evaluation:** the neural network Empyrean I by default, or the hand-written Classical.
- **Analysis:** multiple lines, searches for a mate, and limits by time, depth or nodes.
- **Openings and endings:** Polyglot books and Syzygy tablebases, both off by default. Tables are read from local files or asked online, for the moves at the root and not inside the search.
- **REST API:** an optional [Spring Boot service](chess-engine-api/) for game state and analysis, with Classical.
- **Research tools:** tuning, network training and paired engine matches, all in this repository.

## Empyrean I or Classical

Vex has two evaluators in the same jar. **Empyrean I, a neural network, is the default from v0.11.0 on.** v0.9.0 and v0.10.0 contain it too and start with Classical.

| | Empyrean I (default) | Classical |
| --- | --- | --- |
| Type | Neural network | Hand-written, tuned |
| Match, 196 games at 5+0.05, plain `java -jar` | **130 wins**, 25 draws | 41 wins |
| Match, 100 games at 60+0.6, four threads, vector module | **88 wins**, 8 draws | 4 wins |
| Peak memory, one thread | 9 MiB more in a plain start, 73 MiB more with the vector module | Reference |
| 1,500 forced mates in 2 to 6 | 1,478 solved | 1,468 solved |

The matches played the two evaluators of the v0.10.0 jar against each other on one machine. They give no absolute rating. Each evaluator misses some mates that the other one finds. In one known position Empyrean I gives up a mate in 3 that Classical plays ([#533](https://github.com/coeusyk/chess-engine/issues/533)). The records of the [matches](docs/engineering/investigations/2027-01-01-empyrean-default-matches-results/README.md) and of [mates and memory](docs/engineering/investigations/2027-01-01-default-network-assessment-results/README.md) have every measurement and its limits.

**Choose Classical** with the option `EvalType`, in the engine settings of the GUI or with `setoption name EvalType value Classical`.

**More speed.** Java's vector module makes Empyrean I about twice as fast and takes more memory, as the table shows. Classical does not use it. Put it in front of `-jar`:

```text
--add-modules jdk.incubator.vector -jar "/absolute/path/to/engine-uci.jar"
```

**Updating from v0.10.0 or older.** Some GUIs save every option of an engine and go on sending `EvalType` = `Classical` after the jar is replaced. If Vex does not report `NNUE network loaded` in the engine output, set `EvalType` to `NNUE` or add the engine again. A path left in `EvalFile` is used now as well, because that option belongs to the default evaluator. Clear it to play with the network in the jar.

![How Empyrean I evaluates a position: the position, its 21 active inputs among 768, the two 256-value views, and the evaluation of +12.32 pawns for white.](docs/assets/readme/empyrean-forward.svg)

<sub>One evaluation, [computed from the released network](docs/architecture/empyrean/forward_pass.py). The [network page](docs/architecture/research/nnue/empyrean-1.md) covers its training.</sub>

## Documentation

| Topic | Start here |
| --- | --- |
| Architecture | [How Vex finds a move](docs/architecture/ENGINE_OVERVIEW.md), [NNUE and trainer](docs/architecture/NNUE_TRAINER_ARCHITECTURE.md), [decisions](docs/adr/) |
| Research | [Search development](docs/engineering/search-development.md), [investigations](docs/engineering/investigations/) |
| Validation | [Strength testing policy](docs/engineering/strength-testing-policy.md), [performance gates](docs/engineering/performance-regression-gates.md), [CI](.github/workflows/ci.yml) |
| Changes | [Changelog](CHANGELOG.md), [releases](https://github.com/coeusyk/chess-engine/releases) |

## Licence

Vex and Empyrean I are licensed under the [GPL-3.0](LICENSE). [NOTICE](NOTICE) lists third-party software, fonts and artwork.
