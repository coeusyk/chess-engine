# Syzygy test tables

Three piece tables and KPvKP, for `SyzygyProbeTest`. They are Syzygy tables made with Ronald de Man's generator
(https://github.com/syzygy1/tb), and these copies come from the test data of python-chess
(https://github.com/niklasf/python-chess, `data/syzygy/regular/`).

That repository lists the checksums of the official tables (`checksums/wdl345.txt` and `checksums/dtz345.txt`, printed by
`tbcheck --print`). KBvK, KNvK and KPvKP are equal to them. KPvK, KQvK and KRvK are not: python-chess ships another
build of these three, which `tbcheck` accepts as intact.

`expected.txt` holds the values python-chess computes from these tables, one `FEN|wdl|dtz` per line, with `-` for a DTZ
that needs a table that is not here. It was written by

    python3 generate_expected.py expected.txt 50 1 .

`wide/KPvKP.rtbz` is KPvKP.rtbz with its 8 bit distance maps rewritten as 16 bit maps, because no table of five pieces or
fewer has such a map. The entries are the same. The script is `decoder/widen.py` in the data folder of
`docs/engineering/investigations/2026-12-29-local-syzygy-probing.md`.

SHA-256:

```
bc0d8ab3560de9038460f0e8f61e3b7efd3e3d0327d19ae0387c0da7ddeb244d  KBvK.rtbw
6246c8a5c643eec9d4758d55ed843e31cc28a9b82a6f630c1c950d8b7755975b  KBvK.rtbz
9d3518b12df3d2006441df758bce31e961346e70a11920aaad75c647003bb6e7  KNvK.rtbw
0e49a0f2810a131c32fc14872e83044aa9810ce2c86df071851512077291fc25  KNvK.rtbz
63ad9e15cd0f5e91e42e6f669a9f6116ae9f9eabd85757e9fb28d2be6074aed9  KPvK.rtbw
f2469f063c9b5748b7b8a0e33d65e41be2090c397b4bcbedbeedbc5ff301b596  KPvK.rtbz
6d21860e47a91d00841ccf63a657dc09b78f602e0ec005f925470e2449e1ae05  KPvKP.rtbw
2967707c971ec847c5ef3fe6f1934166aeb10c8cc151a1ae9d7c922c5aed1fc3  KPvKP.rtbz
45c453e5113a714bd4ece1cb5ba78cf5d21dd8b06f89708675d164fbe9bd3b53  KQvK.rtbw
ad20819e947f38bf06865a888dbde488ee4a34d2aa64b5727e1882313b1273a3  KQvK.rtbz
37f8601644113dc83be9822913d6ecf75e5c8b7eeb11b7689c38a3ff986d2a48  KRvK.rtbw
9ce83c0f6204fcca761c4203a4644ad2993462749fa39ac27815a29dee740b20  KRvK.rtbz
6d67615710f9d43447f6e98a43a8e3854d710f320caf04ee1a98355b6670026e  wide/KPvKP.rtbz
```
