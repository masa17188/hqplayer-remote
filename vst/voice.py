"""Pure tube colour: the music passes untouched; warm overtones made from the chosen region are added on top.
Third-octave bands with causal filters (nothing sounds before the note). Every band measures its own momentary pitch and undoes the turn and loss its filter caused there,
so every note gets the same share and the added octave stays locked in phase to the music. Voices: made from the centre of the stage (left plus right);
instruments: left and right each for themselves, so that every one keeps its place and two players do not mix. Instruments use narrower bands, which keep the notes of a chord apart; plucked and struck notes also keep their clean beginning."""
import math,functools
import numpy as np
from gramo import P
D=8; M=9216; BW=.16; CYC=4.4   # periods over which the pitch is measured: 12 was too slow for vibrato (the octave rose and fell by up to 7 dB)
def lp(n,fc): t=np.arange(n)-(n-1)/2; h=np.sinc(2*fc*t)*np.kaiser(n,9.5); return h/h.sum()
LD=lp(65,.052); LU=lp(65,.060)*D        # /8 and x8: 1.9 kHz goes in, 3.8 kHz comes out, everything folded is below -90 dB
fine=lambda o:1 if o==3 else 8     # steps per Hz of the tables: narrow bands need fine ones
@functools.lru_cache(8)
def grid(o):
    """o bands per octave: their centres, widths (Hz), and what makes their shares add up to one. Narrow bands keep the notes of a chord apart; none is narrower than 7 Hz, because it would answer too slowly"""
    b=3*BW/o; cs=[60*2**((i-.5)/o) for i in range(8*o)] if o==3 else [36.]
    while o!=3 and cs[-1]<1900: cs.append(cs[-1]+1.45*max(b*cs[-1],7.))
    w=[b*c if o==3 else max(b*c,7.) for c in cs]; FG=np.arange(4096.*fine(o))/fine(o); return cs,w,1/np.array([(1+((FG-c)/v)**2)**-4. for c,v in zip(cs,w)]).sum(0)
# region from-to, pitch where the tilt turns, lowest pitch, tilt dB/octave, share at amount 1 (breathing off, on), clean beginning ms, left and right apart, bands per octave
MODES=dict(female=(160,950,390,76,-2.,(1.15,1.10),0,0,3),male=(90,750,260,76,0.,(1.155,1.06),0,0,3),
 violin=(190,900,420,110,-2.5,(1.,.96),0,1,5),cello=(65,500,170,40,-1.5,(1.,.94),0,1,5),
 plucked=(80,700,230,50,-1.,(1.,.94),70,1,5),piano=(60,450,170,40,-2.,(1.,.94),70,1,9),jazz=(60,450,170,40,-2.,(1.,.94),0,1,5),
 all=(60,1080,300,40,-1.5,(1.,.94),0,1,9))      # any music: narrow bands over the whole range
PIECE=32; SEEK=(.010,2.,.005); FAINT=.015; NEAR=4; DC=5.; OTHER=(3.,.012,.85,.03)       # in step: samples (at 1/8 rate) per control value; seconds to find the turn (at least; and so many periods of the note) and to reach it; an octave of its own weaker than this is no guide. Another note close by makes the turn go round evenly: from so many Hz (or part of the pitch), this evenly, watched for so many seconds, it is not followed. NEAR: so many bands to each side are asked when a band has nothing to go by. DC: direct voltage goes, below so many Hz
RINGS=('plucked','piano'); HOLD=8.; LMOST=math.log(8)
KINDS=('voice','violin','cello','plucked','piano','jazz','all')     # new ones only at the end: the saved settings count on the order
@functools.lru_cache(32)
def bands(k,r):
    """the filters; their answers end where they would wrap round and sound before the note (that was at -117 dB)"""
    lo,hi=MODES[k][:2]; CS,B,_=grid(MODES[k][8]); f=np.fft.fftfreq(M,1/r); B=[(c,w) for c,w in zip(CS,B) if lo/2**.8<c<hi*2**.8]; cs,bw=np.array(B).T
    H=np.stack([np.where(f>0,2/(1+1j*(f-c)/w)**4,0) for c,w in B]); h=np.fft.ifft(H,axis=1); h[:,M-1023:]=0; return cs,np.fft.fft(h,axis=1).astype(np.complex64),bw,np.minimum((CYC*r/cs).astype(int),4096)
@functools.lru_cache(64)
def shape(k,tilt):
    """share by pitch: the region with soft edges, tilted by so many dB per octave"""
    lo,hi,m,low=MODES[k][:4]; PART=grid(MODES[k][8])[2]; x=np.log2(np.maximum(np.arange(float(len(PART)))/fine(MODES[k][8]),1)); g=np.interp(x,np.log2([max(lo/2**.8,low),lo,hi,hi*2**.8]),[0,1,1,0]); return (g*10**(tilt*np.clip(x-math.log2(m),-1.5,1.5)/20)*PART).astype(np.float32)
DCSTEP=lambda fs:1-math.exp(-2*math.pi*DC*D/fs)
class Core:
    """the overtones of one channel"""
    def __init__(s,k,fs):
        s.fs=fs; s.m=MODES[k]; s.b=bands(k,fs/D); n=len(s.b[0]); s.inb=np.zeros(0); s.dh=np.zeros(len(LD)-1); s.uh=np.zeros(len(LU)//D+1); s.o=np.zeros(D-1); s.x=np.zeros(M,np.float32); s.z=np.zeros((n,1),np.complex64); s.p=np.zeros((n,5121),np.complex64)
        s.wa=max(1,int(s.m[6]*1e-3*fs/D)); s.h=np.zeros((n,s.wa+1),np.float32); s.v=None; s.t=[None,None]
    def down(s,m):
        s.inb=np.concatenate([s.inb,m]); k=len(s.inb)//D
        if not k: return np.zeros(0)
        v=np.concatenate([s.dh,s.inb[:k*D]]); s.inb=s.inb[k*D:]; s.dh=v[len(v)-len(LD)+1:]; return np.lib.stride_tricks.sliding_window_view(v,len(LD))[D-1::D]@LD[::-1]
    def up(s,a,n):
        if len(a):
            q=np.concatenate([s.uh,a]); j=len(s.uh); s.uh=q[len(q)-j:]; L=np.pad(LU,(0,(j+1)*D-len(LU))).reshape(j+1,D); s.o=np.concatenate([s.o,(np.lib.stride_tricks.sliding_window_view(q,j+1)[:,::-1]@L).ravel()])
        a=s.o[:n]; s.o=s.o[n:]; return a
    def __call__(s,x,g,t,tail=0.,same=False):
        """x at 1/8 rate, up to 1024 samples: the added sound"""
        n=len(x); s.x=np.concatenate([s.x[n:],x]).astype(np.float32)
        if abs(s.x).max()<1e-7: s.z[:]=0; s.p[:]=0; s.h[:]=0; s.v=None; s.t=[None,None]; return np.zeros(n)
        cs,H,bw,sm=s.b; z=np.fft.ifft(np.fft.fft(s.x)*H,axis=1)[:,-n:]; q=z*np.conj(np.concatenate([s.z,z[:,:-1]],1)); s.z=z[:,-1:].copy(); s.p=np.concatenate([s.p[:,n:],q],1); N=s.p.shape[1]; r=s.fs/D/2/np.pi
        f=np.stack([np.angle(v[N-n-m:N-n].sum(dtype=np.complex128)+np.cumsum(v[N-n:]-v[N-n-m:N-m],dtype=np.complex128)) for v,m in zip(s.p,sm)])*r; f=np.clip(f,cs[:,None]/1.6,cs[:,None]*1.6); u=1+1j*((f-cs[:,None])/bw[:,None]).astype(np.float32); m2=(u*np.conj(u)).real; W=g[f.astype(np.int32) if s.m[8]==3 else (f*8+.5).astype(np.int32)]/(m2*m2); y=z*(u*u/m2)**2; a=np.maximum(abs(z),1e-9); d=y*y/a
        if same: w=m2*m2; d=W*(s.turn(0,d,x,f,w)+(t*s.turn(1,d*y/a,x,f,w) if t>.004 else 0.))
        else: s.t=[None,None]; d=W*(d+t*d*y/a if t>.004 else d).real
        if s.m[6]: h=np.concatenate([s.h,a],1); s.h=h[:,-s.wa-1:]; c=np.cumsum(h,1,dtype=np.float64); j=h.shape[1]; d*=np.minimum(1,(c[:,j-n:]-c[:,j-n-s.wa:j-s.wa])/s.wa/a)     # rises over 70 ms, falls together with the note
        if tail>0: d=d*s.ring(a,tail)
        else: s.v=None
        return d.sum(0)
    def turn(s,i,d,x,f,w0):
        """the overtone of every band turned in step with what the music has at that pitch itself, so that it always adds. Fixed to the note, as in a real tube, it takes away nearly as often as it adds.
        A note without an octave of its own (a nearly pure tone) gives nothing to go by: then all bands that carry it take the direction of the strongest one, otherwise they would cancel each other.
        f: pitch in every band, w0: what the filter took from the note there. The turn comes from complete pieces and is reached one piece later; while it changes sides the overtone fades for a moment, it never gets louder than without"""
        n=d.shape[1]; m=len(d); T=s.t[i]
        if T is None: T=s.t[i]=[np.zeros(m,complex),np.zeros(m,complex),np.zeros(m),np.zeros(m),np.ones(m,complex),np.ones(m,complex),0,np.zeros(m,complex),np.zeros(m),np.ones(m,complex)]
        c1,c2,q1,q2,r0,r,k,cp,cq,ev=T; dt=PIECE*D/s.fs; ge=1-math.exp(-dt/OTHER[3]); lim=2*np.pi*dt*np.maximum(OTHER[0],OTHER[1]*(2+i)*s.b[0]); whole=k==0 and n%PIECE==0; x=x.astype(np.float32); d=d.astype(np.complex64); j=[0,*range(PIECE-k,n+1,PIECE)]; a=1-np.exp(-PIECE*D/s.fs/np.maximum(SEEK[0],SEEK[1]/s.b[0])); b=1-math.exp(-PIECE*D/s.fs/SEEK[2]); X=[-k]; R=[r0]; o=np.arange(m)[:,None]+np.arange(-NEAR,NEAR+1); here=(o>=0)&(o<m); o=np.clip(o,0,m-1)
        if whole: v=d.reshape(m,-1,PIECE); w=x.reshape(-1,PIECE); P=np.conj(np.einsum('bpt,pt->bp',v,w)).astype(complex); Q=(np.einsum('bpt,bpt->bp',v.real,v.real)+np.einsum('bpt,bpt->bp',v.imag,v.imag)).astype(float)
        else: at=[v for v in j if v<n]; P=np.add.reduceat(x*np.conj(d),at,1).astype(complex); Q=np.add.reduceat(d.real**2+d.imag**2,at,1).astype(float)
        for z in range(len(j)-1):
            u=P[:,z]+cp; w=Q[:,z]+cq; cp=cp*0; cq=cq*0; c0=c2; c1=c1+a*(u-c1); c2=c2+a*(c1-c2); e=c2*np.conj(c0); ev=ev+ge*(e/(abs(e)+1e-30)-ev); go=(abs(np.angle(ev))>lim)&(abs(ev)>OTHER[2]); q1=q1+a*(w-q1); q2=q2+a*(q1-q2); X.append(j[z+1]); R.append(r); l=abs(c2); e=j[z+1]-1; g=np.where(go,r/np.maximum(abs(r),.05),c2/np.maximum(l,1e-30)); no=l<=FAINT*q2*w0[:,e]
            if no.any(): F=f[:,e]; h=(np.where(here&(abs(F[o]-F[:,None])<.015*F[:,None]+1),(q2*r)[o],0)).sum(1); v0=abs(h); g=np.where(no,np.where(v0>1e-30,h/np.maximum(v0,1e-30),r/np.maximum(abs(r),.05)),g)
            r0,r=r,r+b*(g-r)
        if j[-1]<n: cp=cp+P[:,len(j)-1]; cq=cq+Q[:,len(j)-1]
        s.t[i]=[c1,c2,q1,q2,r0,r,n-j[-1] if len(j)>1 else k+n,cp,cq,ev]; X.append(X[-1]+PIECE); R.append(r); X=np.array(X); R=np.stack(R,1).astype(np.complex64)
        if whole: f=(np.arange(1,PIECE+1)/PIECE).astype(np.float32); g=R[:,:-2,None]; h=R[:,1:-1,None]-g; return ((g.real+h.real*f)*v.real-(g.imag+h.imag*f)*v.imag).reshape(m,n)
        t=np.arange(1,n+1); z=np.clip(np.searchsorted(X,t)-1,0,len(X)-2); f=(t-X[z])/PIECE; g=R[:,z]*(1-f)+R[:,z+1]*f
        return d.real*g.real-d.imag*g.imag
    def ring(s,a,tail):
        """the overtones of each band fade more slowly than the note: they follow a peak that takes HOLD seconds to fall by 8.7 dB, and are at most MOST times stronger than usual. When the note has gone they go too"""
        n=a.shape[1]; b=np.log(a); r=np.arange(1,n+1)*D/s.fs/HOLD; v=b[:,:1] if s.v is None else s.v; h=np.maximum.accumulate(np.concatenate([v,b+r],1),1)[:,1:]; s.v=h[:,-1:]-r[-1]; return np.exp(tail*np.minimum(h-r-b,LMOST))
class Voice:
    REF=10**(-24/20)      # level that counts as normal while the loudness of the song is unknown
    reported_latency_samples=LAT=64
    def __init__(s):
        pm=lambda v:f'{v:+.0f}' if round(v) else '0'
        s.parameters=dict(kind=P('Kind',0,20,0,lambda v:KINDS[min(int(round(v)),len(KINDS)-1)]),who=P('Voice',0,1,0,lambda v:'Male' if v>.5 else 'Female'),amount=P('Amount',0,12,4,lambda v:f'{v:.1f} %'),follow=P('Follow',-100,100,50,lambda v:f'{v:+.0f} %' if round(v) else '0 %'),body=P('Body',-5,5,0,pm),third=P('Third',0,180,0,lambda v:f'{v:.0f} %'),pol=P('Polarity',0,1,1,lambda v:'+' if v>.75 else '-' if v<.25 else 'In step'),tail=P('Tail',0,100,0,lambda v:f'{v:.0f} %'),press=P('Press',0,100,0,lambda v:f'{v:.0f} %' if v>=.5 else 'Off')); s.pair=None; s.pr=0.; s.pq=None; s.fs=0; s.last=None; s.ref=None; s.rc=s.rw=0.; s.bad=0   # ref: how loud this song is on average (dB), when known
    def mode(s): v=s.parameters['kind'].v; k=KINDS[min(max(0,int(round(v))),len(KINDS)-1)] if math.isfinite(v) else KINDS[0]; return ('male' if s.parameters['who'].v>.5 else 'female') if k=='voice' else k
    def reset(s):
        if not s.fs: return
        s.c=[Core(s.last,s.fs) for _ in range(2 if MODES[s.last][7] else 1)]; s.e=np.zeros(1+int(.4*s.fs/D)); s.av=[0.,0.]; s.dc=[0.]*len(s.c); s.pk=0.; s.ho=[0.,0.,0.,1.,1.]
    def breath(s,e):
        """e: energy at 1/8 rate; the factor for soft and loud passages. Follow r: +0.5 is the breathing of before (bit for bit), 0 always the same share, negative: more in soft passages"""
        n=len(e); w=len(s.e)-1; e=np.concatenate([s.e[1:],e]); s.e=e[-w-1:]; c=np.cumsum(np.concatenate([[0.],e])); lv=(c[-n:]-c[-n-w:-w])/w; r=s.follow()
        k=1-math.exp(-n*D/s.fs/2); R=s.ref if s.ref is not None and math.isfinite(s.ref) and -90<s.ref<6 else None; s.rc=s.rc if R is None else R if s.rw<.01 else s.rc+k*(R-s.rc); w0=s.rw; s.rw+=k*((R is not None)-s.rw); m=float(e[-n:].mean()); past=math.sqrt(s.av[0]) if s.av[1]>0 else s.REF      # only what has already sounded: this block must not decide about its own beginning
        if m>1e-6: a=n*D/s.fs; s.av[1]=min(20.,s.av[1]+a); s.av[0]+=a/s.av[1]*(m-s.av[0])
        if abs(r)<.005: return 1.
        q=np.sqrt(np.maximum(lv,0)); W=w0+(s.rw-w0)*np.arange(1,n+1)/n; a=10**(s.rc/20)
        if r>0:
            j=max(1.,2*r); lo,hi=.4**j,1.25*2**(j-1); b=np.clip((q/s.REF)**r,.33**j,1.6*1.6**(j-1))
            return b*(1-W)+W*min(1.6,max(.33,(a/s.REF)**min(r,.5)))*np.clip((q/a)**r,lo,hi) if s.rw>.001 else b   # breathes around the song's own level; before, three songs in four sat at the upper limit all the time
        f=int(.03*s.fs/D); q=np.maximum(np.maximum(q,.7*np.sqrt(np.maximum((c[-n:]-c[-n-f:-f])/f,0))),1e-7)     # a loud beginning takes the extra share away at once
        z=lambda a:np.clip((q/a)**r,.25,2.5); b=z(max(past,1e-4)); return b*(1-W)+W*z(a) if s.rw>.001 else b
    def follow(s): v=s.parameters['follow'].v/100; return min(1.,max(-1.,v)) if math.isfinite(v) else 0.
    def added(s,x,g,t,tail=0.,same=False):
        n=x.shape[1]; X=[x.mean(0)] if len(s.c)<2 else x; w=[c.down(m) for c,m in zip(s.c,X)]; k=len(w[0]); o=[[] for _ in w]
        for i in range(0,k,1024):
            v=[a[i:i+1024] for a in w]; b=s.breath(sum(a*a for a in v)/len(v)); l=len(v[0]); e=(1-DCSTEP(s.fs))**-np.arange(1.,l+1)
            for z,(c,a,q) in enumerate(zip(s.c,v,o)): y=c(a,g,t,tail,same); u=(s.dc[z]+DCSTEP(s.fs)*np.cumsum(y*e))/e; s.dc[z]=float(u[-1]); q.append((y-u)*b)
        return np.stack([c.up(np.concatenate(q) if q else np.zeros(0),n) for c,q in zip(s.c,o)])
    def process(s,x,fs,reset=False,buffer_size=0):
        x=np.asarray(x); p=s.parameters; k=s.mode()
        if reset or fs!=s.fs: s.dry=np.zeros((2,s.LAT)); s.last=None; s.pq=None     # another instrument alone never interrupts the music itself
        if k!=s.last: s.fs=fs; s.last=k; s.reset()
        if not np.isfinite(x).all(): x=np.nan_to_num(x,nan=0.,posinf=0.,neginf=0.); s.reset(); s.bad+=1
        z=lambda i:min(p[i].hi,max(p[i].lo,p[i].v)) if math.isfinite(p[i].v) else p[i].lo; B=z('body') if math.isfinite(p['body'].v) else 0.
        if not np.isfinite(s.dry).all(): s.dry=np.where(np.isfinite(s.dry),s.dry,0.); s.reset(); s.bad+=1
        g=shape(k,round(MODES[k][4]+.8*B,2)); w=np.concatenate([s.dry,x],1); s.dry=w[:,x.shape[1]:]; d=w[:,:x.shape[1]]; f,o=MODES[k][5]; r=s.follow()
        try: T3=z('third')/100; a=z('amount')/100*min(1.,math.sqrt(1.36/(1+T3*T3)))*(o if r>=.5 else f+(o-f)*max(0.,2*r))*1.26**(min(B,0)/5)*(-1 if p['pol'].v<.25 else 1)*s.added(x,g,z('third')/100,z('tail')/100 if k in RINGS else 0.,.25<=p['pol'].v<=.75)
        except (IndexError,ValueError,FloatingPointError): a=np.full(1,np.nan)     # a filter that holds something that is not a number
        v=z('press'); s.pair=None; s.pr=0.
        if v>=.5 or s.pq and s.pq[5]>0: d=s.round(d,v,fs)
        else: s.pq=None
        e=math.sqrt(float((d*d).mean())); s.pk=max(e,s.pk*math.exp(-x.shape[1]/fs/.5))
        if not float((a*a).mean())<=(6*s.pk+1e-5)**2: s.bad+=1; s.reset(); return d     # not a number, or far more than any setting can do: the music itself, and a fresh start
        q=s.hold(d,a,.9 if z('tail')<=0 else 1.8,fs); y=d+a if q is None else d+a*q
        if v>=.5: s.pair=(d,y)     # for the live figures: the overtones are counted against the rounded music
        return y
    def round(s,d,v,fs):
        """rounds the peaks of the music itself, like a tube near its limit: z/sqrt(1+(z/T)^2). T lies about 22 dB (light) to 12 dB (most) above the average level of this song, so quiet recordings get their share too. What it takes from the loudness is given back slowly"""
        n=d.shape[1]; E=float((d*d).mean()); a=n/fs
        if s.pq is None: s.pq=[0.,0.,None,0.,0.,0.,1.]
        q=s.pq; ref=s.ref+2. if s.ref is not None and math.isfinite(s.ref) and -90<s.ref<6 else 10*math.log10(q[0]) if q[1]>=3 else -22.     # only what has already sounded
        if E>1e-6: q[1]=min(20.,q[1]+a); q[0]+=a/q[1]*(E-q[0])
        q[2]=ref if q[2] is None else q[2]+(1-math.exp(-a/2))*(ref-q[2]); i=10**(-(q[2]+24-.14*v)/20) if v>=.5 else 0.; r=np.arange(1,n+1)/n; k=q[5]+(i-q[5])*r; q[5]=i     # switched on and off within one block, without a jump
        y=d/np.sqrt(1+(d*k)**2); b=1-math.exp(-a/3); q[3]+=b*(E-q[3]); q[4]+=b*(float((y*y).mean())-q[4]); g=min(1.3,math.sqrt(q[3]/q[4])) if q[4]>1e-9 and v>=.5 else 1.; y=y*(q[6]+(g-q[6])*r); q[6]=g
        m=float(abs(d).max()); s.pr=max(0.,20*math.log10(m/float(abs(y).max()))) if m>1e-5 else 0.; return y
    def hold(s,d,a,most,fs):
        """the added sound never gets louder than so many times the music (46 ms): it is turned down softly and comes back within 0.1 s. None = nothing to do. Worked out from complete pieces of 64 samples and reached one piece later"""
        n=d.shape[1]; A,B,p,k0,k=s.ho
        if n%64: s.ho[3]=k; return None if k>=1 else np.full(n,k)
        e=lambda v:(v*v).mean(0).reshape(-1,64).mean(1).tolist(); a1=1-math.exp(-64/fs/.046); f5=math.exp(-64/fs/.5); f1=math.exp(-64/fs/.1); o=[k0,k]
        for u,v in zip(e(d),e(a)): A+=a1*(u-A); B+=a1*(v-B); p=max(math.sqrt(A),p*f5); k=min((most*p+1e-6)/max(math.sqrt(B),1e-6),1-(1-k)*f1,1.); o.append(k)
        s.ho=[A,B,p,o[-2],o[-1]]; return None if min(o[:-1])>=1 else np.interp(np.arange(1,n+1)/64,np.arange(n//64+1),o[:-1])
