"""Operating characteristics of a capped SPRT on W/D/L with cutechess's normal-approximation LLR. usage: sprt_sim.py"""
import numpy as np
rng=np.random.default_rng(1)
p=lambda e:1/(1+10**(-e/400))
def sim(e0,e1,a,b,theta,draw,cap,n=4000,step=10):
    lo,hi=np.log(b/(1-a)),np.log((1-b)/a)
    s=p(theta); w=s-draw/2; l=1-w-draw
    k=cap//step
    W=np.zeros(n);D=np.zeros(n);L=np.zeros(n); dec=np.zeros(n,int); T=np.full(n,cap); live=np.ones(n,bool)
    s0,s1=p(e0),p(e1)
    for i in range(1,k+1):
        x=rng.multinomial(step,[w,draw,l],size=n)
        W+=x[:,0];D+=x[:,1];L+=x[:,2]; N=i*step
        m=(W+D/2)/N; v=(W+D/4)/N-m*m
        llr=N*(s1-s0)*(2*m-s0-s1)/(2*np.maximum(v,1e-9))
        ok=(W>0)&(L>0)&(D>0)
        up=live&ok&(llr>=hi); dn=live&ok&(llr<=lo)
        dec[up]=1;dec[dn]=-1;T[up|dn]=N; live&=~(up|dn)
        if not live.any(): break
    return (dec==1).mean(),(dec==-1).mean(),(dec==0).mean(),T.mean(),np.percentile(T,90)
for name,e0,e1,a in (("[0,10] a=b=0.025",0,10,.025),("[0,10] a=b=0.05",0,10,.05),("[0,5] a=b=0.05",0,5,.05),("[0,5] a=b=0.025",0,5,.025)):
    for draw in (0.33,0.42):
        for th in (-10,0,5,10,15,20):
            r=sim(e0,e1,a,a,th,draw,10000)
            print(f"{name} draw {draw} theta {th:>3}: accept {r[0]:.3f} reject {r[1]:.3f} inconclusive {r[2]:.3f} mean games {r[3]:.0f} p90 {r[4]:.0f}")
