"""Night listening: soft passages up, loud passages down, the tone unchanged. Only the slow loudness counts (about a second), so the beat does not move the volume;
only what jumps out of it by more than 6 dB is caught quickly. The music is known about 0.08 s ahead, so the volume has already come down when a loud passage starts.
The whole band is turned up or down together and slowly: no new overtones, no delay."""
import math
import numpy as np
from gramo import P
HOP=1024; WIN=2048; SLOW=.9; JUMP=6.; SOFT=-52.; SM=7       # samples at 176.4 kHz; seconds; dB; dB (below this nothing is lifted: hiss and fade-outs); pieces the gain curve is smoothed over, half of them ahead
class Evening:
    reported_latency_samples=0
    def __init__(s):
        d=lambda v:f'{v:.1f} dB'; s.parameters=dict(even=P('Evenness',0,75,50,lambda v:f'{v:.0f} %'),middle=P('Untouched level',-34,-12,-23,d),lift=P('Lift at most',0,10,5,d),hold=P('Hold back at most',0,14,8,d)); s.fs=0; s.ahead=None; s.now=0.; s.reset()
    def reset(s): s.E=None; s.q=[]; s.last=None; s.z=np.zeros((2,WIN)); s.ahead=None; s.now=0.
    def level(s,z):
        """loudness (dB) of every piece of z after its first WIN-HOP samples"""
        k=(z.shape[1]-WIN)//HOP+1; X=np.fft.rfft(np.lib.stride_tricks.sliding_window_view(z,WIN,axis=1)[:,::HOP][:,:k]*s.w); return (abs(X)**2).sum(0)@s.k
    def goal(s,m,L):
        """gain (dB) for a momentary level m and a slow level L"""
        p={k:v.v for k,v in s.parameters.items()}; e=p['even']/100; g=-e*(max(L,m-JUMP)-p['middle']); g=p['lift']*math.tanh(g/max(p['lift'],.01)) if g>0 else p['hold']*math.tanh(g/max(p['hold'],.01))
        return g*min(1.,max(0.,(m-SOFT+8)/8)) if g>0 else g
    def process(s,x,fs,reset=False,buffer_size=0):
        x=np.asarray(x,np.float64); n=x.shape[1]; a=s.ahead; s.ahead=None
        if reset or fs!=s.fs:
            s.fs=fs; s.reset(); f=np.fft.rfftfreq(WIN,1/fs); f[0]=1e-3; s.w=np.hanning(WIN); s.k=(f*f/(f*f+38**2))**2*(1+2.51*(f/1500)**2)/(1+(f/1500)**2)*(f<20000)*2/(WIN*float(s.w@s.w))
        if n%HOP: return x*10**(s.now/20)
        K=n//HOP
        if a is None: z=np.concatenate([s.z,x],1)[:,-(n+WIN-HOP):]; s.z=x[:,-WIN:]; F=0
        else: V,o=a; F=min(12,(V.shape[1]-o-n)//HOP); z=V[:,o-WIN+HOP:o+n+F*HOP]; s.z=x[:,-WIN:]     # pieces known in advance
        if not np.isfinite(z).all(): z=np.nan_to_num(z,nan=0.,posinf=0.,neginf=0.)
        p=s.level(z); dt=HOP/fs; k=1-math.exp(-dt/SLOW); T=[]; E=s.E if s.E is not None else float(p.mean()); fu=max(0,F-SM//2)
        for i in range(K+SM//2 if F else K):        # the gain wanted at piece i looks at the loudest 60 ms among the pieces that come next
            if i<K: E+=k*(float(p[i:i+fu+1].mean())-E); s.E=E
            j=p[i:i+fu+1]; m=max(float(j[q:q+8].mean()) for q in range(0,max(1,len(j)-7),2)) if len(j)>8 else float(j.mean()); T.append(s.goal(10*math.log10(m+1e-12),10*math.log10(E+1e-12)))
        q=(s.q if len(s.q)==SM-1-SM//2 else [T[0]]*(SM-1-SM//2))+T+([] if F else [T[-1]]*(SM//2)); h=np.hanning(SM+2)[1:-1]; g=np.convolve(q,h/h.sum(),'valid')[:K]; s.q=(q[:K+SM-1-SM//2])[-(SM-1-SM//2):]
        g0=s.last if s.last is not None else float(g[0]); r=np.interp(np.arange(1,n+1)/HOP,np.arange(K+1),np.r_[g0,g]); s.last=s.now=float(g[-1]); return x*10**(r/20)
