F='3k4/8/3K4/3B4/8/8/1r6/4R3 b - - 0 1'
for c in old new "new --off mate_verify" "new --off late_quiet_static" "new --off cont_hist" "new --off late_quiet_static,cont_hist" "new --off mate_verify,late_quiet_static,cont_hist" a417664c fc9ab02f f71e0f20; do
  echo "== $c"; ./run.sh $PY12 lab.py search "$F" $c --net --nodes ${NODES:-40000000} 2>/dev/null | awk -v from=12 -f itertrace.awk
done
