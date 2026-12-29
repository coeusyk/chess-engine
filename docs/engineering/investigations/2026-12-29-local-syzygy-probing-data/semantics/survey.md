# Syzygy probing for Vex: implementation survey

Vex develop 7b347c2b, Java release 21 (`wt/a/pom.xml:23-24`), GPLv3. All findings below come from files
opened in this session. Nothing here was verified by running a prober (see "Not run").

## Short answer

No existing Java prober is good enough to adopt. The smallest maintainable option is a WDL+DTZ prober
of Vex's own in `engine-core`, translated from Fathom (MIT), checked differentially against
python-chess and the Fathom CLI. JNI to upstream Fathom is the fallback if pure Java is not a hard
requirement.

## Not run

No third-party Java prober was run. The session's permission check refused a harness that would have run Piazzolla against
python-chess, and JCB was not run for the same reason. What is said about both comes from reading and, for Piazzolla,
compiling the sources. The defects found that way already rule them out as dependencies.

## Piazzolla (github.com/mcoria/piazzolla @ 8dc5eb77, 2026-10-23, v1.1.4 on Maven Central)

Pure Java, WDL+DTZ, up to 7 pieces by constants (`SyzygyConstants.java` TB_PIECES=7; init registers
tables up to 6). 4,006 lines in the syzygy package including javadoc.

- License: `pom.xml:14-19` and README:161 say BSD 3-Clause. There is no LICENSE file (raw
  LICENSE and LICENSE.txt on main return 404) and no copyright notice in the sources. README:157 says
  "closely based on" de Man's Stockfish code, while the API names and layout are Fathom's
  (`Syzygy.java:49,152,160`). Stockfish is GPLv3 and Fathom is MIT with notice required, so BSD-only
  labelling is a provenance problem either way.
- Needs Java 25 (`pom.xml:39`). `MappedFile.java:6-7,42` uses java.lang.foreign; on JDK 21 that is
  preview (javac said so; class minor version 65535). Depends on gardel (and lombok at build time).
- Not thread safe: probe status lives in instance fields `success`, `score`, `dtz`
  (`SyzygyImp.java:55-57`), written by every probe including tb_probe_wdl (`:571`).
- Allocates on every probe: `new short[...]`, `new SyzygyPosition()` (`:574,582,656,661`), `new int[7]`
  in each table probe (`PieceAsymmetricWdl.java:72`), `new byte[]` and pointer clones in
  `PairsData.java:123,151,161`.
- A missing WDL table reads as a draw: `probe_table` returns 0 without clearing `success`
  (`SyzygyImp.java:700-704`). Fathom sets `*success = 0` (`tbprobe.c:1791-1794`).
- Missing DTZ file with WDL present: `BaseEntry.dtz` stays null (`BaseEntry.java:83-84`) and
  `probe_dtz` dereferences it (`:102`), so NPE.
- 16-bit DTZ maps broken: the map index is only built when `(flags & 16) == 0`
  (`PieceDtz.java:45`, same in PawnDtz), so the data pointer is not advanced past wide maps; the read
  then masks the 16-bit value with 0xFF (`PieceDtz.java:106`, `PawnDtz.java:127`). Compare
  `tbprobe.c:1620-1628,1893-1898`.
- `1 + data.read_uint8_t(0) & 0xFF` parses as `(1 + signed byte) & 0xFF`; wrong for length 255
  (`PieceDtz.java:48`, `PawnDtz.java:55`).
- `realNumBlocks + data.read_uint8_t(3)` adds a signed byte (`PairsData.java:39`); C adds uint8.
  `block << blockSize` is int arithmetic (`PairsData.java:123`), overflows past 2 GiB.
- No root ranking with repetition: only the old `tb_probe_root`, no equivalent of
  `root_probe_dtz(hasRepeated, useRule50)`.
- Tests: table tests are `*IntegrationTest` with hardcoded `D:\k8s_shared\syzygy` paths, excluded
  from surefire (`pom.xml:106-112`); CI runs `mvn -B package`, so no table is ever probed in CI.

## JCB (github.com/pepero-lover/JCB @ 4b917d14, 2026-11-28, v1.16.0, JitPack)

Pure Java 21 (`build.gradle:10-11`), a whole chess library with a Syzygy package (3,224 lines).

- MIT (`LICENSE`, pepero-lover only). README:51 says the prober is derived from Fathom, but Fathom's
  copyright lines are in neither LICENSE nor the syzygy sources.
- Good: immutable table records in ConcurrentHashMap (`SyzygyTablebase.java:51-52`), 1 GiB
  MappedByteBuffer windows without FFM (`SyzygyMappedFile.java`), wide DTZ maps parsed
  (`SyzygyDtzMapParser.java`), missing file throws.
- Tied to its own `Chessboard`/`MoveGenerator`.
- Allocates per node: move arrays (`SyzygyTablebase.java:575`), material String per table probe
  (`:651`), int[]/long[] in `SyzygyEncInfo.java:41,64`, `SyzygyFillSquares.java:78`,
  `SyzygyDecompressor.java:126`.
- `getWdlData` calls `probeDtz` for every non-drawn position (`:1147-1156`), so WDL needs DTZ files
  and is far too slow for interior nodes.
- En passant gap: `probeWdl` returns `max(bestCapture, table)` (`:634-636`). When the only legal
  moves are en passant captures that lose, the table scores the position without ep rights as
  stalemate, and JCB returns draw. Fathom has a special case for this ("Now handle the stalemate
  case" in probe_wdl). Found by reading, not run.
- Tests: 4 `@Test` methods, skipped when `D:/tablebases/syzygy/` is absent.

## Fathom (github.com/jdart1/Fathom @ c9c6fef, 2025-12-23)

- MIT, "Ronald de Man, basil00, Jon Dart" (`LICENSE`). Retain the notice.
- `tbprobe.c` 2,715 lines, `tbchess.c` 1,050, only about 176 lines of static tables (indices are
  computed in `init_indices`, `tbprobe.c:1245`). DTM code (probe_dtm_*, root_probe_dtm,
  tb_expand_mate) can be dropped.
- tb_probe_wdl thread safe (`tbprobe.h:205`), tb_probe_root not (`:271`). Lazy init under a mutex
  with acquire/release `ready` flag (`tbprobe.c:1803-1821`). Stack move arrays, no heap per probe.
- Root ranking with rule50 and repetition: `root_probe_dtz` (`tbprobe.c:2342` on), WDL fallback
  `root_probe_wdl`. 7-man (`TB_PIECES 7`).
- WDL API refuses rule50 != 0 and castling rights (`tbprobe.h:221-224`).

## Stockfish src/syzygy (@ 2d91746, 2026-12-28)

GPLv3 or later (header), so compatible with Vex. `tbprobe.cpp` 2,010 lines, tables computed at init,
bounds checks against corrupt files (`set_sizes(..., end)`), root ranking included, no DTM. Uses
Stockfish's Position and movegen. Good second reference when translating; MIT Fathom is the simpler
source because it is plain C with its own minimal bitboard movegen.

## JNI and FFM

- FFM: preview on release 21 (confirmed by javac above), so unusable without `--enable-preview`.
  Finalisation in JDK 22 is taken from the task text; openjdk.org is not reachable here.
- Own JNI shim over vendored upstream Fathom: least logic to own (Bagatur's shim is 46 lines), no
  Java-side allocation, WDL thread safe. Costs: a C toolchain, per-OS/arch binaries in the fat jar,
  temp-file extraction and `System.load`, release pipeline changes (CI and release are Java only,
  mostly ubuntu-latest). JDK 24+ native access warnings (JEP 472): UNVERIFIED here.
- ljgw/syzygy-bridge @ a9b0b92 (2019-02-04): MIT; 243 lines of Java; prebuilt 2019 `.so`/`.dll`
  (Ubuntu gcc 7.3) from a Fathom fork; log4j dependency; loads only from beside the jar, a `file:`
  classpath entry or java.library.path (`SyzygyBridge.java:45-52`), so not from inside a fat jar. No
  root ranking. Reject.
- Bagatur @ 75751752 (2026-06-29): JNI over vendored Fathom; EGTB/LICENSE is EPL 1.0, root LICENSE is
  EPL 2.0 (not usable in a GPLv3 jar without a secondary licence grant); its Java wrapper gives up on
  en passant (`SyzygyTBProbing.java:143-145,185-187`). Reject.
- DroidFish @ 06948d5: GPLv3+, Java is only a JNI front (`RtbProbe.java:28,83,90`). Nothing to port.

## Also checked, no Syzygy code at shallow HEAD

chess4j (only an XBoard comment), Serendipity, Calvin, chess22k, chesslib, chariot. GitHub and web
searches found no Scala or Kotlin prober. Other "Java + Syzygy" repos found (GoldonGao, tablebase-lab)
were not reviewed beyond a file listing.

## Integration facts for Vex

- `Board` is a8 = 0 (`Board.java` RANK_8 = 0xFF); Syzygy is a1 = 0: `Long.reverseBytes` per bitboard,
  ep square `^ 56`.
- Interior probe (`Searcher.java:1529-1533`) checks neither halfmove clock nor castling rights, so the
  prober must refuse both itself.
- `SyzygyProber` returns record objects and has only WIN/DRAW/LOSS, so cursed win and blessed loss
  must be mapped by the prober according to the 50-move option. `WDLResult.win()` allocates.
- Current docs: `SyzygyPath` is accepted and ignored (#524, `docs/ccrl-submission.md:53`).

## What the Java port must get right (the list the defects above teach)

Missing or unreadable table is a failure, never a draw. Probe status is per call or per thread.
Preallocated per-thread scratch. Long offsets and windowed MappedByteBuffer. Unsigned reads masked.
16-bit DTZ maps. EP stalemate case. Keep the MIT notice. Differential test over all 3 to 5 man
signatures with ep, plus a multi-thread run and an allocation assertion. 3 and 4 man tables alone
exercise neither wide maps nor cursed results (my 8,600 sample had WDL values -2, 0, 2 only).
