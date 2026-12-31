#!/bin/bash
# mutate.sh : the four tests against four wrong versions of the change, each has to be caught
cd /dev/null 2>/dev/null; cd "$1"; L="$2"; S=engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java; cp $S $L/S.keep
echo "== the change"; $L/t1.sh $PWD OldScoresAtBareKingRootTest | grep -v "Time elapsed"
mut() { python3 - "$1" "$2" <<'P'
import sys
p='engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java'; s=open(p,newline='').read(); a,b=sys.argv[1:3]; assert s.count(a)==1,(s.count(a),a); open(p,'w',newline='').write(s.replace(a,b))
P
echo "== mutation: $3"; $L/t1.sh $PWD OldScoresAtBareKingRootTest | grep -v "Time elapsed"; cp $L/S.keep $S; }
mut '!(bareKingRoot && TranspositionTable.depthOf(ttData) > effectiveDepth' '!(TranspositionTable.depthOf(ttData) > effectiveDepth' "at every root"
mut '
                        && transpositionTable.isFromEarlierSearch(ttData));' ');' "for entries of the running search as well"
mut 'bareKingRoot && TranspositionTable.depthOf(ttData) > effectiveDepth' 'bareKingRoot' "whatever the depth"
mut 'int ttMoveInt = ttHit ? ' 'int ttMoveInt = ttScoreUsable ? ' "without the old move"
mut 'bareKingRoot = (board' 'bareKingRoot = bareKingRoot || (board' "decided once and kept"
sed -i 's/return ageOf(currentGeneration, (byte) (data \& 0xFF)) != 0;/return currentGeneration > (byte) (data \& 0xFF);/' engine-core/src/main/java/coeusyk/game/chess/core/search/TranspositionTable.java; echo "== mutation: signed comparison of the generation"; $L/t1.sh $PWD OldScoresAtBareKingRootTest | grep -v "Time elapsed"; git checkout -q -- engine-core/src/main/java/coeusyk/game/chess/core/search/TranspositionTable.java
