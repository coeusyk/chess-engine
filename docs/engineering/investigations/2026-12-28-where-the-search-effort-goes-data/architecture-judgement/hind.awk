# How often the two hindsight conditions of Stockfish 17.1 would fire on the late quiet records the static rule (#588) leaves.
# Usage: zcat records-classical.csv.gz | awk -f hind.awk
# $9 is the node's static value minus alpha, $18 is minus the child's raw evaluation minus alpha.
# Child no worse than the parent thought: $18 >= $9. Worse by more than 188 cp: $9 - $18 > 188.
BEGIN{FS=","}
{d=$2+0; m=$3+0; s=$9+0; c=$18+0; r=int(1+log(d)*log(m+1)/1.7); if(r<1)r=1; if(!$5)r++; left=d-1-r; if(left<0)left=0; if($10!=0 && s+40*left<=0)next
 N++; K+=$20; rd=d-1-r; if(rd<1)rd=1
 if(r>=3 && c>=s){A++; AK+=$20}
 if(s-c>188){B++; BK+=$20; if(rd>=2)B2++}
 if(rd<2)LOW++}
END{printf "records left %d; reduced depth 1: %.1f%%\n",N,100*LOW/N; printf "deeper condition (reduction 3 or more, child no worse): %.1f%%, raise %.2f%% (all left %.2f%%)\n",100*A/N,A?100*AK/A:0,100*K/N; printf "shallower condition (worse by >188): %.1f%%, with reduced depth 2 or more: %.1f%%, raises there %d of %d\n",100*B/N,100*B2/N,BK,K}
