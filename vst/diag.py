"""Two more faults the check-up can find; both only look, the sound is not changed.
Sync: one channel later than the other. In a studio mix every sound reaches both channels at the same instant, so the delays of all clean spots of the spectrum pile up at one value: 0 when all is well.
A recorder with a crooked head or a badly set converter moves the whole pile. Recordings with two microphones have no pile (there the delay belongs to the room) and are left alone.
Source: a wall in the treble. A file with a high sample rate that ends abruptly near 22 kHz was made from a CD-quality master; a CD file that ends near 16 to 19 kHz went through a compressed format."""
import math
import numpy as np
N=2048; H=1024; ED=np.arange(-130.5,131.5); BANDS=((400,1000),(1000,2000),(2000,3800),(3800,6000)); FEW=9.; MUCH=25.
_k=np.hanning(9)/np.hanning(9).sum()
def _sm(z): c=np.cumsum(np.pad(z,((2,1),(0,0))),0); z=c[3:]-c[:-3]; c=np.cumsum(np.pad(z,((0,0),(2,1))),1); return c[:,3:]-c[:,:-3]
def _pile(h):
    """where the delays gather, and which share of them lies there"""
    t=h.sum()
    if t<=0: return 0.,0.
    k=int(np.convolve(h,_k,'same').argmax()); i=np.arange(max(0,k-4),min(len(h),k+5)); w=h[i]; c=float((w*(i-130)).sum()/(w.sum()+1e-20)); j=int(round(c))+130; return c,float(h[max(0,j-4):j+5].sum()/t)
class Sync:
    SEC=2.
    def __init__(s): s.clear()
    def clear(s): s.z=[]; s.n=0; s.fs=0; s.H=[]; s.top=0.; s.mono=0
    def add(s,at,x,fs):
        if fs!=s.fs:
            s.clear(); s.fs=fs; f=np.fft.rfftfreq(N,1/fs); s.a,s.b=np.searchsorted(f,BANDS[0][0]),np.searchsorted(f,BANDS[-1][1]); s.f=f[s.a:s.b]; s.w=np.hanning(N)
            s.c=[(max(lo,s.f[0])<=s.f)&(s.f<hi) for lo,hi in BANDS]
        s.z.append(x.astype(np.float32)); s.n+=x.shape[1]
        if s.n<s.SEC*fs: return
        z=np.concatenate(s.z,1); s.z=[z[:,-H:]]; s.n=H; m=(z.shape[1]-N)//H+1
        if np.abs(z[0]-z[1]).max()<1e-4: s.mono+=1; return
        X=np.stack([np.fft.rfft(np.lib.stride_tricks.sliding_window_view(c,N)[::H][:m]*s.w)[:,s.a:s.b] for c in z]); a,b=X; aa,bb,ab=_sm(abs(a)**2),_sm(abs(b)**2),_sm(a*b.conj()); e=np.sqrt(aa*bb); s.top=max(s.top*.995,float(np.percentile(e,99.5)))
        ok=(abs(ab)>.985*e)&(e>s.top*1e-4)&(aa<16*bb)&(bb<16*aa); d=-np.angle(ab)/(2*np.pi*s.f)*1e6; w=e**.25; o=np.zeros((len(BANDS),len(ED)-1),np.float32)
        for i,c in enumerate(s.c): q=ok&c[None]; o[i]=np.histogram(d[q],ED,weights=w[q])[0]
        s.H.append((at,o,int(ok.sum())))
        if len(s.H)>20000: del s.H[:5000]
    def report(s,since,now):
        """us > 0: the right channel is that many microseconds late... s: 0 fine, 1 a little, 2 clearly; sure: heard enough to say so"""
        L=[v for v in list(s.H) if since<=v[0]<=now and v[2]>40]; r=dict(s=0,us=0.,sure=False)
        if len(L)<12: return r
        T=np.sum([v[1] for v in L],0); c,sh=_pile(T[:3].sum(0)); n=max(3,min(8,len(L)//4)); P=[_pile(np.sum([v[1] for v in q],0)[:3].sum(0)) for q in (L[len(L)*i//n:len(L)*(i+1)//n] for i in range(n))]; r['sure']=True
        if sh<.12 or abs(c)<FEW: return r
        P=[p for p,h in P if h>=.12]; g=[p for p,h in (_pile(T[i]) for i in range(4 if abs(c)<60 else 3)) if h>=.10]
        if len(P)>=3 and np.mean([abs(p-c)<=6 for p in P])>=.8 and len(g)>=2 and max(abs(p-c) for p in g)<=8: r.update(us=round(c,1),s=2 if abs(c)>=MUCH else 1)
        return r
class Source:
    STEP=100; TOP=300                      # 100 Hz wide steps up to 30 kHz
    def __init__(s): s.clear()
    def clear(s): s.rate=0; s.P=[]; s.z=[]; s.n=0; s.cur=None; s.k=0
    def add(s,at,x,rate):
        """x: the music at the file's own rate; one short look every quarter of a second"""
        if rate!=s.rate:
            s.clear(); s.rate=rate; s.N=4096*max(1,round(rate/44100)); s.w=np.hanning(s.N); f=np.fft.rfftfreq(s.N,1/rate); s.i=(f/s.STEP).astype(int); s.m=s.i<min(s.TOP,int(rate/2/s.STEP)); s.i=s.i[s.m]; s.c=np.maximum(1,np.bincount(s.i,minlength=s.TOP)); s.next=0
        if x.shape[1]<1: return
        s.z.append(x); s.n+=x.shape[1]
        if s.n<max(s.N,rate//4): return
        z=np.concatenate(s.z,1)[:,-s.N:]; s.z=[]; s.n=0; p=(abs(np.fft.rfft(z*s.w))**2).sum(0)[s.m]; p=np.bincount(s.i,p,s.TOP)/s.c; s.cur=p if s.cur is None else s.cur+p; s.k+=1
        if s.k>=8: s.P.append((at,s.cur.astype(np.float64))); s.cur=None; s.k=0
        if len(s.P)>20000: del s.P[:5000]
    def report(s,since,now):
        L=[p for a,p in list(s.P) if since<=a<=now]; r=dict(s=0,k=0,cd=False,sure=len(L)>=7)
        if not r['sure']: return r
        n=min(s.TOP,int(s.rate/2/s.STEP)); v=10*np.log10(np.sum(L,0)[:n]+1e-20); peak=v[2:40].max(); hi=s.rate>=80000
        for c in range(110,n-10):
            lo=np.median(v[c-6:c-1]); up=np.median(v[c+6:c+9])
            if lo-up>25 and lo>peak-95 and np.median(v[c+6:])<lo-22:
                k=c*s.STEP/1000
                if hi and k<=24.6 or not hi and k<=19.2: r.update(s=1,k=round(k,1),cd=bool(hi and k>19.2))
                break
        return r
