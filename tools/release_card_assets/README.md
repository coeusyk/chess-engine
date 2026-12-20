# Release card assets

Third-party assets used by `tools/release_card.py` (release cards) and `docs/architecture/empyrean/forward_pass.py` (the forward-pass figure). None of them is part of an engine jar.

| Files | Work | Author | Licence |
|---|---|---|---|
| `fonts/Archivo-ascii.ttf` | Archivo, variable (weight and width axes) | The Archivo Project Authors, https://github.com/Omnibus-Type/Archivo | SIL Open Font License 1.1, `fonts/OFL-Archivo.txt` |
| `fonts/Gloock-ascii.ttf` | Gloock | The Gloock Project Authors, https://github.com/duartp/gloock | SIL Open Font License 1.1, `fonts/OFL-Gloock.txt` |
| `pieces/*.svg` | cburnett chess pieces, as distributed by lichess (https://github.com/lichess-org/lila, `public/piece/cburnett`) | Colin M.L. Burnett | GNU GPL version 2 or later; used here under version 3, like Vex (`LICENSE`) |

## Changes

- Both fonts are subset to printable ASCII (U+0020 to U+007E) with fontTools, keeping their variation axes and the `kern`, `liga` and `calt` features:
  `pyftsubset <font> --unicodes=U+0020-007E --layout-features=kern,liga,calt`.
  Neither font declares a Reserved Font Name, so the subsets keep their names.
- Each piece file carries `style="color-scheme:light only"` on its root element. The drawings are unchanged.

The generated SVGs contain glyph outlines and piece drawings, never the font files themselves. Each SVG names its sources in a comment.
