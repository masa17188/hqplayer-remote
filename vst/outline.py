"""The outline of a song for the progress bar: how loud it is from place to place, and where the recording is clipped, harsh or boomy.
Looks at the original music only and changes nothing.
  outline.py FFMPEG FILE     a whole song, one line of JSON ("-": the song itself comes on stdin)
  outline.py live            the running sound of an iPhone (44.1 kHz, 16 bit, stereo) in small packets, answers questions about it
Numbers: v = level in dB per place (null: not heard yet), c = clipping there (1 some, 2 much), t = trouble there (1 harsh, 2 boomy)."""
import os,sys,json,math,struct,subprocess
HERE=os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.append(HERE)
import boot
import numpy as np, care
N=240            # places of a song
SOME,MUCH=8.,40. # flattened peaks per second
def pack(c,rate,a,ln,now=1e18,full=False,frm=None):
    """c: care.Check that heard the song, a: where the song begins, ln: its length in seconds, frm: leave out what came before"""
    n=ln*rate; frm=a if frm is None else max(a,frm); b=[r for r in list(c.b) if frm<=r[0]<=min(now,a+n)]
    if len(b)<8 or n<=0: return None
    v=np.array(b,float); k=np.minimum(((v[:,0]-a)/n*N).astype(int),N-1); m=np.bincount(k,minlength=N); h=m>0; lv=np.full(N,np.nan)
    lv[h]=10*np.log10(np.bincount(k,v[:,13],N)[h]/m[h]+1e-12)
    r=c.report(min(now,a+n),rate,frm) or {}; bad={i['k'] for i in r.get('items',()) if i['s']>0}; L=10*np.log10(v[:,13]+1e-12); w=L>np.percentile(L,95)-20; t=np.zeros(N,int)
    for i,(q,*_,T) in reversed(list(enumerate(care.ISSUES))):
        if q not in bad: continue
        x,y=v[:,2+2*i],v[:,3+2*i]; o=w&(10*np.log10((x+1e-15)/(y+1e-15))>T)&(x>.004*v[:,12]); t[(np.bincount(k,o,N)/np.maximum(m,1)>.4)&(m>0)]=1 if i<2 else 2
    F=[(p,l) for p,l in list(c.fl) if frm<=p<=min(now,a+n)]; C=np.zeros(N,int)
    if F:
        at=np.concatenate([np.full(len(l),p) for p,l in F]); g=20*np.log10(np.concatenate([l for _,l in F])); H,e=np.histogram(g,np.arange(-40,1,.1)); near=abs(g-e[int(np.argmax(H))]-.05)<.15
        if near.sum()>.5*len(g): x=np.bincount(np.minimum(((at[near]-a)/n*N).astype(int),N-1),minlength=N)/(ln/N); C=np.where(x>=MUCH,2,np.where(x>=SOME,1,0))
    i=np.flatnonzero(h)                                # a very short song has fewer measurements than places: small gaps are filled from the left
    for x,y in zip(i[:-1],i[1:]):
        if 1<y-x<=4: lv[x+1:y]=(lv[x]+lv[y])/2; C[x+1:y]=C[x]; t[x+1:y]=t[x]; h[x+1:y]=True
    return dict(n=N,full=bool(full),v=[None if not h[i] else round(float(lv[i]),1) for i in range(N)],c=C.tolist(),t=t.tolist())
def whole(ff,src,data=None):
    # the same rate as the file (another rate would round the flattened peaks); DSD is brought down to the nearest rate of the list
    cmd=[ff,'-v','error',*(['-i','pipe:0'] if data is not None else ['-nostdin','-i',src]),'-map','0:a:0','-af','aformat=sample_fmts=flt:channel_layouts=stereo:sample_rates=44100|48000|88200|96000|176400|192000','-c:a','pcm_f32le','-f','wav','pipe:1']
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=0x08000000 if os.name=='nt' else 0)
    if data is not None:
        import threading
        def feed():
            try: p.stdin.write(data); p.stdin.close()
            except OSError: pass
        threading.Thread(target=feed,daemon=True).start()
    try:
        g=p.stdout; rate=0
        if g.read(12)[:4]!=b'RIFF': raise ValueError('no sound found')
        while True:
            q=g.read(8)
            if len(q)<8: raise ValueError('no sound found')
            i,z=q[:4],struct.unpack('<I',q[4:])[0]
            if i==b'data': break
            d=g.read(z+z%2); rate=struct.unpack('<I',d[4:8])[0] if i==b'fmt ' else rate
        c=care.Check(); at=0; K=4096*max(1,round(rate/44100))
        while at<rate*7200:
            d=g.read(K*8); m=len(d)//8
            if m<K and (m<64 or not at): break
            x=np.frombuffer(d[:m*8],np.float32).reshape(-1,2).T.astype(float); at+=m; c.add(at,x,rate)
            if m<K: break
    finally: p.kill()
    r=pack(c,rate,0,at/rate,full=True) if at else None
    if not r: raise ValueError('too short')
    return dict(r,len=round(at/rate,1))
def live():
    """packets: a letter, the length, the content. P = sound, Q = question {"at": where the song began, "frm": from where on it counts, both in bytes, "len": seconds}"""
    f=sys.stdin.buffer; c=care.Check(); z=b''; n=0; K=4096*4
    while True:
        h=f.read(5)
        if len(h)<5: return
        d=f.read(struct.unpack('<I',h[1:])[0])
        if h[:1]==b'P':
            z+=d
            while len(z)>=K: n+=K; c.add(n//4,np.frombuffer(z[:K],'<i2').reshape(-1,2).T/32768.,44100); z=z[K:]
        else:
            q=json.loads(d)
            try: r=pack(c,44100,q['at']//4,float(q['len']),frm=q['frm']//4)
            except Exception as e: r=dict(err=f'{type(e).__name__}: {e}'[:120])
            sys.stdout.write(json.dumps(r)+'\n'); sys.stdout.flush()
if __name__=='__main__':
    if sys.argv[1:]==['live']: live()
    else:
        try: r=whole(sys.argv[1],sys.argv[2],sys.stdin.buffer.read() if sys.argv[2]=='-' else None)
        except Exception as e: r=dict(err=f'{type(e).__name__}: {e}'[:160])
        print(json.dumps(r))
