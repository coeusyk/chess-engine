#!/bin/bash
# Runs one command in one of two shared slots at the lowest priority. Every engine process of the diagnosis goes through this.
# The pause at the end lets a waiting job take the slot before the next one of the same loop does.
d=$(dirname "$(readlink -f "$0")")/slots
while :; do for s in 1 2; do exec 9> "$d/$s"; if flock -n 9; then nice -n 19 ionice -c 3 "$@" 9>&-; r=$?; exec 9>&-; sleep 2; exit $r; fi; done; sleep 0.5; done
