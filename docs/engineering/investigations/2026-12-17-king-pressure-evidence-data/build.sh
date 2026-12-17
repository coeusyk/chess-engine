#!/bin/bash
# Compile engine-core of fixed commits into separate class folders. Repository is only read.
set -e
W="$1"; CPS=$(cat "$2"); REPO="$3"
while read -r name rev; do
  d="$W/$name"; rm -rf "$d"; mkdir -p "$d/src" "$d/cls"
  git -C "$REPO" archive "$rev" engine-core/src/main | tar -x -C "$d/src"
  cp -r "$d/src/engine-core/src/main/resources/." "$d/cls/" 2>/dev/null || true
  find "$d/src" -name '*.java' ! -name module-info.java > "$d/files"
  javac --add-modules jdk.incubator.vector -nowarn -proc:none -cp "$CPS" -d "$d/cls" @"$d/files" 2> "$d/javac.log" || { tail -5 "$d/javac.log"; echo "FAIL $name"; exit 1; }
  echo "$name $(git -C "$REPO" rev-parse --short "$rev") ok"
done <<EOF
dev bdc77be7
b51 51a56af
c475 7c1570dc
c472 a5cbf855
c470 fd7cd042
b469 ee36fa88
c469 59df3347
b386 00971b24
c386 9cae03a6
EOF
