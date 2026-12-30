"""De-harsh and tight bass: a band is turned down only while it stands out from its neighbours, whatever the volume of the record.
y = x - (1-g)*bandpass(x) with g never above 1: this can only take away, by construction it can never make anything louder. Minimum phase, no delay.
The same unit also holds the fixed cut for bright records (bright) and the two stage effects of stage.py (spot, quiet); only the last one can lift anything."""
import math,functools,time
import diag
import numpy as np
from gramo import P
HOP=64
# name, centre, Q, neighbours from-to, centre of the stage only, attack ms, release ms, thresholds for light/medium/strong, only what jumps out of its own average by so many dB (0 = also long notes)
# 2026-12-27: calmer (slow neighbours, slow release) and sibilance narrower: the first version moved the voice's 3-5 kHz with every s
HARSH=((('提琴/女声','Violin, voice'),3300.,1.1,350.,1900.,0,18.,300.,(.4,-1.6,-3.6),0.),(('人声齿音','Sibilance'),7400.,1.7,500.,3800.,1,4.,110.,(-1.6,-5.6,-8.7),6.),(('老录音','Old records'),2600.,.8,300.,1400.,0,25.,350.,(.4,-1.6,-3.5),0.),(('铜管','Brass'),2100.,.9,250.,1100.,0,15.,260.,(1.4,-.6,-2.5),0.))
BASS=((('轰','Boom'),60.,.9,110.,900.,0,40.,350.,(6.4,3.4,1.4),0.),(('嗡','Hum'),130.,1.,240.,1500.,0,35.,320.,(10.5,7.6,4.6),0.),(('糊','Mud'),280.,1.,500.,2500.,0,30.,300.,(14.6,11.7,9.3),0.))
# 2026-12-27 b: the neighbours are followed twice, as fast as the band and slowly, and the louder one counts: a note that starts, or an accompaniment that stops, is no longer mistaken for harshness
MOST=(2.,4.,6.); SLOPE=.6; KNEE=3.
# 2026-12-30: listens ahead by so many seconds, about as long as the measuring and the soft start take: the reduction is there together with the harshness, no longer after it
AHEAD=((.055,.012,.055,.055),(.070,.066,.066))
def fast(n):
    b=1<<math.ceil(math.log2(n)); return min(v for v in (b,b*3//4,b*5//8) if v>=n)
def bpf(f,f0,q,fs):
    """0 dB at the centre, as a digital filter of second order"""
    w=2*math.pi*f0/fs; a=math.sin(w)/2/q; z=np.exp(-2j*np.pi*f/fs); return a*(1-z*z)/(1+a-2*math.cos(w)*z+(1-a)*z*z)
@functools.lru_cache(24)
def tables(b,o,fs,n):
    """spectra of the band filter and of the two detectors (band and neighbours); the filter's ringing is cut where it is 100 dB down"""
    _,f0,q,lo,hi,*_=(BASS if b else HARSH)[o]; H=min(int(fs*.075),int(fs*11.6*q/math.pi/f0)+64); N=fast(H+n); f=np.fft.rfftfreq(N,1/fs); h=np.fft.irfft(bpf(f,f0,q,fs),N); h[H:]=0; B=np.fft.rfft(h); D=8 if b else 4
    if N%D: D=4
    R=bpf(f,math.sqrt(lo*hi),math.sqrt(lo*hi)/(hi-lo),fs)**2; r=np.fft.irfft(R,N); r[H:]=0; return H,N,D,B,np.fft.rfft(r)
class Care:
    reported_latency_samples=0
    def __init__(s):
        db1=lambda v:f'{v:.1f} dB'; t=lambda T:(lambda v:T[int(round(v))][0][1]); lv=lambda v:('Off','Light','Medium','Strong')[int(round(v))]
        s.parameters=dict(harsh=P('De-harsh',0,3,0,lv),what=P('Sound',0,3,0,t(HARSH)),bass=P('Tight bass',0,3,0,lv),where=P('Trouble',0,2,0,t(BASS)),bright=P('Bright records',0,4,0,db1),spot=P('Spotlight',0,8,0,db1),quiet=P('Quiet detail',0,8,0,db1),guard=P('Spare s-sounds',0,1,1,lambda v:'On' if v>.5 else 'Off'),air=P('Air',0,8,0,db1),deep=P('Bass overtones',0,60,0,lambda v:f'{v:.0f} %')); s.fs=0; s.gr=[0.]*7; s.key=None; s.treble=None; s.bad=0; from stage import Stage; from air import Air; from deep import Deep; s.stage=Stage(); s.air=Air(); s.deep=Deep(); s.reset()
    def reset(s): s.ahead=None; s.hd=[None,None]; s.h=np.zeros((2,0)); s.e=[None,None]; s.gr=[0.]*7; s.A=0.; s.pk=0.; s.dp=0.; s.stage.reset(); s.air.reset(); s.deep.reset()
    def cut(s,most):
        """fixed cut (dB) for this record: nothing up to 3 dB brighter than the average of the library, all of it from 7 dB on"""
        T=s.treble; return most*min(1.,max(0.,(T-3)/4)) if T is not None and math.isfinite(T) else 0.
    def one(s,b,o,lv,x,n,fut):
        """the reduction and the band for one of the two jobs"""
        _,f0,q,lo,hi,mid,at,rl,th,bu=(BASS if b else HARSH)[o]; H,N,D,B,R=tables(b,o,s.fs,n); w=s.h[:,-(H+n):]; w=np.pad(w,((0,0),(N-w.shape[1],0))); w=w.mean(0,keepdims=True) if mid else w
        X=np.fft.rfft(w); band=bd=np.fft.irfft(X*B,N)[:,N-n:]; k=n//HOP
        if fut is not None:
            V,o0=fut; i=o0+min(int(AHEAD[b][o]*s.fs),V.shape[1]-o0-n); v=V[:,i:i+n].mean(0,keepdims=True) if mid else V[:,i:i+n]; h=s.hd[b] if s.hd[b] is not None and s.hd[b].shape[0]==len(v) else w[:,:N-n]; w=np.concatenate([h,v],1)[:,-N:]; w=np.pad(w,((0,0),(N-w.shape[1],0))); s.hd[b]=w[:,n-N:]; X=np.fft.rfft(w); bd=np.fft.irfft(X*B,N)[:,N-n:]
        else: s.hd[b]=None
        ne=np.fft.irfft((X*R)[:,:N//D//2+1],N//D)[:,-(n//D):]/D*math.sqrt(1)
        pb=(bd*bd).sum(0).reshape(k,HOP).mean(1); pn=(ne*ne).sum(0).reshape(k,-1).mean(1); pt=(w[:,N-n:]**2).sum(0).reshape(k,HOP).mean(1); dt=HOP/s.fs
        e=s.e[b]
        if e is None: e=[pb.mean(),pn.mean(),pt.mean(),0.,pb.mean(),0.,pn.mean()]
        a1,a2,a3=(1-math.exp(-dt/t) for t in ((.05 if b else .003 if bu else .025),(.4 if b else .25),.4)); kl,ks=1-math.exp(-dt/1.5),1-math.exp(-dt/(.012 if b else .003 if bu else .008)); ka,kr=1-math.exp(-dt/at*1e3),1-math.exp(-dt/rl*1e3); T=th[lv-1]; mx=MOST[lv-1]; o_=np.empty(k+1); o_[0]=e[5]; eb,en,et,r,es,y,ef=e
        for i,(p,u,v) in enumerate(zip(pb.tolist(),pn.tolist(),pt.tolist())):
            eb+=a1*(p-eb); en+=a2*(u-en); ef+=a1*(u-ef); et+=a3*(v-et); es+=kl*(p-es)
            if et<1e-9: g=0.
            else:
                d=10*math.log10((eb+1e-15)/(max(en,ef,et*.03)+1e-15))-T
                if bu: d=min(d,10*math.log10((eb+1e-15)/(es+1e-15))-bu)
                g=0. if d<=-KNEE else SLOPE*((d+KNEE)**2/4/KNEE if d<KNEE else d); g=mx*math.tanh(g/mx)
            r+=(ka if g>r else kr)*(g-r); y+=ks*(r-y); o_[i+1]=y
        s.e[b]=[eb,en,et,r,es,y,ef]; s.gr[b]=max(float(o_.max()),0.); return band,o_
    def process(s,x,fs,reset=False,buffer_size=0):
        x=np.asarray(x,np.float64); n=x.shape[1]; q={k:p.v for k,p in s.parameters.items()}; q={k:min(p.hi,max(p.lo,q[k])) if math.isfinite(q[k]) else p.lo for k,p in s.parameters.items()}
        if not np.isfinite(x).all(): x=np.nan_to_num(x,nan=0.,posinf=0.,neginf=0.); reset=True; s.bad+=1
        if reset or fs!=s.fs: s.fs=fs; s.reset()
        y=s.work(x,n,q); e=math.sqrt(float((x*x).mean())); s.pk=max(e,s.pk*math.exp(-n/fs/.5)); d=y-x
        if y is not x and not float((d*d).mean())<=(2.*s.pk+1e-6)**2: s.bad+=1; s.reset(); s.h=x; return x     # not a number, or more than any setting can do: the music itself, and a fresh start
        return y
    def work(s,x,n,q):
        v={k:int(round(q[k])) for k in ('harsh','what','bass','where')}; key=(v['harsh']>0 and v['what'],v['bass']>0 and v['where'])
        if s.key!=key:
            for b in (0,1):
                if s.key is None or s.key[b]!=key[b]: s.e[b]=s.hd[b]=None
            s.key=key
        K=int(s.fs*.075)+n; s.h=np.concatenate([s.h,x],1)[:,-K:]; y=x; rh=None
        fut=s.ahead; s.ahead=None
        for b,o,lv in ((0,v['what'],v['harsh']),(1,v['where'],v['bass'])):
            if not lv or n%HOP: s.gr[b]=0.; continue
            band,r=s.one(b,o,lv,x,n,fut)
            if b==0 and o!=1: rh=r
            if r.max()<1e-3: continue
            g=np.interp(np.arange(1,n+1)/HOP,np.arange(len(r)),1-10**(-r/20)); y=y-g*band
        A0=s.A; A=s.cut(q['bright']); s.A=A0+(A-A0)*(1-math.exp(-n/s.fs/1.5)) if abs(A-A0)>1e-3 else A
        if s.A>0 or A0>0:     # together with de-harsh the larger of the two counts, they do not add up
            r=A0+(s.A-A0)*np.arange(1,n+1)/n; r=np.maximum(0.,r-np.interp(np.arange(1,n+1)/HOP,np.arange(len(rh)),rh)) if rh is not None else r; s.gr[4]=float(r.max()); H,N,D,B,R=tables(0,0,s.fs,n); w=s.h[:,-(H+n):]; w=np.pad(w,((0,0),(N-w.shape[1],0))); y=y-(1-10**(-r/20))*np.fft.irfft(np.fft.rfft(w)*B,N)[:,N-n:]
        else: s.gr[4]=0.
        a=s.stage.process(x,s.fs,q['spot'],q['quiet'],q['guard']>.5); s.gr[2:4]=s.stage.gr
        b=s.air.process(x,s.fs,q['air']); s.gr[5]=s.air.gr
        for v in (a,b,s.low(x,n,q['deep']/100)): y=y if v is None else y+v
        return y
    def low(s,x,n,to):
        """bass overtones; the setting is reached over 50 ms"""
        d=s.dp; s.dp=d+(to-d)*(1-math.exp(-n/s.fs/.05)); s.dp=to if abs(s.dp-to)<1e-4 else s.dp
        if max(d,s.dp)<=0: s.gr[6]=0.; s.deep.reset(); return None
        h=s.deep.process(x,s.fs)*(d+(s.dp-d)*np.arange(1,n+1)/n); s.gr[6]=100*math.sqrt(float((h*h).mean())/max(float((x*x).mean()),1e-9)); return h
# ---- check-up of a record: the same yardsticks, only counting
# key, name, where, detector (0 de-harsh / 1 bass, number), limit in dB for 50 ms spectra (from 109 songs of a mixed library)
ISSUES=(('harsh',('刺耳','Harsh'),'2–4 kHz',(0,0),-1.6),('sib',('齿音','Sibilance'),'7 kHz',(0,1),-4.3),('boom',('轰','Boom'),'60 Hz',(1,0),5.7),('hum',('嗡','Hum'),'130 Hz',(1,1),9.8),('mud',('糊','Mud'),'280 Hz',(1,2),12.9))
CLIP=(3.,40.)   # flattened peaks per second: a little, clearly
class Check:
    """listens to the original music, changes nothing: how often each trouble occurs, how lively and how bright the record is"""
    N=2048
    def __init__(s): s.sync=diag.Sync(); s.src=diag.Source(); s.clear()
    def clear(s): s.key=None; s.b=[]; s.z=np.zeros((2,0)); s.memo=(None,0,None,0.); s.ring=[]; s.fs=0; s.fl=[]; s.top=0.; s.sync.clear(); s.src.clear()
    def tops(s,at,x,dec):
        """peaks pressed flat: at least four neighbours at the same height (0.4 %) in the upper half; where they gather is the ceiling, it need not be 0 dB"""
        s.top=max(s.top,float(np.abs(x).max())); L=[]
        if s.top<.1: return
        for c in np.abs(x):
            m=(np.abs(np.diff(c))<.004*c[1:])&(c[1:]>.5*s.top); e=np.diff(np.r_[0,m.astype(np.int8),0]); a,b=np.where(e==1)[0],np.where(e==-1)[0]; k=b-a>=3*dec
            L+=[float(c[i:j+1].max()) for i,j in zip(a[k],b[k]) if c[i:j+1].min()>.99*c[i:j+1].max()]
        if L: s.fl.append((at,np.array(L,np.float32)))
        if len(s.fl)>40000: del s.fl[:10000]
    def clip(s,now,since,sec):
        L=[l for a,l in list(s.fl) if since<=a<=now]
        if not L or sec<=0: return dict(s=0,n=0.,at=0.)
        v=20*np.log10(np.concatenate(L)); h,e=np.histogram(v,np.arange(-40,1,.1)); c=e[int(np.argmax(h))]+.05; near=int((abs(v-c)<.15).sum()); n=near/sec if near>.5*len(v) else 0.
        return dict(s=2 if n>=CLIP[1] else 1 if n>=CLIP[0] else 0,n=round(n,1),at=round(float(c),1))
    def add(s,at,x,rate):
        dec=max(1,round(rate/44100)); s.tops(at,x,dec); pk=float(np.abs(x).max()); s.src.add(at,x,rate); x=x[:,:x.shape[1]//dec*dec].reshape(2,-1,dec).mean(2) if dec>1 else x; fs=rate/dec; N=s.N; s.sync.add(at,x,fs)
        if s.key!=fs:
            s.key=fs; f=np.fft.rfftfreq(N,1/fs); f[0]=1e-3; W=[]
            for *_,(b,o),_ in ISSUES: _n,f0,q,lo,hi,*_=(BASS if b else HARSH)[o]; m=math.sqrt(lo*hi); W+=[abs(bpf(f,f0,q,fs))**2,abs(bpf(f,m,m/(hi-lo),fs))**4]
            k=(f*f/(f*f+38**2))**2*(1+2.51*(f/1500)**2)/(1+(f/1500)**2)*(f<20000); r=lambda a,b:((f>=a)&(f<b)).astype(float); s.W=np.stack(W+[np.ones(len(f)),k,r(1800,9900),r(288,1524),r(36,154)],1); s.h=np.hanning(N); s.nm=2/(N*float(s.h@s.h))
        s.fs=fs; g=s.ring; g.append((at,x.mean(0).astype(np.float32)))
        if len(g)>40 and at-g[20][0]>40*rate: del g[:20]
        s.z=np.concatenate([s.z,x],1); o=[]
        while s.z.shape[1]>=N: o.append((abs(np.fft.rfft(s.z[:,:N]*s.h))**2).sum(0)@s.W); s.z=s.z[:,N:]
        for v in o: s.b.append((at,pk,*v))
        if len(s.b)>90000: del s.b[:30000]
    def piece(s,a,b,rate):
        """the original music between two places (one channel) and its sample rate; empty when the beginning is gone"""
        g=list(s.ring); q=[v for at,v in g if a<at<=b]; return (np.concatenate(q),s.fs) if q and g[0][0]<=a+.3*rate else (np.zeros(0),s.fs)
    def report(s,now,rate,since=0.):
        t=time.time(); b=s.b
        if s.memo[0]==id(b) and t-s.memo[1]<1 and abs(since-s.memo[3])<2*rate: return s.memo[2]   # the same song, asked again within a second
        v=np.array(b[:],float) if b else np.zeros((0,17)); v=v[(v[:,0]<=now)&(v[:,0]>=since)] if len(v) else v; r=None
        if len(v)>20:
            e=v[:,13]*s.nm; lv=10*np.log10(e+1e-12); ld=lv>np.percentile(lv,95)-20; sec=len(v)*s.N/s.key; w=v[ld]; it=[]
            for i,(k,n,f,job,T) in enumerate(ISSUES):
                a,c=w[:,2+2*i],w[:,3+2*i]; p=100*float(((10*np.log10((a+1e-15)/(c+1e-15))>T)&(a>.004*v[ld,12])).mean()); it.append(dict(k=k,n=n,f=f,p=round(p),s=2 if p>=20 else 1 if p>=8 else 0,job=job))
            m=e[e>e.mean()*.1].mean(); lo=10*math.log10(m+1e-12); q=max(1,round(3*s.key/s.N)); c=np.cumsum(np.r_[0,e]); st=10*np.log10((c[q:]-c[:-q])[::max(1,q//6)]/q+1e-12) if len(e)>q*2 else lv; st=st[st>lo-20]; d=lambda a,b:10*math.log10((v[:,a].sum()+1e-15)/(v[:,b].sum()+1e-15)); tr,ba=d(14,15),d(16,15)
            adv=[]
            for g in (0,1):
                x=max((i for i in it if i['job'][0]==g),key=lambda i:i['p'])
                if x['s']: adv.append(dict(k='bass' if g else 'harsh',o=x['job'][1],v=x['s']))
            pl=20*math.log10(float(v[:,1].max())+1e-9)-lo
            r=dict(clip=s.clip(now,since,sec),sync=s.sync.report(since,now),src=s.src.report(since,now),sec=round(sec),ready=sec>=5,sure=sec>=20,items=it,adv=adv,loud=round(lo,1),plr=round(pl,1),range=round(float(np.percentile(st,95)-np.percentile(st,10)),1) if len(st) else 0.,dyn=0 if pl<11 else 1 if pl<13.3 else 2 if pl<18 else 3,treble=round(tr+11.5,1),bass=round(ba+5.,1),tone=[1 if tr>-5.1 else -1 if tr<-21.9 else 0,1 if ba>3.5 else -1 if ba<-18.9 else 0])
        s.memo=(id(b),t,r,since); return r
