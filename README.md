# ![Vex: an independently engineered chess engine, written in Java.](docs/assets/readme/vex-hero.svg)

<sub>The figure is a real search of the starting position: nodes per depth and the preferred move ([raw output](docs/assets/readme/search-trace.json)).</sub>

Vex is a UCI chess engine written in Java, with its own search, a hand-written evaluation and an optional neural network trained by this project.

**[Download Vex v0.10.0](https://github.com/coeusyk/chess-engine/releases/tag/v0.10.0)** | [Quick start](#quick-start) | [Evaluators](#classical-or-empyrean-i) | [Documentation](#documentation)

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

This build has no network inside. [Adding Empyrean I](networks/empyrean-1/README.md) takes one more argument.

## What it does

- **Search:** iterative deepening with principal variation search, a transposition table and selective pruning, on one or more threads.
- **Evaluation:** Classical by default, or the neural network Empyrean I.
- **Analysis:** multiple lines, searches for a mate, and limits by time, depth or nodes.
- **Openings and endings:** Polyglot books and Syzygy tablebases, both off by default. Tables are read from local files or asked online, for the moves at the root and not inside the search.
- **REST API:** an optional [Spring Boot service](chess-engine-api/) for game state and analysis.
- **Research tools:** tuning, network training and paired engine matches, all in this repository.

## Classical or Empyrean I

| | Classical (default) | Empyrean I |
| --- | --- | --- |
| Type | Hand-written, tuned | Neural network |
| Match, 200 games | 22 wins | **164 wins**, 14 draws |
| Nodes per second | Reference | About 0.86 times |
| Peak memory | Reference | About 70 MiB more per process |
| Short forced mates | **More reliable** | Misses some, and lost a win in one test position |
| Choose it for | Mate finding, little memory | Stronger play |

The match pitted the two evaluators of the same jar against each other at 20+0.2 with one thread: +308 Elo for Empyrean I, with a 95 percent interval of +251 to +383. The figure is relative to Classical and gives no absolute rating. The match and the speed were measured with v0.9.0, the memory with v0.10.0. Longer time controls and more threads were not measured. Empyrean I is optional because it failed two of its qualification gates, on short mates and on memory. The [adoption recommendation](docs/engineering/investigations/2026-12-20-empyrean-1-adoption-recommendation.md) has every measurement.

The release jar contains Empyrean I. To use it, set the option `EvalType` to `NNUE`, and start Java with `--add-modules jdk.incubator.vector` to enable vector acceleration.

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
