---
version: 1
slug: "docs-releases-v0-9-0-card-svg"
primary_target: "docs/releases/v0.9.0-card.svg"
related_targets: ["tools/release_card.py", "docs/releases/v0.9.0-card.json"]
---

Scope: the release card, a 1280x640 SVG image at the top of each GitHub release page. Mode: Persuade.
Audience: chess-engine enthusiasts, engine developers and testers, and technically sophisticated portfolio visitors, equally.
Job: in one glance, know what this release is and why it matters; the evidence lives in the release notes.
Constraints: rendered by GitHub as an image, so no fonts, scripts or requests (all type outlined); ASCII; readable on GitHub light and dark themes at about 880 px desktop and 358 px phone widths; deterministic rendering from a JSON spec; the release workflow names the release from the card title.

## Direction contract

THESIS: Prove, don't claim. Each card's artwork is drawn from the release's own material. For v0.9.0 it is twelve learned weight slices of the released Empyrean I network, read from the network file, beside a large serif headline.

OWN-WORLD: Off-white page #eeefeb, ink #111111, secondary ink #4a4c44, one release accent (cobalt #1f3fbf for v0.9.0). Gloock for headline and lead numerals; Archivo for wordmark, statement and evidence. Weight tiles on a diverging scale from ink through the page to the accent, framed by hairline rules; 2 px ink rules in the masthead; no gradients, glows or cards.

STORY: The visitor learns that Empyrean I is Vex's first independently trained neural evaluator, sees +308 Elo with its interval and basis, and sees that it is optional with a memory cost and a known tactical weakness.

FIRST VIEWPORT: Masthead (VEX wordmark, version, date, 2 px rule) over the text column on the left: the headline in large serif, a two-line statement, a one-line caption for the artwork, then +308 in the accent with Elo, basis and interval, then two lines of limits in secondary ink. The artwork fills a 496 x 560 box on the right.

FORM: Contemporary editorial layout, direction B2 (text column left, artwork right), chosen from three concepts (seed key 08d94416). Hero H1, learned geometry, chosen over the annotated game position and a forward-pass diagram.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
