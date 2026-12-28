# Applies the condition of the static late quiet rule (#588) to the late quiet records of d2-search-redesign and
# compares, on all records and on the records the rule leaves, what the static value and the node type add.
# Usage: zcat records-classical.csv.gz | awk -f skip.awk
# Cell frequency models, two folds by the parity of the root key, log loss as a ratio to (depth, index, improving).
BEGIN{FS=","}
{d=$2+0; m=$3+0; imp=$5+0; s=$9+0; pv=($10==0); y=$20+0
 r=int(1+log(d)*log(m+1)/1.7); if(r<1)r=1; if(!imp)r++
 left=d-1-r; if(left<0)left=0
 skip=(!pv && s+40*left<=0)
 db=(d<=4)?d:(d<=7?5:8); mb=(m<=5)?4:(m<=8?6:(m<=15?9:16))
 sb=(s<=-200)?1:(s<=-100?2:(s<=-40?3:(s<=0?4:(s<=40?5:6))))
 f=substr($1,length($1),1)%2
 N++; K+=y; if(skip){SN++; SK+=y}
 c0=db" "mb" "imp; c1=c0" "sb; c2=c0" "$10
 for(set=0;set<2;set++){ if(set==1 && skip)continue
  n0[set,f,c0]++; k0[set,f,c0]+=y; n1[set,f,c1]++; k1[set,f,c1]+=y; n2[set,f,c2]++; k2[set,f,c2]+=y; tn[set,f]++; tk[set,f]+=y }
 if(!skip){bn[sb]++; bk[sb]+=y}
}
function loss(N_,K_,pre,   a,x,f,c,p,tot,p0){tot=0; for(a in N_){split(a,x,SUBSEP); if(x[1]!=pre)continue; f=x[2]; c=x[3]; p0=tk[pre,1-f]/tn[pre,1-f]; p=(K_[pre,1-f,c]+5*p0)/(N_[pre,1-f,c]+5); tot+= -K_[a]*log(p)-(N_[a]-K_[a])*log(1-p)}; return tot}
END{printf "records %d raises %d; in the skip set %d (%.1f%%), raises there %d (%.1f%%)\n",N,K,SN,100*SN/N,SK,100*SK/K
 for(set=0;set<2;set++){a=loss(n0,k0,set); printf "%s: static/base %.3f  nodetype/base %.3f\n",(set?"records the rule leaves":"all records"),loss(n1,k1,set)/a,loss(n2,k2,set)/a}
 for(i=1;i<=6;i++) printf "left, static bucket %d: n %d raise %.3f%%\n",i,bn[i],bn[i]?100*bk[i]/bn[i]:0
}
