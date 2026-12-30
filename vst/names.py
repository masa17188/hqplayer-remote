"""The names of all music files in the chosen folders (names only, nothing is listened to): which file belongs to the song that Roon plays?"""
import os,re,sys,json,time,threading,queue,subprocess,unicodedata,difflib,collections
EXT=('.flac','.dsf','.dff','.wav','.ape','.m4a','.mp3','.aif','.aiff','.wv','.ogg','.opus'); QUIET=0x08000000|0x40 if os.name=='nt' else 0
def simple(t):
    """traditional Chinese characters as simplified ones (Windows knows them), one for one"""
    if os.name!='nt' or not t or t.isascii(): return t
    import ctypes; k=ctypes.windll.kernel32; b=ctypes.create_unicode_buffer(len(t.encode('utf-16-le'))//2+1); n=k.LCMapStringEx('zh-CN',0x02000000,ctypes.c_wchar_p(t),-1,b,len(b),None,None,0); return b.value if n else t
def nm(t): return re.sub(r'[\W_]+','',''.join(c for c in unicodedata.normalize('NFKD',simple(str(t or ''))) if not unicodedata.combining(c)).lower())
head=lambda t: re.split(r'[(\[（【〔]',str(t or ''))[0]
def length(ff,p):
    """seconds, from the head of the file only"""
    try: d=re.search(rb'Duration: (\d+):(\d+):([\d.]+)',subprocess.run([ff,'-hide_banner','-nostdin','-i',p],capture_output=True,timeout=15,creationflags=QUIET).stderr); return int(d[1])*3600+int(d[2])*60+float(d[3]) if d else 0.
    except (OSError,subprocess.SubprocessError): return 0.
class Names:
    def __init__(s,data,ff,log=lambda m:None):
        s.f=os.path.join(data,'names.txt'); s.ff,s.log=ff,log; s.dirs=[]; s.L=[]; s.at=0.; s.busy=False; s.ready=threading.Event(); s.fold={}; s.stop=False; s.err=''; threading.Thread(target=s.load,daemon=True).start()
    def load(s):
        try:
            with open(s.f,encoding='utf-8') as f: h=json.loads(f.readline()); s.put([l.rstrip('\n') for l in f]); s.at=h['t']; s.of=h['dirs']
        except (OSError,ValueError,KeyError): s.of=None
        s.ready.set()
    def put(s,P): B=simple('\n'.join(os.path.splitext(p.rsplit('/',1)[-1])[0] for p in P)).split('\n'); s.L=[(nm(b),p) for b,p in zip(B,P)] if len(B)==len(P) else [(nm(os.path.basename(p)),p) for p in P]; s.fold={}
    def use(s,dirs):
        """the folders to look after; the list is made anew when they change and once a day"""
        s.dirs=[d.rstrip('/\\').replace('\\','/') for d in dirs]
        if not s.busy and s.ready.is_set() and s.dirs and (s.of!=s.dirs or time.time()-s.at>86400): s.err='' if s.of!=s.dirs else s.err; s.busy=True; threading.Thread(target=s.walk,daemon=True).start()
    def walk(s):
        t=time.time(); q=queue.Queue(); P=[]; bad=[]; D=list(s.dirs); [q.put(d) for d in D]
        def w():
            while True:
                d=q.get()
                if d is None: return
                try:
                    if not s.stop:
                        for e in os.scandir(d+'/'):
                            if e.name[0] in '.@#$' or '\n' in e.name: continue
                            if e.is_dir(follow_symlinks=False): q.put(d+'/'+e.name)
                            elif e.name.lower().endswith(EXT): P.append(d+'/'+e.name)
                except OSError: bad.append(d)
                q.task_done()
        W=[threading.Thread(target=w,daemon=True) for _ in range(3)]; [x.start() for x in W]; q.join(); [q.put(None) for _ in W]
        try:
            if any(d in bad for d in D): s.log('names: folder not found: '+', '.join(d for d in D if d in bad)); s.at=time.time()-86400+600; s.of=D; s.err=', '.join(d for d in D if d in bad); return   # the old list stays; again in ten minutes
            s.err=''; P.sort(); s.put(P); s.at=time.time(); s.of=D
            with open(s.f+'.new','w',encoding='utf-8',newline='\n') as f: f.write(json.dumps(dict(t=s.at,dirs=D),ensure_ascii=False)+'\n'+'\n'.join(P))
            os.replace(s.f+'.new',s.f); s.log(f'names: {len(P)} files in {time.time()-t:.0f} s')
        except (OSError,UnicodeError) as x: s.log(f'names: {type(x).__name__} {x}'[:160])
        finally: s.busy=False
    def album(s,p): d=p.rsplit('/',1)[0]; r=s.fold.get(d); s.fold[d]=r=r or nm('/'.join(d.split('/')[-3:])); return r
    def find(s,t,a,l,ln):
        """[path] whose length fits, the best first; empty when it is not clear"""
        if not s.ready.wait(6) or not s.L or ln<5: return []
        T=nm(head(t)) or nm(t); A={nm(x) for x in re.split(r'[/,;&、]',str(a or ''))[:8]}-{''}; B=nm(head(l)); L=s.L
        if not T or re.match(r'unknown|untitled|track\d*$|未知',T): T=''
        fit=lambda ps: [p for p,d in zip(ps,s.many(ps)) if abs(d-ln)<1.3]; X=nm(t); Y=nm(l); like=lambda a,b: difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()
        base=lambda p: nm(os.path.splitext(p.rsplit('/',1)[-1])[0]).lstrip('0123456789'); near=lambda r: sorted(r,key=lambda p:-(like(base(p),X)+.6*like(nm(p.rsplit('/',2)[-2]),Y)))      # several with the same length: the one whose names are most alike
        def score(n,p): f=s.album(p); return 4*(len(B)>1 and B in f)+2*any(len(x)>1 and (x in f or x in n) for x in A)
        c=sorted(((score(n,p),p) for n,p in L if T and T in n),key=lambda x:-x[0])
        if c:
            top=c[0][0]; w=[p for k,p in c if k==top or k>=4][:12]
            if top>=2 or len(c)==1 and len(T)>2:
                r=fit(w)
                if r: return near(r)
            if len(T)>=12:                      # a long title says enough, whatever the folders are called
                r=near(fit([p for _,p in c[:40]]))
                if r and (len(r)==1 or len({base(p) for p in r})==1): return r
        if len(B)<3: return []
        F=[(n,p) for n,p in L if B in s.album(p)][:300]       # other words in the title: the only file of this album with that length, or the one that is named most alike
        if len(F)>80: F=[x for x in F if any(len(y)>1 and y in s.album(x[1]) for y in A)][:80]
        N={p:n for n,p in F}; r=fit([p for _,p in F]); k=lambda p: difflib.SequenceMatcher(None,N[p].lstrip('0123456789'),nm(t)).ratio(); r.sort(key=k,reverse=True)
        return r[:1] if len(r)==1 or r and k(r[0])>max(.5,k(r[1])+.15) else []
    def many(s,ps):
        if len(ps)<2: return [length(s.ff,p) for p in ps]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(6) as x: return list(x.map(lambda p: length(s.ff,p),ps))
