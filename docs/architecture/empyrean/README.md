# Empyrean visual record

This folder holds the visual record of the Empyrean network work: a research deck, a system architecture diagram, a benchmark report and a roadmap. Every number in it comes from a committed record. The records are named in the benchmark report (section "Records and hashes", with SHA-256 values) and in `records.manifest.json`. Records are as of 2026-12-20, except the roadmap and the text marked with a later date, which are as of 2026-12-23.

**Later change, 2027-01-02:** Empyrean I is the default evaluator from v0.11.0 on (`dev-entries/phase-26.md`). The files of this folder and the text below show the state of their own dates, when Classical was the default.

Classical remains the default evaluator. Empyrean I is released as an optional evaluator in Vex v0.9.0 (published 2026-12-20, tag on master commit `d6e7c94d`, release jar `engine-uci-0.9.0.jar` with the network bundled at `nnue/empyrean-1.nnue`), selected with `EvalType=NNUE`. The production qualification on develop failed its registered gates and no match was played on develop, so none of these files states an Elo figure for a production build on develop or for the released jar. The three reliability investigations that followed the qualification are finished and are shown as kind (e), record-only measurements. The fixes that followed are shown as kind (f): simple mates, KPK and the endgame assessment pass on the candidates, the tactical gate still fails and the step 4 peak-memory rule fails for candidate C and for the V8 candidate (+53.3 MiB against a limit of 30.52 MiB, where C measured +104.4 in the same session). The V8 candidate was then measured in three matches, shown as kind (g) in two parts that are never combined: (g1) self-play against Classical on the same jar, which was void by its frozen evaluator check and is accepted through a documented protocol deviation, and (g2) matches against chess22k 1.14 and Carballo 1.8, paired with the published v0.8.1 baselines. Those matches are informational and waive no failed gate. Self-play Elo is relative to Vex's own evaluator and is not strength against other engines. The tactical gate and the peak-memory rule failed as registered and stay failed. On 2026-12-20 the owner chose option B (an optional evaluator with Classical as the default), accepted the +53.3 MiB peak-memory cost for optional use as a product trade-off without passing the rule, and accepted `mates-60` and `src-3` as known practical tactical weaknesses for optional use only. The proposed replacement tactical thresholds were not approved. The production pull request #541 was merged into develop as `ea4ea189`, the match harness evaluator check #543 as `af49ef2b` and the distribution pull request #544 as `a2955e28`, and #534 (simple mates, KPK and endgame assessment rules) was closed as completed. The weights are GPL-3.0 like Vex, and the network and `raw.bin` (its float weights) are in `networks/empyrean-1/`. A verified copy of the recovery folder is on a second physical NVMe drive of the same machine, which protects against one drive failing and not against losing the machine, so an off-machine copy remains recommended. On 2026-12-21 the milestone `Empyrean: Ascension` was closed as the completed first generation, with limitations. #537 is decided for Empyrean I: it stays optional and Classical stays the default, and the gates for a default did not pass. #535 is closed on the release, with the memory rule still failed. #533, the tactical weakness, is not resolved and stays open under Synapse (#405), outside the milestone. The throughput phase (#545) and the successor data research (#546) are finished. In #562 the network `s512_base` was accepted against Empyrean I. In #563 a smaller network with another output head was rejected against `s512_base`. In #575 `h512_s8_a`, which has the width of `s512_base` and that output head, was accepted against it and is the research incumbent, not a released network.

## Files

| File | What it is |
|---|---|
| `empyrean-research-and-results.pdf` | The deck, 24 slides at 1280 by 720, printed from `deck/empyrean-research-and-results.html` with headless Chromium. |
| `architecture.svg` | System architecture, hand authored. Offline GPU training on the left, the Java CPU run time on the right. The bundled-network loader and the hand-over of KPK and bare-king endings to Classical's evaluator are shown as items on develop and in the v0.9.0 release jar. |
| `roadmap.svg` | Completed research, the completed milestone `Empyrean: Ascension` with its issues, the work of Phase 25 under Synapse, concluded on 2026-12-23, and future research that is not committed. Generated from `roadmap.json`. |
| `benchmark-report.html` | Self-contained report (no script, no external request) with the figures below, a table view under each, the status board, the record hashes and an index of every number with its record and location. |
| `figures/*.svg` | The figures of the report, one file each. |
| `records.manifest.json` | SHA-256 of every record read, every hand-written source and every generated file, and the details of the PDF print. |
| `build.py` | The generator. Standard library only. |
| `deck/slides.html`, `deck/deck.css` | Deck source. Numbers are `{{key}}` placeholders resolved by `build.py`. |
| `roadmap.json` | Roadmap source. |
| `forward-pass.svg`, `forward_pass.py` | One position through Empyrean I, from its pieces to the network's evaluation (section "One position through the network"). Generated by `forward_pass.py` from the released network, outside `build.py` and its manifest. |

## Seven kinds of evidence

Every figure and every slide carrying a number is labelled with one of seven kinds, and the kinds are never combined.

* (a) Leorik feasibility: a borrowed, re-encoded network in the v0.8.1 jar against Classical.
* (b) Empyrean I training and offline gates: one run, scored without games.
* (c) Empyrean I against Classical in self-play: 400 games at 5+0.05 with the v0.8.1 jar. A gain over Vex's own evaluator, not strength against other engines.
* (d) Production qualification on develop: failed gates, no match played on develop.
* (e) Reliability investigations: static scores and traces from the unchanged develop jar that explain failures of (d). No behaviour change, no match.
* (f) Reliability fixes on unmerged branches: the registered gates re-run on two candidate builds, and step 4 (speed and memory) run for the first time and again for the V8 candidate. Two gates fail, the tactical gate and the peak-memory rule. No match was played on candidates A and C, so this is not playing strength.
* (g) Competitive measurements of the integrated V8 candidate (commit `e5db07c7`, bundled jar `aa49aa65...`), in two parts that are never combined. (g1) self-play against Classical on the same jar, 200 games at 20+0.2: relative to Vex's own evaluator, not strength against other engines; void by its frozen check and accepted through a documented protocol deviation. (g2) external matches against chess22k 1.14 and Carballo 1.8, 100 games each at 10+0.1, with the score and interval per opponent, the v0.8.1 Classical baseline beside it, and the registered paired difference per opening. Not a rating, and no failed gate is waived.

## Figures

![Why a network: error removed](figures/fig-f0-why.svg)

![Leorik feasibility match](figures/fig-f1a-leorik.svg)

![Offline error](figures/fig-f3a-offline-error.svg)

![Training curve](figures/fig-f4-training-curve.svg)

![Empyrean I against Classical](figures/fig-f1c-empyrean.svg)

![Missed mates](figures/fig-f6-missed-mates.svg)

![Bare-king endings](figures/fig-f9-mop-up.svg)

![Short mates](figures/fig-f10-short-mates.svg)

![Gates after the reliability fixes](figures/fig-f11-fix-gates.svg)

![Counts behind the gates](figures/fig-f12-fix-counts.svg)

![Memory after V8](figures/fig-f13-memory-v8.svg)

![V8 against Classical on the same jar, kind g1](figures/fig-g1-internal.svg)

![External matches, kind g2](figures/fig-g2-external.svg)

## One position through the network

![One position through Empyrean I](forward-pass.svg)

The position is game 3 of the internal match, before 27.Rh7+, with white (Empyrean I) to move. Each line joins a piece to its input among the 768 seen from white's side: twelve 8 by 8 planes, the side's own pawn to king and then the opponent's, 21 of them active. The bars are the 256 hidden values of the white and black accumulators after the clipped ReLU (0 to 255; most are clipped to 0). The evaluation, +12.32 pawns for white, is computed from the network file with the engine's integer arithmetic and equals the `eval` output of the v0.9.0 jar for this position (+1232 cp). The generator refuses to write the figure if the two differ.

```
python docs/architecture/empyrean/forward_pass.py   # needs fontTools and uharfbuzz, as tools/release_card.py
```

## Regenerating and checking

```
python build.py                     # regenerate every generated file
python build.py --check             # fail if a record hash or a generated file differs from the manifest
python build.py --update-manifest   # accept changed records, rewrite the manifest hashes
python build.py --pdf --chromium <path to a Chromium or Chrome binary>   # print the PDF (or set VEX_CHROMIUM)
python build.py --evidence          # print the table of numbers with record and location
```

The generator refuses to run when a record differs from the manifest, so a number cannot drift from its record unnoticed. The figures, the report and the roadmap are reproduced byte for byte. The PDF is printed by the host's Chromium and is not byte-reproducible: reprinting it, even on the same machine, can give different bytes (the PDF carries a creation time and the browser's own layout and font handling). `--check` therefore does not compare PDF bytes. The manifest pins instead the SHA-256 of the deck HTML the PDF was printed from, the page count and the Chromium version string, and `--check` verifies that the deck HTML regenerates byte for byte and that its hash matches the pinned one. Printing again with `--pdf` and updating the manifest records the new PDF.

Fonts are DejaVu Sans and DejaVu Sans Mono, with common system fallbacks. Nothing is downloaded.
