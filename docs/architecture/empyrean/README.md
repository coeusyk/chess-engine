# Empyrean visual record

This folder holds the visual record of the Empyrean network work: a research deck, a system architecture diagram, a benchmark report and a roadmap. Every number in it comes from a committed record. The records are named in the benchmark report (section "Records and hashes", with SHA-256 values) and in `records.manifest.json`. Records are as of 2026-12-18.

Classical remains the default evaluator. Empyrean I is a research result. The production qualification on develop failed its registered gates and the three approved matches were not played, so none of these files states an Elo figure for a production build, and none states strength against another engine. The three reliability investigations that followed the qualification are finished and are shown as kind (e), record-only measurements. The experiments they propose have not been run and wait for the owner. Exact KPK on the network score was tried and neither variant goes to production.

## Files

| File | What it is |
|---|---|
| `empyrean-research-and-results.pdf` | The deck, 19 slides at 1280 by 720, printed from `deck/empyrean-research-and-results.html` with headless Chromium. |
| `architecture.svg` | System architecture, hand authored. Offline GPU training on the left, the Java CPU run time on the right. The bundled-network loader is shown as an item of an unmerged branch, not on develop. Exact KPK on the network score is not drawn: it was tried and not taken to production. |
| `roadmap.svg` | Completed research, the active milestone `Empyrean: Ascension` with its five issues, and future research that is not committed. Generated from `roadmap.json`. |
| `benchmark-report.html` | Self-contained report (no script, no external request) with the figures below, a table view under each, the status board, the record hashes and an index of every number with its record and location. |
| `figures/*.svg` | The figures of the report, one file each. |
| `records.manifest.json` | SHA-256 of every record read, every hand-written source and every generated file, and the details of the PDF print. |
| `build.py` | The generator. Standard library only. |
| `deck/slides.html`, `deck/deck.css` | Deck source. Numbers are `{{key}}` placeholders resolved by `build.py`. |
| `roadmap.json` | Roadmap source. |

## Five kinds of evidence

Every figure and every slide carrying a number is labelled with one of five kinds, and the kinds are never combined.

* (a) Leorik feasibility: a borrowed, re-encoded network in the v0.8.1 jar against Classical.
* (b) Empyrean I training and offline gates: one run, scored without games.
* (c) Empyrean I against Classical in self-play: 400 games at 5+0.05 with the v0.8.1 jar. A gain over Vex's own evaluator, not strength against other engines.
* (d) Production qualification on develop: failed gates, no match played.
* (e) Reliability investigations: static scores and traces from the unchanged develop jar that explain failures of (d). No behaviour change, no experiment run, no match. The proposed experiments wait for the owner.

## Figures

![Why a network: error removed](figures/fig-f0-why.svg)

![Leorik feasibility match](figures/fig-f1a-leorik.svg)

![Offline error](figures/fig-f3a-offline-error.svg)

![Training curve](figures/fig-f4-training-curve.svg)

![Empyrean I against Classical](figures/fig-f1c-empyrean.svg)

![Missed mates](figures/fig-f6-missed-mates.svg)

![Bare-king endings](figures/fig-f9-mop-up.svg)

![Short mates](figures/fig-f10-short-mates.svg)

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
