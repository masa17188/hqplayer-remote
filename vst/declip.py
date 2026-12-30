"""Clipping repair: many loud records were cut flat at one level while they were made. This finds that level and works out the missing tops again from the
sound around them. A record that was not cut passes unchanged. Where the tops were cut clean (lossless), only the cut samples are written; where they are
uneven (squeezed or resampled after the cut) their edges cannot be told apart to the sample, and a few neighbours close below the level are worked out as well.
Works on the file's own samples, before any effect, and only on sound that has already been read ahead: it adds no delay."""
import collections,math,threading,time,struct,subprocess,sys,os,weakref
if __name__=='__main__': sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import boot
import numpy as np
UNDER=.12; WIDE=.3; HOLE=.95; ROUGH=.005; MOM=.8; END=1e-3     # dB below the level that count as cut: for uneven tops, and next to them; unevenness (dB) from which tops count as uneven; momentum and last threshold of the calculation
db=lambda v:20*math.log10(max(float(v),1e-12))
def plateaus(x,rate,low=.2):
    """flat tops with corners, in one channel: (middle, level, width, unevenness in dB). A natural top is round: its height follows from how steeply it is entered and how wide it is. A cut one is far too low for that"""
    a=np.abs(x); d=np.abs(np.diff(x)); k=max(1,round(rate/48000)); m=max(4,3*k+1)
    f=(d<.0045*a[1:]/k)&(a[1:]>low); e=np.diff(np.r_[0,f.astype(np.int8),0]); l=np.flatnonzero(e==1); r=np.flatnonzero(e==-1); q=(r-l+1>=m)&(l>=3*k)&(r+3*k<len(x)); l,r=l[q],r[q]      # samples l..r
    if not len(l): return np.zeros((4,0))
    s=np.sign(x[l]); up=lambda i:x[i]*s; W=r-l+1; L=up((l+r)//2); i=np.minimum(l[:,None]+(np.arange(9)*(W[:,None]-1)//8),r[:,None]); v=x[i]*s[:,None]; top=v.max(1); edge=np.minimum(up(l),up(r)); lev=np.median(v,1)
    slope=np.minimum(up(l)-up(l-3*k),up(r)-up(r+3*k))/(3*k)                                        # the flatter of the two sides counts
    ok=(slope>0)&(slope*W/4>3*(top-edge)+.004*lev)&(top-v.min(1)<.02*lev); return np.stack([((l+r)/2)[ok],lev[ok],W[ok].astype(float),20*np.log10(lev[ok]/v.min(1)[ok])])
class Finder:
    """the level at which this song was cut, for each channel. Learns while the sound is read ahead"""
    NEED=6; WIN=30.
    def __init__(s,rate): s.rate=rate; s.ev=[collections.deque(maxlen=6000) for _ in range(2)]; s.old=np.zeros((2,0)); s.at=0; s.lk=threading.Lock(); s.known=[{},{}]; s.rough=[{},{}]; s.pk=collections.deque(maxlen=4000)
    def add(s,x):
        """x follows directly on what came before"""
        k=64*max(1,round(s.rate/48000)); y=np.concatenate([s.old,x],1); o=s.at-s.old.shape[1]
        if x.shape[1]:
            with s.lk: s.pk.append((s.at,*(db(v) for v in np.abs(x).max(1))))
        with s.lk: q=[v[1:] for v in s.pk if v[0]>=s.at-s.WIN*s.rate]
        for c in range(2):
            P=plateaus(y[c],s.rate,.2*min(1.,max(.25,10**(max((v[c] for v in q),default=0.)/20))))       # a record turned down after the cut is judged by its own peaks
            with s.lk:
                for m,l,w,u in P.T.tolist():
                    if m+o>(s.ev[c][-1][0] if s.ev[c] else -1)+.5: s.ev[c].append((m+o,20*math.log10(l),w,u))
        s.at+=x.shape[1]; s.old=y[:,-k*2:].copy()
    def level(s,c,at,start=0):
        """where this channel is cut around position 'at' (dBFS), None = nowhere. Only the song that begins at 'start' counts"""
        with s.lk: q=max(start,at-s.WIN*s.rate); L=[v[1] for v in s.ev[c] if v[0]>=q]; U=[v[3] for v in s.ev[c] if v[0]>=q]; M=[v[c+1] for v in s.pk if v[0]>=q]
        if len(L)>=s.NEED and M:       # M is empty for a moment when a song has just begun
            L=np.array(L); h,e=np.histogram(L,np.arange(-27,3.01,.1)); h2=h[:-1]+h[1:]; j=int(np.argmax(h2*(1+np.arange(len(h2))*1e-6))); lo,hi=e[j],e[j+2]; n=int(h2[j]); above=int((L>hi+.05).sum())
            near=float(np.mean(h[max(0,j-20):max(1,j-1)]))*2                                          # how many flat tops lie by chance at any level just below
            if n>=s.NEED and n>=.08*len(L) and n>=6*near and above<=.3*n and np.percentile(M,97)<=hi+.7: g=(L>=lo)&(L<=hi); s.known[c]={start:float(np.median(L[g]))}; s.rough[c]={start:float(np.median(np.array(U)[g]))}
        v=s.known[c].get(start)
        if v is not None and len(M)>20 and np.percentile(M,90)>v+1.5: s.known[c].pop(start,None); v=None       # much louder music than that has come since: it was not the limit of this record
        return v
    def under(s,c,start):
        """(how far below the level a sample still counts as cut (dB), whether the tops are uneven)"""
        v=s.known[c].get(start); u=s.rough[c].get(start,1.)
        if v is None: return UNDER,False
        return (UNDER,True) if u>ROUGH else (max(.0015,2*u,20*math.log10(1+2.5/32768/10**(v/20))),False)
def cut(v,T,wide,rate):
    """which samples of one channel are to be worked out again. T = level less the allowance (linear)"""
    a=np.abs(v); b=a>=T
    if not wide or not b.any(): return b
    k=max(1,round(rate/48000)); n=len(b); c=np.cumsum(np.r_[0,b]); g=4*k; i=np.arange(n); near=c[np.minimum(i+g+1,n)]-c[np.maximum(i-g,0)]>0; q=near&(a>=T*10**(-(WIDE-UNDER)/20)); d=np.diff(np.r_[1,q.astype(np.int8),1]); l=np.flatnonzero(d==-1); r=np.flatnonzero(d==1)      # l..r-1 = holes
    for x,y in zip(l,r):
        if y-x<=2*k and x>0 and y<n and (a[x:y]>=HOLE*T).all(): q[x:y]=True
    return q
class Repair:
    def __init__(s,rate,rounds=40,ov=2):
        s.rate=rate; s.N=4096*max(1,round(rate/48000)); s.H=s.N//ov; w=np.sin(np.pi*(np.arange(s.N)+.5)/s.N).astype(np.float32); s.w=w; s.w2=w*(2/ov); s.rounds=rounds; s.fw=np.sqrt(1+(np.fft.rfftfreq(s.N,1/rate)/2000)**2).astype(np.float32)     # treble has to stand out more to count as music
    def margin(s): return 2*s.N
    def __call__(s,x,T,a,b,top=4.,rounds=None,budget=None,wide=(False,False)):
        """x: two channels with sound on both sides; T: level per sample or per channel (linear, inf = not cut). Gives x[:,a:b] with the tops worked out again, and how many samples that were"""
        t0=time.perf_counter(); N,H,it=s.N,s.H,rounds or s.rounds; bd=[cut(x[c],T[c],wide[c],s.rate) for c in range(2)]; left=sum(bool(q[a:b].any()) for q in bd); out=x[:,a:b].copy(); cnt=0
        for c in range(2):
            v=x[c]; bad=bd[c]
            if not bad[a:b].any(): continue
            n=len(v); m=n+(-(n-N))%H if n>N else N; y=np.zeros(m,np.float32); y[:n]=v; B=np.zeros(m,bool); B[:n]=bad
            I=np.arange(0,m-N+1,H)[:,None]+np.arange(N); I=I[B[I].any(1)]; J=I.ravel(); bi=np.flatnonzero(B); X=y[bi]; up=X>0; e=y.copy(); cover=np.bincount(J,(np.broadcast_to(s.w*s.w2,I.shape)).ravel(),m)[bi]; edge=cover<.99
            Z=np.fft.rfft(e[I]*s.w); g=float(np.abs(Z).max())*.1; i=0; old=X.copy(); t1=time.perf_counter(); end=None if budget is None else t1+(budget-(t1-t0))/left; left-=1
            while i<it:
                if i==2 and end: q=(time.perf_counter()-t1)/2; it=int(min(it,max(12,(end-t1)/q)))     # as many rounds as the time allows
                l=g*END**(i/(it-1))*s.fw; P=Z.real**2+Z.imag**2; q=np.fft.irfft(Z*np.maximum(0,1-l*l/np.maximum(P,1e-20)),N).astype(np.float32)*s.w2; u=np.bincount(J,q.ravel(),m)[bi]; u=np.where(edge,X,u)
                u=np.where(up,np.clip(u,X,top),np.clip(u,-top,X)); z=u+MOM*(u-old) if i<it-1 else u; old=u; e[bi]=np.where(up,np.clip(z,X,top),np.clip(z,-top,X))       # with momentum: wide tops get to their height in far fewer rounds
                if i<it-1: Z=np.fft.rfft(e[I]*s.w)
                i+=1
            r=e[a:b]; k=bad[a:b]; out[c][k]=r[k]; cnt+=int(k.sum())
        return out,cnt

# ---------------------------------------------------------------- the calculation runs in a process of its own, so that the music never waits for it
HD=struct.Struct('<8i4d')
def work():
    i,o=sys.stdin.buffer,sys.stdout.buffer; R={}
    while True:
        h=i.read(HD.size)
        if len(h)<HD.size: return
        k,rate,n,a,b,w0,w1,_,t0,t1,top,budget=HD.unpack(h); x=np.frombuffer(i.read(8*n),'<f4').reshape(2,n)
        r=R.setdefault(rate,Repair(rate)); y,_=r(x,(t0,t1),a,b,top,budget=budget,wide=(w0,w1)); m=b''; c=[]
        for q in range(2): j=np.flatnonzero(y[q]!=x[q,a:b]); c.append(len(j)); m+=j.astype('<i4').tobytes()+y[q][j].astype('<f4').tobytes()
        o.write(struct.pack('<3i',k,*c)+m); o.flush()
class Worker:
    def __init__(s): s.lk=threading.Lock(); s.p=None; s.n=0; s.bad=0
    def __call__(s,x,rate,T,a,b,top,budget,wide=(0,0)):
        """((places, values), (places, values)) that differ from x[:,a:b]; None = no answer"""
        with s.lk:
            if s.bad>4: return None
            tm=None
            try:
                if not s.p or s.p.poll() is not None: s.p=subprocess.Popen([sys.executable,'-X','utf8',os.path.abspath(__file__),'--work'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=0x08004000 if os.name=='nt' else 0,env={**os.environ,'OPENBLAS_NUM_THREADS':'1'})
                p=s.p; tm=threading.Timer(15,p.kill); tm.start(); s.n+=1
                p.stdin.write(HD.pack(s.n&0xffffff,rate,x.shape[1],a,b,int(wide[0]),int(wide[1]),0,T[0],T[1],top,budget)+x.astype('<f4').tobytes()); p.stdin.flush(); h=p.stdout.read(12)
                if len(h)<12: raise OSError('gone')
                r=[]
                for c in struct.unpack('<3i',h)[1:]: j=np.frombuffer(p.stdout.read(4*c),'<i4'); v=np.frombuffer(p.stdout.read(4*c),'<f4'); r.append((j,v))
                s.bad=0; return r
            except (OSError,ValueError):
                s.bad+=1
                if s.p: s.p.kill()
                s.p=None; return None
            finally:
                if tm: tm.cancel()
class Pool:
    """several of them: at the start of a song ten seconds are needed almost at once"""
    N=max(1,min(4,(os.cpu_count() or 4)//4))
    def __init__(s): s.w=[Worker() for _ in range(s.N)]; s.free=threading.Semaphore(s.N); s.lk=threading.Lock(); s.busy=set()
    def __call__(s,*a):
        with s.free:
            with s.lk: k=min((i for i in range(s.N) if i not in s.busy),key=lambda i:(not s.w[i].p,i)); s.busy.add(k)
            try: return s.w[k](*a)
            finally:
                with s.lk: s.busy.discard(k)
    def warm(s):
        """starting a process takes longer than a piece of music may take"""
        if not s.w[-1].p: x=np.zeros((2,8),np.float32); [threading.Thread(target=w,args=(x,44100,(9.,9.),0,8,4.,.1),daemon=True).start() for w in s.w if not w.p]
WORK=Pool(); SET=dict(on=False,room=3.,much=1.); UP=1.5     # dB above full scale that pass without any extra room
class Fixer:
    """belongs to one stream of music: looks for the cut level in what was read ahead and has the tops repaired before the music gets there"""
    PIECE=1.; SOON=1.5; LOOK=4.; WAIT=.5     # WAIT: the longest that the start of a song may take longer, in seconds, and only when its first seconds were cut
    def __init__(s,st): s.st=weakref.ref(st); s.rate=st.rate; s.find=Finder(st.rate); s.pos=0; s.a=0; s.seg=collections.deque(); s.on=False; s.done=[]; s.pics=collections.deque(maxlen=4000); s.late=0; s.wait=s.WAIT; s.open=set(); s.M=Repair(st.rate).margin(); threading.Thread(target=s.loop,daemon=True).start()
    def loop(s):
        while True:
            st=s.st()
            if st is None or st.dead: return
            try: w=s.step(st)
            except Exception: w=False; s.a+=s.rate
            del st
            if not w: time.sleep(.03)
    def sound(s,st,a,b):
        """raw sound a..b of the stream, silence where there is none"""
        o=np.zeros((2,b-a),np.float32)
        with st.cv: p=st.first; L=list(st.blk)
        for q in L:
            e=p+q.shape[1]
            if e>a and p<b: u,v=max(a,p),min(b,e); o[:,u-a:v-a]=q[:,u-p:v-p]
            p=e
        return o
    def step(s,st):
        r=s.rate; have,end,given=st.have,st.end,st.given
        if have-s.pos>=r//4 or end and have>s.pos: s.pos=max(s.pos,st.first); b=min(have,s.pos+r); s.find.add(s.sound(st,s.pos,b).astype(np.float64)); s.pos=b; k=max([k for k in st.marks if k<=b],default=0); [s.find.level(c,b,k) for c in (0,1)]; return True
        if not SET['on']: s.a=max(s.a,given or 0); return False
        if given is not None and s.a<given: s.a=given+int(.15*r)
        a=s.a; first=s.wait>0 and a-st.base<14*r; near=given is not None and a-given<(4. if first else s.SOON)*r      # the music is close behind: less time for each piece
        if len(s.open)>=Pool.N or a>=have or not (end or have-a>=s.LOOK*r or near and have>=a+int(s.PIECE*r)+s.M): return False
        m=max([k for k in st.marks if k<=a],default=0); nx=min([k for k in st.marks if k>a],default=1<<62); b=min(a+int(s.PIECE*r),nx,have); T=[s.find.level(c,s.find.at,m) for c in (0,1)]; U=[s.find.under(c,m) for c in (0,1)]; T=[math.inf if v is None else 10**((v-U[c][0])/20) for c,v in enumerate(T)]; wide=tuple(q[1] for q in U)
        if min(T)==math.inf: s.on_to(st,b); return True
        x=s.sound(st,a-s.M,b+s.M); bad=(cut(x[0],T[0],wide[0],r)|cut(x[1],T[1],wide[1],r))[s.M:s.M+b-a+1]
        if b not in (nx,have):      # end where nothing is missing
            ok=np.flatnonzero(~(bad[1:-1]|bad[2:]))
            if len(ok): b=a+int(ok[-1])+1
        if not bad[:b-a].any(): s.on_to(st,b); return True
        s.open.add(a); s.a=b; threading.Thread(target=s.piece,args=(x,a,b,T,.5*(b-a)/r*(.3 if near else 1),wide),daemon=True).start(); return True
    def on_to(s,st,b):
        with st.cv: s.a=b; st.cv.notify_all()
    def clear(s): return min(s.open|{s.a})     # everything before this place is finished
    def piece(s,x,a,b,T,budget,wide):
        try: s.repair(x,a,b,T,budget,wide)
        finally:
            s.open.discard(a); st=s.st()
            if st is not None:
                with st.cv: st.cv.notify_all()
    def repair(s,x,a,b,T,budget,wide):
        r=s.rate; z=WORK(x,r,T,s.M,s.M+b-a,10**((UP+SET['room'])/20),budget,wide); st=s.st()
        if z is None or st is None: return
        with st.cv:
            if st.given is not None and a<st.given: s.late+=1; return
            s.seg.append((a,b,[(j.astype(np.int64)+a,v) for j,v in z])); p=s.pic(x,z,a)
            if p: s.pics.append(p)
            while s.pics and s.pics[0][0]<st.first: s.pics.popleft()
            while s.seg and s.seg[0][1]<st.first: s.seg.popleft()
        tops=sum(int((np.diff(j)>1).sum())+1 for j,_ in z if len(j)); up=max((float((np.abs(v)/np.maximum(np.abs(x[c,s.M+j]),1e-9)).max()) for c,(j,v) in enumerate(z) if len(j)),default=1.); s.done.append((a,tops,20*math.log10(up))); del s.done[:-4000]
    def pic(s,x,z,a):
        """the top of this piece that gained most, for the picture on the page: (place, before, after, first and last flat point, step), always drawn upwards"""
        best=None
        for c,(j,v) in enumerate(z):
            if not len(j): continue
            q=np.flatnonzero(np.diff(j)>1); l=np.r_[0,q+1]; r=np.r_[q,len(j)-1]; g=np.r_[0,np.cumsum(np.abs(v)-np.abs(x[c,s.M+j]))]; g=(g[r+1]-g[l])*(r-l>=2); k=int(g.argmax())
            if g[k]>0 and (best is None or g[k]>best[0]): best=(g[k],c,int(j[l[k]]),int(j[r[k]]))
        if best is None: return None
        _,c,l,r=best; n=max(int(s.rate*.0007),2*(r-l+1)); u=max(0,s.M+l-n); w=min(x.shape[1],s.M+r+n+1); o=x[c,u:w].astype(np.float32).copy(); h=o.copy(); j,v=z[c]; e,f=np.searchsorted(j,(u-s.M,w-s.M)); h[j[e:f]+s.M-u]=v[e:f]; k=-1. if o[s.M+l-u]<0 else 1.; t=max(1,math.ceil(len(o)/180))
        return a+l,k*o,k*h,s.M+l-u,s.M+r-u,t
    def put(s,x,at):
        """x = sound of the stream from 'at' on: the repaired tops go in. Switched only where no top is cut in two (called with the lock held)"""
        n=x.shape[1]; w=SET['on']
        if w!=s.on and not any(a<=at<=b and any(len(j) and ((k:=int(np.searchsorted(j,at)))<len(j) and j[k]==at) and k>0 and j[k-1]==at-1 for j,_ in q) for a,b,q in s.seg): s.on=w
        if s.on:
            for a,b,q in s.seg:
                if b>at and a<at+n:
                    for c,(j,v) in enumerate(q): u,e=np.searchsorted(j,(at,at+n)); i=j[u:e]-at; h=v[u:e]; g=SET['much']; x[c,i]=h if g==1 else np.clip(x[c,i]+g*(h-x[c,i]),-(m:=10**((UP+SET['room'])/20)),m)       # his own amount: less or more than calculated
        return x
    def wave(s,now,mark):
        """the newest repaired top that is being heard, with his own amount"""
        try: p=max((q for q in list(s.pics) if mark<=q[0]<=now),key=lambda q:q[0],default=None)
        except RuntimeError: return None
        if p is None or not SET['on']: return None
        at,o,h,l,r,t=p; m=10**((UP+SET['room'])/20); y=np.clip(o+SET['much']*(h-o),-m,m); y=np.where(h==o,o,y); f=lambda v:[round(float(q),4) for q in v[::t]]
        return dict(id=int(at),cap=bool(y[l:r+1].max()>=m*.999),ago=round((now-at)/s.rate,1),b=f(o),a=f(y),i=[l//t,r//t],ms=round((r-l+1)/s.rate*1e3,2),db=round(20*math.log10(max(1.,float(y[l:r+1].max())/max(1e-6,float(o[l:r+1].max())))),1))
    def info(s,now,mark):
        L=[s.find.known[c].get(mark) for c in (0,1)]; d=[q for q in s.done if mark<=q[0]<=now]; f=[v for v in L if v is not None]
        return dict(w=s.wave(now,mark),level=round(max(f),1) if f else None,tops=sum(q[1] for q in d),up=round(max((q[2] for q in d),default=0.),1),late=s.late)
if __name__=='__main__' and '--work' in sys.argv: work()
