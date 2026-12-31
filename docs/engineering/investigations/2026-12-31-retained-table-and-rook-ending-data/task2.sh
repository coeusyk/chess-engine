v() { ./var.sh "$1" "$2" tt kbbk 1 40 20; }
if [ $1 = a ]; then
./var.sh new "" new kbbkp 1 40 6; ./var.sh fix "" fix kbbkp 1 40 6
v base ""; v clear "-Ddiag.old=clear"; v nocut "-Ddiag.old=nocut"; v deeper "-Ddiag.old=deeper"; v noupper "-Ddiag.old=noupper"; v near2 "-Ddiag.near=2"; v replace "-Ddiag.old=replace"; v visited "-Ddiag.old=visited"
else
./var.sh old "" old kbbkp 1 40 6
v progress "-Ddiag.progress=2 $T"; v progressclear "-Ddiag.progress=2 $T -Ddiag.old=clear"
v nomove "-Ddiag.old=nomove"; v noroot "-Ddiag.old=noroot"; v noexact "-Ddiag.old=noexact"; v nolower "-Ddiag.old=nolower"; v shallow "-Ddiag.old=shallow"; v far3 "-Ddiag.far=3"; v maxage1 "-Ddiag.maxage=1"; v clearhist "-Ddiag.old=clearhist"
fi
