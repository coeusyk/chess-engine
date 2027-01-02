# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Two audiences in equal measure. Chess-engine people: enthusiasts who run engines in UCI GUIs, rating-list testers, and other engine developers deciding whether a release is worth testing. Technically sophisticated portfolio visitors reading the project as engineering work. Both mostly meet Vex on GitHub: the repository page and the release pages, where a release card is the first thing shown.

## Product Purpose

Vex is a chess engine written in Java that speaks the UCI protocol. It runs in any UCI GUI or match runner. Releases are shipped as one runnable jar. Success is a stronger, well-understood engine whose every release claim is backed by recorded evidence.

## Positioning

Vex is built end to end in-house: its search, its tuning pipeline, and since v0.9.0 its own trained neural evaluator, Empyrean I, which it trained on its own pipeline and validated in matches. It is an independently engineered engine with serious research behind it.

## Operating Context

Used through UCI: the engine is driven by GUIs (Cute Chess and others) and match runners. Strength is measured by SPRT and fixed-game matches against earlier Vex versions and external engines (for v0.9.0: chess22k and Carballo). The research is recorded in the repository: dev-entries/, docs/engineering/investigations/, docs/architecture/.

## Capabilities and Constraints

- Empyrean I, a neural network, is the default evaluator from v0.11.0 on and is bundled in every jar. Classical (hand-crafted) is selected with `EvalType=Classical`. In v0.9.0 and v0.10.0 Classical was the default.
- Empyrean I architecture, factual: 768 inputs per side to 256, two perspectives to 1 output, clipped ReLU, incrementally updated accumulators. Trained offline on a GPU with the bullet trainer; run on the CPU in Java.
- Release automation: `tools/release_card.py` renders a release card from `docs/releases/vX.Y.Z-card.json`; the release workflow names the release "Vex vX.Y.Z <em dash> <title>" from the card. The card is shown on GitHub as an image, so it cannot load fonts or make requests.
- Licence: GPL-3.0 for Vex and for the Empyrean I weights.

## Brand Commitments

- Name: Vex. Network family: Empyrean (Empyrean I is the first generation). Release naming: "Vex vX.Y.Z <em dash> <theme>".
- No logo or mark exists yet; a simple wordmark may be introduced.
- Measured honesty is a non-negotiable communication principle: every number carries its basis; relative match Elo is never presented as an absolute rating; failed gates are never presented as passed.
- Release visuals must read well on GitHub's light and dark themes and read as chess at a glance.
- Release cards carry only a few figures, without detail dumps.

## Evidence on Hand

v0.9.0 (Empyrean I), from the release body and its records:
- Internal integrated candidate against Classical: +308 Elo, 200 head-to-head games at 20+0.2, one thread, 95 percent interval +251 to +383 (protocol deviation documented).
- External: +0.4225 points per game over v0.8.1's Classical against chess22k and Carballo at 10+0.1.
- Cost: about +53.3 MiB peak memory per engine process; the registered memory gate failed.
- Known weakness: some short mates are missed (mates-60, src-3); the registered tactical gate failed.
No testimonials, users, ratings-list entries or press exist; none may be invented.

## Product Principles

1. Evidence before claims: show a number only with its basis.
2. Built, not borrowed: the identity is independent engineering and research.
3. The default stays conservative: new components ship opt-in until they pass their gates.
4. Each release has its own story, told inside one recognizable Vex system.
