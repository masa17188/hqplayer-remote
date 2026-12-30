"""瞬态塑型 (first called 起音舒展): the first moments of a drum hit or a plucked string stand out more. Five bands, each looks ahead and lifts only the first ~30 ms of a hit. A negative strength does the opposite: the same moments get softer. Between the hits
the music passes unchanged either way (2026-12-30: the first version kept the loudness of every band, which took 1-3 dB from bass and voice between the hits; he heard that as a hollow voice).
A hit jumps up within 9 ms, does not go on rising and is heard in several bands at once; sung syllables take longer, s-sounds are only high up. The voice range is lifted least. A matter of taste, not a repair: what a squeezed record has lost cannot be calculated back."""
import math,functools
import numpy as np
ED=(180.,700.,2500.,6500.); SM=(.024,.012,.006,.004,.004); SH=(.8,.5,.25,.9,.5); MOST=6.; THR=4.; NEAR=.009; RISE=(4.,3.); AHEAD=.024; UP=.6; PAST=.06; FALL=.03; CAP=14.; STEPS=(0.,.35,.71,1.08,1.47,1.93); AGREE=(1.,.7); VOTE=(1.,1.,1.,.5,.5);
@functools.lru_cache(8)
def tables(fs,n):
    M=int(.012*fs); N=2**math.ceil(math.log2(2*M+n)); q=2**math.ceil(math.log2(fs*.2)); f=np.fft.rfftfreq(q,1/fs); t=np.arange(-M,M+1); w=np.cos(np.pi/2*np.clip((abs(t)/M-.6)/.4,0,1))**2; o=[]
    for e in ED: h=np.fft.irfft(1/(1+(f/e)**4),q)[t]*w; o.append(np.fft.rfft(h/h.sum(),N))
    return M,N,np.stack(o)
db=lambda p:10*np.log10(p+1e-12)
class Punch:
    def __init__(s): s.fs=0; s.k=0.; s.on=False; s.q=0.; s.setup(44100)
    def setup(s,fs):
        s.fs=fs; s.H=64*2**max(0,round(math.log2(fs/48000))); dt=s.dt=s.H/fs; s.m=[max(1,round(v/dt)) for v in SM]; s.W=round(PAST/dt); s.D=max(s.m)+round(AHEAD/dt)+5; s.f=round(NEAR/dt); s.L=round(AHEAD/dt); s.M=int(.012*fs); s.reset()
    def lat(s,fs):
        if fs!=s.fs: s.setup(fs)
        return s.M+s.D*s.H
    def reset(s): s.x=np.zeros((2,2*s.M)); s.d=np.zeros((2,s.lat(s.fs))); s.B=None; s.gr=0.; s.k=s.q if s.on else 0.
    def fresh(s): s.B=np.zeros((5,2,s.D*s.H)); K=s.D+s.W+2*max(s.m)+4; s.P=np.zeros((5,K)); s.a=np.zeros(5); s.A=np.zeros((5,4)); s.R=np.zeros((5,4)); s.top=np.full(5,-80.)
    def process(s,x,fs):
        if fs!=s.fs: s.setup(fs)
        n=x.shape[1]; v=np.concatenate([s.d,x],1); dry=v[:,:n]; s.d=v[:,n:]; to=s.q if s.on else 0.; k0=s.k; s.k=to if abs(to-k0)<1e-3 else k0+(to-k0)*(1-math.exp(-n/fs/.05)); h=np.concatenate([s.x,x],1); s.x=h[:,n:]
        if max(abs(k0),abs(s.k),abs(to))<=0 or n%s.H: s.B=None; s.gr=0.; return dry
        if s.B is None: s.fresh()
        M,N,T=tables(fs,n); lp=np.fft.irfft(np.fft.rfft(h,N)*T[:,None],N)[...,2*M:2*M+n]; xd=h[:,M:M+n]; b=np.concatenate([lp[:1],np.diff(lp,axis=0),(xd-lp[-1])[None]]); H=s.H; nh=n//H
        s.P=np.concatenate([s.P,(b*b).mean(1).reshape(5,nh,H).mean(2)],1); K=s.P.shape[1]; C=np.cumsum(np.pad(s.P,((0,0),(1,0))),1); s.P=s.P[:,nh:]; first=K-nh-s.D+2; Q=nh+2; R=np.empty((5,Q)); A=np.empty((5,nh)); f=math.exp(-s.dt/FALL)     # hop 'first' is decided now, two hops before it is heard
        for i,m in enumerate(s.m):
            j=np.arange(first,first+Q+s.L); L=db((C[i,j+m]-C[i,j])/m); jj=j[:Q]; past=db((C[i,jj-m]-C[i,jj-m-s.W])/s.W); l=L[:Q]; hot=l>=np.lib.stride_tricks.sliding_window_view(L,s.L+1).max(1)[:Q]-3; s.top[i]=max(s.top[i]-n/fs*2,l.max()); D=np.where(hot&(l>max(-75.,s.top[i]-45)),np.maximum(0,l-past-THR),0.); near=db((C[i,jj-s.f+2]-C[i,jj-s.f-2])/4); R[i]=D*np.clip((l-np.maximum(near,past)-RISE[0])/RISE[1],0,1)      # a hit jumps within 9 ms and does not go on rising, a sung syllable takes longer
        E=np.concatenate([s.R[:,-2:],R],1); s.R=R[:,:nh][:,-4:]; hits=np.array(VOTE)@np.lib.stride_tricks.sliding_window_view(np.clip(E/6,0,1),5,axis=1).max(2)      # and it is heard in several bands at once
        for i in range(5):
            want=np.minimum(MOST,UP*SH[i]*R[i,:nh])*np.clip((hits[:nh]-AGREE[0])/AGREE[1],0,1); a=s.a[i]
            for t,w in enumerate(want.tolist()): a=max(w,a*f); A[i,t]=a
            s.a[i]=a
        A=np.concatenate([s.A,A],1); s.A=A[:,-4:]; g=(A[:,:-2]+2*A[:,1:-1]+A[:,2:])/4; g=CAP*np.tanh(g[:,-(nh+2):]*(k0+(s.k-k0)*(np.arange(nh+2)-.5)/nh)/CAP)      # smoothed; one more on each side for the lines between
        at=(np.arange(n)+.5)/H+.5; i0=at.astype(int); w=at-i0; z=np.concatenate([s.B,b],2); s.B=z[:,:,n:]; z=z[:,:,:n]
        y=dry.copy()
        for i in range(5):
            u=g[i]
            if abs(u).max()>1e-4: y+=z[i]*(10**((u[i0]*(1-w)+u[i0+1]*w)/20)-1)
        s.gr=float(g.max() if s.k>0 else g.min()); return y
