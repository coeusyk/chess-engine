---
name: Vex release card
description: A fixed editorial frame for each release (wordmark, headline, one measured result), with one accent colour and one piece of real engineering artwork per release.
colors:
  page: "#eeefeb"
  ink: "#111111"
  ink-secondary: "#4a4c44"
  rule: "#b9bcb3"
  accent-v0-9-0: "#1f3fbf"
  accent-v0-10-0: "#1b6b45"
  board-light: "#f8f8f5"
  board-dark: "#d2d5cd"
typography:
  wordmark:
    fontFamily: "Archivo, sans-serif"
    fontSize: "30px"
    fontWeight: 900
    letterSpacing: "0.06em"
  headline:
    fontFamily: "Gloock, serif"
    fontSize: "90px to 150px, fit to the text column"
    fontWeight: 400
  statement:
    fontFamily: "Archivo, sans-serif"
    fontSize: "36px"
    fontWeight: 600
    lineHeight: "42px"
  context:
    fontFamily: "Archivo, sans-serif"
    fontSize: "18px"
    fontWeight: 500
  result-numeral:
    fontFamily: "Gloock, serif"
    fontSize: "108px"
    fontWeight: 400
  result-unit:
    fontFamily: "Archivo, sans-serif"
    fontSize: "34px"
    fontWeight: 650
  result-basis:
    fontFamily: "Archivo, sans-serif"
    fontSize: "26px"
    fontWeight: 550
  result-evidence:
    fontFamily: "Archivo, sans-serif"
    fontSize: "24px"
    fontWeight: 450
  limit:
    fontFamily: "Archivo, sans-serif"
    fontSize: "20px"
    fontWeight: 500
    lineHeight: "26px"
  plate-wordmark:
    fontFamily: "Archivo, sans-serif"
    fontSize: "84px"
    fontWeight: 900
    letterSpacing: "0.06em"
  plate-statement:
    fontFamily: "Gloock, serif"
    fontSize: "36px"
    fontWeight: 400
    lineHeight: "44px"
  plate-subline:
    fontFamily: "Archivo, sans-serif"
    fontSize: "23px"
    fontWeight: 500
    lineHeight: "32px"
  plate-figure-label:
    fontFamily: "Archivo, sans-serif"
    fontSize: "24px"
    fontWeight: 650
spacing:
  page-margin: "64px"
  column-width: "592px"
  column-gutter: "64px"
  art-gap: "16px"
  plate-width: "1040px"
  plate-margin: "48px"
components:
  masthead-rule:
    backgroundColor: "{colors.ink}"
    height: "2px"
    width: "592px"
  result-numeral:
    textColor: "{colors.accent-v0-9-0}"
    typography: "{typography.result-numeral}"
  limit-line:
    textColor: "{colors.ink-secondary}"
    typography: "{typography.limit}"
  artwork-frame:
    backgroundColor: "{colors.page}"
    width: "496px"
    height: "560px"
---

# Design System: Vex release card

## Overview

**Creative North Star: "The Lab Plate"**

A release card is one plate from a lab notebook: a printed headline, one measured number with its method written underneath, and a specimen drawn from the release's own data. The frame is the same every release, so cards read as one series. Only the accent and the specimen change, and the specimen is always a rendering of something committed in the repository.

The tone is flat, quiet and evidential. There is no depth, no gradient and no glow. Hierarchy comes from size and weight alone, with colour reserved for the single number the release stands on. The card is a 1280 by 640 SVG on an opaque warm-grey page, so it reads the same on GitHub's light and dark themes.

**Key Characteristics:**
- Fixed frame, per-release accent and artwork.
- One lead result per card; everything else is quieter than it.
- Every letter is an outlined path (no fonts load on GitHub), copy is plain keyboard ASCII, and output is deterministic from JSON.
- Alt text lives in the SVG title element and restates the headline, the result with its basis, the limits and what the artwork shows.

## Colors

A warm-grey page, near-black ink, a muted secondary ink, one hairline grey, and exactly one saturated accent per release.

### Primary
- **Release Accent** (`accent-v0-9-0`, #1f3fbf, cobalt for v0.9.0): the lead numeral, its sign and unit, and the positive end of the artwork's colour ramp. Chosen per release in the card JSON; the generator refuses any accent below 4.5:1 contrast on the page.

### Neutral
- **Page** (#eeefeb): the opaque card background; also the zero point of artwork ramps.
- **Ink** (#111111): wordmark, masthead rule, headline, statement, basis, and the negative end of artwork ramps.
- **Secondary Ink** (#4a4c44): date, context line, evidence line, limit lines, artwork labels.
- **Rule** (#b9bcb3): hairline frames around artwork tiles.
- **Board Light and Board Dark** (#f8f8f5, #d2d5cd): chessboard square tints, used only by documentation figures that draw a board (the forward-pass figure), not by the card frame.

### Named Rules
**The One Accent Rule.** The accent appears on the lead result and in the artwork ramp, nowhere else. A second saturated colour does not enter the card.

**The Contrast Floor Rule.** A release accent must reach 4.5:1 against the page. The check is in the generator, which rejects a failing colour.

## Typography

**Display Font:** Gloock (serif), for the headline and the lead numeral only.
**Body Font:** Archivo (variable weight and width), for everything else.

**Character:** a high-contrast serif for the two things the card announces, set against a plain, sturdy grotesque for every claim and caveat. The wordmark uses Archivo at its heaviest and widest.

### Hierarchy
- **Wordmark** (Archivo 900, width 125, 30px, tracking 0.06em): VEX, beside the version in Archivo 500 at 22px and a 2px vertical bar.
- **Headline** (Gloock, 90px to 150px, fit to the 592px column): the release name. Text that would need less than 90px is refused.
- **Statement** (Archivo 600, 36px, 42px leading): one or two lines.
- **Context** (Archivo 500, 18px, secondary ink): one line, may shrink to 14px.
- **Lead result:** sign in Archivo 500 at 67px, numeral in Gloock 108px, unit in Archivo 650 at 34px, all in the accent. Basis in Archivo 550 at 26px, evidence in Archivo 450 at 24px (floor 20px) in secondary ink.
- **Limits** (Archivo 500, 20px, secondary ink, floor 18px): one or two lines.
- **Artwork label** (Archivo 650, 13px, uppercase, tracking 0.08em, secondary ink).
- **Plate wordmark** (Archivo 900, width 125, 84px, tracking 0.06em): the card's wordmark scaled in proportion, project plates only.
- **Plate statement** (Gloock, 36px, 44px leading): three lines, project hero only.
- **Plate sub-line** (Archivo 500, 23px, 32px leading, secondary ink): two lines under the statement.
- **Plate figure label** (Archivo, 24px): move labels in the hero figure in their own case, weight 650 in ink where the preferred move changes and 450 in secondary ink where it repeats, the final row in the accent.
- **Stage caption** (Archivo, two lines): a 24px weight 650 title in ink over a 23px weight 450 line in secondary ink, under each stage of the Empyrean figure.

### Named Rules
**The Refuse-Don't-Shrink Rule.** Each line has a size floor. Copy that does not fit above its floor is a rendering error and the copy is shortened.

**The Two Voices Rule.** Gloock is used for the headline and the lead numeral and for nothing else. On project plates it also sets the hero statement, the plate's one announcement.

## Layout

A fixed 1280 by 640 canvas in two zones. The text column runs 64px to 656px (592px wide) with a 64px gutter to the artwork box (720,40 to 1216,600; 496 by 560px). Left to right is the same every release, top to bottom in the column: masthead (baseline 66, 2px rule 20px below), headline (baseline 204), statement (baselines 256 and 298), context (340), lead result (baseline 456) with basis and evidence 42px and 74px below, limits from baseline 574 at 26px steps.

The evidence hierarchy is fixed: one lead result with its basis and interval, then quieter limits below it. Space, not boxes, separates the groups. Nothing is repeated in a grid of equal tiles on the text side.

## Elevation & Depth

Flat. No shadows, gradients, glows or blur. Depth is not conveyed at all; separation uses one 2px ink rule under the masthead and 1px Rule-coloured frames around artwork tiles.

## Shapes

Square and axis-aligned. Corners are unrounded. The masthead mark is a 22px square outlined in 2px ink with two filled diagonal quarters, a quiet reference to a chessboard. Artwork is built from square cells in a gridded tile (14px cells, 16px gaps for the weights kind).

## Components

### Masthead
Mark, VEX wordmark, a 2px vertical bar and the version at left; the ISO date right-aligned in secondary ink; a 2px ink rule across the column beneath.

### Lead Result
Sign, numeral and unit on one baseline in the accent, with basis (ink) and evidence (secondary ink) stacked beneath. The basis states what the number is measured against; the evidence states the interval and the games or runs behind it.

### Limits
One or two plain sentences in secondary ink. They state cost and weakness at a glance, never decorated.

### Artwork
The artwork is per release and deliberately not standardized. Each release shows something real from its own engineering (a chess position, a search tree, network weights, a performance plot) drawn from committed data. Each kind is one drawing function registered in the ARTWORK table of `tools/release_card.py`, taking the card's artwork spec and the accent and returning SVG elements inside the artwork box.

The first kind, `weights`, draws one to three rows of one to four 8 by 8 tiles. Each tile is one hidden neuron's 64 weights for one piece plane, laid out as a board. Zero is the page colour, positive weights run to the accent, negative to ink, and each tile is scaled to 70 percent of its own largest absolute weight, with a checksum of the network verified before drawing. Rows carry an uppercase label and the neuron numbers, so the selection is auditable.

The second kind, `pairs`, draws the 1,000 openings of one match as a grid of 40 by 25 squares. Each opening was played with both colours, and its square shows the points of the new version: both games won in the accent, both lost in ink, level on the page colour. The squares are sorted, and a key below the grid carries the five counts, which give the result on the card.

## Surface Families: Project Plates

The system has two surface families. Release cards (1280 by 640, one per release) are described above. Project plates are the README's surface: 1040px wide, drawn by `tools/readme_art.py` (which reuses the lettering and colours of `tools/release_card.py`) into `docs/assets/readme/`, on the same opaque page ground so one file reads on GitHub light and dark. Plates name no version and no evaluator, and change only when their recorded data changes. The cobalt of the v0.9.0 card is the plates' accent, and the One Accent Rule applies unchanged.

### Project Hero (`vex-hero.svg`)
Text left, figure right, 48px margin. The VEX lockup (mark plus wordmark, 84px) scales from the card's 22px mark and 30px wordmark in proportion. Beneath it sit a three-line Gloock statement at 36px and two Archivo sub-lines at 23px. The figure is real engine output: the iterative-deepening trace read from the committed `docs/assets/readme/search-trace.json`, one row per depth on a logarithmic node axis (10 to 1,000,000), moves in bold where the preferred move changes, and the final principal variation in the accent. The figure heading is a 15px uppercase label, the one piece of plate text below the 23px floor, and a one-line caption in the README repeats what it says. The three labelled axis ticks (10, 1,000 and 100,000) are 20px.

### Empyrean Figure (`empyrean-forward.svg`)
A sub-identity of the network inside the project system: one evaluation read left to right in four stages hung on one horizontal axis, joined by plain secondary-ink connectors that follow the real data paths: an arrow from the position to the inputs, a fork from the inputs to both views (each view reads every input), and a join from both views into the evaluation. No other connections are drawn. The stages are a real position (a 200px board of the cburnett pieces), its 768 inputs as twelve 40px boards (white's pieces above, black's below, each marked with its piece, the 21 active squares filled in ink), the two 256-value accumulators after the clipped ReLU as 16 by 16 grids of 8px cells labelled "White's view" and "Black's view" in words, shaded linearly from the page colour at 0 to ink at 255 with a legend beneath, and the evaluation in the accent, Gloock numerals with an Archivo sign. Every value is computed from the released network by `docs/architecture/empyrean/forward_pass.py`, which refuses a score that differs from the engine's. Each stage has a two-line caption. The row composition answers the hero's text-left, figure-right layout instead of repeating it. The H1 learned-geometry tiles stay a release-card artwork and are not used on project plates, where they need too much explanation.

### Phone-Legibility Rule
GitHub shows README images at about 358px on a phone, which scales a 1040px plate to about a third. The text a reader needs at that width (statement, sub-lines, move labels, stage captions and the principal variation) is therefore at least 23px on the canvas, axis numbers at least 20px, and the generator refuses a principal variation under 23px. Anything smaller is repeated in the README text. This rule set the 1040px width.

### Native Markdown Rule
Functional content (installation, commands, configuration, navigation) is always native Markdown and never an image. The H1 hero carries short alt text. The full description of a figure is in its SVG title, and the README adds one caption line with a link to the record behind it. It does not retell the figure.

## Do's and Don'ts

### Do:
- **Do** keep the wordmark, masthead, typography, palette, column geometry and evidence hierarchy identical across releases.
- **Do** give every number its basis, and state relative match Elo as a difference against a named opponent, never as an absolute rating.
- **Do** show failed gates as failed, in the limits line, in plain words.
- **Do** make the artwork from committed data, name how its items were selected, and keep it to what the data shows.
- **Do** write copy in plain keyboard ASCII and keep the alt text in the SVG title, complete enough to replace the picture.
- **Do** render from the JSON with `tools/release_card.py` so the same card always produces the same bytes.

### Don't:
- **Don't** use gradients, glows, glassmorphism, shadows or decorative blur.
- **Don't** add a row of identical KPI cards or anything with a dashboard look.
- **Don't** draw an invented diagram or an illustration that implies more than its data shows.
- **Don't** add a second accent colour or a second lead result.
- **Don't** shrink text below its floor to make copy fit, or add copy beyond the statement, context, result and one or two limits.
- **Don't** use text elements, scripts, external references or non-ASCII characters in the card.
