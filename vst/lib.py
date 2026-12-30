"""the workshop's side of the library scan: runs scan.py, lets it work only while nothing plays, and asks it which file is playing"""
import os,re,sys,json,time,math,threading,subprocess
import numpy as np, fp, care, outline
class Lib:
    def __init__(s,e,data,ff,log):
        s.e,s.data,s.ff,s.log=e,data,ff,log; s.p=None; s.lk=threading.Lock(); s.ans={}; s.cv=threading.Condition(); s.n=0; s.srv=None; s.song=None; s.hit=None; s.tried=0; s.st=None; s.stt=0; s.quiet=0; s.sent=None; s.hqt=0; s.busy=None; s.err=''; s.outs={}; s.one=threading.Lock(); s.wv=None
        if s.ff and os.path.exists(os.path.join(data,'scan.json')): threading.Thread(target=s.start,daemon=True).start()
        threading.Thread(target=s.loop,daemon=True).start()
    # --- the process
    def start(s):
        with s.lk:
            if s.p and s.p.poll() is None: return
            s.sent=None; s.p=p=subprocess.Popen([sys.executable,'-X','utf8',os.path.join(os.path.dirname(os.path.abspath(__file__)),'scan.py'),s.data,s.ff],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=0x08000000|0x40)
            threading.Thread(target=s.read,args=(p,),daemon=True).start()
    def read(s,p):
        for l in p.stdout:
            try: d=json.loads(l)
            except ValueError: continue
            with s.cv: s.ans[d.get('id')]=d; s.cv.notify_all()
        with s.cv: s.cv.notify_all()
    def tell(s,d):
        with s.lk: s.p.stdin.write(json.dumps(d)+'\n'); s.p.stdin.flush()
    def ask(s,c,wait=8,**k):
        if not s.ff: raise ValueError('没有 ffmpeg')
        if not s.p or s.p.poll() is not None: s.start()
        with s.cv: s.n+=1; i=s.n
        s.tell(dict(c=c,id=i,**k)); t=time.time()
        with s.cv:
            while i not in s.ans:
                if time.time()-t>wait or s.p.poll() is not None: raise ValueError('扫描程序没有回应')
                s.cv.wait(.25)
            d=s.ans.pop(i); [s.ans.pop(x) for x in list(s.ans) if x is None or x<i-50]
        if d.get('err'): s.log(f"library {c}: {d['err']}"); raise ValueError('打不开这个文件夹' if c=='ls' else '扫描程序出错了，请再试一次')
        return d['r']
    def cmd(s,q):
        c=q.get('c')
        if not s.ff: raise ValueError('没有 ffmpeg')
        if c=='set':
            v={}
            for k,x in (q.get('v') or {}).items():
                if k in ('dirs','names') and isinstance(x,list): v[k]=[str(d)[:400] for d in x]
                elif k=='mode' and x in ('quick','full','both'): v[k]=x
                elif k in ('daily','run'): v[k]=bool(x)
                elif k=='hours' and (x is None or isinstance(x,list) and len(x)==2 and all(type(h) is int and 0<=h<24 for h in x) and x[0]!=x[1]): v[k]=x
            r=s.ask('set',v=v); s.keep(r); s.hqt=0; return r
        if c in ('status','retry'): return s.ask(c)
        if c=='ls': return s.ask('ls',wait=12,d=str(q.get('d') or ''))
        if c=='net': return s.ask('net',wait=14,d=str(q.get('d') or '')[:400],off=bool(q.get('off')))
        if c=='rank': return s.ask('rank',wait=20,k=str(q.get('k')))
        if c=='album': return s.ask('album',wait=12,d=str(q.get('d') or '')[:400])
        if c=='top': return s.ask('top',wait=20,k=str(q.get('k')))
        raise ValueError('?')
    def brief(s):
        if s.p and time.time()-s.stt>3: s.stt=time.time(); threading.Thread(target=s.peek,daemon=True).start()
        return s.st
    def peek(s):
        try: s.keep(s.ask('status'))
        except (ValueError,OSError): pass
    def keep(s,r): s.stt=time.time(); s.st={k:r[k] for k in ('all','quick','full','active','walking','left','go')}|dict(run=r['set']['run'],mode=r['set']['mode'],dirs=len(r['set']['dirs']))
    # --- what is playing
    def heard(s,k,ln,at,now,rate,sid):
        a=now-at*rate; w=s.wv; q=(str(k)[:300],sid); ch=s.e.rack.watch.check
        if not w or w[0]!=q or w[3] is not ch: s.wv=(q,a,a,ch)
        elif abs(a-w[1])>2.5*rate: s.wv=(q,a,now,ch)       # somebody jumped: what was heard before belongs to other places
        s.srv=(str(k)[:300],float(ln or 0),now-at*rate,rate,sid,time.time())   # the remote knows the title and how far the song is
    def current(s):
        """(key, where the song begins, its length, rate)"""
        e=s.e; f=e.phone; c=e.chain
        if f and f.heard and not f.done and time.time()-f.pp[1]<3 and f.pp[0]:
            m=f.song()
            if m: return (('f',f.id,m[0]),m[1],m[2],f.rate)
            return (('f',f.id),0. if f.base==0 else -1e12,f.dur,f.rate)
        if not c.cur or c.state not in ('running','paused'): return None
        v=s.srv
        if v and v[4]==c.cur.id and time.time()-v[5]<12: return ((v[0],v[4]),v[2],v[1],v[3])
        t=c.q[0] if c.q else None
        return (('t',t.n,c.cur.id),float(t.at),0,t.rate) if t and t.rate and c.cur.base==0 else None
    # --- the outline for the progress bar
    def wave(s,q):
        """what is known of a song: the whole file when it is in the library, otherwise what has passed through so far. more: ask again"""
        t,a,l=(str(q.get(k) or '')[:300] for k in 'tal'); ln=float(q['len']) if re.fullmatch(r'\d{1,5}',str(q.get('len') or '')) else 0.; k=(t,a,l,ln); o=s.outs.get(k); lv=None; c=s.current()
        here=bool(q.get('live')) and bool(c) and (c[0][0].split('\x1f')[0]==t if c[0][0]!='f' else c[0][2:]==(t[:120],))
        if not o:
            o=s.outs[k]=dict(st='find' if ln>=5 and s.p else 'no',w=None,tried=set(),t=time.time())
            while len(s.outs)>40: s.outs.pop(next(iter(s.outs)))
        h=s.hit; p=h[1]['hits'][0]['path'] if here and h and s.song and h[0]==c[0] else None      # recognised by its sound: surer than the title
        if o['st']=='no' and not o['w'] and ln>=5 and s.p and time.time()-o['t']>300: o['st']='find'     # perhaps the list of names is newer now
        if o['st']=='find' or o['st']=='no' and p and p not in o['tried']: o['st']='work'; threading.Thread(target=s.outline,args=(o,k,p),daemon=True).start()
        if o['w']: return dict(ok=True,wave=o['w'],more=False)
        if here and c[2]>=5 and c[1]>-1e11: lv=s.part(c)
        return dict(ok=True,wave=lv,more=here or o['st']=='work')
    def part(s,c):
        """the part of the running song that the workshop has heard"""
        key,a,ln,rate=c; w=s.wv; ch=s.e.rack.watch.check
        if not w or w[0]!=key or w[3] is not ch: w=(key,a,a,ch)      # not told by the remote: a song from a phone or the first one of a stream
        return outline.pack(ch,rate,w[1],ln,frm=w[2])
    def outline(s,o,k,p):
        try:
            with s.one:
                for p in [p] if p else (s.ask('find',wait=12,t=k[0],a=k[1],l=k[2],len=k[3]) or [])[:3]:
                    if p in o['tried'] or o['w']: continue
                    o['tried'].add(p); t=time.time(); r=subprocess.run([sys.executable,'-X','utf8',os.path.join(os.path.dirname(os.path.abspath(__file__)),'outline.py'),s.ff,p],capture_output=True,timeout=90,stdin=subprocess.DEVNULL,creationflags=0x08000000|0x40 if os.name=='nt' else 0)
                    d=json.loads(r.stdout or b'{"err":"nothing came back"}'); g=d.pop('len',0)
                    if d.get('err'): s.log('outline: '+os.path.basename(p)[:60]+' '+d['err'])
                    elif abs(g-k[3])<1.7: o['w']=d; s.log(f"outline: {os.path.basename(p)[:60]} ({time.time()-t:.1f} s)")
        except Exception as x: s.log(f'outline: {type(x).__name__} {x}'[:160])
        o['st']='ok' if o['w'] else 'no'; o['t']=time.time()
    def loop(s):
        while True:
            time.sleep(.5)
            try: s.gate(); s.recognise(); s.feel(); s.err=''
            except Exception as x:
                m=f'{type(x).__name__} {x}'[:160]
                if m!=s.err: s.err=m; s.log('library: '+m)
                time.sleep(3)
    def gate(s):
        """the scan may only run while neither the workshop nor HQPlayer itself plays"""
        if not s.p or s.p.poll() is not None: return
        if s.st is None: s.brief(); return
        e=s.e; f=e.phone; play=e.chain.state=='running' or bool(f and not f.done and f.pp[0]==2 and time.time()-f.pp[1]<5)
        if not play and s.st and s.st['run'] and time.time()-s.hqt>5:
            s.hqt=time.time()
            try: s.busy=e.chain.hq.pos()[0]==2
            except Exception: s.busy=False   # HQPlayer is not open
        if play or s.busy: s.quiet=time.time()
        elif s.busy is None and not (s.st and s.st['run']): return   # not asked HQPlayer yet
        go=time.time()-s.quiet>10
        if go!=s.sent: s.tell(dict(c='go',v=go)); s.sent=go; s.stt=0
    OFF=-3.6   # (median of ten songs) from the loudness of the check-up to the level the voice effect measures
    def feel(s):
        """tells the voice effect how loud this song is on average: from the scan at once, otherwise from the check-up after 20 s"""
        q=s.current(); L=None; R=s.e.rack
        if q:
            k,a,ln,rate=q; r=s.result(None); R.song=(k,a,a+ln*rate if ln and a>=0 else math.inf,r['treble'] if r else None)     # which part of the stream is this song, and how bright it is on the whole (only from the scan)
            if not r: r=s.e.rack.watch.check.report(a+ln*rate if ln else 1e18,rate,a); r=r if r and r['sec']>=20 else None
            L=r['loud']+s.OFF if r else None
        else: R.song=None
        for i in ('voice','vinyl'):
            u=s.e.rack.units.get(i)
            if u and u.spec.get('native'): u.pl.ref=L
    def recognise(s):
        q=s.current()
        if not q: s.song=s.hit=None; return
        key,a,ln,rate=q
        if not s.song or key!=s.song[0]: s.song=(key,a); s.hit=None; s.tried=0; s.t0=time.time()
        if s.hit or s.tried>=2 or not s.p or not (s.st and s.st['quick']): return
        a=s.song[1]; x,fs=s.e.rack.watch.check.piece(a+2*rate,a+12*rate,rate); sec=len(x)/fs if fs else 0; name=key[0] if len(key)==2 and key[0]!='f' else None
        if sec>=(5 if not s.tried else 9.5):
            s.tried+=1; w,ok=fp.words(x,fs); r=s.ask('who',w=w.tolist(),ok=ok.tolist(),len=ln or None,k=name)
        elif time.time()-s.t0>14 and s.tried<2: s.tried=2; r=s.ask('named',k=name) if name else None   # came in the middle: do we know the title from another time?
        else: return
        if r: s.hit=(key,r); s.log(f"library: {os.path.basename(r['hits'][0]['path'])[:60]} ({r['d']}, {len(r['hits'])})")
    def result(s,live):
        """the check-up from the scan, or None"""
        h=s.hit
        if not h or not s.song or h[0]!=s.song[0]: return None
        L=h[1]['hits']; b=min(L,key=lambda x:abs(x['r']['loud']-live['loud'])) if live and live['sec']>=12 and len(L)>1 else L[0]
        r=dict(b['r']); p={i[0]:i for i in r['items']}; r['items']=[dict(k=k,n=n,f=f,p=p[k][1],s=p[k][2],job=job) for k,n,f,job,_ in care.ISSUES if k in p]
        return dict(r,sec=round(b['len']),ready=True,sure=True,lib='full' if b['full'] else 'quick')
