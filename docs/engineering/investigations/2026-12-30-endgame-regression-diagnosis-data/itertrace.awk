/^info/{d=s=n=p="";for(i=1;i<=NF;i++){if($i=="depth")d=$(i+1);if($i=="score")s=$(i+1)" "$(i+2);if($i=="nodes")n=$(i+1);if($i=="pv")p=$(i+1)" "$(i+2)" "$(i+3)" "$(i+4)};if(d>=from)printf "  d%s %s n%.2fM %s\n",d,s,n/1e6,p}
/^best/{print "  "$0}
