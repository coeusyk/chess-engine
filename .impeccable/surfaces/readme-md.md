---
version: 1
slug: "readme-md"
primary_target: "README.md"
related_targets: ["docs/assets/readme/vex-hero.svg","docs/assets/readme/empyrean-forward.svg","tools/readme_art.py"]
---

Scope: the repository README, the GitHub front page of Vex. Mode: Read, with a project hero.
Audience: chess-engine enthusiasts, engine developers and testers, and technically sophisticated portfolio visitors, equally.
Job: know what Vex is in one glance, then build and run it within the first screen of text; everything functional stays native Markdown.
Constraints: GitHub renders images only (SVG outlined, no fonts or requests); opaque plates so one file reads on light and dark themes; readable at desktop (about 880 px) and phone (about 358 px) widths; the hero names no version or evaluator and is redrawn only when the recorded trace's claim changes.

## Direction contract

THESIS: Show the engine thinking. The hero is a scientific figure of Vex's own iterative deepening from the starting position, refusing the badge row and the screenshot of terminal output.

OWN-WORLD: The release system's page #eeefeb, ink #111111, secondary ink #4a4c44, cobalt #1f3fbf; VEX lockup; Gloock for the statement and numerals, Archivo for labels; hairline rules, log-scale axis, no gradients, cards or glows.

STORY: The visitor sees an engine that searches deeper and deeper and settles on a line, learns it is an independently engineered Java engine, and finds build and run directly below. Further down, one evaluation by Empyrean I shows how its network turns a position into a score.

FIRST VIEWPORT: Plate 1040 wide: VEX lockup and a three-line Gloock statement on the left; on the right thirteen depth rows on a logarithmic node axis, each ending in the move preferred at that depth, the final row and its full principal variation in cobalt. Below the plate, a contents line, then Build and run.

FORM: Search trace, dealt structure index 4 (lead), locked with the owner's steer; seed key a80a07a7. Empyrean I gets a separate four-stage figure further down (position, inputs, two accumulators, evaluation), which replaced a row of learned weight tiles the owner rejected as ambiguous.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
