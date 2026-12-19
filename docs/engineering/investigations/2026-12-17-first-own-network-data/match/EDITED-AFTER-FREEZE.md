# Edited after the freeze

On 2026-12-20, after the match, the name of a desktop application was replaced with a neutral description in two files of this folder: `decision-record-frozen.md` (the host row and the sentence after the table) and a comment in `wait-and-launch.sh`. No rule, setting, command or result changed.

`FROZEN.sha256` still lists the hashes of the files as they were frozen before the first game, so `sha256sum -c FROZEN.sha256` reports these two files as changed. Every other listed file that is kept in this folder still matches; the rest of the list (jars, network, tools) was not copied here.
