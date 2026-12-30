"""Binaural stage, for headphones: takes the music apart into direct sounds and recorded surroundings and puts them around the head, in real time.
Every direct sound gets its own angle (time and level between the ears, average of six measured heads) and, with 'cue', the tone a head hears from straight ahead.
A real control room answers from the same angles; how much depends on the song: a dry record gets more, a live hall next to nothing. Below 120 Hz nothing changes.
Works at the rate of the music. Off = the music itself, only later by lat() samples (bit-exact)."""
import os,math
import numpy as np
B=os.path.dirname(os.path.abspath(__file__)); WIDE=38.; SIZE=4096; CUE=(0.,.5,1.); ROOM=(.14,.30,.55); NEAR=(0.,1.,2.16); SPACE=4.; TRY=((0.,0.),(3.,0.),(6.,0.),(0.,1.)); DIP=1250.; T=None; KEPT={}
SUR=((62.,.62,0.),(118.,.62,.0113),(152.,.48,.0197))
def tab():
    global T
    if T is None: z=np.load(B+'/front.npz'); T={k:z[k].astype(np.float64) for k in z.files}
    return T
def route(X,P1,P2,C,e,keep=.5):
    """direct sound and surroundings, the same for left and right (after a review by ChatGPT, 2026-12-30: the first version took its phase from the left channel and lost sounds that were only in the right one).
    What cannot be placed for certain (out of phase, very wide) stays as recorded: dry + sent direct + sent surroundings = the music"""
    C=C*np.minimum(1.,np.sqrt(P1*P2)/np.maximum(abs(C),1e-30)); am=np.maximum(0.,(P1+P2-np.hypot(P1-P2,2*abs(C)))/2); S1,S2=np.maximum(P1-am,0.),np.maximum(P2-am,0.); T=S1+S2
    D=np.stack([S1*X[0]+C*X[1],C.conj()*X[0]+S2*X[1]])/(am+T+e); A=X-D; u,v=np.sqrt(S1),np.sqrt(S2); z=(u*D[0]+v*D[1])/np.sqrt(np.maximum(T,1e-30)); q=np.clip(1-2*u*v*(u*v-C.real)/np.maximum(T*T,1e-30),0.,1.); h=np.clip((q-.5)/.35,0.,1.); w=h*h*(3-2*h)
    m=w*z/np.sqrt(np.maximum(q,.5)); b=np.clip((T/(P1+P2+e)-.1)/.3,0.,1.); eta=1-keep*(1-b); g1,g2=np.sqrt(S1+e),np.sqrt(S2+e); return m/2**.5,m,(g1-g2)/(g1+g2),(1-w)*D+(1-eta)*A,w*D,eta*A
def minph(L,f):
    """the phase that belongs to a size (natural log, 8193 points up to 24 kHz)"""
    n=16384; c=np.fft.irfft(L,n); c[1:n//2]*=2; c[n//2+1:]=0; return np.interp(f,np.arange(n//2+1)*48000/n,np.fft.rfft(c).imag)
class Front:
    def __init__(s,size=SIZE): s.size=size; s.fs=0; s.keep=.5; s.beta=0.; s.early=0.; s.dip=0.; s.win=0.; s.causal=True; s.on=False; s.cue=.5; s.room=ROOM[1]; s.bad=0
    def lat(s,fs): return s.size*3//4*max(1,round(fs/48000))      # window less one step
    def setup(s,fs):
        if fs==s.fs: return s.reset()
        if fs in KEPT and s.size==SIZE: s.__dict__.update(KEPT[fs]); return s.reset()
        t=tab(); s.fs=fs; N=s.N=s.size*max(1,round(fs/48000)); s.H=N//4; s.W=np.sqrt(.5-.5*np.cos(2*np.pi*np.arange(N)/N)); f=np.fft.rfftfreq(N,1/fs); K=s.K=int(np.searchsorted(f,min(23500.,fs*.49))); s.f=f=f[:K]; g=np.fft.rfftfreq(4096,1/48000)
        ip=lambda M:np.apply_along_axis(lambda v:np.interp(f,g,v),-1,M); s.L=ip(t['L']); s.ph=ip(t['ph']); s.D=t['D']/1e6; s.D=s.D-s.D[30].mean(); s.L0=s.L[30].mean(0); s.p0=s.ph[30].mean(0)
        s.low=(1j*f/(1j*f+150.)) if s.causal else np.clip(np.log2(np.maximum(f,1)/120)/1.3,0,1)**.5; s.F=np.exp(-.5*(np.log2(np.maximum(f,1)/8000)/.2)**2)*np.maximum(-s.L0,0); w=2*np.pi*DIP/fs; A=10**(-6/40); al=np.sin(w)/2.8; z=np.exp(-2j*np.pi*f/fs); q_=1-2*np.cos(w)*z+z*z; h_=(q_+al*A*(1-z*z))/(q_+al/A*(1-z*z)); s.P0=(np.log(abs(h_))+1j*np.unwrap(np.angle(h_)))/6; s.pF=minph(np.interp(np.arange(8193)*48000/16384,f,s.F,right=0.),f); k=np.arange(K); o=1/12; s.a=np.maximum(0,np.floor(k*2**(-o/2)).astype(int)); s.b=np.minimum(K,np.ceil(k*2**(o/2)).astype(int)+1); s.a3=np.maximum(0,np.floor(k*2**(-1/6)).astype(int)); s.b3=np.minimum(K,np.ceil(k*2**(1/6)).astype(int)+1); s.band=slice(int(np.searchsorted(f,200)),int(np.searchsorted(f,9000)))
        s.kw=1/(1+(110/np.maximum(f,1))**4)*(1+1.5*(f>1500))
        # what the feeds go through: five places of the room, then left and right surroundings (short: heads and small delays)
        n=int(round(t['R'].shape[2]*fs/48000)); Y=np.fft.rfft(t['R']*t['Rk']); m=n//2+1; Y=Y[...,:m] if m<=Y.shape[-1] else np.pad(Y,((0,0),(0,0),(0,m-Y.shape[-1]))); R=np.fft.irfft(Y,n)*(n/t['R'].shape[2])
        q=1<<math.ceil(math.log2(.05*fs)); fq=np.fft.rfftfreq(q,1/fs); S=np.zeros((2,2,q//2+1),complex)
        for i,(az,gn,dt) in enumerate(SUR):
            for c in (0,1):
                j=2*i+c
                for e in (0,1): S[c,e]+=gn*np.exp(np.interp(fq,g,t['aL'][j,e])+1j*np.interp(fq,g,t['aph'][j,e])-2j*np.pi*fq*(dt*(1. if c==0 else 1.07)+t['aD'][j,e]/1e6+.0006))
        S=np.fft.irfft(S,q); h=R[2]; u=(np.arange(h.shape[1])/fs-24/48000)*1000; p=(h*h).sum(0); w=max(1,int(fs*.0005)); p=np.convolve(p,np.ones(w)/w,'same'); p[(u<2.5)|(u>20)]=0; tr=u[int(np.argmax(p))]; d=min(5.,tr-1.8); s.tr=tr; E=(h*np.where(abs(u-tr)<=d,.5+.5*np.cos(np.pi*(u-tr)/d),0.))[None,:,:int(.027*fs)]; g_=np.where((u>=12)&(u<=45),1+.6*np.sin(np.pi*(u-12)/33),np.where(u>60,np.exp(-np.maximum(u-60,0)/120),1.)); s.ir=(R,S,E,R*(g_*np.sqrt((R**2).sum((1,2))/((R*g_)**2).sum((1,2)))[:,None,None]-1)); s.fx={}
        if s.size==SIZE: KEPT[fs]={k:s.__dict__[k] for k in ('fs','N','H','W','K','f','L','ph','D','L0','p0','low','a','b','band','kw','ir','fx','F','pF','a3','b3','tr','P0')}      # tables, the same for every song of this rate
        s.reset()
    def reset(s):
        s.x=np.zeros((2,s.N)); s.y=np.zeros((9,s.N)); s.P=None; s.dry=np.zeros((2,s.N-s.H)); s.w=1. if s.on else 0.; s.fh=np.zeros((7,s.ir[0].shape[2]+1)); s.ps=None; s.G=0.; s.lv=1.; s.c=s.cue; s.warm=0; s.share=0.; s.pk=1e-3; s.bl=np.zeros(s.K); s.e=s.early; s.dp=s.dip; s.wn=s.win; s.new=True; s.lu=None; s.lw=None
    def state(s): return (s.fs,s.ps,s.G,s.lv,s.w,s.c,s.warm,getattr(s,'pr',0.),s.lu)
    def go_on(s,q):
        """start of a song: the levels learned from its first second stay, the memories are empty"""
        if q[0]==s.fs and q[1] is not None and s.on: _,s.ps,s.G,s.lv,s.w,s.c,s.warm,s.pr,s.lu=q; s.new=not s.G>0
    def blur(s,P): c=np.empty(P.shape[:-1]+(s.K+1,),P.dtype); c[...,0]=0; np.cumsum(P,-1,out=c[...,1:]); return (c[...,s.b]-c[...,s.a])/(s.b-s.a)
    def frame(s,z):
        X=np.fft.rfft(z*s.W); U=X[:,s.K:].copy(); X=X[:,:s.K]; dt=s.H/s.fs; q=[s.blur(abs(X[0])**2),s.blur(abs(X[1])**2),s.blur(X[0]*X[1].conj())]; a=math.exp(-dt/.09)
        s.P=q if s.P is None else [a*u+(1-a)*v for u,v in zip(s.P,q)]; P1,P2,C=s.P; e=1e-13+1e-7*float((P1+P2).max()); src,m,pan,dry,D,A=route(X,P1,P2,C,e,s.keep)
        s.c+=(1-math.exp(-dt/.1))*(s.cue-s.c); th=np.degrees(np.arctan(pan*math.tan(math.radians(WIDE)))); v=(th+90)/3; i=np.clip(v.astype(int),0,59); w=v-i; k=np.arange(s.K); Y=np.empty((9,s.N//2+1),complex); u=1-s.c
        bk=0.
        if s.beta or s.bl.any():      # sounds at the sides get part of the 8 kHz notch back, the middle keeps it
            z_=np.clip((abs(th)-8)/22,0,1); pw=abs(src)**2+1e-20; q_=s.beta*z_*z_*(3-2*z_)*pw; cs=lambda v:np.concatenate([[0.],np.cumsum(v)]); a_,b_=cs(q_),cs(pw); s.bl+=(1-math.exp(-dt/.1))*(np.clip((a_[s.b3]-a_[s.a3])/np.maximum(b_[s.b3]-b_[s.a3],1e-9*b_[-1]+1e-20),0,s.beta)-s.bl); bk=s.c*s.bl*(s.F+1j*s.pF)
        s.dp+=(1-math.exp(-dt/.1))*(s.dip-s.dp)
        if s.dp>1e-3: z_=np.clip((abs(th)-8)/17,0,1); bk=bk+s.dp*(1-z_*z_*(3-2*z_))*s.P0      # the middle only
        for j in (0,1): Y[j,:s.K]=X[j]+s.low*(dry[j]-X[j]+src*np.exp(bk+s.L[i,j,k]*(1-w)+s.L[i+1,j,k]*w-u*s.L0+1j*(s.ph[i,j,k]*(1-w)+s.ph[i+1,j,k]*w-u*s.p0-2*np.pi*s.f*(s.D[i,j]*(1-w)+s.D[i+1,j]*w)))); Y[j,s.K:]=U[j]
        t3=th*1.3; Y[2:,s.K:]=0
        for j,a_ in enumerate((60,30,0,-30,-60)): Y[2+j,:s.K]=m*np.sqrt(np.clip(1-abs(t3-a_)/30,0,1))
        Y[7:,:s.K]=A*s.low; b=s.band; pd=float((abs(D[:,b])**2).sum()); pa=float((abs(A[:,b])**2).sum()); s.warm+=dt; r=1-math.exp(-dt/min(6.,.3+s.warm))
        n=np.array([pd,pa]); s.ps=n if s.ps is None else s.ps+r*(n-s.ps); return np.fft.irfft(Y,s.N)*s.W/2
    def loud(s,*v):
        """power of both ears, weighted roughly as the ear hears"""
        n=v[0].shape[1]; f=np.fft.rfftfreq(n,1/s.fs)
        if s.lw is None or len(s.lw)!=len(f): s.lw=1/(1+(60/np.maximum(f,1))**4)*(1+1.5/(1+(1500/np.maximum(f,1))**4))
        return np.array([float((abs(np.fft.rfft(q*np.hanning(n)))**2*s.lw).sum()) for q in v])
    def conv(s,f):
        """the feeds through room and surroundings: long filters, block by block"""
        n=f.shape[1]; R,S,E,Z_=s.ir; out={}
        for nm,a,b,I in (('r',0,5,R),('a',5,7,S))+((('e',2,3,E),) if s.early or s.e else ())+((('w',0,5,Z_),) if s.win or s.wn else ()):
            L=I.shape[2]; k=(n,nm)
            if k not in s.fx:
                M=L+n; M=min(v for v in (1<<math.ceil(math.log2(M)),3*(1<<max(0,math.ceil(math.log2(M/3)))),5*(1<<max(0,math.ceil(math.log2(M/5))))) if v>=M); s.fx[k]=(M,np.fft.rfft(I,M))
            M,Z=s.fx[k]; h=np.concatenate([s.fh[a:b,-(M-n):],f[a:b]],1) if M-n<=s.fh.shape[1] else np.concatenate([np.zeros((b-a,M-n-s.fh.shape[1])),s.fh[a:b],f[a:b]],1); out[nm]=np.fft.irfft((np.fft.rfft(h)[:,None]*Z).sum(0),M)[:,M-n:]
        s.fh=np.concatenate([s.fh,f],1)[:,-s.fh.shape[1]:]; return out
    def process(s,x,fs):
        if fs!=s.fs: s.setup(fs)
        n=x.shape[1]; d=np.concatenate([s.dry,x],1); s.dry=d[:,n:]; d=d[:,:n]; tg=1. if s.on else 0.
        if tg==0 and s.w==0:
            s.x=np.concatenate([s.x,x],1)[:,-s.N:]; s.P=None; s.ps=None; s.warm=0; s.share=0.
            if s.y.any() or s.fh.any(): s.y=np.zeros((9,s.N)); s.fh[:]=0
            return d
        assert n%s.H==0; z=np.concatenate([s.x,x],1); s.x=z[:,-s.N:]; O=np.empty((9,n))
        for i in range(0,n,s.H): s.y+=s.frame(z[:,i+s.H:i+s.H+s.N]); O[:,i:i+s.H]=s.y[:,:s.H]; s.y=np.concatenate([s.y[:,s.H:],np.zeros((9,s.H))],1)
        q=s.conv(O[2:]); r,a=q['r'],q['a']; t=np.arange(1,n+1)/n
        if 'w' in q: e_=s.wn+(1-math.exp(-n/fs/.1))*(s.win-s.wn); r=r+q['w']*(s.wn+(e_-s.wn)*t); s.wn=e_ if abs(e_-s.win)>1e-4 else s.win
        if 'e' in q: e_=s.e+(1-math.exp(-n/fs/.1))*(s.early-s.e); r=r+q['e']*(s.e+(e_-s.e)*t); s.e=e_ if abs(e_-s.early)>1e-4 else s.early
        # in the first second the room has not built up and everything looks like direct sound: measured then, the room came out up to 5 times too strong; so it starts at a usual size
        # power of the room on the same scale as the spectra (half of the bins; .75 is not physics - the exact factor is 1, found by Gemini - but the steps were chosen by ear with it: the true targets are ROOM/.75 = .19 .40 .73)
        pd,pa=s.ps; e=float((r*r).sum())/n*s.N/2*s.N/2*.75; first=s.new; s.pr=e if first else s.pr+(1-math.exp(-n/fs/min(6.,.3+s.warm)))*(e-s.pr); g=min(1.8,.64*math.sqrt(s.room)*math.exp(min(9.,max(0.,s.warm-1)*2)),math.sqrt(max(s.room*pd-pa,.12*s.room*pd)/(s.pr+1e-20))) if s.pr>1e-9 else 0. if first else s.G
        if first and g>0: s.G=g; s.new=False
        G=s.G+(1-math.exp(-n/fs/.4))*(g-s.G); y=O[:2]+a+r*(s.G+(G-s.G)*t); w_=s.loud(d,y); s.G=G       # the loudness of what is really played, not of the target (found by GPT)
        s.lu=w_ if s.lu is None else s.lu+(1-math.exp(-n/fs/min(2.,.3+s.warm)))*(w_-s.lu); v=min(1.5,max(.6,math.sqrt((s.lu[0]+1e-12)/(s.lu[1]+1e-12))))
        V=s.lv+(1-math.exp(-n/fs/.4))*(v-s.lv); y=y*(s.lv+(V-s.lv)*t); s.lv=V; s.share=100*math.sqrt(g*g*s.pr/(pd+1e-20))
        w=min(1.,s.w+n/fs/.15) if tg else max(0.,s.w-n/fs/.15); m=s.w+(w-s.w)*t; s.w=w; y=d*(1-m)+y*m if m.min()<1 else y
        s.pk=max(abs(d).max(),abs(x).max(),s.pk*math.exp(-n/fs/1.),1e-3)     # the room goes on for a moment after the music has stopped
        if not np.isfinite(y).all() or abs(y).max()>8*s.pk: s.bad+=1; s.reset(); s.w=0.; return d
        return y
