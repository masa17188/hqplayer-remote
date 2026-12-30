"""Tone Lab engine: Roon zone "VST" or a song cast from a phone (phone.py) -> effects -> HQPlayer. Serves its page and commands on this computer only (127.0.0.1:8771);
the HQP Remote passes them on to the phone. Usage: engine.py auto[,ROON_IP]|ROON_IP [port]"""
import sys,os,time,json,re,pickle,threading,http.server,socket,struct,math,secrets,copy,urllib.parse
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import boot,declip
import rack as R,roonlink,catalog,phone,lib
from catalog import CATALOG,STATIONS,COMBOS,STEPS
def fr(v):
    """an output resistance in ohms, 0 = off"""
    try: v=float(v)
    except (TypeError,ValueError): return 0
    return round(v,2) if .1<=v<=200 else 0
def points(q):
    """check a typed impedance curve: (Hz, ohm) pairs in rising order"""
    try: p=sorted((round(float(a),1),round(float(b),2)) for a,b in q)
    except (TypeError,ValueError): raise ValueError('请只填数字')
    if len(p)<4: raise ValueError('至少要填 4 个点')
    if len(p)>39: raise ValueError('最多填 39 个点')
    if any(not 10<=a<=40000 for a,_ in p): raise ValueError('频率要在 10 到 40000 Hz 之间')
    if any(not .5<=b<=2000 for _,b in p): raise ValueError('阻抗要在 0.5 到 2000 欧之间')
    if any(b[0]<a[0]*1.01 for a,b in zip(p,p[1:])): raise ValueError('有两个点的频率几乎一样')
    return tuple(p)
def moved(i,raw,u):
    """settings saved by an earlier version: breathing on/off became the follow slider (+50 % is the same sound), and what did not exist yet is off"""
    raw=dict(raw)
    if i=='voice' and 'breathe' in raw: b=raw.pop('breathe'); raw.setdefault('follow',.75 if b>.5 else .5)
    if i=='care': raw={**{k:u.def_[k] for k in ('bright','spot','quiet','guard','air','deep') if k in u.def_},**raw}
    if i=='voice':
        raw.setdefault('tail',0.)
        if 'press' not in raw: raw['press']=0.; raw['third']=raw.get('third',0.)/3     # the slider for the 3rd harmonic went to 60 % before, now to 180 %
    return raw
LIVE=('bright','spot','quiet','air','deep')     # the sliders of the correction unit
MUCH=(.7,1.,1.3)     # his own amount for the repaired tops; 1 = as calculated
ROOM=(0,1,2,3)     # dB kept free for repaired tops; 0 = off. 2 fits 90 % of the tops in 75 of 77 clipped songs, 3 in all
def step(v,L,d):     # settings saved when there were larger steps
    v=float(v) if isinstance(v,(int,float)) else d; return v if v in L else float(L[-1]) if v>L[-1] else d
class Engine:
    def __init__(s,host,port=3483,http=8771,hq=None,data=H,log=print):
        s.log=log; s.data=data; s.http=http; s.rack=R.Rack(log); s.lk=threading.RLock(); s.ab=None; s.stop=False; s.dirty=0; s.saved={}; s.t0=time.time(); s.sets=s.read('presets.json',[]); s.phone=None; s.songs={}; s.plk=threading.Lock()
        st=s.read('state.json',{}); s.keep=st.get('units',{}); r=s.rack; r.on=st.get('on',True); s.mt=bool(st.get('match',True)); s.even=bool(st.get('even',False)); s.hold=0.; r.match=s.mt or s.even; r.fr=fr(st.get('fr',0)); s.spks=[x for x in s.read('speakers.json',[]) if isinstance(x,dict) and x.get('n')]; s.own=fr(st.get('own',0)); s.speaker(st.get('spk',''))
        if st.get('sel',{}).get('night',{}).get('id')=='kotelnikov':     # replaced by an own effect (2026-12-30), which starts at the middle strength
            st['sel']['night']['id']='evening'
        for k,v in st.get('sel',{}).items():
            if k in r.sel and v.get('id') in CATALOG and CATALOG[v['id']]['st']==k: r.sel[k]=dict(id=v['id'],on=bool(v['on']))
        if not r.sel['tube']['id'] and 'voice' in CATALOG: r.sel['tube']=dict(id='voice',on=False)   # a page without an effect would be empty
        if not r.sel['tape']['id'] and 'chow' in CATALOG: r.sel['tape']=dict(id='chow',on=False)   # the only one on its page
        if not r.sel['fun']['id'] and 'vinyl' in CATALOG: r.sel['fun']=dict(id='vinyl',on=False)
        if not r.sel['night']['id'] and 'evening' in CATALOG: r.sel['night']=dict(id='evening',on=False)
        s.kept=False; s.clip=step(st.get('clip',0),ROOM,0.); s.much=step(st.get('much',1.),MUCH,1.); s.front(int(step(st.get('stage',0),(0,1,2,3),0)),int(step(st.get('cue',1),(0,1,2),1)),int(step(st.get('near',0),(0,1,2),0)),0); r.hits=int(step(st.get('hit',{1:2,2:3,3:3}.get(st.get('hits',0),0)),range(6),0)); r.soft=bool(st.get('soft')); s.room(True); r.first=s.first; s.go=threading.Event(); s.order=[v['id'] for v in r.sel.values() if v['id']]+sorted(CATALOG,key=lambda i:not CATALOG[i].get('own'))
        for i in dict.fromkeys(s.order):
            if i in CATALOG and s.there(i): r.need(i)
        s.chain=roonlink.Chain(host,port,hq=hq,http=http,log=log,go=s.go); s.chain.used=s.used=st.get('used',bool(st)); s.lib=lib.Lib(s,data,phone.FFMPEG or '',log); s.srv=server(s,http); threading.Thread(target=s.srv.serve_forever,daemon=True).start()
    def read(s,f,d):
        try: return json.load(open(os.path.join(s.data,f),encoding='utf-8'))
        except (OSError,ValueError): return d
    def write(s,f,d): p=os.path.join(s.data,f); json.dump(d,open(p+'.new','w',encoding='utf-8'),ensure_ascii=False,indent=1); os.replace(p+'.new',p)
    def there(s,i):
        q=CATALOG[i]; f=q.get('file')
        if f is None: return True
        if not os.path.exists(f) and hasattr(f,'pat'): q['file']=catalog.find(f.pat); f=q['file']
        return os.path.exists(f)
    def first(s,i,u):
        k=s.keep.pop(i,None)
        if k: u.raw.update({a:u.safe(a,float(b)) for a,b in moved(i,k.get('raw',{}),u).items() if a in u.par}); u.pct=k.get('pct',u.pct); u.rev+=1
    # --- songs from a phone (cast.py asks)
    def speaker(s,n):
        """choose whose impedance the resistance steps work on; '' = the built-in LS5/9"""
        x=next((x for x in s.spks if x['n']==n),None)
        try: p=points(x['p']) if x else None
        except (ValueError,KeyError): x=p=None
        s.spk=n if x else ''; s.rack.spk=p
        if x and fr(x.get('r')): s.own=fr(x['r'])
    def curve(s,p,ohm):
        f,d=R.spkcurve(p or R.LS59,ohm); return [round(float(v),2) for v in d[::8]]
    def room(s,now=False):
        """clipping repair: works before all effects; the room for the tops comes off at the very end"""
        v=s.clip if s.rack.on else 0.; declip.SET.update(on=v>0,room=v or 3.,much=s.much); import front as F; s.kept=bool((s.rack.stage or s.rack.hits and not s.rack.soft) and s.rack.on) or s.kept and not now; s.hold=max(s.hold,s.clip) if s.even else 0.; s.rack.room=s.hold+F.SPACE if s.even else v+(F.SPACE if s.kept else 0.); a=s.rack.room     # 'even' (button 对齐音量): the same room for every setting of every effect, off included. Otherwise: the scene lets peaks of very loud records grow by 5 dB: room for them, the same for every step; switched off, the song keeps it to its end, so that on and off compare at the same volume
        if now: s.rack.rg=a
        if v: declip.WORK.warm()
    def front(s,v=None,c=None,e=None,t=None):
        """headphones: how much room (0 = off, 1-3) and how much of the tone of 'straight ahead' (0-2), how strong the first reflections of the middle are (0-2)"""
        import front as F
        r=s.rack
        if v is not None: r.stage=v; r.front.room=F.ROOM[max(0,v-1)]
        if c is not None: s.cue=c; r.front.cue=F.CUE[c]
        if e is not None: s.near=e; r.front.early=F.NEAR[e]
        if t is not None: s.ahead=t; r.front.dip,r.front.win=F.TRY[t]      # trial: a voice further in front, two ways
        s.room()
    def active(s): r=s.rack; return bool(s.even or r.on and (s.clip or r.stage or r.hits or r.fr or any(v['on'] for v in r.sel.values())))
    def cast(s,q):
        a=q.get('do'); p=s.songs.get(q.get('id'))
        if a=='open':
            if not s.active(): return dict(ok=False,off=True)
            if not re.fullmatch(r'http://127\.0\.0\.1:\d+/m/\d+\.[a-z0-9]+',str(q.get('src'))): raise ValueError('address')
            t=time.time(); p=phone.Song(q['src'],str(q['tag']),s.chain.hq,float(q.get('at') or 0),s.log,bool(q.get('live'))); far=bool(s.clip and s.rack.on)
            if p.live and far: p.part.first(12.,p.FAR)
            with s.plk:
                s.songs[p.id]=p
                for i in list(s.songs)[:-2]: s.songs.pop(i).close()
            s.log(f"phone song {p.id}: {p.rate} Hz, {p.dur:.0f} s, opened in {time.time()-t:.2f} s"); return dict(ok=True,id=p.id,rate=p.rate,size=p.size,dur=p.dur,at=p.part.at,far=far)
        if a=='active': return dict(ok=True,active=s.active(),over=bool(p and p.over),far=bool(s.clip and s.rack.on))
        if not p: return dict(ok=False)
        if a=='seek': v=p.seek(q['to'],bool(q.get('end'))); return dict(ok=v is not None,seam=v)
        if a=='close':
            with s.plk: s.songs.pop(p.id,None)
            p.close(); s.phone=None if s.phone is p else s.phone; return dict(ok=True)
        raise ValueError('?')
    # --- main thread: plugins may only be loaded here
    def main(s):
        last=0
        while not s.stop:
            r=s.rack; i=None
            if s.kept and not (r.stage or r.hits and not r.soft) and s.chain.state not in ('running','paused') and not s.phone: s.kept=False      # nothing plays any more: full volume again
            s.room()
            if not r.load_one(): s.go.set(); time.sleep(.1)   # Roon may connect as soon as nothing is loading in this process
            if time.time()-last>15:
                last=time.time()
                for i in CATALOG:
                    if i not in r.units and i not in r.why and i not in r.todo and i not in r.far and s.there(i): s.log(f'{i}: found, loading'); r.need(i)
            if s.chain.used!=s.used: s.used=s.chain.used; s.dirty=time.time()
            if s.dirty and time.time()-s.dirty>1.5: s.dirty=0; s.save()
        s.save(); s.chain.close()
    def save(s):
        r=s.rack
        if s.ab: return
        s.write('state.json',dict(used=s.used,on=r.on,match=s.mt,even=s.even,fr=r.fr,clip=s.clip,much=s.much,stage=r.stage,hit=r.hits,soft=r.soft,cue=s.cue,near=s.near,ahead=s.ahead,spk=s.spk,own=s.own,sel=r.sel,units={**s.keep,**{i:dict(raw=u.raw,pct=u.pct) for i,u in r.units.items()}}))
    # --- commands
    def snapshot(s):
        r=s.rack; d=dict(fr=r.fr,clip=s.clip,much=s.much,spk=s.spk,sel=copy.deepcopy(r.sel),units={})
        for v in r.sel.values():
            if v['id'] in r.units and v['on']: u=r.units[v['id']]; d['units'][v['id']]=dict(raw=dict(u.raw),pct=u.pct)
        return d
    def restore(s,d):
        r=s.rack
        for i,k in d['units'].items():
            u=r.units.get(i)
            if u: u.change(moved(i,k['raw'],u)); u.pct=k['pct']; u.rev+=1
            elif i in CATALOG: s.keep[i]=k; r.need(i,True)
        at={CATALOG[v['id']]['st']:v for v in d['sel'].values() if v.get('id') in CATALOG}   # an effect may have moved to another place since the set was saved, or be gone
        with r.lk: r.sel={k:dict(id=at.get(k,r.sel[k])['id'],on=bool(at.get(k,{}).get('on'))) for k in STATIONS}; s.speaker(d.get('spk','')); r.fr=fr(d['fr']); r.on=True
        s.clip=step(d.get('clip',s.clip),ROOM,s.clip); s.much=step(d.get('much',s.much),MUCH,s.much)
    def combo(s,n):
        q=COMBOS[n][1]; r=s.rack
        for st,(i,v) in q.items():
            u=r.units.get(i)
            if not u: raise ValueError('这款效果还在加载，请等一会儿')
            u.change(pct=v) if 'pct' in u.spec else u.preset(v)
        with r.lk: r.sel={k:dict(id=q[k][0],on=True) if k in q else dict(r.sel[k],on=k=='night' and r.sel[k]['on']) for k in STATIONS}; r.on=True   # the night levelling stays as it is
    def cmd(s,q):
        if q.get('do')=='scan': return dict(scan=s.lib.cmd(q))
        r=s.rack; a=q.get('do'); u=r.units.get(q.get('id'))
        if a=='test': return s.test(q)
        if a=='spkprev':
            if not fr(q.get('r')): raise ValueError('功放内阻要在 0.1 到 200 欧之间')
            return dict(curve=s.curve(points(q.get('p') or []),fr(q['r'])))
        if s.ab: raise ValueError('盲听进行中，请先结束盲听')
        if a in ('pick','station','night','care','live','preset','raw','pct','combo','load','reset'):     # an own effect that was switched off after an error gets another chance when the user asks for it
            for w in r.units.values():
                if w.err and 'native' in w.spec: w.pl.reset(); w.err=''
        if a=='master': r.on=bool(q['on'])
        elif a=='pick':
            i=q['id']; st=CATALOG[i]['st']
            if i not in r.units: raise ValueError(r.why.get(i) or '正在加载，请稍等')
            with r.lk: r.sel[st]=dict(id=i,on=bool(q.get('on',True))); r.on=r.on or r.sel[st]['on']
        elif a=='off':
            with r.lk: [v.update(on=False) for v in r.sel.values()]; r.fr=0; s.clip=0.; r.stage=0; r.hits=0
        elif a=='station':
            with r.lk:
                if r.sel[q['st']]['id'] in r.units: r.sel[q['st']]['on']=bool(q['on']); r.on=r.on or bool(q['on'])
        elif a=='clip':
            if q.get('v',s.clip) not in ROOM or q.get('m',s.much) not in MUCH: raise ValueError('?')
            s.clip=float(q.get('v',s.clip)); s.much=float(q.get('m',s.much)); r.on=r.on or s.clip>0; s.room()
        elif a=='punch':
            v=int(q.get('v',r.hits))
            if v not in range(6): raise ValueError('?')
            r.hits=v; r.soft=bool(q.get('soft',r.soft)); r.on=r.on or 'v' in q and bool(v); s.room()
        elif a=='front':
            v,c,e,t=(q.get(k) for k in 'vcet')
            if v not in (None,0,1,2,3) or c not in (None,0,1,2) or e not in (None,0,1,2) or t not in (None,0,1,2,3): raise ValueError('?')
            s.front(v,c,e,t); r.on=r.on or bool(v)
        elif a=='night':
            v=int(q['v']); u=r.units.get('evening')
            if not u: raise ValueError(r.why.get('evening') or '正在加载，请稍等')
            if v: u.preset(min(v,len(u.pre_sets))-1)
            with r.lk: r.sel['night']=dict(id='evening',on=v>0); r.on=r.on or v>0
        elif a=='care':
            u=r.units.get('care'); k={'harsh':('harsh','what',3),'bass':('bass','where',2)}[q['k']]
            if not u: raise ValueError('正在加载，请稍等')
            d={}
            if 'v' in q: d[k[0]]=min(3,max(0,int(q['v'])))/3
            if 'o' in q: d[k[1]]=min(k[2],max(0,int(q['o'])))/k[2]
            with r.lk:
                if not r.sel['fix']['on']: d={'harsh':0.,'bass':0.,**{k:0. for k in LIVE},**d}   # switched off as a whole before: start with this one only
                u.change(d); w=s.busy_care(u); r.sel['fix']=dict(id='care',on=w); r.on=r.on or w and 'v' in q
        elif a=='live':     # sliders in dB
            u=r.units.get('care'); k=q['k']
            if not u: raise ValueError('正在加载，请稍等')
            if k=='guard': d=dict(guard=1. if q['v'] else 0.)
            elif k in LIVE: p=u.pl.parameters[k]; v=float(q['v']); d={k:min(1.,max(0.,(v-p.lo)/(p.hi-p.lo))) if math.isfinite(v) else 0.}
            else: raise ValueError('?')
            with r.lk:
                if not r.sel['fix']['on'] and k!='guard': d={'harsh':0.,'bass':0.,**{j:0. for j in LIVE},**d}
                u.change(d); w=s.busy_care(u) and (r.sel['fix']['on'] or k!='guard'); r.sel['fix']=dict(id='care',on=w); r.on=r.on or w and k!='guard'
        elif a=='retry':
            if u and u.err: u.retry() if hasattr(u,'retry') else (u.pl.reset(),setattr(u,'err',''))
        elif a=='pct': u.change(pct=q['v'])
        elif a=='raw': u.change({q['k']:q['v']})
        elif a=='preset': u.preset(int(q['n']))
        elif a=='program': u.program(q['name'])
        elif a=='reset': u.preset(min(u.spec.get('start',0),len(u.pre_sets)-1)) if u.pre_sets else (u.change(u.def_),u.change(pct=u.spec.get('pct0')))
        elif a=='fr': r.fr=fr(q['v']); r.on=r.on or bool(r.fr)
        elif a=='spk': s.speaker(str(q['n']))
        elif a=='spksave':
            n=str(q['n']).strip()[:24]; p=points(q['p']); ohm=fr(q.get('r'))
            if not n: raise ValueError('请先起个名字')
            if not ohm: raise ValueError('功放内阻要在 0.1 到 200 欧之间')
            if len(s.spks)>=30 and all(x['n']!=n for x in s.spks): raise ValueError('最多保存 30 个')
            s.spks=[x for x in s.spks if x['n'] not in (n,str(q.get('old') or n))]+[dict(n=n,p=p,r=ohm)]; s.write('speakers.json',s.spks); s.speaker(n); r.fr=ohm; r.on=True
        elif a=='spkdel':
            s.spks=[x for x in s.spks if x['n']!=q['n']]; s.write('speakers.json',s.spks)
            if s.spk==q['n']: s.speaker(''); r.fr=0
        elif a=='match': s.mt=bool(q['on']); s.even=s.even and s.mt; r.match=s.mt or s.even; s.room()
        elif a=='even': s.even=bool(q['on']); r.match=s.mt or s.even; s.room()
        elif a=='combo': s.combo(int(q['n']))
        elif a=='save':
            n=str(q['name']).strip()[:24]
            if not n: raise ValueError('请先起个名字')
            s.sets=[x for x in s.sets if x['name']!=n]+[dict(name=n,**s.snapshot())]; s.write('presets.json',s.sets)
        elif a=='load': s.restore(next(x for x in s.sets if x['name']==q['name']))
        elif a=='del': s.sets=[x for x in s.sets if x['name']!=q['name']]; s.write('presets.json',s.sets)
        elif a=='quit': s.stop=True
        else: raise ValueError('?')
        s.dirty=time.time()
        if a!='raw': s.log('set '+json.dumps(q,ensure_ascii=False)[:160])
    def test(s,q):
        r=s.rack; b=s.ab; c=q['c']
        if c=='start':
            w=q.get('what','all')
            if b: return
            if w!='all' and not (r.sel[w]['on'] if w in r.sel else r.fr) or w=='all' and not (r.fr or any(v['on'] for v in r.sel.values())) or not r.on: raise ValueError('要先打开效果，才能和关闭时比较')
            s.ab=b=dict(what=w,x=secrets.choice('AB'),n=0,ok=0,of=10,cur='A',last='',hist='',heard=''); r.test=w; s.log('blind test '+w)
        elif not b: return
        elif c=='stop': s.log(f"blind test {b['what']}: {b['ok']} of {b['n']} {b['hist']}"); s.ab=None; r.test=None; r.show=True; return
        elif c=='play' and q['v'] in ('A','B','X') and b['n']<b['of']: b['cur']=q['v']; b['heard']+=q['v']
        elif c=='answer' and q['v'] in ('A','B') and b['n']<b['of'] and 'X' in b['heard']:
            good=q['v']==b['x']; b['n']+=1; b['ok']+=good; b['hist']+='✓' if good else '✗'; b['last']=[b['n'],b['x'],good]; b['x']=secrets.choice('AB'); b['cur']='A'; b['heard']=''
            if b['n']==b['of']: s.log(f"blind test {b['what']}: {b['ok']} of {b['n']} {b['hist']}")
        k=b['x'] if b['cur']=='X' else b['cur']; r.show=k=='B'
    # --- what the page shows
    def checkup(s,now,rate,at=None):
        q=s.live(now,rate,at); r=s.lib.result(q)
        if r and q: r.update({k:q.get(k) for k in ('clip','sync','src') if k not in r})   # scanned before these checks existed
        return r or q
    def live(s,now,rate,at=None):
        # the music already prepared but not heard yet (2 to 11 s) counts too, so the result is there almost at once
        # Roon sends an album as one endless piece: the remote tells how far into the song we are (at, seconds)
        try: return s.rack.watch.check.report(now+15*rate,rate,0. if at is None else now-(at-1.)*rate)
        except Exception as e: s.log(f'check-up: {type(e).__name__} {e}'[:160]); return None
    def busy_care(s,u): return max(u.raw['harsh'],u.raw['bass'])>.1 or max(u.raw[k] for k in LIVE)>.001
    def cut(s,now,f):
        c=s.chain; st=f.part.st if f else c.cur; o=dict(v=s.clip,m=s.much)
        if st is not None and hasattr(st,'fx') and (f or c.state in ('running','paused')): o.update(st.fx.info(now,max([m for m in st.marks if m<=now],default=0)))
        if s.ab: o.pop('w',None)   # the picture would give the answer away
        return o
    def care(s):
        import care as C
        u=s.rack.units.get('care'); on=s.rack.sel['fix']['on']; z=lambda k,m:int(round(u.raw[k]*m)) if u else 0
        lv=lambda k:round(u.pl.parameters[k].lo+(u.pl.parameters[k].hi-u.pl.parameters[k].lo)*u.raw[k],2) if u and on else 0.; g=s.rack.song; T=g[3] if g else None
        return dict(bright=lv('bright'),spot=lv('spot'),quiet=lv('quiet'),air=lv('air'),deep=lv('deep'),guard=bool(u and u.raw['guard']>.5),tone=None if T is None else dict(t=round(T,1),cut=round(lv('bright')*min(1.,max(0.,(T-3)/4)),2)),harsh=z('harsh',3) if on else 0,what=z('what',3),bass=z('bass',3) if on else 0,where=z('where',2),whats=[t[0] for t in C.HARSH],wheres=[t[0] for t in C.BASS],most=C.MOST,ok=bool(u))
    def info(s,live=0,at=None,st='tube'):
        r=s.rack; c=s.chain; t=c.q[0] if c.q else None; b=s.ab; now=max(0,c.pos()) if c.cur else 0; m=None
        for q in reversed(list(r.meters)):
            if q[0]<=now: m=q; break
        f=s.phone; f=f if f and f.heard and not f.done and time.time()-f.pp[1]<3 and f.pp[0] else None   # a song from a phone is in HQPlayer
        if f:
            now=(f.pos()-f.base/f.rate)*f.rate; m=next((q for q in reversed(list(r.meters)) if q[0]<=now),None)
        if b: m=None   # the meters would give the answer away
        lv=None; go=c.state=='running' or f and f.pp[0]==2
        if live: r.watch.until=time.time()+5
        if m and go and st in m[1]:
            lv,sp=r.watch.look(now,f.rate if f else t.rate if t and t.rate else r.rate,0 if f or not t else max(0,now-t.played),st); m[1][st]['sp']=sp
            if not live: lv=None
        tiles=[dict(id=i,st=q['st'],n=q['n'],by=q['by'],pic=q['pic'],d=q['d'],s='ok' if i in r.units and not r.units[i].err else 'bad' if i in r.units else 'load' if i in r.todo or r.busy==i or s.there(i) and i not in r.why else 'miss',miss=q.get('miss','') if i not in r.why or not s.there(i) else r.why[i]) for i,q in CATALOG.items()]
        sm={}
        for k,v in r.sel.items():
            u=r.units.get(v['id']); sm[k]=dict(id=v['id'],on=v['on'],n=CATALOG[v['id']]['n'] if v['id'] else None,pic=CATALOG[v['id']]['pic'] if v['id'] else None,v=(f"{u.pct:g} %" if u.pct is not None and 'pct' in u.spec else u.pre_sets[u.which()][0] if u.which()>=0 else ['自定义','Custom']) if u else '')
        ab=dict({k:b[k] for k in ('what','n','ok','of','cur','last','hist')},can='X' in b['heard'],p=round(100*sum(math.comb(b['n'],i) for i in range(b['ok'],b['n']+1))/2**b['n'],1)) if b else None
        return dict(ok=True,used=c.used,ff=bool(phone.FFMPEG),pid=os.getpid(),live=lv,on=r.on,match=r.match,even=s.even,fr=r.fr,sel=sm,fail=[dict(id=u.id,n=CATALOG[u.id]['n'],back='正在重新加载' in u.err) for k,v in r.sel.items() if v['on'] and (u:=r.units.get(v['id'])) and u.err],tiles=tiles,busy=r.busy,left=len(r.todo)+len(r.far),combos=[n for n,_ in COMBOS],sets=[x['name'] for x in s.sets],ab=ab,steps=STEPS,frs=R.FRS,spk=dict(cur=s.spk,own=s.own,list=s.spks,curve=s.curve(r.spk,r.fr) if r.fr else None),
            roon=c.online,zone=c.name,trouble=c.trouble,nodac=c.nodac and not f,other=c.other if not f else False,phone=bool(f),state=c.state if not f else 'running' if f.pp[0]==2 else 'paused',rate=f.rate if f else t.rate if t else 0,bits=t.bits if t and not f else 0,pos=round(f.now(),1) if f else round(max(0,t.played)/t.rate,1) if t and t.rate else 0,delay=round(max(0.,f.v/f.rate-f.pos()) if f else c.delay(),1),lim=r.lim,load=round(100*r.cpu),
            clip=s.cut(now,f),front=dict(v=r.stage,c=s.cue,e=s.near,t=s.ahead,share=round(r.front.share) if go and r.front.on else None),punch=dict(v=r.hits,soft=r.soft,g=round(r.punch.gr,1)),care=s.care(),scan=s.lib.brief(),check=s.checkup(now,f.rate if f else r.rate,((now-f.song()[1])/f.rate if f.song() else None) if f else at) if (go or c.state=='paused') and not b else None,brakes=sum(t.br.on for t in r.st.values()),
            meter=dict(st={k:dict(pk=v.get('pk'),gr=v.get('gr'),b=v.get('b'),c=v['c'],vu=v['vu'],g=v['g'],n=v['n'],sp=v.get('sp')) for k,v in m[1].items()},lv=m[2]) if m and (c.state=='running' or f and f.pp[0]==2) else None)
TYPES={'.html':'text/html; charset=utf-8','.webp':'image/webp','.jpg':'image/jpeg','.txt':'text/plain; charset=utf-8','.js':'text/javascript; charset=utf-8','.woff':'font/woff'}
def server(e,port):
    class S(http.server.BaseHTTPRequestHandler):
        protocol_version='HTTP/1.0'
        def log_message(s,*a): pass
        def ok(s,ct,b,cache='no-store',code=200): s.send_response(code); s.send_header('Content-Type',ct); s.send_header('Content-Length',str(len(b))); s.send_header('Cache-Control',cache); s.end_headers(); s.wfile.write(b)
        def js(s,d,code=200): s.ok('application/json; charset=utf-8',json.dumps(d,ensure_ascii=False).encode(),code=code)
        def mine(s):
            # only programs on this computer, and no foreign web pages
            if (s.headers.get('Host') or '') not in (f'127.0.0.1:{port}',f'localhost:{port}') or s.headers.get('Origin') not in (None,f'http://127.0.0.1:{port}',f'http://localhost:{port}'): s.send_error(403); return False
            return True
        def do_POST(s):
            if not s.mine(): return
            try: q=json.loads(s.rfile.read(min(65536,int(s.headers.get('Content-Length') or 0))) or b'{}'); s.js(e.cast(q)) if s.path=='/phone' else s.js(dict(ok=True,**(e.cmd(q) or {})))
            except ValueError as x: s.js(dict(ok=False,error=str(x)))
            except Exception as x: e.log(f'command: {type(x).__name__} {x}'); s.js(dict(ok=False,error='这个操作没有成功'))
        def do_HEAD(s): s.do_GET(True)
        def do_GET(s,head=False):
            if not s.mine(): return
            p,_,q=s.path.partition('?'); q=dict(x.partition('=')[::2] for x in q.split('&'))
            if p=='/info':
                if q.get('ui'): e.chain.page=time.time()   # a page is open: also watch what else HQPlayer plays
                at=q.get('at','')
                at=float(at) if re.fullmatch(r'\d{1,6}(\.\d+)?',at) else None; c=e.chain
                if at is not None and q.get('k') and c.cur and c.state=='running' and c.q and c.q[0].rate: e.lib.heard(urllib.parse.unquote(q['k']),q.get('len') if re.fullmatch(r'\d{1,6}',q.get('len','')) else 0,at,max(0,c.pos()),c.q[0].rate,c.cur.id)
                pa=q.get('pat',''); f=e.phone
                if f and f.heard and re.fullmatch(r'\d{1,6}(\.\d+)?',pa): f.mk=(urllib.parse.unquote(q.get('pk',''))[:120],(f.pos()-f.base/f.rate-float(pa))*f.rate,float(q['len']) if re.fullmatch(r'\d{1,6}',q.get('len','')) else 0.,time.time())
                return s.js(e.info(q.get('live'),at,q.get('st') if q.get('st') in ('tape','fun') else 'tube'))
            if p=='/at': return s.js(e.chain.where())
            if p=='/wave': return s.js(e.lib.wave({k:urllib.parse.unquote(v) for k,v in q.items()}))
            if p=='/unit':
                u=e.rack.units.get(q.get('id')); from urllib.parse import unquote
                
                try: d=dict(ok=True,**u.info(unquote(q.get('group','')) or True if q.get('full') else False)) if u else 0
                except (OSError,EOFError,ValueError,RuntimeError,pickle.PickleError): d=0     # its process has just ended
                return s.js(d or dict(ok=False,error='还没加载好'))
            m=re.fullmatch(r'/(|page\.html|photos/[a-z0-9]+\.(?:jpg|webp)|photos/CREDITS\.txt|fonts/[a-z-]+\.woff|serif\.woff)',p)
            if m: f=os.path.join(os.path.dirname(H) if p.startswith('/fonts/') else H,*(m[1] or 'page.html').split('/')); return s.ok(TYPES[os.path.splitext(f)[1]],open(f,'rb').read(),'no-cache' if f.endswith('html') else 'max-age=86400') if os.path.exists(f) else s.send_error(404)
            m=re.fullmatch(r'/p/(\d+)\.wav',p)
            if m: return s.phone(e.songs.get(int(m[1])))
            m=re.fullmatch(r'/s/(\d+)\.wav',p); c=e.chain; st=c.cur
            if not m or not st or st.id!=int(m[1]): return s.send_error(404)
            s.send_response(200); s.send_header('Content-Type','audio/wav'); s.send_header('Accept-Ranges','none'); z=st.size*8; z and s.send_header('Content-Length',str(z+44)); s.end_headers()
            if head: return
            if e.phone: e.phone.gen+=1   # Roon takes over
            st.gen+=1; g=st.gen; s.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1); s.connection.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,65536); at=0
            with e.lk:   # HQPlayer opens the stream twice; one reader at a time uses the effects
                try:
                    if st.gen!=g: return
                    s.wfile.write(b'RIFF'+struct.pack('<I',z+36 if z else 0xffffffff)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,2,st.rate,st.rate*8,8,32)+b'data'+struct.pack('<I',z or 0xffffffff)); at=c.feed(st,g,e.rack,s.wfile.write)
                    if not st.dead and st.gen==g: e.log(f'stream {st.id}: all {at/st.rate:.2f} s delivered, load {100*e.rack.cpu:.0f} %, limiter {e.rack.lim}')
                except OSError: e.log(f'stream {st.id}: listener closed') if not st.dead and st.gen==g else None
        def phone(s,p):
            if not p: return s.send_error(404)
            g=p.listener(); c=e.chain
            if c.cur: c.cur.gen+=1   # HQPlayer has left Roon's stream; the effects are free
            old=e.phone
            if old and old is not p: old.close()   # and the song before: paused and cut off, it would not notice by itself and keep the effects
            with e.lk:
                try:
                    if p.gen!=g: return s.send_error(409)
                    if e.phone is not p: old,e.phone=e.phone,p; old and old.close()
                    s.send_response(200); s.send_header('Content-Type','audio/wav'); s.send_header('Content-Length',str(p.size)); s.send_header('X-At',f'{p.part.at:.3f}'); s.end_headers()
                    s.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1); s.connection.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,262144); s.wfile.write(p.head())
                    if p.play(g,e.rack,s.wfile.write): e.log(f'phone song {p.id}: all delivered, {p.v/p.rate:.1f} s, load {100*e.rack.cpu:.0f} %, limiter {e.rack.lim}')
                except OSError: e.log(f'phone song {p.id}: listener closed') if p.gen==g else None
                finally:
                    if p.gen==g: p.part.close(); p.heard=True; s.close_connection=True
    class Srv(http.server.ThreadingHTTPServer): daemon_threads=True; allow_reuse_address=False
    return Srv(('127.0.0.1',port),S)
if __name__=='__main__':
    lf=open(os.path.join(H,'engine.log'),'a',encoding='utf-8',buffering=1)
    if lf.tell()>2e6: lf.truncate(0)
    def log(m):
        l=time.strftime('%m-%d %H:%M:%S ')+str(m); lf.write(l+'\n')
        if sys.stdout: print(l)
    try: e=Engine(sys.argv[1],http=int(sys.argv[2]) if len(sys.argv)>2 else 8771,log=log)
    except OSError as x: log(f'cannot start: {x}'); os._exit(3)
    log('engine ready')
    try: e.main()
    except KeyboardInterrupt: e.chain.close()
    except Exception as x: import traceback; log(traceback.format_exc())
    log('engine ended'); os._exit(0)   # some plugins crash when Python unloads them
