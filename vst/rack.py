"""Analog Workshop: three stations in series (tube, tape, fun). Every station holds one effect.
The effects work at 176.4/192 kHz; only what they ADD to the music is brought back, so with everything off the music is bit-exact."""
import traceback
import os,sys,re,json,math,time,threading,collections,subprocess,pickle,struct,functools,types
from concurrent.futures import ThreadPoolExecutor
import front,punch
import boot,numpy as np
from catalog import CATALOG,STATIONS,label,group
from care import Check
H=os.path.dirname(os.path.abspath(__file__)); BLK=2048; HEAD=10**(-3/20); LOUD=-20.; BUD=512; LA=128; PAST=4096
CAL=json.load(open(os.path.join(H,'cal.json'))); LS59=tuple(map(tuple,json.load(open(os.path.join(H,'ls59.json'))))); FRS=(0,1.9,2.5,4)
db=lambda v:20*math.log10(max(float(v),1e-12)); dbp=lambda v:10*math.log10(max(float(v),1e-24))
def knob(k,p):
    """setting that adds p % in loud passages (measured on four recordings)"""
    t=CAL[k]; q=np.array([v[1]*10**(-v[2]/20) for v in t]); return float(np.interp(np.log(p),np.log(np.maximum.accumulate(q)),[v[0] for v in t]))
class Dly:
    def __init__(s,n,ch=2): s.n=n; s.z=np.zeros((ch,n))
    def __call__(s,x):
        if not s.n: return x
        w=np.concatenate([s.z,x],1); s.z=w[:,w.shape[1]-s.n:]; return w[:,:x.shape[1]]
@functools.lru_cache(256)
def fit(n):
    """the next length that transforms quickly"""
    return min(a*b*(1<<max(0,math.ceil(math.log2(n/(a*b))))) for a in (1,3,9,27) for b in (1,5,25))
class Fir:
    def __init__(s,h): s.h=np.asarray(h); s.z=np.zeros((2,len(h)-1)); s.F={}
    def __call__(s,x):
        y=np.concatenate([s.z,x],1); n=fit(y.shape[1]+1); s.z=y[:,y.shape[1]-len(s.h)+1:]
        if n not in s.F: s.F[n]=np.fft.rfft(s.h,n)
        return np.fft.irfft(np.fft.rfft(y,n)*s.F[n],n)[:,len(s.h)-1:y.shape[1]]
class PFir:
    """long filter in equal parts of BLK samples (no delay)"""
    def __init__(s,h): n=-(-len(h)//BLK); h=np.pad(h,(0,n*BLK-len(h))); s.H=np.fft.rfft(h.reshape(n,BLK),2*BLK,axis=1)[:,None,:]; s.X=np.zeros((n,2,BLK+1),complex); s.z=np.zeros((2,BLK)); s.i=0
    def __call__(s,x):
        n=x.shape[1]; x=np.pad(x,((0,0),(0,BLK-n))) if n<BLK else x; s.i=(s.i-1)%len(s.X); s.X[s.i]=np.fft.rfft(np.concatenate([s.z,x],1),axis=1); s.z=x; k=len(s.X)-s.i
        return np.fft.irfft((s.X[s.i:]*s.H[:k]).sum(0)+(s.X[:s.i]*s.H[k:]).sum(0),axis=1)[:,BLK:BLK+n]
@functools.lru_cache(64)
def spkcurve(pts,R):
    """400 frequencies and dB: how a loudspeaker's (or headphone's) response moves behind an amplifier with R ohms of output resistance. pts: (Hz, ohm) pairs; the impedance phase follows from the magnitude"""
    F=np.geomspace(20,20000,400); L=np.log(F); p=np.log(np.array(pts,float)); x,y=p[:,0],p[:,1]
    if len(x)<40:   # few points: a smooth curve through them that never overshoots
        h=np.diff(x); d=np.diff(y)/h; m=np.zeros(len(x)); w1,w2=2*h[1:]+h[:-1],h[1:]+2*h[:-1]; ok=d[:-1]*d[1:]>0; m[1:-1][ok]=((w1+w2)[ok])/(w1[ok]/d[:-1][ok]+w2[ok]/d[1:][ok])
        def ev(q): i=np.clip(np.searchsorted(x,q)-1,0,len(h)-1); t=np.clip((q-x[i])/h[i],0,1); return y[i]*(1+2*t)*(1-t)**2+m[i]*h[i]*t*(1-t)**2+y[i+1]*t*t*(3-2*t)+m[i+1]*h[i]*t*t*(t-1)
    else: ev=lambda q:np.interp(q,x,y)
    n=1<<15; g=np.fft.rfftfreq(n,1/80000); c=np.fft.irfft(ev(np.log(np.maximum(g,10))),n); w=np.zeros(n); w[0]=w[n//2]=1; w[1:n//2]=2; z=np.exp(ev(L)+1j*np.interp(F,g,np.fft.rfft(c*w).imag))
    d=20*np.log10(abs(z/(z+R))); d=d-10*np.log10(np.mean(10**(d[(F>100)&(F<8000)]/10))); return F,np.clip(d,-12,6)
def fir300(R,spk,rate):
    """the same as a filter, minimum phase, 0.25 s"""
    f,d=spkcurve(spk or LS59,R); n=1<<18; g=np.fft.rfftfreq(n,1/rate); m=np.interp(np.log(np.maximum(g,1)),np.log(f),d)/20*np.log(10); q=np.fft.irfft(m,n); w=np.zeros(n); w[0]=w[n//2]=1; w[1:n//2]=2
    h=np.fft.irfft(np.exp(np.fft.rfft(q*w)),n)[:rate//4]; k=rate//20; h[-k:]*=.5+.5*np.cos(np.pi*np.arange(k)/k); return h
def lowpass(m): n=np.arange(-32*m,32*m+1); return np.sinc(n/m)/m*np.kaiser(64*m+1,9)

TP=10**(-1.2/20); K=112; TPF={m:np.stack([(lambda t:np.sinc(t)*np.kaiser(25,7)[:24])(np.arange(24)-11-k/m) for k in range(1,max(m,2))],1) for m in (2,4)}; TPF[1]=TPF[2]
class Unit:
    """one loaded effect with its settings; 'raw' values run from 0 to 1"""
    told=None
    def __init__(s,spec):
        s.spec=spec; s.id=spec['id']; s.err=''; s.rev=0; s.pre=1.; s.lat=0; s.loud=None; s.pct=spec.get('pct0',4); s.lk=threading.Lock(); t=time.time()
        if 'native' in spec: s.pl=spec['native']()
        elif 'airwindows' in spec: from airwin import new; s.pl=new(str(spec['file']),spec['airwindows'],spec.get('vals',()))
        else: from pedalboard import VST3Plugin; s.pl=VST3Plugin(str(spec['file']))
        hide=re.compile(spec.get('hide','$^')); s.par=collections.OrderedDict((k,p) for k,p in s.pl.parameters.items() if not re.match(r'(?i)midi|cc_?\d|input_level|output_level|mono_behaviour|bypass$|master_bypass|bypass_bypass',k) and not hide.search(k))
        for k,v in spec.get('fixed',{}).items(): s.put(k,v)
        prog=next((s.pl.parameters[k] for k in ('program','programs') if k in s.pl.parameters),None); s.progs=[]
        s.par.pop('program',None); s.par.pop('programs',None); s.def_=s.read(); s.pre_sets=[]
        if prog is not None and spec.get('programs'):
            k='program' if 'program' in s.pl.parameters else 'programs'; vv=list(prog.valid_values)
            for x in vv:
                if not re.match(r'(?i)user\d+|program \d+|-$|init$',x): setattr(s.pl,k,x); s.settle(); s.progs.append((x,s.read()))
            setattr(s.pl,k,vv[0]); s.settle(); s.write(s.def_)
            for q,v in spec.get('fixed',{}).items(): s.put(q,v)
        for n_,v in spec.get('presets',()):
            if isinstance(v,str): d=next((d for x,d in s.progs if x.lower()==v.lower()),None)
            elif 'raw' in v: d=dict(zip(s.par,v['raw']))
            else:
                s.write(s.def_)
                for k,q in v.items(): s.put(k,q)
                s.settle(); d=s.read()
            if d is not None: s.pre_sets.append((n_,d))
        s.write(s.def_); s.settle(); s.raw=dict(s.def_); s.app=dict(s.def_)
        s.cap={}
        for k,v in spec.get('cap',{}).items(): a=s.par[k].raw_value; s.put(k,v); s.cap[k]=float(s.par[k].raw_value); s.par[k].raw_value=a
        if 'pct' in spec: s.change(pct=s.pct)
        if s.pre_sets: s.preset(min(spec.get('start',0),len(s.pre_sets)-1))
        s.load=time.time()-t
    def settle(s): s.pl.process(np.zeros((2,2048),np.float32),192000,reset=False)
    def put(s,k,v):
        if isinstance(v,(int,float)) and not isinstance(v,bool) and 'native' in s.spec: s.pl.parameters[k].set(v)
        else: setattr(s.pl,k,v)
    def read(s): return {k:float(p.raw_value) for k,p in s.par.items()}
    def write(s,d):
        for k,v in d.items():
            if k in s.par and abs(s.par[k].raw_value-v)>1e-6: s.par[k].raw_value=float(v)
    # settings: changed here, used by the sound thread at the next silent moment of the effect
    def change(s,raw=None,pct=None):
        with s.lk:
            if raw: s.raw.update({k:s.safe(k,float(v)) for k,v in raw.items() if k in s.par}); s.pct=None if s.spec.get('pct')=='set' and 'triode' in raw else s.pct
            if pct is not None and 'pct' in s.spec: s.pct=min(15.,max(.5,float(pct))); s.raw.update({'triode':knob('set',s.pct)} if s.spec['pct']=='set' else {})
            s.rev+=1
    def safe(s,k,v): a,b=s.spec.get('lim',{}).get(k,(0.,1.)); return min(getattr(s,'cap',{}).get(k,1.),b,max(a,v))
    def preset(s,i): d=dict(s.pre_sets[i][1]); p=d.pop('pct',None); s.raw.update(s.def_); s.change({**s.raw,**d} if d else None,p)
    def program(s,name):
        d=next((d for n,d in s.progs if n==name),None)
        if d: s.change({**s.def_,**d})
    def which(s):
        for i,(n,d) in enumerate(s.pre_sets):
            if 'pct' in d:
                if s.pct is not None and abs(s.pct-d['pct'])<.01: return i
            elif all(abs(s.raw[k]-v)<2e-3 for k,v in d.items() if k in s.raw): return i
        return -1
    def apply(s):
        with s.lk:
            for k,v in s.raw.items():
                if k=='mix' and s.spec.get('ownmix'): v=1.   # the workshop mixes, after the loudness match
                if abs(s.app.get(k,-1)-v)>1e-7: s.par[k].raw_value=v; s.app[k]=v
            s.pre=10**(knob(s.spec['pct'],s.pct)/20) if s.spec.get('pct') in ('pp','tape') else 10**(s.spec.get('pre',0)/20); rev=s.rev
        s.settle(); s.lat=int(getattr(s.pl,'reported_latency_samples',0) or 0)+s.spec.get('lag',0); return rev
    def __call__(s,x,fs):
        y=s.pl.process((x*s.pre).astype(np.float32),fs,reset=False,buffer_size=8192).astype(np.float64)/(-s.pre if s.spec.get('inv') else s.pre)
        if y.shape[1]!=x.shape[1]: y=np.pad(y,((0,0),(max(0,x.shape[1]-y.shape[1]),0)))[:,-x.shape[1]:]
        return y
    def steady(s):   # for the live measurement: the settings without wobble, None when there is no wobble
        q=s.spec['quiet']; return ('tape',s.id,tuple({**s.app,**dict.fromkeys(q,0.)}.items()) if any(s.app[k]>0 for k in q) else None)
    def text(s,k,r=None):
        p=s.par[k]; r=s.raw[k] if r is None else r
        try: t=p.get_text_for_raw_value(r)
        except Exception: t=f'{r*100:.0f} %'
        t=str(t).strip(); m=re.fullmatch(r'(-?\d+\.\d*?)0*',t); t=m[1].rstrip('.') if m and '.' in t else t; m=re.fullmatch(r'(-?\d+\.\d+)(\s*)(\D*)',t)
        if m: v=float(m[1]); a=abs(v); t=f'{v:.{0 if a>=100 else 1 if a>=10 else 2}f}'; t=(t.rstrip('0').rstrip('.') if '.' in t else t)+m[2]+m[3]
        t=re.sub(r'(?i)\bhz$','Hz',t); return '0' if t=='-0' else t
    def info(s,full=False):
        def one(k):
            p=s.par[k]; vv=p.valid_values; n=len(vv) if vv is not None else 0; q=dict(k=k,n=label(s.id,k,p.name),r=round(s.raw[k],5),t=s.text(k)+unit_(p,s.text(k)))
            if n==0 or n>12: q['s']=[s.text(k,i/20)+unit_(p,s.text(k,i/20)) for i in range(21)]
            if k in s.spec.get('lim',{}): q['lo'],q['hi']=s.spec['lim'][k]
            if k in s.spec.get('opt',{}): q['o']=s.spec['opt'][k]; q.pop('s',None); q['t']=min(q['o'],key=lambda o:abs(o[1]-s.raw[k]))[0]; return q
            if k in s.spec.get('sw',()): q['b']=1; q['o']=[['Off',0],['On',1]]; q.pop('s',None); q['t']='On' if s.raw[k]>.5 else 'Off'; return q
            if n==2: q['b']=1; q['o']=[[s.text(k,0.),0],[s.text(k,1.),1]]
            elif 2<n<=12: q['o']=[[s.text(k,i/(n-1)),i/(n-1)] for i in range(n)]
            return q
        d=dict(id=s.id,pct=s.pct if 'pct' in s.spec else None,preset=s.which(),presets=[n for n,_ in s.pre_sets],knobs=[one(k) for k in s.spec.get('knobs',list(s.par)[:6]) if k in s.par])
        ns=[q['n'][0] for q in d['knobs']]
        if len(set(ns))<len(ns):
            for q in d['knobs']: q['gp']=group(s.id,q['k'])
        if full:
            g=collections.OrderedDict()
            for k in s.par:
                if not re.search(s.spec.get('noshow','$^'),k): g.setdefault(group(s.id,k),[]).append(k)
            d['groups']=list(g); d['programs']=[n for n,_ in s.progs]; full=full if full in g else next(iter(g),None); d['group']=full; d['all']=[one(k) for k in g.get(full,[])]
        return d
class Far(Unit):
    """an effect that runs in a process of its own (host.py)"""
    class Pl:
        def __init__(s,u): s.u=u
        def reset(s): s.u.ask('reset')
    def __init__(s,spec):
        s.spec=spec; s.id=spec['id']; s.err=''; s.rev=1; s.loud=None; s.lk=threading.Lock(); s.io=threading.Lock(); s.until=0.; s.fell=[]; s.gone=False; s.app={}; t=time.time(); s.open(); s.pl=s.Pl(s)
        try: s.__dict__.update(s.ask('load',s.id))
        except Exception: s.close(); raise
        s.par=collections.OrderedDict((k,None) for k in s.par); s.load=time.time()-t
    def open(s):
        s.p=subprocess.Popen([sys.executable,'-X','utf8','-s',os.path.join(H,'host.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=H,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'ABOVE_NORMAL_PRIORITY_CLASS',0))
        threading.Thread(target=s.watch,args=(s.p,),daemon=True).start()
    MAX=dict(run=1.2,apply=2.,reset=2.,info=2.,load=120.)     # seconds; whoever takes longer hangs and is ended. The music is 2 s ahead
    def fail(s,x):
        """the plugin crashed or hung: the music goes on without it, and it is loaded again, at most three times in ten minutes"""
        if s.err or s.gone: return
        n=time.time(); s.fell=[q for q in s.fell if n-q<600]+[n]; s.err='这款插件意外退出，正在重新加载' if len(s.fell)<4 else '这款插件反复出错，已停用'; print(f'{s.id}: {type(x).__name__} {x}'[:160]); s.told and s.told(f'{s.id}: plugin ended by itself or hung ({type(x).__name__}), '+('loading it again' if len(s.fell)<4 else 'switched off'))
        if len(s.fell)<4: threading.Thread(target=s.again,daemon=True).start()
    def retry(s):
        if '正在重新加载' not in s.err: s.fell=[]; s.err='这款插件意外退出，正在重新加载'; threading.Thread(target=s.again,daemon=True).start()
    def again(s):
        try:
            s.p.kill(); time.sleep(1.); s.open(); s.ask('load',s.id); s.app={}; s.rev+=1; s.err=''; s.told and s.told(f'{s.id}: back again')
        except Exception as x: s.err='这款插件反复出错，已停用'; s.told and s.told(f'{s.id}: could not be loaded again: {x}'[:160])
    def ask(s,*a):
        b=pickle.dumps(a,5)
        with s.io:
            s.until=time.time()+s.MAX[a[0]]
            try:
                s.p.stdin.write(struct.pack('<I',len(b))+b); s.p.stdin.flush(); h=s.p.stdout.read(4)
                if len(h)<4: raise EOFError('process ended')
                ok,r=pickle.loads(s.p.stdout.read(struct.unpack('<I',h)[0]))
            finally: s.until=0.
        if not ok: raise RuntimeError(r)
        return r
    def watch(s,p):
        while p.poll() is None:
            time.sleep(.1); t=s.until
            if t and time.time()>t and p is s.p: p.kill()
    def close(s):
        s.gone=True
        try: s.p.stdin.close()
        except OSError: pass
    def apply(s):
        with s.lk: raw,pct,rev=dict(s.raw),s.pct,s.rev
        try: s.lat=s.ask('apply',raw,pct); s.app=raw
        except (OSError,EOFError,ValueError,pickle.PickleError) as x: s.fail(x)
        return rev
    def __call__(s,x,fs):
        try: return s.ask('run',x,fs)
        except (OSError,EOFError,ValueError,pickle.PickleError,RuntimeError) as e: s.fail(e); return np.full(x.shape,np.nan)
    def info(s,full=False): return s.ask('info',dict(s.raw),s.pct,full)
def unit_(p,t):
    u=(p.label or '').strip(); u=next((v for k,v in (('threshold','dB'),('freq','Hz'),('gain scale','%'),('gain','dB'),('attack','ms'),('release','ms'),('lookahead','ms'),('knee','dB'),('rms length','ms'),('rms mix','%'),('smooth','%')) if re.sub('side |target |output |dynamic ','',u.lower()).startswith(k)),'' if u.lower() in ('q','side q') else u); return '' if not u or u in t or not re.search(r'\d',t) or t[-1].isalpha() else ' '+u

OCT=[63*2**i for i in range(9)]
class Loud:
    """loudness before and after an effect (ear-weighted), and the band it changes most at this moment"""
    W={}
    def __init__(s): s.x=s.y=0.; s.n=0
    @classmethod
    def w(c,n,fs):
        if (n,fs) not in c.W:
            f=np.fft.rfftfreq(n,1/fs); k=(f*f/(f*f+38**2))**2*(1+2.51*(f/1500)**2)/(1+(f/1500)**2)*(f<20000); c.W[n,fs]=(np.hanning(n),k,[(f>=o/2**.5)&(f<o*2**.5) for o in OCT])
        return c.W[n,fs]
    def add(s,x,y,fs):
        s.now=None
        if float((x*x).mean())>=1.: return None     # louder than any recording can be: not used for the match
        h,k,b=s.w(x.shape[1],fs); X=(abs(np.fft.rfft(x*h))**2).sum(0); Y=(abs(np.fft.rfft(y*h))**2).sum(0); ex=float((X*k).sum()); ey=float((Y*k).sum())
        if ex>0 and np.isfinite(ey): a=max(1/(s.n+1),x.shape[1]/fs/40); s.x+=a*(ex-s.x); s.y+=a*(ey-s.y); s.n+=1
        bx=np.array([X[i].sum() for i in b]); by=np.array([Y[i].sum() for i in b]); s.now=(ex,ey,*(float(v) for v in (bx[:2].sum(),by[:2].sum(),bx[5:].sum(),by[5:].sum(),bx.sum(),by.sum()))); ok=bx>bx.sum()*1e-4+1e-12; r=np.where(ok,10*np.log10((by+1e-15)/(bx+1e-15)),0.); i=int(np.argmin(r)); j=int(np.argmax(r)); return (round(float(r[i]),1),OCT[i],round(float(r[j]),1),OCT[j])
    def gain(s): return min(16.,max(1/100,math.sqrt(s.x/s.y))) if s.x>0 and s.y>0 else 1.
class Spy:
    """what an effect adds to the music, measured live: everything in the output that no level or tone change of the input can explain (per frequency, averaged over about a second), split by order: 2nd, 3rd, 4th+5th harmonics (each fitted with what the lower ones could not explain); and the tone change itself"""
    C=40*2**(np.arange(31)*.3); LO=C*2**-.15; HI=C*2**.15   # 31 bands, 40 Hz to 20 kHz
    BK=13*np.arctan(.00076*C)+3.5*np.arctan((C/7500)**2); BK=BK[:,None]-BK[None]; MASK=10**(np.where(BK>=0,-12.*BK,27.*BK)/10)   # how far each band of the music hides its neighbours (steeper towards the bass)
    def __init__(s,odd=0): s.n=0; s.x=s.y=np.zeros((2,0)); s.out=None; s.fs=0; s.k=0; s.odd=odd   # odd: an effect that makes no even harmonics (tape): fit 3rd and 5th first
    def add(s,x,y,fs):
        if fs!=s.fs:
            s.fs=fs; s.N=N=2**round(math.log2(fs*.045)); f=np.fft.rfftfreq(N,1/fs); s.i=(f>=30)&(f<min(24000,fs*.45)); f=f[s.i]; s.h=np.hanning(N); s.hd=np.gradient(s.h)*N/8; df=fs/N; s.be=np.concatenate([[f[0]-df/2],f+df/2]); s.nm=2/(N*float((s.h**2).sum())); s.n=0; s.x=s.y=np.zeros((2,0)); s.out=None; s.M=max(8,round(fs/N))
        s.x=np.concatenate([s.x,x],1); s.y=np.concatenate([s.y,y],1)
        while s.x.shape[1]>=s.N: s.frame(s.x[:,:s.N],s.y[:,:s.N]); s.x=s.x[:,s.N:]; s.y=s.y[:,s.N:]
    def frame(s,x,y):
        F=lambda v,h:np.fft.rfft(v*h)[:,s.i]; q=x*x; Y=F(y,s.h)
        Z=np.stack([F(x,s.h),F(x,s.hd),*(F(v-v.mean(1,keepdims=True),s.h) for v in ((q*x,q*q*x,q,q*q) if s.odd else (q,q*x,q*q,q*q*x)))])   # the input, its first-order memory term (tone changes and delays), then powers 2 to 5
        v=[np.einsum('icf,jcf->ijf',Z,Z.conj()),np.einsum('cf,jcf->jf',Y,Z.conj()),(abs(Y)**2).sum(0)]; e=np.array([float((x*x).mean()),float((y*y).mean())]); p=np.array([abs(x).max(),abs(y).max()])
        if s.n==0: s.v=v; s.e=e; s.p=p
        else:
            a=max(1/(s.n+1),1/s.M); s.v=[o+a*(w-o) for o,w in zip(s.v,v)]; s.e=s.e+a*(e-s.e); s.p=np.maximum(p,s.p*.93)
        s.n+=1; s.k+=1
        if s.n>=8 and s.k%4==0: s.show()
    def show(s):
        G,c,yy=s.v; t=float(yy.sum())
        if t<=0 or s.e[0]<1e-9: s.out=None; return
        z=1e-30; G=G.copy(); c=c.copy(); d0=[G[i,i].real.copy() for i in range(6)]; res=yy.copy(); part=[]; xx=d0[0]+z; lin=abs(c[0])**2/xx
        for i in range(6):   # explain the output step by step; each step takes only what the earlier ones could not
            pv=np.maximum(G[i,i].real,d0[i]*1e-7)+z; g=np.minimum(res,abs(c[i])**2/pv); part.append(g); res=res-g
            for j in range(i+1,6):
                k=G[j,i]/pv; c[j]=c[j]-c[i]*k.conj()
                for l in range(i+1,6): G[j,l]=G[j,l]-k*G[i,l]
        ev,od,hi=(part[4]+part[5],part[2],part[3]) if s.odd else (part[2],part[3],part[4]+part[5]); new=res+ev+od+hi; pc=lambda v:float(f'{100*math.sqrt(max(0.,float(v.sum()))/t):.2g}')
        B=lambda v:np.maximum(0.,np.interp(s.HI,s.be,np.concatenate([[0.],np.cumsum(v)]))-np.interp(s.LO,s.be,np.concatenate([[0.],np.cumsum(v)])))+z
        m,a,li,xb=B(part[0]+part[1]),B(new),B(lin),B(xx); d=lambda v:[round(max(-120.,q),1) for q in (10*np.log10(v*s.nm)).tolist()]; top=m.max()
        s.out=dict(m=d(m),a=d(a),b=d(B(od)) if s.odd else None,t=[round(10*math.log10(p/q),1) if q>top*1e-6 else None for p,q in zip(li,xb)],n=pc(new),e=pc(ev),o=pc(od),q=pc(hi),h=round(float((10*np.log10(a/(s.MASK@m)))[m>top*1e-6].max()),1),c=round(db(s.p[1]/s.p[0])-10*math.log10(s.e[1]/s.e[0]),1))
class Add(Spy):
    """for an effect that leaves the music untouched and only adds (spec 'pure'): the added sound is known exactly, nothing has to be estimated; left and right are measured apart.
    Split by place: what falls on twice (three times) the frequency of a tone that is there now, and the rest"""
    r=0.; TOL=.035; TH=3e-3   # TOL: how far from the exact place still counts: 3.5 % for a wide vibrato, but never more than half the way to the sum tone of the neighbouring note; TH: tones weaker than this part of the strongest are left out
    def add(s,x,y,fs):
        if fs!=s.fs: s.fs=fs; s.d=max(1,round(fs/44100)); N=s.N=16384; f=np.fft.rfftfreq(N,s.d/fs); s.i=(f>=30)&(f<20000); g=f[s.i]; d=f[1]; s.f=f; s.h=np.hanning(N); s.be=np.concatenate([[g[0]-d/2],g+d/2]); s.nm=2/(N*float((s.h**2).sum())); s.n=0; s.x=np.zeros((4,0)); s.out=None; s.w=np.zeros((4,0))
        s.w=np.concatenate([s.w,np.concatenate([x,y-x])],1); k=s.w.shape[1]//s.d*s.d; q=s.w[:,:k].reshape(4,-1,s.d).mean(2); s.w=s.w[:,k:]; s.x=np.concatenate([s.x,q],1)
        while s.x.shape[1]>=s.N: s.frame(s.x[:,:s.N]); s.x=s.x[:,s.N//8:]
    def frame(s,v):
        P=abs(np.fft.rfft(v*s.h))**2; X,A=P[0]+P[1],P[2]+P[3]; k=np.flatnonzero((X[1:-1]>X[:-2])&(X[1:-1]>X[2:])&(X[1:-1]>X.max()*s.TH))+1; k=k[s.f[k]<1900]; n=len(X); m=np.zeros((2,n),bool); g=np.diff(k); i=g*s.f[1]>=15; a,b=k[np.r_[True,i]] if len(k) else k,k[np.r_[i,True]] if len(k) else k; g=np.r_[n,g[i],n]//2   # tones closer than 15 Hz are taken as one tone with vibrato
        for i in (0,1):
            if i==0 or s.r>.004: w=lambda c,h:np.maximum(1,np.minimum(h,np.maximum(3,(s.TOL*(2+i)*c).astype(int)))); q=np.bincount(np.maximum(0,(2+i)*a-w(a,g[:-1])),minlength=n+1)[:n+1]-np.bincount(np.minimum(n,(2+i)*b+w(b,g[1:])+1),minlength=n+1)[:n+1]; m[i]=np.cumsum(q)[:n]>0
        b=A[m[0]&m[1]].sum(); c=s.r**2/(1+s.r**2); v=np.array([A[m[0]&~m[1]].sum()+b*(1-c),A[m[1]&~m[0]].sum()+b*c]); C=A*np.where(m[1],np.where(m[0],c,1.),0.); a=max(1/(s.n+1),1/20); s.v=[X,A,v,C] if s.n==0 else [o+a*(w-o) for o,w in zip(s.v,(X,A,v,C))]; s.n+=1; s.k+=1
        # s.v[3]: where the 3rd harmonic is
        if s.n>=8 and s.k%4==0: s.show()
    def show(s):
        X,A,v,C=s.v; t=float(X.sum())
        if t*s.nm<2e-9: s.out=None; return
        B=lambda v:np.maximum(0.,np.interp(s.HI,s.be,np.concatenate([[0.],np.cumsum(v)]))-np.interp(s.LO,s.be,np.concatenate([[0.],np.cumsum(v)])))+1e-30
        m,a=B(X[s.i]),B(A[s.i]); d=lambda v:[round(max(-120.,q),1) for q in (10*np.log10(v*s.nm)).tolist()]; pc=lambda v:float(f'{100*math.sqrt(max(0.,float(v))/t):.2g}'); T=float(A.sum())
        s.out=dict(m=d(m),a=d(a),b=d(B(C[s.i])) if s.r>.004 else None,t=[0.]*len(m),n=pc(T),e=pc(v[0]),o=pc(v[1]),q=pc(T-v.sum()),h=round(float((10*np.log10(a/(s.MASK@m)))[m>m.max()*1e-6].max()),1),c=0.,w=round(100*float(v.sum()/(T+1e-30))))
class Sides(Add):
    """for the record player: also how much of the added sound is at the sides (left against right) and how much in the middle"""
    def frame(s,v):
        d=(v[2]-v[3])/2; q=np.array([2*float((d*d).sum()),float((v[2:]**2).sum())]); a=max(1/(s.n+1),1/20); s.g=q if s.n==0 else s.g+a*(q-s.g); super().frame(v)
    def show(s):
        super().show()
        if s.out: k=min(1.,s.g[0]/(s.g[1]+1e-30)); s.out.update(b=None,sd=float(f"{s.out['n']*math.sqrt(k):.2g}"),md=float(f"{s.out['n']*math.sqrt(1-k):.2g}"))
class Shade:
    """the same effect once more, for measuring only, with its wobble at 0: a tape that runs a little faster and slower would look like distortion to the measurement. What it gives is never heard"""
    def __init__(s,spec): s.u=Far(spec) if spec.get('own') else Unit({k:v for k,v in spec.items() if k not in ('programs','presets','spy')}); s.raw=None; s.fs=0
    def __call__(s,raw,x,fs):
        if raw!=s.raw or fs!=s.fs: s.raw=raw; s.fs=fs; s.u.raw.update(raw); s.u.apply(); s.d=None; s.b=[]; s.n=0
        y=s.u(x,fs)
        if s.d is None:   # find the delay once
            s.b.append((x,y)); s.n+=x.shape[1]
            if s.n<.7*fs: return None
            X=np.concatenate([a.mean(0) for a,_ in s.b]); Y=np.concatenate([b.mean(0) for _,b in s.b]); s.b=[]; m=len(X); f=np.fft.rfftfreq(2*m,1/fs)>300; c=np.fft.irfft(np.conj(np.fft.rfft(X,2*m)*f)*np.fft.rfft(Y,2*m)*f)[:BUD]; s.d=Dly(int(np.argmax(c))); s.d(x); return None
        return s.d(x),y
class Watch:
    """all live measuring happens here, on copies and in a thread of its own: the sound never waits for it. If the computer is busy, measurements are dropped, never music"""
    def __init__(s): s.q=collections.deque(); s.ev=threading.Event(); s.lk=threading.Lock(); s.gen=0; s.until=0.; s.lost=0; s.err=''; s.shade=None; s.check=Check(); s.clear(); threading.Thread(target=s.work,daemon=True).start()
    def clear(s):
        with s.lk: s.gen+=1; s.q.clear(); s.check=Check(); s.fast=collections.deque(maxlen=400); s.slow=collections.deque(maxlen=4000); s.st={}; s.last={}; s.buf=None
    def put(s,*job):
        if len(s.q)>60: s.q.clear(); s.lost+=1
        s.q.append((s.gen,s.lost,*job)); s.ev.set()
    def work(s):
        while True:
            s.ev.wait(); s.ev.clear()
            while True:
                try: j=s.q.popleft()
                except IndexError: break
                try: s.tap(*j) if len(j)>7 else s.look_at(*j) if len(j)==5 else s.music(*j)
                except Exception as e: s.err=f'{type(e).__name__} {e}'[:160]
    def look_at(s,gen,lost,at,x,rate):
        c=s.check
        if gen==s.gen: c.add(at,x,rate)
    def tap(s,gen,lost,at,k,key,x,y,fs,rate):
        key=(gen,lost,k,key)
        w=s.st.get(k) or s.st.setdefault(k,types.SimpleNamespace(spy=None,key=None,mark=0,tr=collections.deque(maxlen=20000))); how=key[3][2]
        if key!=w.key:
            if w.key and (w.key[0],w.key[2])==(gen,k) and w.key[3]!=key[3]: w.mark=at   # other settings: start the averages again
            w.key=key; w.spy=(Sides if len(how)>2 else Add)() if how and how[0]==1 else Spy(bool(how))
            if how and how[0]==1: w.spy.r=how[1]
        p=w.spy; n=p.k
        if how and how[0]=='tape' and how[2]:
            v=s.shade and s.shade(dict(how[2]),x,fs)
            if not v: return
            x,y=v
        p.add(x,y,fs)
        if p.k//4==n//4 or p.n<8: return
        with s.lk:
            if gen!=s.gen: return
            s.last[k]=p.out; s.slow.append((at,k,p.out))
            if p.out:
                v=p.out['n']; b=int(at/rate*2)
                if w.tr and w.tr[-1][0]==b: q=w.tr[-1]; w.tr[-1]=(b,q[1]+v,q[2]+1,max(q[3],v))
                else: w.tr.append((b,v,1,v))
    def music(s,gen,lost,at,x,rate,g):
        dec=max(1,round(rate/44100)); N=4096; lv=10*math.log10(float((x*x).mean())+1e-12)+g; x=x[:,:x.shape[1]//dec*dec].reshape(2,-1,dec).mean(2) if dec>1 else x
        if s.buf is None or s.buf[0]!=(gen,lost,rate): h=np.hanning(N); f=np.fft.rfftfreq(N,dec/rate); d=f[1]; s.buf=[(gen,lost,rate),np.zeros((2,N)),h,np.concatenate([[f[0]-d/2],f+d/2]),2/(N*float((h*h).sum()))]
        b=s.buf; b[1]=np.concatenate([b[1],x],1)[:,-N:]; c=np.concatenate([[0.],np.cumsum((abs(np.fft.rfft(b[1]*b[2]))**2).sum(0))]); v=10*np.log10((np.interp(Spy.HI,b[3],c)-np.interp(Spy.LO,b[3],c))*b[4]+1e-12)+g
        with s.lk:
            if gen==s.gen: s.fast.append((at,[round(q) for q in v.tolist()],round(lv,1)))
    def look(s,now,rate,start,k):
        """what belongs to the moment that is heard now, and a little ahead so that the page can draw it smoothly"""
        with s.lk: fast=list(s.fast); slow=s.slow; sp=next((q[2] for q in reversed(slow) if q[0]<=now and q[1]==k),None); w=s.st.get(k); tr=list(w.tr) if w else []; gen=s.gen; mark=w.mark if w else 0
        T=now/rate; a=max(start,mark if mark<=now else 0)/rate; w=[q for q in tr if a*2-1<=q[0]<=T*2]; n=sum(q[2] for q in w)
        return dict(gen=gen,now=round(T,3),fr=[[round(q[0]/rate,3),q[1],q[2]] for q in fast if now-.1*rate<=q[0]<=now+1.1*rate],tr=[[round(q[0]/2-T,1),round(q[1]/q[2],3)] for q in tr if T*2-120<=q[0]<=T*2],avg=round(sum(q[1] for q in w)/n,3) if n else None,top=max(q[3] for q in w) if n else None),sp
class Brake:
    """no effect may become louder than the music itself was in the last ten seconds (+4 dB; bass or treble alone +7 dB): stops accidents, whatever setting caused them"""
    def __init__(s): s.h=np.zeros(4); s.b=1.; s.on=0; s.p=s.q=0.
    def __call__(s,v,g,sec,lvl=0.):
        """v: energies before/after (weighted, bass, treble, all), g: gain that follows. Returns the extra gain, 1 = nothing to do"""
        x=np.array(v[0::2]); y=np.array(v[1::2])*g*g; s.h=np.maximum(x,s.h*10**(-.05*max(0.,sec)) if s.b<1 else s.h*10**(-.1*sec)); n=1.
        if s.h[0]>0 and np.isfinite(y).all():
            n=min(n,math.sqrt(2.51*s.h[0]/max(y[0],1e-30)))
            n=min(n,math.sqrt(3.16*s.h[3]/max(y[3],1e-30)))
            for i in (1,2):
                if y[i]>.1*s.h[3]: n=min(n,math.sqrt(5.*max(s.h[i],.02*s.h[3])/y[i]))
        # and in a soft part after a loud one: not more than 8 dB above the music of the same moment (0.4 s average; normal settings stay below 6.1); lvl 0 = not for this effect
        k=1-math.exp(-sec/.4); s.p+=k*(x[0]-s.p); s.q+=k*((y[0] if np.isfinite(y[0]) else 0.)-s.q)
        if lvl>1e-6 and s.q>6.31*s.p>0: n=min(n,math.sqrt(6.31*s.p/s.q))
        n=min(1.,n); s.on+=n<.97 and s.b>=.97; s.b=n if n<s.b else min(1.,s.b*10**(.15*sec)); return s.b
def nomatch(u): return u.spec.get('pure') or u.spec.get('nomatch')   # no level matching: 'pure' leaves the music alone; for the night levelling the slow matching would undo its work within a minute
class Station:
    def __init__(s,name): s.name=name; s.reset()
    def reset(s): s.u=None; s.ahead=None; s.rev=-1; s.mix=1.; s.w=0.; s.g=1.; s.dry=Dly(BUD); s.wet=Dly(BUD); s.dc=np.zeros((2,1)); s.hist=collections.deque(); s.hn=0; s.bad=0; s.mt=None; s.age=0.; s.since=9.; s.hold=0.; s.calm=True; s.tap=None; s.br=Brake(); s.bg=1.
    def swap(s,u,fs):
        s.mix=float(u.raw.get('mix',1.)) if u.spec.get('ownmix') else 1.; s.u=u; s.rev=u.apply(); s.wet=Dly(max(0,BUD-u.lat)); s.dc[:]=0; s.age=0.; new=u.loud is None or u.loud[0]!=s.rev; L=Loud() if new else u.loud[1]; u.loud=(s.rev,L); last=None; ys=[]
        for b in list(s.hist):
            y=u(b,fs); last=(b,y); s.age+=b.shape[1]/fs; ys.append(y)
            if b.shape[1]>1024 and s.age>.25: L.add(b,y,fs)
        if u.spec.get('autolag') and s.hn>fs*.6:
            # this effect changes its delay with its settings: find it, so that switching stays clean
            X=np.concatenate([a.mean(0) for a in s.hist]); Y=np.concatenate([q.mean(0) for q in ys]); n=len(X); f=np.fft.rfftfreq(2*n,1/fs); a=np.fft.rfft(X,2*n)*(f>300); b_=np.fft.rfft(Y,2*n)*(f>300); c=np.fft.irfft(np.conj(a)*b_)[:BUD]; j=int(np.argmax(c))
            if c[j]>.5*math.sqrt(float((abs(a)**2).sum()*(abs(b_)**2).sum()))/n: s.wet=Dly(max(0,BUD-j))
        s.g=1. if nomatch(u) else L.gain()
        if last: m=(last[1]*s.g).mean(1,keepdims=True)-last[0].mean(1,keepdims=True); s.dc=m if abs(m).max()<.2 and not u.spec.get('pure') else s.dc; s.wet(last[1])
    def run(s,x,fs,want,show,match):
        """want: effect or None; show False = keep computing but let the music pass untouched (blind test)"""
        xd=s.dry(x)
        try: return s.work(x,xd,fs,want,show,match)
        except Exception as e:
            u=want or s.u; s.u=None; s.w=0.; s.rev=-1; s.mt=s.tap=None; s.since=0.
            if u is not None and not u.err: u.err='这款效果出错，已停用；再点一次可以重新打开'; u.told and u.told(f'{u.id}: switched off, {type(e).__name__} {e} | '+' < '.join(f'{f.name}:{f.lineno}' for f in traceback.extract_tb(e.__traceback__)[-1:-4:-1]))
            return xd
    def work(s,x,xd,fs,want,show,match):
        n=x.shape[1]; out=xd
        if want is not None and (want.err or want is s.u and want.rev==s.rev): tgt=want if not want.err else None
        else: tgt=want if want is None or s.calm and (s.since>=s.hold or want is not s.u) else s.u   # many quick changes: take them together; none while the sound is behind
        wait=tgt is not None and tgt is s.u and tgt.rev!=s.rev and (s.since<s.hold or not s.calm); s.since+=n/fs
        same=wait or tgt is not None and tgt is s.u and tgt.rev==s.rev
        if s.w==0 and not same:
            s.u=None
            if tgt is not None: t0=time.perf_counter(); s.swap(tgt,fs); s.since=0.; s.hold=max(.4,6*(time.perf_counter()-t0)); same=True
        s.hist.append(x); s.hn+=n
        while s.hn-s.hist[0].shape[1]>1.2*fs: s.hn-=s.hist.popleft().shape[1]
        s.mt=s.tap=None
        if s.u is None: return out
        if s.ahead is not None and hasattr(s.u.pl,'ahead'): s.u.pl.ahead=s.ahead     # the music that comes next, for effects that look ahead
        try: y=s.u(x,fs)
        except Exception as e: y=np.full(x.shape,np.nan); s.err=f'{type(e).__name__} {e}'[:160]     # whatever happens inside an effect, the music goes on
        if not np.isfinite(y).all() or np.sqrt((y*y).mean())>30*np.sqrt((x*x).mean())+.5:
            s.bad+=1; s.wet(np.zeros_like(x)); s.w=0.
            if s.bad>12: s.u.err='这款效果输出异常，已自动停用'
            return out
        L=s.u.loud[1]; ch=L.add(x,y,fs) if n>1024 and (s.age>.25 or L.n) else None; g1=L.gain() if match and not nomatch(s.u) else 1.; s.age+=n/fs; lim=10**(max(.15,.5*abs(db(g1/s.g)))*n/fs/20); g1=min(s.g*lim,max(s.g/lim,g1)) if s.w>0 else g1
        r=np.arange(1,n+1)/n; wv=s.wet(y); gr=s.g+(g1-s.g)*r
        if ch and L.now and not nomatch(s.u):
            b1=s.br(L.now,g1,n/fs,0. if s.name=='fun' else float((xd*xd).mean()))
            if b1<1 or s.bg<1: gr=gr*(np.interp(r*n,[0,min(n,.004*fs)],[s.bg,b1]) if b1<s.bg else s.bg+(b1-s.bg)*r)
            s.bg=b1
        e=wv*gr-xd; e=e*s.mix if s.mix<1 else e; s.g=g1; m=e.mean(1,keepdims=True); k=1-np.exp(-n/fs/.3); d1=s.dc+k*(m-s.dc); e=e-(s.dc+(d1-s.dc)*r); s.dc=d1
        q=getattr(s.u.pl,'pair',None); rec=s.u.id=='vinyl'
        if s.u.spec.get('spy') and (rec or q): s.tap=((id(s.u),s.rev,(1,.2,'sides') if rec else (1,s.u.pl.parameters['third'].v/100)),*q,fs) if q else None     # this effect knows itself what it adds; its own tone does not count as added
        elif s.u.spec.get('spy'): s.tap=(id(s.u),s.rev,s.u.spec.get('pure') and (1,s.u.pl.parameters['third'].v/100) or 'quiet' in s.u.spec and s.u.steady()),xd,(xd+e)/gr if s.mix<1 else wv,fs
        goal=1. if same and show else 0.; step=n/fs/.07; w1=s.w+min(step,max(-step,goal-s.w)); q=s.w+(w1-s.w)*r if w1!=s.w else w1; s.w=w1
        if s.w==0 and np.isscalar(q): out=xd
        else: out=xd+e*q
        s.mt=dict(pk=round(s.u.pl.pr,1) if s.u.id=='voice' else None,gr=[round(v,1) for v in s.u.pl.gr] if s.u.id=='care' else None,b=round(db(s.bg),1),c=ch,vu=[round(db(np.sqrt((out[i]**2).mean()))-LOUD,1) for i in (0,1)],g=round(db(s.g),1),n=round(db(np.sqrt((out*out).mean())+1e-9)-db(np.sqrt((xd*xd).mean())+1e-9),1)); return out
class Block: __slots__=('n','rate','at','song','bad','mt','W','wf','d','v','G','y','z','nx','lv','pk')     # one piece of music on the assembly line
POOL=ThreadPoolExecutor(3,thread_name_prefix='line')
class Rack:
    def __init__(s,log=print):
        s.log=log; s.units={}; s.why={}; s.lk=threading.RLock(); s.st={k:Station(k) for k in STATIONS}; s.on=True; s.match=True; s.fr=0; s.spk=None; s.sel={k:dict(id=None,on=False) for k in STATIONS}; s.test=None; s.show=True; s.song=None
        s.room=0.; s.rg=0.; s.late=0.; s.warming=False; s.cpu=0.; s.lim=0; s.faults=0; s.g=0.; s.drive=0.; s.meters=collections.deque(maxlen=1200); s.todo=collections.deque(); s.busy=''; s.far=set(); s.first=lambda i,u:None; s.watch=Watch(); s.front=front.Front(); s.stage=0; s.punch=punch.Punch(); s.hits=0; s.soft=False; s.reset(44100)
    def reset(s,rate):
        s.rate=rate; s.m=4 if rate<=48000 else 2 if rate<=96000 else 1; s.blk=BLK*4//s.m; s.up=Fir(lowpass(4)*s.m); s.dn=Fir(lowpass(4)); N=len(STATIONS)*BUD   # effects hear up to 24 kHz; anything above passes untouched
        s.d=Dly((256+N)//s.m); s.ud=Dly(N); s.gd=Dly(N,1); s.eo=s.ec=0; s.ef=1.; s.po=s.pc=None; s.eh=np.zeros((2,max(BLK*8,rate//4//BLK*BLK+BLK))); s.lz=np.zeros((2,2*LA)); s.line=[None]*s.STEPS; s.zp=np.zeros((2,PAST)); s.fifo=np.zeros((2,s.STEPS*s.blk)); s.iq=np.zeros((2,0)); s.ig=np.zeros((1,0)); s.sick=0; s.meters.clear(); s.at=0; s.watch.clear(); s.front.setup(rate); s.punch.lat(rate); s.punch.reset()
        for t in s.st.values(): t.reset()
        # a VST plugin must not be reset from the sound thread: some (IVGI, MJUC, CHOW) then stop working and pass the music unchanged. Silence clears what is left of the last song instead
        for i,u in list(s.units.items()):
            if 'native' in u.spec or 'airwindows' in u.spec: u.pl.reset()
            elif any(q['on'] and q['id']==i for q in s.sel.values()):
                try: [u(np.zeros((2,8192)),rate*s.m) for _ in range(-(-rate*s.m*2//5//8192))]
                except Exception as e: s.log(f'{i}: could not be cleared: {e}'[:200])
    def lag(s): return s.STEPS*s.blk+s.d.n+LA+s.front.lat(s.rate)+s.punch.lat(s.rate)
    def heal(s):
        """something in the chain itself holds a broken number: every memory except that of the plain music starts afresh, the effects fade in again"""
        N=len(STATIONS)*BUD; s.faults+=1; s.up=Fir(lowpass(4)*s.m); s.dn=Fir(lowpass(4)); s.ud=Dly(N); s.gd=Dly(N,1); s.eo=s.ec=0; s.ef=1.; s.po=s.pc=None; s.eh=np.zeros_like(s.eh)
        for t in s.st.values(): t.reset()
        for u in list(s.units.values()):
            if 'native' in u.spec: u.pl.reset()
    def begin(s,rate,preview=None):
        """a new stream: learn the loudness from its first second, then start clean with the effects already in place"""
        s.g=s.drive; s.reset(rate); s.warming=True
        if preview is not None and preview.shape[1]>rate//4:
            for i in range(0,preview.shape[1]-s.blk+1,s.blk): s.run(preview[:,i:i+s.blk],rate)
            for i in range(s.STEPS-1): s.step(None)
            keep={k:(t.u,t.rev,t.g,t.w,t.dc.copy()) for k,t in s.st.items()}; wet={k:t.wet.n for k,t in s.st.items()}; mx={k:t.mix for k,t in s.st.items()}; fq=s.front.state(); s.reset(rate); s.front.go_on(fq)
            for k,(u,rev,g,w,dc) in keep.items():
                t=s.st[k]
                if u is not None: t.u,t.rev,t.g,t.w,t.dc=u,rev,u.loud[1].gain() if s.match and not nomatch(u) else 1.,w,dc*0; t.mix=mx[k]; t.wet=Dly(wet[k]); t.age=1.
        s.lim=0; s.rg=s.room; s.late=0.; s.warming=False
    def want(s,k):
        q=s.sel[k]; u=s.units.get(q['id']) if q['on'] and s.on else None; return u,(s.show if s.test and (s.test=='all' or s.test==k) else True)
    # The assembly line: tube | tape | vinyl, repair, night | the way out. Every step works on a block of its own at the same moment, each one block behind the step before it.
    # Every step still gets every block once and in order, so the sound is exactly the same as one after the other; it only comes later: STEPS-1 blocks for the line and one for odd ends at the entrance. The music is worked out ahead anyway.
    STEPS=4; GROUPS=(('tube',),('tape',),('fun','fix','night'))
    def machines(s,b,ks):
        for k in ks:
            t=s.st[k]
            if k=='fix':
                c=s.units.get('care'); g=b.song     # the brightness belongs to one song only: not used before its beginning or after its end; at the end the spotlight looks for a singer again
                if c is not None and hasattr(c.pl,'stage'):
                    c.pl.treble=g[3] if g and g[1]-b.rate<=b.at<g[2] else None
                    if g and b.at<g[2]<=b.at+b.n: c.pl.stage.song()
            t.ahead=(b.nx,PAST-STATIONS.index(k)*BUD) if b.nx is not None else None; b.y=t.run(b.y,b.rate*s.m,b.W[k][0],b.W[k][1],s.match)
            if t.mt: b.mt[k]=t.mt; t.mt['sp']=s.watch.last.get(k)
            if t.tap: s.watch.put(b.at+b.n,k,*t.tap,b.rate)
    def wayout(s,b):
        try: s.leave(b)
        except Exception as e:
            s.log(f'way out: {type(e).__name__} {e} | '+' < '.join(f'{f.name}:{f.lineno}' for f in traceback.extract_tb(e.__traceback__)[-1:-4:-1])); s.sick=2; s.fifo=np.concatenate([s.fifo,np.clip(b.d*HEAD,-1,1-2**-31)],1)
    def leave(s,b):
        n,rate,d=b.n,b.rate,b.d; r=np.arange(1,n+1)/n; Gd=np.where(b.G==0,1.,b.G); e=s.dn((b.y-b.v)/Gd)[:,::s.m]
        if not b.bad and not np.isfinite(e).all(): b.bad=True; s.sick=max(s.sick,1)     # broken numbers stop here: the plain music goes on, and nothing after this ever sees them
        out=d if b.bad or not e.any() else d+e
        s.punch.on=bool(s.hits and s.on and (s.show or s.test!='all')); s.punch.q=punch.STEPS[s.hits]*(-1 if s.soft else 1); out=s.punch.process(out,rate)     # hits: after the machines and the night function, which would round them off again
        if not np.isfinite(out).all(): out=d; s.sick=2     # the headphone stage would turn broken numbers into silence without telling anybody
        if s.ef>=1 and b.wf!=s.ec:
            s.eo,s.po=s.ec,s.pc; s.ec=b.wf; s.pc=None; s.ef=0.
            if b.wf:
                s.pc=PFir(fir300(*b.wf,rate))
                for i in range(0,s.eh.shape[1],BLK): s.pc(s.eh[:,i:i+BLK])
        s.eh=np.concatenate([s.eh,out],1)[:,-s.eh.shape[1]:]
        if s.ec or s.ef<1:
            q1=min(1.,s.ef+n/rate/.12); w=s.ef+(q1-s.ef)*r; pf=lambda p:np.concatenate([p(out[:,i:i+BLK]) for i in range(0,n,BLK)],1); c=pf(s.pc) if s.pc else out; out=c if s.ef>=1 else c*w+(pf(s.po) if s.po else out)*(1-w); s.ef=q1
        s.front.on=bool(s.stage and s.on and (s.show or s.test!='all')); out=s.front.process(out,rate)     # headphones: after all effects, so that these work on the music as it was recorded
        if not np.isfinite(out).all(): out=d; s.sick=2     # last check before the sound leaves: the plain music instead of anything broken
        q=s.rg; s.rg+=min(12*n/rate,max(-12*n/rate,s.room-s.rg)); out=out*HEAD      # room for repaired tops: the same for the whole song
        if q or s.rg: out=out*10**(-(q+(s.rg-q)*r)/20)
        s.meters.append((b.at+n,b.mt,b.lv,b.pk)); s.fifo=np.concatenate([s.fifo,s.guard(out)],1)
    def step(s,b):
        """moves the line on by one block (None: nothing new comes in)"""
        s.line=[b]+s.line[:s.STEPS-1]; L=s.line; J=[(s.machines,L[i],ks) for i,ks in enumerate(s.GROUPS) if L[i]]+([(s.wayout,L[-1])] if L[-1] else [])
        b2=L[2]; look=b2 and any(b2.W[k][0] is not None and hasattr(getattr(b2.W[k][0],'pl',None),'ahead') for k in s.GROUPS[2])
        if look:     # the last PAST samples before this block, the block itself and the two that follow, as they entered the machines
            e=np.zeros_like(b2.z); b2.nx=np.concatenate([s.zp,b2.z,L[1].z if L[1] else e,L[0].z if L[0] else e],1)
        if b2: s.zp=b2.z[:,-PAST:]
        busy=sum(any(s.st[k].u is not None or L[i].W[k][0] is not None for k in ks) for i,ks in enumerate(s.GROUPS) if L[i])+bool(s.stage or s.hits)
        if busy>1:
            own=next((q for q in J if len(q)>2 and q[2]==('tape',)),J[0]); F=[POOL.submit(*q) for q in J if q is not own]     # the tape plugin always stays on this thread
            try: own[0](*own[1:])
            finally: E=[f.exception() for f in F]
            for x in E:
                if x: raise x
        else:
            for q in J: q[0](*q[1:])
        if s.sick:
            if s.sick>1: s.front.reset(); s.punch.reset()
            s.sick=0; s.heal()     # the plain music instead of anything broken, also for the blocks that are still on the line
            for q in s.line:
                if q: q.bad=True
    def run(s,x,rate):
        t0=time.perf_counter(); n=x.shape[1]; x=x.astype(np.float64)
        if not np.isfinite(x).all(): x=np.nan_to_num(x,nan=0.,posinf=0.,neginf=0.)
        if np.abs(x).max(initial=0.)>4: x=np.clip(x,-4,4)     # no recording is louder than 1; repaired tops reach 2
        for t in s.st.values(): t.calm=s.warming or s.late<.25
        g0=s.g; s.g=s.g+min(1.5*n/rate,max(-6*n/rate,s.drive-s.g)); N=n*s.m; G=10**((g0+(s.g-g0)*np.arange(1,N+1)[None]/N)/20); q=s.blk
        if s.iq.shape[1] or n!=q: s.iq=np.concatenate([s.iq,x],1); s.ig=np.concatenate([s.ig,G],1)     # where one song joins the next there are odd ends: they wait until a whole block is there
        else: s.block(x,G,rate)
        while s.iq.shape[1]>=q: x,s.iq=s.iq[:,:q],s.iq[:,q:]; G,s.ig=s.ig[:,:q*s.m],s.ig[:,q*s.m:]; s.block(x,G,rate)
        out=s.fifo[:,:n]; s.fifo=s.fifo[:,n:]; t0=time.perf_counter()-t0; s.cpu=.98*s.cpu+.02*t0/(n/rate); s.late=max(0.,s.late+t0-n/rate); return out
    def block(s,x,G,rate):
        n=x.shape[1]; b=Block(); b.n,b.rate,b.at,b.song,b.bad,b.mt=n,rate,s.at,s.song,False,{}
        with s.lk: b.W={k:s.want(k) for k in STATIONS}; b.wf=(s.fr,s.spk) if s.fr and s.on and (s.show or s.test not in ('all','fr')) else 0
        b.d=s.d(x)
        if s.m>1: u=np.zeros((2,n*s.m)); u[:,::s.m]=x; u=s.up(u)
        else: u=s.up(x)
        v=u*G; b.v=s.ud(v); b.G=s.gd(G); b.y=b.z=v; b.nx=None; pk=float(np.abs(x).max()); b.lv=round(db(np.sqrt((x**2).mean())),1); b.pk=round(db(pk),1); s.at+=n
        s.watch.put(s.at,x,rate)
        if s.watch.until>time.time(): s.watch.put(s.at,x,rate,s.g)
        s.step(b)
    def guard(s,x):
        """look-ahead limiter: does nothing (bit-exact) unless a peak, also one between two samples, would pass -1 dB (it aims at -1.2 because its own estimate is a little short)"""
        v=np.concatenate([s.lz,x],1); s.lz=v[:,v.shape[1]-2*LA:]; n=x.shape[1]; o=v[:,LA:LA+n]; p=np.abs(v).max(0)
        if p.max()<=.5: return o
        if True:   # peaks between the samples; the last 12 samples are not complete yet and are left out by K
            w=np.lib.stride_tricks.sliding_window_view(np.pad(v,((0,0),(11,12))),24,axis=1); q=np.abs(w@TPF[s.m]).max((0,2)); p=np.maximum(p,np.maximum(q,np.r_[0.,q[:-1]]))
        if p[LA-K:LA+n+K].max()<=TP: return o
        need=np.where(p>TP,.995*TP/np.maximum(p,1e-9),1.); a=np.lib.stride_tricks.sliding_window_view(need[LA-K:LA+n+K],K+1).min(1); h=np.hanning(K+3)[1:-1]; g=np.convolve(a,h/h.sum(),'valid'); s.lim+=int((need[LA:LA+n]<1).sum()); return np.clip(o*g[:n],-1,1-2**-31)
    # --- loading happens on the main thread only
    def need(s,i,first=False):
        with s.lk:
            if i in s.units or i in s.why or i in s.todo or i in s.far or i not in CATALOG: return
            (s.todo.appendleft if first else s.todo.append)(i)
    def load_one(s):
        with s.lk:
            if not s.todo: return False
            i=s.todo.popleft(); own=CATALOG[i].get('own')
            if own: s.far.add(i)
            else: s.busy=i
        if own: threading.Thread(target=s.load_now,args=(i,Far),daemon=True).start()
        else: s.load_now(i,Unit); s.busy=''
        return True
    def load_now(s,i,kind):
        spec=CATALOG[i]
        try:
            if spec.get('file') and not os.path.exists(spec['file']): raise FileNotFoundError(spec.get('miss','没有安装'))
            u=kind(spec); u.told=s.log; s.first(i,u)
            if 'quiet' in spec: s.watch.shade=Shade(spec)   # plugins can only be made on the main thread, not where the measuring happens
            with s.lk: s.units[i]=u
            s.log(f'{i}: ready in {u.load:.1f} s, {len(u.par)} settings, {len(u.progs)} built-in presets')
        except Exception as e: s.why[i]=str(e)[:200]; s.log(f'{i}: {type(e).__name__} {e}'[:260])
        s.far.discard(i)
