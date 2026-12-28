# What each signal adds to (depth, index, improving) on the late quiet records that the static rule (#588) does not skip.
# Usage: zcat records-classical.csv.gz | awk -f surv.awk
# Cell frequency models, two folds by the parity of the root key, pseudocount 5 toward the training half rate.
BEGIN{FS=","}
{d=$2+0; m=$3+0; s=$9+0; r=int(1+log(d)*log(m+1)/1.7); if(r<1)r=1; if(!$5)r++; left=d-1-r; if(left<0)left=0; if($10!=0 && s+40*left<=0){SN++; SK+=$20; N++; K+=$20; next}
 N++; K+=$20; y=$20+0; f=substr($1,length($1),1)%2
 c0=(d<=4?d:(d<=7?5:8))" "(m<=5?4:(m<=8?6:(m<=15?9:16)))" "$5
 h=$6+$7+$8; c=$18+0
 k[1]=c0; k[2]=c0" "(s<=-40?1:(s<=0?2:(s<=40?3:(s<=120?4:5)))); k[3]=c0" "$17 $15; k[4]=c0" "(h<0?1:(h>0?2:0)); k[5]=c0" "(c<=-200?1:(c<=-100?2:(c<=-40?3:(c<=0?4:(c<=40?5:6))))); k[6]=c0" "$10
 for(i=1;i<=6;i++){n[i,f,k[i]]++; q[i,f,k[i]]+=y}; tn[f]++; tk[f]+=y}
END{printf "skip set %d of %d (%.1f%%), raises %d of %d\n",SN,N,100*SN/N,SK,K
 for(a in n){split(a,x,SUBSEP); i=x[1]; f=x[2]; c=x[3]; p0=tk[1-f]/tn[1-f]; p=(q[i,1-f,c]+5*p0)/(n[i,1-f,c]+5); L[i]+= -q[a]*log(p)-(n[a]-q[a])*log(1-p)}
 split("base static board history value_after_move node_type",nm," "); for(i=2;i<=6;i++) printf "records left %s/base %.3f\n",nm[i],L[i]/L[1]}
