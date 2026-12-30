"""sound fingerprint: 32 bands 150-6000 Hz, every 0.1 s one 31-bit word: is the step from one band to the next growing or shrinking?
Level, file format and conversion do not matter. Only the first seconds of a song are kept."""
import numpy as np
HOP=.1; WIN=.37; KEEP=160; E=np.geomspace(150,6000,33); W=1<<np.arange(31,dtype=np.uint32)
POP=np.array([bin(i).count('1') for i in range(65536)],np.uint8)
def words(m,fs):
    """mono samples -> (words, which moments are loud enough to count)"""
    n=int(WIN*fs); h=HOP*fs; N=1<<int(np.ceil(np.log2(n))); f=np.fft.rfftfreq(N,1/fs); w=np.hanning(n); k=int((len(m)-n)//h)
    if k<12: return np.zeros(0,np.uint32),np.zeros(0,bool)
    e=np.searchsorted(f,E); P=np.empty((k,32))
    for i in range(k): j=int(i*h); q=np.abs(np.fft.rfft(m[j:j+n]*w,N))**2; c=np.r_[0,np.cumsum(q)]; P[i]=(c[e[1:]]-c[e[:-1]])/(e[1:]-e[:-1])
    lv=P.sum(1)[3:]; d=np.diff(np.log(P+1e-9*P.sum(1).max()+1e-20),axis=1); return ((d[3:]-d[:-3]>0)*W).sum(1).astype(np.uint32),lv>lv.max()*1e-5
def search(q,ok,DB,shifts=32):
    """DB: songs x KEEP words -> per song the smallest share of different bits (same recording below 0.2, others above 0.38)"""
    best=np.ones(len(DB),np.float32); q=q[:KEEP-shifts]; ok=ok[:len(q)]; i=np.nonzero(ok)[0]
    if len(i)<15: return best
    for s in range(shifts):
        x=DB[:,i+s]^q[i]; best=np.minimum(best,(POP[x&65535]+POP[x>>16]).sum(1,dtype=np.uint32)/(31*len(i)))
    return best
