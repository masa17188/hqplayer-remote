"""Bass overtones: deep notes (35-75 Hz) also get their own octave (70-150 Hz), so that they are easier to follow. The music itself is not touched.
Two sets of filters listen to the same bass. The wide ones answer at once, the narrow ones keep two notes apart but need 0.2 s;
the wide set fills in until the narrow one has caught up, and a note that has ended ends in both. Most deep notes have an octave of their own; the added one is turned in step with it, otherwise half of the notes would lose theirs instead of gaining. Left and right each for themselves."""
import math,functools
import numpy as np
RATE=2756.; CYC=(4.,4.); REGION=(20.,35.,75.,130.); STEP=.1; CTL=8; FOLLOW=.012; LOOK=.12; EVEN=(.6,.35); QUIET=.2; HOLD=.1; NARROW=(7.,10.); WIDE=(28.,40.)      # filter width and spacing, Hz
def lp(n,fc,b=8.): t=np.arange(n)-(n-1)/2; h=np.sinc(2*fc*t)*np.kaiser(n,b); return h/h.sum()
@functools.lru_cache(8)
def rates(fs): D=max(1,round(fs/RATE)); n=6*D+1; return D,lp(n,.5/D)[::-1].copy(),lp(n,.5/D)*D
@functools.lru_cache(16)
def bank(r,w,step,M,cyc):
    """filters whose answer never sounds before the note; the share of each by pitch"""
    cs=np.arange(26.,130.,step); f=np.fft.fftfreq(M,1/r); H=np.where(f>0,2/(1+1j*(f-cs[:,None])/w)**4,0); h=np.fft.ifft(H,axis=1); h[:,M-M//8:]=0
    F=np.arange(0,2200)/10.; part=1/((1+((F-cs[:,None])/w)**2)**-4.).sum(0).clip(1e-3); g=np.interp(np.log2(np.maximum(F,1)),np.log2(REGION),[0,1,1,0]); return cs,np.fft.fft(h,axis=1),(g*part),np.minimum((cyc*r/cs).astype(int),M//4)
class Side:
    """one channel"""
    def __init__(s,fs):
        s.D,s.L,s.U=rates(fs); s.r=fs/s.D; s.M=1536; n=len(s.L); s.inb=np.zeros(0); s.dh=np.zeros(n-1); s.uh=np.zeros(n//s.D+1); s.o=np.zeros(s.D-1); s.x=np.zeros(s.M); s.lat=(n-1+s.D-1)/fs; s.w=np.hanning(round(STEP*s.r)+2)[1:-1]; s.w/=s.w.sum(); s.clear()
    def clear(s): s.st=[None,None]; s.c=np.zeros((2,len(s.w)-1),complex); s.tn=0; s.th=[0.,0.]; s.zs=[0j]*(1+2*round(LOOK/2*s.r/CTL)); s.ok=0.
    def down(s,m):
        s.inb=np.concatenate([s.inb,m]); k=len(s.inb)//s.D
        if not k: return np.zeros(0)
        v=np.concatenate([s.dh,s.inb[:k*s.D]]); s.inb=s.inb[k*s.D:]; s.dh=v[len(v)-len(s.L)+1:]; return np.lib.stride_tricks.sliding_window_view(v,len(s.L))[s.D-1::s.D]@s.L
    def up(s,a,n):
        if len(a): q=np.concatenate([s.uh,a]); j=len(s.uh); s.uh=q[len(q)-j:]; L=np.pad(s.U,(0,(j+1)*s.D-len(s.U))).reshape(j+1,s.D); s.o=np.concatenate([s.o,(np.lib.stride_tricks.sliding_window_view(q,j+1)[:,::-1]@L).ravel()])
        a=s.o[:n]; s.o=s.o[n:]; return a
    def set(s,i,X,n,w,step):
        cs,H,g,sm=bank(s.r,w,step,s.M,CYC[i]); z=np.fft.ifft(X*H,axis=1)[:,-n:]; k=int(sm.max())
        if s.st[i] is None: s.st[i]=(np.zeros((len(cs),1),complex),np.zeros((len(cs),k+1),complex))
        l,p=s.st[i]; q=z*np.conj(np.concatenate([l,z[:,:-1]],1)); p=np.concatenate([p,q],1)[:,-(n+k+1):]; s.st[i]=(z[:,-1:].copy(),p[:,-(k+1):]); N=p.shape[1]; c=np.cumsum(p,1)
        f=np.stack([np.angle(c[j,N-n:]-c[j,N-n-m:N-m]) for j,m in enumerate(sm)])*s.r/2/np.pi; f=np.clip(f,cs[:,None]-1.5*w,cs[:,None]+1.5*w).clip(5,215); u=1+1j*(f-cs[:,None])/w; m2=(u*np.conj(u)).real
        y=z*(u*u/m2)**2; e=np.exp(4j*np.pi*f*s.lat); return (g[(f*10+.5).astype(int)]/(m2*m2)*y*y/np.maximum(abs(z),1e-9)*np.stack([np.ones_like(e),e])).sum(1)      # turn and loss of the filter undone at the pitch of the note; the second line also undoes the delay of the output
    def __call__(s,m,on=True):
        n=len(m); x=s.down(m); k=len(x); o=[]
        for i in range(0,k,128):
            v=x[i:i+128]; s.x=np.concatenate([s.x[len(v):],v])
            if abs(s.x).max()<1e-6: s.clear(); o.append(np.zeros(len(v))); continue
            X=np.fft.fft(s.x); a,b=s.set(0,X,len(v),*NARROW),s.set(1,X,len(v),*WIDE); A,B=abs(a[0])+1e-9,abs(b[0])+1e-9; y=a*np.minimum(1,B/A)+b*np.maximum(0,1-A/B); o.append((y[1]*s.step(y[0],v)).real)
        return s.up(np.concatenate(o) if o else np.zeros(0),n)
def step(s,y,v):
    """the turn that brings the added octave in step with the note's own one, from what the music has in common with it over the last 0.1 s.
    An own octave stands still against the note. A quiet neighbour (103 Hz beside 100 Hz) keeps turning at an even pace, and following it would carry the overtone away to the neighbour's pitch:
    while that goes on, the last turn is kept. Everything else is followed at once, because an overtone out of step takes away instead of adding"""
    c=np.concatenate([s.c,np.stack([v*np.conj(y),abs(y)**2])],1); s.c=c[:,-(len(s.w)-1):]; n=len(y); at=[i for i in range(n) if (s.tn+i+1)%CTL==0]; s.tn+=n; t0,t1=s.th; X=[-1.]; A=[t0]; dt=CTL/s.r; wr=lambda a:a-2*math.pi*round(a/2/math.pi)
    if at:
        W=np.lib.stride_tricks.sliding_window_view(c,len(s.w),axis=1)[:,at]@s.w; a2=1-math.exp(-dt/FOLLOW); H=len(s.zs)//2
        for i,C,p in zip(at,W[0].tolist(),W[1].real.tolist()):
            X.append(float(i)); A.append(t1); z=C/(p+1e-12) if p>1e-10 else 0j; s.zs=[*s.zs[1:],z]; a,m=s.zs[0],s.zs[H]; turn=False
            if min(abs(a),abs(m),abs(z))>.004 and abs(z)<QUIET: g=wr(math.atan2(m.imag,m.real)-math.atan2(a.imag,a.real)); h=wr(math.atan2(z.imag,z.real)-math.atan2(m.imag,m.real)); turn=g*h>0 and abs(g+h)>EVEN[0] and abs(g-h)<EVEN[1]*abs(g+h)
            s.ok=min(HOLD,s.ok+dt) if turn else max(0.,s.ok-dt)
            if s.ok<.5*HOLD and abs(z)>.01: t1+=a2*wr(math.atan2(z.imag,z.real)-t1)
    if X[-1]<n-1: X.append(X[-1]+CTL); A.append(t1)
    r=np.interp(np.arange(n),X,A) if len(X)>1 else np.full(n,t1); s.th=[float(r[-1]),t1]; return np.exp(1j*r)
Side.step=step
class Deep:
    """what has to be added at 100 %"""
    def __init__(s): s.fs=0; s.c=None
    def reset(s): s.c=None
    def process(s,x,fs):
        if s.c is None or fs!=s.fs: s.fs=fs; s.c=[Side(fs),Side(fs)]
        return np.stack([c(m) for c,m in zip(s.c,x)])
