"""On stage, two effects for the correction unit (care.py), both without any delay:
spotlight - while somebody sings in the middle, the sides step back around 1.6 kHz; the middle itself is never touched;
quiet detail - small sounds that stand out of a soft passage (breath, bow, fingers) are lifted between about 1.5 and 8 kHz.
Every control value comes from pieces of music that are already complete and is reached one piece later: nothing can act before its cause."""
import math,functools
import numpy as np
from care import bpf,fast
HF=64; HS=512          # control steps in samples: quiet detail (0.4 ms), spotlight (2.9 ms)
SPOT=(1600.,.9); QUIET=(3460.,.53); SIB=(7400.,1.7); NEAR=(500.,3800.); QD=4; PD=16; PN=512
LN=math.log(10)/20; TOP=(8.,8.)            # largest spotlight depth and largest lift, dB
@functools.lru_cache(16)
def tables(fs,n):
    H=int(fs*.003)+64; N=fast(H+n); f=np.fft.rfftfreq(N,1/fs)
    def cut(R): h=np.fft.irfft(R,N); h[H:]=0; return np.fft.rfft(h)
    m=math.sqrt(NEAR[0]*NEAR[1]); return H,N,cut(bpf(f,*SPOT,fs)),cut(bpf(f,*QUIET,fs)),cut(bpf(f,*SIB,fs)),cut(bpf(f,m,m/(NEAR[1]-NEAR[0]),fs)),cut(1/(1+1j*f/2500)**4)
WIN=np.hanning(PN); WAC=np.fft.irfft(abs(np.fft.rfft(WIN,2*PN))**2)[:PN]
class Stage:
    def __init__(s): s.fs=0; s.trace=None; s.reset()
    def reset(s):
        s.h=np.zeros((2,0)); s.lo=np.zeros(PN); s.n=0; s.d=[0.,0.]; s.gr=[0.,0.]
        s.q=[1e-12,1e-12,1e-12,1e-12,0.]; s.qg=[0.,0.]                       # quiet detail: fast, slow, sibilance, its neighbours, hold; the last two lifts
        s.e=[0.,0.,0.]; s.w=[0.,0.,0.]; s.run=0; s.sp=[0.,0.,0.,1.,1.]; s.sg=[0.,0.]   # spotlight: left, right, product (80 ms and 0.7 s); sung now, verse, open, side guard, picture guard
    def song(s): s.sp[1]=0.                                                   # another song: the spotlight closes softly and looks for a singer again
    def ramp(s,last,new,n,hop):
        """in the piece after piece i the value goes from i-1 to i"""
        k=n//hop; v=np.array([*last,*new[:-1]]); last[:]=[*last,*new][-2:]; return np.interp(np.arange(1,n+1)/hop,np.arange(k+1),v)
    def process(s,x,fs,spot,quiet,guard=True):
        """returns what has to be added to the music, or None"""
        n=x.shape[1]
        if fs!=s.fs: s.fs=fs; s.reset()
        K=int(fs*.003)+64; w=np.concatenate([s.h,x],1); s.h=w[:,-K:]
        s.to=[min(m,max(0.,v)) for m,v in zip(TOP,(spot,quiet))]; go=[max(u,v)>=1e-3 for u,v in zip(s.d,s.to)]; s.d=[u if g else 0. for u,g in zip(s.d,go)]     # the setting itself is reached over 50 ms
        if not any(go): s.gr=[0.,0.]; return None
        if n%HS: s.sg=[s.sg[1]]*2; s.qg=[s.qg[1]]*2                          # an odd piece at the very end of a stream: the values stand still
        H,N,FS,FQ,FB,FN,FL=tables(fs,n); w=np.pad(w[:,-(H+n):],((0,0),(max(0,N-w[:,-(H+n):].shape[1]),0)))[:,-N:]; X=np.fft.rfft(w); o=np.zeros((2,n)); low=lambda F,d:np.fft.irfft((X*F)[:,:N//d//2+1],N//d)[:,-(n//d):]/d
        if go[1]: b=np.fft.irfft(X*FQ,N)[:,N-n:]; g=s.quiet(b,low(FB,QD),low(FN,QD),n,guard) if n%HS==0 else np.full(n,s.qg[1]); s.gr[1]=float(g.max()); o+=(np.exp(g*LN)-1)*b if s.gr[1]>1e-4 else 0.
        else: s.gr[1]=0.
        if go[0]: b=np.fft.irfft(X*FS,N)[:,N-n:]; g=s.spot(b,low(FL,PD).mean(0),n) if n%HS==0 else np.full(n,s.sg[1]); s.gr[0]=float(g.max()); d=(1-np.exp(-g*LN))*(b[0]-b[1])/2 if s.gr[0]>1e-4 else 0.; o[0]-=d; o[1]+=d
        else: s.gr[0]=0.
        return o
    def quiet(s,b,sb,nb,n,guard):
        k=n//HF; p=(b*b).sum(0).reshape(k,HF).mean(1).tolist(); u=(sb*sb).sum(0).reshape(k,-1).mean(1).tolist(); v=(nb*nb).sum(0).reshape(k,-1).mean(1).tolist()   # left and right each filtered, then their energies: opposite phase cannot hide a sound
        t=HF/s.fs; A=lambda q:1-math.exp(-t/q); a1,a2,a3,a4,a5=A(.001),A(.008),A(.06),A(.0015),math.exp(-t/.06); f,l,c,m,h=s.q; o=[]; mx=s.d[1]; to=s.to[1]; ad=A(.05); lg=math.log10
        for e,q,r in zip(p,u,v):
            mx+=ad*(to-mx); f+=(a1 if e>f else a2)*(e-f); l+=a3*(e-l); c+=a4*(q-c); m+=a4*(r-m); lv=10*lg(l/2+1e-12); g=min(1.,max(0.,(10*lg((f+1e-12)/(l+1e-12))-3)/6))*min(1.,max(0.,(lv+48)/3))*min(1.,max(0.,(-22-lv)/3))
            z=min(1.,max(0.,(10*lg((c+1e-12)/(m+1e-12))+8.6)/3)) if c>1e-9 else 0.; h=max(z,h*a5); o.append(mx*g*(1-h if guard else 1.))
        s.q=[f,l,c,m,h]; s.d[1]=mx; return s.ramp(s.qg,o,n,HF)
    def spot(s,b,m,n):
        k=n//HS; E=np.stack([b[0]**2,b[1]**2,b[0]*b[1]]).reshape(3,k,HS).mean(2).T.tolist(); t=HS/s.fs; A=lambda q:1-math.exp(-t/q); a80,a700,a5,a22,a4,a15,a1,a05,a03=A(.08),A(.7),A(.05),A(.22),A(4.),A(1.5),A(1.),A(.05),A(.3)
        z=np.concatenate([s.lo,m]); s.lo=z[-PN:]; c=[i for i in range(k) if (s.n+i+1)%4==0]; pt={}
        if c: v=np.stack([z[(i+1)*HS//PD:(i+1)*HS//PD+PN] for i in c])*WIN; r=np.fft.irfft(abs(np.fft.rfft(v,2*PN,axis=1))**2,axis=1)[:,:PN]/WAC; pt=dict(zip(c,(r[:,12:123].max(1)/(r[:,0]+1e-12)>.6).tolist()))     # a clear pitch between 90 and 900 Hz
        L,R,X=s.e; L2,R2,X2=s.w; p,v,q,sd,pg=s.sp; o=[]; mx=s.d[0]; to=s.to[0]; lg=math.log10
        for i,(l,r,y) in enumerate(E):
            if i in pt: s.run=s.run+1 if pt[i] else 0
            L+=a80*(l-L); R+=a80*(r-R); X+=a80*(y-X); L2+=a700*(l-L2); R2+=a700*(r-R2); X2+=a700*(y-X2)
            D=abs(10*lg((L+1e-12)/(R+1e-12))); on=D<3 and X>.5*math.sqrt(L*R+1e-20) and s.run>=6 and L+R>2e-7
            p+=(a5 if on else a22)*(on-p); v+=a4*((p>.5)-v); q+=a15*(min(1.,max(0.,3*v-.3))-q); sd+=(a1 if D<10 else a05)*((D<10)-sd)
            if L2+R2>1e-10: j=min(1.,max(0.,X2/math.sqrt(L2*R2+1e-20)*5)); pg+=(a1 if j>pg else a03)*(j-pg)       # left and right have nothing in common any more (an interlude): step aside in about two seconds. A faster exit made the accompaniment swing 9 to 39 times a minute (16 songs)
            mx+=a05*(to-mx); o.append(mx*q*sd*pg)
            if s.trace is not None: s.trace.append((q,sd,pg,l,r,y))
        s.n+=k; s.d[0]=mx; s.e=[L,R,X]; s.w=[L2,R2,X2]; s.sp=[p,v,q,sd,pg]; return s.ramp(s.sg,o,n,HS)
