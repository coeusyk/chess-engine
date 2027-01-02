#!/usr/bin/env bash
# Starts a built engine-uci jar the ways a user does and checks which evaluator answers.
#   bash tools/check_uci_jar.sh JAR NETWORK_SHA256
# In a plain `java -jar` and with the vector module: the default is NNUE, it loads exactly the bundled network NETWORK_SHA256 and plays a move.
# EvalType=Classical plays without a network. Used by ci.yml (Linux and Windows) and release.yml.
set -euo pipefail
JAR=$1 SHA=$2
[[ "$SHA" =~ ^[0-9a-f]{64}$ ]] || { echo "FAIL: '$SHA' is no SHA-256" >&2; exit 1; }

# The pause lets the engine search before quit ends it.
session() { { printf '%s\n' "${@:2}"; sleep 4; echo quit; } | timeout 60s java $1 -jar "$JAR" 2>&1 | tr -d '\r'; }

for MODULE in "" "--add-modules jdk.incubator.vector"; do
  HOW="java${MODULE:+ $MODULE} -jar"
  fail() { printf '%s\n' "$OUT" "FAIL ($HOW): $*" >&2; exit 1; }
  has() { grep -Fxq -- "$1" <<< "$OUT" || fail "no line '$1'"; }

  OUT="$(session "$MODULE" uci isready 'position startpos' 'go depth 6')" || fail "the engine ended with an error"
  for LINE in uciok readyok 'option name EvalType type combo default NNUE var Classical var NNUE' "info string NNUE network sha256 $SHA (bundled)"; do has "$LINE"; done
  grep -qE '^bestmove [a-h][1-8][a-h][1-8]' <<< "$OUT" || fail "no move from the default evaluator"
  # The engine says so when it runs without the module. That tells the two starts apart.
  if grep -q 'NNUE runs without the vector module' <<< "$OUT"; then SLOW=1; else SLOW=0; fi
  [[ "$SLOW" == "$([[ -z "$MODULE" ]] && echo 1 || echo 0)" ]] || fail "the vector module is not in the state this start asks for"

  OUT="$(session "$MODULE" uci 'setoption name EvalType value Classical' isready 'position startpos' 'go depth 6')" || fail "Classical ended with an error"
  has readyok
  grep -qE '^bestmove [a-h][1-8][a-h][1-8]' <<< "$OUT" || fail "no move from Classical"
  if grep -q 'info string NNUE' <<< "$OUT"; then fail "Classical touched a network"; fi
  echo "ok: $HOW, NNUE by default and Classical on request"
done
