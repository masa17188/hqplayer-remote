"""Air: a little more of what the record itself has between about 10 and 18 kHz, mostly at the sides; nothing is made up.
It steps aside for s-sounds, for the moment something is struck, in very quiet places, and while only steady hiss is there. No delay; every control value comes from complete pieces of music and is reached one piece later."""
import math,functools
import numpy as np
from care import bpf,fast
from stage import SIB,NEAR,LN
HF=128; QD=4; BAND=(13400.,1.15); TOP=8.; MID=.35; HIT=(6.,8.); REL=.3; SEG=32; NEW=(20,.85,1.6,100.)     # one look at the spectrum takes so many control steps (23 ms); new hiss: so many looks, evenness, steadiness (power), dB per second at which the floor then rises
@functools.lru_cache(16)
def tables(fs,n):
    H=int(fs*.003)+64; N=fast(H+n); f=np.fft.rfftfreq(N,1/fs)
    def cut(R): h=np.fft.irfft(R,N); h[H:]=0; return np.fft.rfft(h)
    m=math.sqrt(NEAR[0]*NEAR[1]); return H,N,cut(bpf(f,*BAND,fs)**2),cut(bpf(f,*SIB,fs)),cut(bpf(f,m,m/(NEAR[1]-NEAR[0]),fs))
@functools.lru_cache(8)
def look(fs): N=SEG*HF; e=np.searchsorted(np.fft.rfftfreq(N,1/fs),np.arange(10000.,18001.,1000.)); return np.hanning(N),e[:-1],int(e[-1])
class Air:
    def __init__(s): s.fs=0; s.trace=None; s.reset()
    def reset(s): s.h=np.zeros((2,0)); s.d=0.; s.gr=0.; s.q=[1e-12]*7+[0.,1.,0.,1e-12]; s.b=[0.,0,[]]; s.w=np.zeros((2,SEG*HF)); s.sn=0; s.sp=0.; s.sg=[]; s.to=0.; s.g=[0.,0.]; s.m=[MID,MID]
    def process(s,x,fs,most):
        """returns what has to be added to the music, or None"""
        n=x.shape[1]
        if fs!=s.fs: s.fs=fs; s.reset()
        K=int(fs*.003)+64; w=np.concatenate([s.h,x],1); s.h=w[:,-K:]; to=min(TOP,max(0.,most))
        if max(s.d,to)<1e-3 or fs<40000: s.d=0.; s.gr=0.; return None
        if n%HF: s.g=[s.g[1]]*2; s.m=[s.m[1]]*2
        H,N,FA,FB,FN=tables(fs,n); w=w[:,-(H+n):]; w=np.pad(w,((0,0),(N-w.shape[1],0))); X=np.fft.rfft(w); low=lambda F:np.fft.irfft((X*F)[:,:N//QD//2+1],N//QD)[:,-(n//QD):]/QD
        b=np.fft.irfft(X*FA,N)[:,N-n:]
        if n%HF: g,m=np.full(n,s.g[1]),np.full(n,s.m[1])
        else: g,m=s.gain(b,low(FB),low(FN),x,n,to)
        s.gr=float(g.max())
        if s.gr<1e-4: return None
        a=np.exp(g*LN)-1; c=(b[0]+b[1])/2*a*m; d=(b[0]-b[1])/2*a; return np.stack([c+d,c-d])
    def ramp(s,last,new,n):
        k=n//HF; v=np.array([*last,*new[:-1]]); last[:]=[*last,*new][-2:]; return np.interp(np.arange(1,n+1)/HF,np.arange(k+1),v)
    def flat(s,x,k):
        """for every piece that is complete now: how even the spectrum is between 10 and 18 kHz (1 = hiss); a steady slope does not count, tape hiss usually falls towards the top"""
        w=np.concatenate([s.w,x],1); s.w=w[:,-SEG*HF:]; h,e,z=look(s.fs); o={}
        for i in range(k):
            s.sn+=1
            if s.sn%SEG==0: j=(i+1)*HF; q=(abs(np.fft.rfft(w[:,j:j+SEG*HF]*h))**2).sum(0)[:z]; q=np.log(np.add.reduceat(q,e)+1e-20); u=np.arange(len(q))-(len(q)-1)/2; q=q-q.mean()-u*float(u@q)/float(u@u); o[i]=float(1/np.exp(q).mean())
        return o
    def gain(s,b,sb,nb,x,n,to):
        k=n//HF; F=s.flat(x,k); e=lambda v:(v*v).reshape(2,k,-1).mean(2); L,R=(e(b)+0.).tolist(); u=e(sb).sum(0).tolist(); v=e(nb).sum(0).tolist(); w=e(x).sum(0).tolist(); t=HF/s.fs; A=lambda q:1-math.exp(-t/q); lg=math.log10
        a1,a8,a60,a15,a400,a80,a50,rel,hold=A(.001),A(.008),A(.06),A(.0015),A(.4),A(.08),A(.05),A(REL),math.exp(-t/.06); up=10**(.05*t); fast_=10**(NEW[3]*t/10); f,l,c,m,W,EL,ER,h,fl,y,l4=s.q; bs,bn,bl=s.b; nb_=max(1,round(.1/t)); o=[]; q=[]; mx=s.d
        for i,(p0,p1,r,z,z2) in enumerate(zip(L,R,u,v,w)):
            p=p0+p1; mx+=a50*(to-mx); f+=(a1 if p>f else a8)*(p-f); l+=a60*(p-l); c+=a15*(r-c); m+=a15*(z-m); W+=a400*(z2-W); EL+=a80*(p0-EL); ER+=a80*(p1-ER)
            l4+=a400*(p-l4); bs+=p; bn+=1
            if bn==nb_:          # steady hiss = the quietest 0.3 s the band has had, slowly forgotten (0.5 dB per second); a rise out of silence does not count
                bl=[*bl,bs/bn][-3:]; bs=0.; bn=0
                if len(bl)==3 and max(bl)>1e-10: fl=min(fl*up**nb_,max(bl))
            s.sp+=p
            if i in F:           # new hiss comes in while the music goes on (another tape, an open microphone): even over the whole band and steady for half a second. Music fades or moves in that time
                s.sg=[*s.sg,(F[i],s.sp/SEG)][-NEW[0]:]; s.sp=0.; E=[q for _,q in s.sg]; s.to=min(E) if len(E)==NEW[0] and min(q for q,_ in s.sg)>NEW[1] and max(E)<NEW[2]*min(E) else 0.
            if s.to>fl: fl=min(s.to,fl*fast_)
            G=min(1.,max(0.,(10*lg(W/2+1e-12)+55)/8))*min(1.,max(0.,(10*lg((l4+1e-13)/(fl+1e-13))-3)/5)) if fl<1. else 0.; G*=1-min(1.,max(0.,(10*lg((f+1e-13)/(l+1e-13))-HIT[0])/HIT[1]))
            j=min(1.,max(0.,(10*lg((c+1e-12)/(m+1e-12))+8.6)/3)) if c>1e-9 else 0.; h=max(j,h*hold); G*=1-h
            y=G if G<y else y+rel*(G-y); o.append(mx*y); q.append(MID+(1-MID)*min(1.,max(0.,(abs(10*lg((EL+1e-13)/(ER+1e-13)))-6)/6)))       # a sound from one side only is lifted there and nowhere else
            if s.trace is not None: s.trace.append((y,h,10*lg(l+1e-13),10*lg(min(fl,1.)+1e-13),10*lg(W/2+1e-12)))
        s.q=[f,l,c,m,W,EL,ER,h,fl,y,l4]; s.b=[bs,bn,bl]; s.d=mx; return s.ramp(s.g,o,n),s.ramp(s.m,q,n)
