#!/bin/bash
# Two single-threaded processes at nice 10: the production search, and the same search without its selective rules.
W="$1"; CPS=$(cat "$2"); cd "$W" || exit 1
run(){ nice -n 10 java "$1" --add-modules jdk.incubator.vector -Xmx1g -cp "h/dev:dev/cls:$CPS" SearchDump fens.txt "$2" 7 100000 "$3" > "$2.log" 2>&1; }
run -Dx=1 out/full.tsv 4,6,8,10 &
run -Dvex.off=nmp,rfp,razoring,futility,lmp,lmr,see_prune out/unpruned.tsv 4,6 &
wait
wc -l out/full.tsv out/unpruned.tsv
