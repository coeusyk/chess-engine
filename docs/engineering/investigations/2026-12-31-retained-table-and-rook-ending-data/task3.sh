#!/bin/bash
# task3.sh LANE PRIMARYFLAGS VARIANTFLAGS : the held-out sets, seed 101. Labels: candidate, fix, clear, primary, variant.
cd "$(dirname "$0")"; . ../release-0100/env.sh; export PY12
all() { ./var.sh $1 "$2" $3 kbbk 101 160 20; ./var.sh $1 "$2" $3 kqk 101 60 12; ./var.sh $1 "$2" $3 krk 101 60 16; ./var.sh $1 "$2" $3 kbnk 101 40 30; }
if [ $1 = 1 ]; then all primary "$2" tt3; all fix "" fix; ./var.sh old "" old kbbk 101 40 20
else all variant "$3" tt3; all candidate "" new; all clear "-Ddiag.bare=true -Ddiag.old=clear" tt3; fi
