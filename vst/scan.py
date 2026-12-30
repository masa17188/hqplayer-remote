"""Library scan: listens to the music files beforehand, so that the record check-up is there at once. A process of its own with the lowest priority; it only reads.
scan.py DATA_DIR FFMPEG       talks to the workshop in lines of JSON (standard input and output)
scan.py --work FFMPEG         one worker: a path in, a result out"""
import sys,os,json,time,threading,subprocess,sqlite3,re,collections
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import boot
import numpy as np, fp, names, net
EXT=('.flac','.dsf','.dff','.wav','.ape','.m4a','.mp3','.aif','.aiff','.wv','.ogg','.opus'); QUIET=0x08000000|0x40; FS=44100
# ---------------------------------------------------------------- worker
def work(ff):
    import care
    def dec(p,L,ch,fs):   # one call for all pieces: starting the program takes longer than reading 20 s
        r=subprocess.run([ff,'-hide_banner','-nostdin',*[a for ss,t in L for a in ('-ss','%.2f'%ss,*(['-t','%.2f'%t] if t else []),'-i',p)],*(['-map','0:a:0'] if len(L)<2 else ['-filter_complex',''.join(f'[{i}:a:0]' for i in range(len(L)))+f'concat=n={len(L)}:v=0:a=1']),'-ac',str(ch),'-ar',str(fs),'-f','f32le','-'],capture_output=True,timeout=300,creationflags=QUIET)
        return np.frombuffer(r.stdout[:len(r.stdout)//(4*ch)*4*ch],np.float32).reshape(-1,ch).T.astype(float),r.stderr
    for l in sys.stdin:
        q=json.loads(l); p=q['p']; o=dict(p=p,full=q['full'])
        try:
            m,e=dec(p,[(0,16)],1,16000); d=re.search(rb'Duration: (\d+):(\d+):([\d.]+)',e); D=int(d[1])*3600+int(d[2])*60+float(d[3]) if d else 0
            if not m.shape[1]: raise ValueError((e.decode('utf-8','replace').strip().splitlines() or ['no sound'])[-1][:120])
            w,ok=fp.words(m[0],16000); o['len']=round(D,1); o['fp']=np.where(ok,w,0)[:fp.KEEP].tobytes().hex()
            whole=q['full'] or D<75 or D>7200
            if D>7200: L=[(D*k/7,30) for k in range(1,7)]   # a whole evening in one file: samples only
            else: L=[(0,0)] if whole else [(D*k-10,20) for k in (.2,.5,.8)]
            c=care.Check(); at=0; g=re.search(rb'Audio: [^\n]*?(\d{4,7}) Hz',e); fs=FS*2 if g and int(g[1])>=80000 else FS; n=4096*fs//FS   # high sample rates: only there one can see whether the treble was cut off at CD quality
            x,_=dec(p,L,2,fs)
            for i in range(0,x.shape[1]-n+1,n): at+=n; c.add(at,x[:,i:i+n],fs)
            r=c.report(1e18,fs)
            if r: r.pop('ready',0); r.pop('sure',0); r['items']=[[i['k'],i['p'],i['s']] for i in r['items']]
            o['r']=r; o['full']=bool(whole)
        except Exception as x: o['err']=f'{type(x).__name__}: {x}'[:160]
        sys.stdout.write(json.dumps(o)+'\n'); sys.stdout.flush()
# ---------------------------------------------------------------- the scan itself
SET=dict(dirs=[],mode='both',auto=True,hours=None,daily=True,run=False,names=[],was=[],net=[])
class Scan:
    N=int(os.environ.get("SCANN") or max(1,min(6,(os.cpu_count() or 4)//3)))
    def __init__(s,data,ff,say):
        s.data,s.ff,s.say=data,ff,say; s.lk=threading.RLock(); s.go=False; s.set=dict(SET); s.err=''; s.now={}; s.speed=collections.deque(maxlen=60); s.stop=False; s.walkat=0; s.walking=False; s.found=0; s.wake=threading.Event()
        try: s.set.update({k:v for k,v in json.load(open(os.path.join(data,'scan.json'),encoding='utf-8')).items() if k in SET})
        except (OSError,ValueError): pass
        s.db=sqlite3.connect(os.path.join(data,'scan.db'),check_same_thread=False,isolation_level=None); s.db.execute('pragma journal_mode=wal'); s.db.execute('pragma synchronous=normal')
        s.db.execute('create table if not exists song(path text primary key,dir text,size int,mtime int,len real,fp blob,quick text,full text,err text,seen int)'); s.db.execute('create index if not exists sdir on song(dir)'); s.db.execute('create table if not exists name(k text primary key,path text)'); s.db.execute('create table if not exists meta(k text primary key,v text)')
        r=s.q("select v from meta where k='walk'"); s.walkat=float(r[0][0]) if r else 0; s.mem=None; s.fresh=[]; s.load()
        s.names=names.Names(data,ff); threading.Thread(target=s.boss,daemon=True).start(); threading.Thread(target=s.lister,daemon=True).start()
    def lister(s):
        while not s.stop: s.names.use(s.set['names']); time.sleep(2)
    def q(s,*a):
        with s.lk: return s.db.execute(*a).fetchall()
    def save(s): p=os.path.join(s.data,'scan.json'); json.dump(s.set,open(p+'.new','w',encoding='utf-8'),ensure_ascii=False,indent=1); os.replace(p+'.new',p)
    def load(s):
        r=s.q('select path,len,fp from song where fp is not null'); s.paths=[x[0] for x in r]; s.len=np.array([x[1] for x in r],np.float32); s.DB=np.zeros((len(r),fp.KEEP),np.uint32)
        for i,x in enumerate(r): b=np.frombuffer(x[2],np.uint32); s.DB[i,:len(b)]=b
        s.fresh=[]
    def like(s): return [d.rstrip('/\\').replace('\\','/')+'/' for d in s.set['dirs']]
    def where(s):
        L=s.like(); return ('('+' or '.join(['substr(path,1,?)=?']*len(L))+')',[v for d in L for v in (len(d),d)]) if L else ('0',[])
    # --- which files are there
    def walk(s):
        """all chosen folders; new and changed files are noted, missing ones forgotten when a folder was read without any trouble"""
        t=int(time.time()); s.walking=True; s.found=0; ok=True
        try:
            for top in s.like():
                st=[top.rstrip('/')+('/' if re.fullmatch(r'[A-Za-z]:/',top) else '')]; good=os.path.isdir(top)
                if not good: s.err='找不到目录：'+top; ok=False; continue
                while st and not s.stop:
                    d=st.pop(); new=[]
                    try:
                        for e in os.scandir(d):
                            n=e.name
                            if n[0] in '.@#$': continue
                            if e.is_dir(follow_symlinks=False): st.append(d.rstrip('/')+'/'+n)
                            elif n.lower().endswith(EXT): v=e.stat(); new.append((d.rstrip('/')+'/'+n,d.rstrip('/'),v.st_size,int(v.st_mtime),t))
                    except OSError: good=False; continue
                    if new:
                        with s.lk:
                            s.db.execute('begin'); s.db.executemany('insert into song(path,dir,size,mtime,seen) values(?,?,?,?,?) on conflict(path) do update set seen=excluded.seen,quick=case when size=excluded.size and mtime=excluded.mtime then quick end,full=case when size=excluded.size and mtime=excluded.mtime then full end,err=case when size=excluded.size and mtime=excluded.mtime then err end,size=excluded.size,mtime=excluded.mtime',new); s.db.execute('commit')
                        s.found+=len(new); s.wake.set()
                    if not s.set['run']: return
                if good and not s.stop: s.q('delete from song where substr(path,1,?)=? and seen<?',(len(top),top,t))
                ok=ok and good
            if ok: s.err=''
            s.walkat=t; s.q("insert or replace into meta values('walk',?)",(str(t),))
        finally: s.walking=False
    # --- giving out the work
    def allowed(s):
        if not s.set['run'] or not s.set['dirs']: return False
        if not s.go: return False
        h=s.set['hours']
        if h:
            n=time.localtime().tm_hour; a,b=h
            if not (a<=n<b if a<b else n>=a or n<b): return False
        return True
    def todo(s):
        w,v=s.where(); m=s.set['mode']; o=[]
        if m!='full': o=[(p,False) for p, in s.q(f'select path from song where {w} and quick is null and full is null and err is null order by rowid limit 40',v)]
        if not o and m!='quick': o=[(p,True) for p, in s.q(f'select path from song where {w} and full is null and err is null order by rowid limit 40',v)]
        return o
    def boss(s):
        W=[]; busy={}; done=[]; got=threading.Event()
        def reader(p):
            for l in p.stdout: done.append((p,l)); got.set()
            done.append((p,None)); got.set()
        def end():
            for p in W:
                try: p.kill()
                except OSError: pass
            W.clear(); busy.clear(); s.now={}
        while not s.stop:
            if not s.allowed():
                if W: end()
                s.wake.wait(1); s.wake.clear(); done.clear(); continue
            if not s.walking and (time.time()-s.walkat>86400 and s.set['daily'] or not s.walkat): s.walking=True; threading.Thread(target=s.walk,daemon=True).start()
            left=[x for x in s.todo() if x[0] not in busy.values()]
            if not left and not busy:
                if W: end(); s.load()
                s.wake.wait(3); s.wake.clear(); continue
            while len(W)<s.N: p=subprocess.Popen([sys.executable,'-X','utf8',os.path.abspath(__file__),'--work',s.ff],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=QUIET); W.append(p); threading.Thread(target=reader,args=(p,),daemon=True).start()
            t0=time.time()
            for p in W:
                if p not in busy and left:
                    x,f=left.pop(0); busy[p]=x; s.now[x]=f
                    try: p.stdin.write(json.dumps(dict(p=x,full=f))+'\n'); p.stdin.flush()
                    except OSError: pass
            got.wait(.5); got.clear()
            while done:
                p,l=done.pop(0)
                if p not in W: continue
                x=busy.pop(p,None); s.now.pop(x,None)
                if l is None:
                    W.remove(p)
                    if x: s.q('update song set err=? where path=?',('worker ended',x))
                    continue
                o=json.loads(l); k='full' if o['full'] else 'quick'
                if 'err' in o or not o.get('r'): s.q('update song set err=? where path=?',(o.get('err') or 'too short',o['p']))
                else:
                    b=bytes.fromhex(o['fp']); s.q(f'update song set len=?,fp=?,{k}=?,err=null where path=?',(o['len'],b,json.dumps(o['r'],separators=(',',':')),o['p'])); s.fresh.append((o['p'],o['len'],np.frombuffer(b,np.uint32)))
                    if len(s.fresh)>3000: s.load()
                s.speed.append((time.time(),o['full']))
        end()
    # --- questions
    def status(s):
        w,v=s.where(); a,q,f,e=s.q(f'select count(*),count(coalesce(quick,full)),count(full),count(err) from song where {w}',v)[0]; m=s.set['mode']; sp=[t for t,_ in s.speed]; per=(sp[-1]-sp[0])/(len(sp)-1) if len(sp)>8 and time.time()-sp[-1]<30 else 0
        n=0 if m=='full' else a-q-e; k=max(0,a-f-e) if m!='quick' else 0; last=s.speed[-1][1] if s.speed else False
        return dict(set=s.set,names=dict(n=len(s.names.L),busy=s.names.busy or not s.names.ready.is_set(),err=s.names.err),all=a,quick=q,full=f,err=e,walking=s.walking,go=s.go,active=bool(s.now),now=[os.path.basename(p) for p in list(s.now)[:1]],dir=os.path.basename(os.path.dirname(next(iter(list(s.now)),''))),left=round((k if m!='quick' and (last or not n) else n)*per) if per else None,pass2=bool(m!='quick' and not n),trouble=s.err,total=s.q('select count(fp) from song')[0][0])
    def ls(s,d):
        d=str(d or '').replace('\\','/').rstrip('/')
        if not d:
            import string
            return [f'{c}:/' for c in string.ascii_uppercase if c!='C' and os.path.isdir(f'{c}:/')]
        if d.startswith('//'):
            r,_,L=net.look(d)
            if r!='ok': raise OSError(r)
            return L
        o=[]
        for e in os.scandir(d+'/'):
            if e.name[0] not in '.@#$' and e.is_dir(follow_symlinks=False) and e.name.lower() not in ('system volume information','windows','program files','program files (x86)','programdata'): o.append(d+'/'+e.name)
        return sorted(o,key=str.lower)[:400]
    def who(s,w,ok,ln):
        """which file is this? w = words of the first seconds, ln = length in seconds if known"""
        w=np.array(w,np.uint32); ok=np.array(ok,bool); fr=list(s.fresh); D=s.DB; L=s.len; P=s.paths
        if fr: x=np.zeros((len(fr),fp.KEEP),np.uint32); [x.__setitem__((i,slice(0,len(b))),b) for i,(_,_,b) in enumerate(fr)]; D=np.concatenate([D,x]); L=np.concatenate([L,np.array([f[1] for f in fr],np.float32)]); P=P+[f[0] for f in fr]
        i=np.nonzero(np.abs(L-ln)<3)[0] if ln else np.arange(len(P))
        if not len(i): return None
        b=np.concatenate([fp.search(w,ok,D[i[k:k+4000]]) for k in range(0,len(i),4000)]); j=np.argsort(b)[:6]; best=float(b[j[0]])
        if best>.28: return None
        o=[]
        for n in dict.fromkeys(P[i[k]] for k in j if b[k]<min(.28,best+.06)):
            r=s.q('select path,len,quick,full from song where path=?',(n,))
            if r and (r[0][2] or r[0][3]): o.append(dict(path=n,len=r[0][1],full=bool(r[0][3]),r=json.loads(r[0][3] or r[0][2])))
        return dict(d=round(best,3),hits=o) if o else None
    def find(s,q):
        """the file of a song by its title and length (whole seconds); None when that is not clear enough"""
        import unicodedata; nm=lambda x: re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',str(x or '')).lower()); t=str(q.get('t') or ''); T=nm(re.split(r'[(\[（【]',t)[0]) or nm(t); ln=float(q.get('len') or 0)
        if not T or ln<5 or re.match(r'unknown|untitled|track\d*$|未知',T): return None
        c=[(p,nm(p)) for p,_ in s.q('select path,len from song where len between ? and ?',(ln-1.7,ln+1.7)) if T in nm(os.path.basename(p))]
        w=[nm(x) for x in re.split(r'[/,;&]',str(q.get('a') or ''))[:6]+[re.split(r'[(\[（【]',str(q.get('l') or ''))[0]]]; w=[x for x in w if len(x)>1]; k=[sum(x in n for x in w) for _,n in c]
        if not c or max(k)==0 and (len(c)>1 or len(T)<3): return None
        return c[k.index(max(k))][0]
    def top(s,k):
        """albums (folders) where something is most often too much"""
        w,v=s.where(); A=collections.defaultdict(list); n={'harsh':0,'sib':1,'boom':2,'hum':3,'mud':4}.get(k)
        for d,r in s.q(f'select dir,coalesce(full,quick) from song where {w} and coalesce(full,quick) is not null',v): r=json.loads(r); A[d].append(r['items'][n][1] if n is not None else r['plr'])
        R=[(sum(x)/len(x),d,len(x)) for d,x in A.items() if len(x)>=3]; R.sort(key=lambda x:x[0],reverse=n is not None); return [dict(v=round(a,1),d=d,n=c) for a,d,c in R[:40]]
    # the same grades as in the record check-up (care.py): share of the loud moments 8 / 20 %, loudest moment above the average 11 / 13.3 dB, clipping as counted there
    @staticmethod
    def marks(r):
        """one song: harsh (the worse of harsh and sibilant), boom, clipping, flat; each (number, grade 0-2); clean = the check-up has nothing to say"""
        I=r['items']; a=max(I[0][1],I[1][1]); g=lambda p: 2 if p>=20 else 1 if p>=8 else 0; c=r.get('clip'); y=r['dyn']; o=r.get('src') or {}
        return dict(harsh=(a,g(a)),boom=(I[2][1],g(I[2][1])),clip=(c['n'],c['s']) if c else (0,0),dyn=(r['plr'],2 if y==0 else 1 if y==1 else 0),clean=not any(i[2] for i in I) and bool(c) and not c['s'] and y>0,src=(o.get('k') or 0,2 if o.get('cd') else 1 if o.get('s') else 0),adv=r.get('adv') or [])
    def songs_of(s,sql,v): return [(p,d,s.marks(json.loads(r))) for p,d,r in s.q(sql,v)]
    def rank(s,k):
        """albums (folders with 3 songs or more): the cleanest, or those with one kind of trouble, the worst first"""
        w,v=s.where(); A=collections.defaultdict(list); [A[d].append(dict(m,x=os.path.splitext(p)[1].lower())) for p,d,m in s.songs_of(f'select path,dir,coalesce(full,quick) from song where {w} and coalesce(full,quick) is not null',v)]
        A={d:x for d,x in A.items() if len(x)>=3}; al=s.q(f'select count(*) from (select dir from song where {w} group by dir having count(*)>=3)',v)[0][0]; R=[]
        for d,x in A.items():
            n=len(x)
            if k=='clean':
                m=sum(q['clean'] for q in x)
                if m*2>=n: R.append(((-m/n,sum(q['harsh'][0]+q['boom'][0]+q['clip'][0] for q in x)/n),dict(d=d,n=n,m=m,g=0)))
            elif k=='clip':
                m=sum(q['clip'][1]>0 for q in x)
                if m: R.append(((-sum(q['clip'][1] for q in x)/n,-sum(q['clip'][0] for q in x)/n),dict(d=d,n=n,m=m,g=2 if m*2>=n else 1)))
            elif k=='src':   # large files with no more in them than a CD; or lossless files whose treble was cut like MP3
                y=[q for q in x if q['src'][1] and q['x'] not in('.mp3','.ogg','.opus','.m4a')]; m=len(y)
                if m: f=sum(q['x'] in('.dsf','.dff') for q in y); h=sum(q['src'][1]>1 for q in y); R.append(((-(m*2>=n),-m/n,-n),dict(d=d,n=n,m=m,g=2 if m*2>=n else 1,t='dsd' if f*2>=m else 'hi' if h*2>=m else 'mp3')))
            else:
                a=sum(q[k][0] for q in x)/n; g=(2 if a<11 else 1 if a<13.3 else 0) if k=='dyn' else 2 if a>=20 else 1 if a>=8 else 0
                if g: R.append(((a if k=='dyn' else -a,),dict(d=d,n=n,v=round(a,1),g=g)))
        R.sort(key=lambda r:r[0]); return dict(rows=[r for _,r in R[:30]],more=max(0,len(R)-30),seen=len(A),all=al)
    def album(s,d):
        """the songs of one album and what is worth switching on for it: only what at least a quarter of the songs needs"""
        w,v=s.where(); L=sorted(s.songs_of(f'select path,dir,coalesce(full,quick) from song where {w} and dir=? and coalesce(full,quick) is not null',v+[str(d)]),key=lambda x:x[0].lower()); n=len(L); T=[]
        if n and sum(m['clip'][1]>0 for *_,m in L)*4>=n: T.append(dict(k='clip',v=2))
        for g in('harsh','bass'):
            a=[(x['o'],x['v']) for *_,m in L for x in m['adv'] if x['k']==g]
            if a and len(a)*4>=n: o=collections.Counter(o for o,_ in a).most_common(1)[0][0]; y=sorted(v for q,v in a if q==o); T.append(dict(k=g,o=o,v=y[len(y)//2]))
        return dict(d=d,use=T,songs=[dict(t=os.path.splitext(os.path.basename(p))[0],**{k:m[k] for k in('harsh','boom','clip','dyn','clean','src')}) for p,_,m in L[:200]])
    def cmd(s,q):
        c=q['c']
        if c=='rank': return s.rank(str(q.get('k')) if q.get('k') in('clean','clip','src','harsh','boom','dyn') else 'clean')
        if c=='album': return s.album(q.get('d'))
        if c=='go': s.go=bool(q['v']); s.wake.set(); return None
        if c=='status': return s.status()
        if c=='set':
            for k,v in q['v'].items():
                if k in ('dirs','names'): v=[str(d).replace('\\','/') for d in v][:200]; v=[d for d in v if d in s.set[k] or net.allowed(d)]; v=[d for d in v if not any(d!=e and d.startswith(e.rstrip('/')+'/') for e in v)]
                if k=='names' and not v and s.set['names']: s.set['was']=s.set['names']     # so that it can be switched on again
                if k in SET: s.set[k]=v
            if 'dirs' in q['v'] or q['v'].get('run'): s.walkat=0
            s.save(); s.wake.set(); return s.status()
        if c=='retry': s.q('update song set err=null'); s.walkat=0; s.wake.set(); return s.status()
        if c=='ls': return s.ls(q.get('d'))
        if c=='net':     # a device or a shared folder in the home network is added to the list, or taken off it
            a=str(q.get('d') or '')
            if q.get('off'): s.set['net']=[x for x in s.set['net'] if x!=a]; s.save(); return dict(state='ok',set=s.set)
            r,p,L=net.look(a)
            if r=='ok' and p not in s.set['net']: s.set['net']=(s.set['net']+[p])[-20:]; s.save()
            return dict(state=r,path=p,ls=L,set=s.set)
        if c=='who':
            r=s.who(q['w'],q['ok'],q.get('len'))
            if r and q.get('k'): s.q('insert or replace into name values(?,?)',(q['k'],r['hits'][0]['path']))
            return r
        if c=='named':
            r=s.q('select path,len,quick,full from song join name using(path) where k=? and coalesce(full,quick) is not null',(q.get('k'),)); return dict(d=0,hits=[dict(path=r[0][0],len=r[0][1],full=bool(r[0][3]),r=json.loads(r[0][3] or r[0][2]))]) if r else None
        if c=='find':
            r=s.names.find(q.get('t'),q.get('a'),q.get('l'),float(q.get('len') or 0)) if s.set['names'] else []; o=None if r else s.find(q); return r or ([o] if o else [])
        if c=='top': return s.top(q.get('k'))
def main():
    o=threading.Lock(); say=lambda d:(o.acquire(),sys.stdout.write(json.dumps(d,ensure_ascii=False)+'\n'),sys.stdout.flush(),o.release())
    s=Scan(sys.argv[1],sys.argv[2],say)
    for l in sys.stdin:   # the end of the input means the workshop is gone
        try: q=json.loads(l); r=s.cmd(q); say(dict(id=q.get('id'),r=r)) if q.get('id') is not None else None
        except Exception as x: say(dict(id=q.get('id') if isinstance(q,dict) else None,err=f'{type(x).__name__}: {x}'[:200]))
    s.stop=True; s.wake.set(); time.sleep(1); os._exit(0)
if __name__=='__main__': work(sys.argv[2]) if sys.argv[1]=='--work' else main()
