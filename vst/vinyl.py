"""Record player: what a round diamond adds when it rolls through a groove. Every channel is one wall of the groove; the diamond touches the wall not at its middle but where the slopes meet,
so it draws a slightly different curve than the cutter did. Everything the two walls have in common then lands in antiphase: a voice in the centre gets its 2nd harmonic at the sides.
Only what the diamond ADDS is calculated and put on top; the music itself passes untouched. Plus: warm 2nd harmonics for the sides (the same clean core as the pure tube) and the tone of the cartridge."""
import math,functools
import numpy as np
from gramo import P
import voice
voice.MODES['warm']=(180,900,400,90,-1.,(1.,1.),0,0,3)
TIPS=(18.,8.,6.); SPEED=(50.,35.,22.)     # um: conical; elliptical and Shibata from Ortofon's data sheet. Groove speed cm/s at 146, 100 and 63 mm from the middle, 33 1/3 rpm
CURVE=(((60,.1),(200,.4),(700,-.3),(3000,-.7),(8000,-1.9),(14000,-3.5),(20000,-5.3)),((60,0),(1500,0),(5000,-.7),(9000,.2),(14000,2.),(20000,.8)),((60,0),(2000,0),(6000,-.2),(10000,.9),(15000,3.),(20000,2.6)))   # own choice after published measurements of typical cartridges, not a certain model
REF=3.54; TURNS=5; H=40; LAT=160; K=6144; N=1<<16
riaa=lambda f:(1+2j*np.pi*f*3180e-6)*(1+2j*np.pi*f*75e-6)/(1+2j*np.pi*f*318e-6)
K1=abs(riaa(1000.))
@functools.lru_cache(4)
def cut(fs):
    """music -> path of the wall (cm), and back: causal, with a linear-phase end at 20 kHz (H samples late each)"""
    k=K if fs<250000 else 2*K; f=np.fft.rfftfreq(N,1/fs); w=2j*np.pi*f; t=np.arange(2*H+1)-H; b=np.sinc(2*21500/fs*t)*np.kaiser(2*H+1,7); b/=b.sum(); L=np.fft.rfft(b,N); hp=(w/(w+2*np.pi*45))**3; q=np.where(f>0,w,1)
    o=[]
    for G in (L*hp*riaa(f)/K1/q,L*hp*w*K1/riaa(f)):
        h=np.fft.irfft(G,N)[:k]; h[-k//4:]*=np.hanning(k//2)[k//4:]; o.append(h)
    return o
@functools.lru_cache(16)
def tone(tip,amt,fs):
    """minimum-phase filter of a cartridge"""
    f=np.fft.rfftfreq(8192,1/fs); a=np.interp(np.log(np.maximum(f,20)),np.log([p[0] for p in CURVE[tip]]),[p[1] for p in CURVE[tip]])*amt; c=np.fft.irfft(a*math.log(10)/20,8192); c[1:4096]*=2; c[4097:]=0; h=np.fft.irfft(np.exp(np.fft.rfft(c)),8192)[:2048]; h[-512:]*=np.hanning(1024)[512:]; return h
@functools.lru_cache(256)
def fit(n): return min(a*b*(1<<max(0,math.ceil(math.log2(n/(a*b))))) for a in (1,3,9,27) for b in (1,5,25))     # the next length that transforms quickly
class Fir:
    def __init__(s,h,ch=2): s.h=h; s.k=len(h); s.z=np.zeros((ch,s.k-1)); s.F={}
    def __call__(s,x):
        n=x.shape[1]; w=np.concatenate([s.z,x],1); s.z=w[:,w.shape[1]-s.k+1:]; m=fit(w.shape[1]); F=s.F.get(m)
        if F is None: F=s.F[m]=np.fft.rfft(s.h,m)
        return np.fft.irfft(np.fft.rfft(w,m)*F,m)[:,s.k-1:s.k-1+n]
class Dl:
    def __init__(s,n,ch=2): s.z=np.zeros((ch,n)); s.n=n
    def __call__(s,x):
        if not s.n: return x
        w=np.concatenate([s.z,x],1); s.z=w[:,x.shape[1]:]; return w[:,:x.shape[1]]
def roll(d,r,dx,m):
    """height of a circle of radius r that rests on the curve d (step dx), minus the curve itself. d has m extra samples at both ends.
    First the highest point among whole samples (so a diamond too big for a narrow valley rests on both its sides, as a real one does), then exactly between them"""
    n=d.shape[1]-2*m; c=np.arange(m,m+n); best=d[:,m:m+n].copy(); at=np.zeros(best.shape); J=min(m-2,int(.92*r/dx))
    for j in range(1,J+1):
        s=math.sqrt(r*r-(j*dx)**2)-r
        for q in (j,-j): v=d[:,m+q:m+q+n]+s; b=v>best; np.copyto(best,v,where=b); np.copyto(at,q,where=b)
    u=at; lim=.93*r/dx; D=d.ravel(); c=c+np.array([[0],[d.shape[1]]])
    for i in range(TURNS):
        k=np.floor(u).astype(int); f=u-k; k=k+c; a,b0,b1,b2=(D.take(k+q) for q in (-1,0,1,2)); A=.5*(b1-a); B=a-2.5*b0+2*b1-.5*b2; C=.5*(b2-a)+1.5*(b0-b1); y=((C*f+B)*f+A)*f+b0
        z=np.clip(u*dx,-.95*r,.95*r); q=np.sqrt(r*r-z*z); F=y+q-r
        if i==TURNS-1: break
        g=((3*C*f+2*B)*f+A)/dx-z/q; g2=(6*C*f+2*B)/dx**2-r*r/q**3; u=np.clip(np.where(g2<0,u-g/np.where(g2<0,g2,-1.)/dx,u),at-1,at+1); u=np.clip(u,-lim,lim)
    return np.maximum(F,best)-d[:,m:m+n]
class Vinyl:
    reported_latency_samples=LAT
    def __init__(s):
        nm=lambda *a:lambda v:a[min(len(a)-1,max(0,int(round(v))))]
        s.parameters=dict(tip=P('Stylus',0,2,1,nm('Conical','Elliptical','Fine line')),place=P('Place on the record',0,2,1,nm('Outer','Middle','Inner')),groove=P('Groove',0,4,1,lambda v:f'{v:.1f} x'),centre=P('Centre',0,1,0,lambda v:f'{v*100:.0f} %'),warm=P('Warm sides',0,12,4,lambda v:f'{v:.1f} %'),tone=P('Cartridge tone',0,2,1,lambda v:f'{v*100:.0f} %'))
        s.fs=0; s.key=None; s.ref=None; s.bad=0; s.pair=None
    def reset(s):
        if not s.fs: return
        a,b=cut(s.fs); s.A=Fir(a); s.B=Fir(b); s.m=4+int(math.ceil(.92*18e-4/22*s.fs)); s.buf=np.zeros((2,2*s.m)); s.dry=Dl(LAT); s.eq=None; s.key=None; s.fit=Dl(LAT-2*H-s.m); s.w=voice.Core('warm',s.fs); s.wd=Dl(LAT-64,1); s.av=[0.,0.]; s.gn=None; s.pk=0.; s.ho=[0.,0.,0.,1.,1.]
    def level(s,x,n):
        """how far the groove swings: a song of average loudness is cut at 3.54 cm/s, like the usual reference"""
        m=float((x*x).mean()); R=s.ref
        if m>1e-7: a=n/s.fs; s.av[1]=min(20.,s.av[1]+a); s.av[0]+=a/s.av[1]*(m-s.av[0])
        known=R is not None and math.isfinite(R); q=10**(R/20) if known else math.sqrt(s.av[0]*min(1.,s.av[1]/4)+10**-2.4*max(0.,1-s.av[1]/4)); g=REF/min(.35,max(.01,q)); o=g if s.gn is None else s.gn+(1-math.exp(-n/s.fs/1.5))*(g-s.gn); l=o if s.gn is None else s.gn; s.gn=o
        return l+(o-l)*np.arange(1,n+1)/n
    def process(s,x,fs,reset=False,buffer_size=0):
        x=np.asarray(x,float)
        if reset or fs!=s.fs: s.fs=fs; s.reset()
        if not np.isfinite(x).all(): x=np.nan_to_num(x,nan=0.,posinf=0.,neginf=0.); s.reset(); s.bad+=1
        z=lambda i:min(p.hi,max(p.lo,p.v)) if math.isfinite((p:=s.parameters[i]).v) else p.lo; tip=int(round(z('tip'))); V=SPEED[int(round(z('place')))]; G=z('groove'); W=z('warm'); T=round(z('tone'),2); C=z('centre'); n=x.shape[1]; d=s.dry(x); e=np.zeros_like(d); mid=(x[0]+x[1])/2; g=s.level(mid,n)
        y=np.concatenate([s.buf,s.A(x)*g*[[1.],[-1.]]],1); s.buf=y[:,n:]     # the walls: left as it is, right mirrored, so that a sound in the centre moves the needle sideways
        h=roll(y,TIPS[tip]*1e-4,V/fs,s.m) if G>.004 else np.zeros((2,n))
        a=s.fit(s.B(h*[[1.],[-1.]]/g))
        if G>.004: M=(a[0]+a[1])/2*C; D=(a[0]-a[1])/2; e+=G*np.array([M+D,M-D])
        q=s.wd(mid[None])[0]; v=s.w.down(q); o=[s.w(v[i:i+1024],voice.shape('warm',-1.),0.) for i in range(0,len(v),1024)] if W>.02 else [np.zeros(len(v))]; b=s.w.up(np.concatenate(o) if o else np.zeros(0),n)
        if W>.02: e+=W/100*np.array([b,-b])
        t=math.sqrt(float((d*d).mean())); s.pk=max(t,s.pk*math.exp(-n/fs/.5))
        q=voice.Voice.hold(s,d,e,.3+.3*C,fs); e=e if q is None else e*q     # a hissing s on an inner groove: turned down softly before it gets louder than a third of the music
        if not float((e*e).mean())<=(2*s.pk+1e-5)**2: s.bad+=1; s.reset(); s.pair=None; return d
        o=d+e
        if T>.004:
            if s.key!=(tip,T): s.key=(tip,T); z0=s.eq and s.eq.z; s.eq=Fir(tone(tip,T,fs),4); s.eq.z=z0 if z0 is not None else s.eq.z
            r=s.eq(np.concatenate([d,o])); s.pair=r[:2],r[2:]; return r[2:]
        s.eq=None; s.key=None; s.pair=d,o; return o
