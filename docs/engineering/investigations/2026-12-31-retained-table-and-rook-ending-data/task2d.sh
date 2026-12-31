T="-Ddiag.tables=$PWD/tables"
./var.sh progress "-Ddiag.progress=2 $T" tt3 kbbk 1 40 20; ./var.sh progressclear "-Ddiag.progress=2 $T -Ddiag.old=clear" tt3 kbbk 1 40 20
