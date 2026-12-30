"""Folders in the home network (SMB): \\\\device\\share without a drive letter. Reading only. Windows does the sign-in; no password is asked for or kept here."""
import os,re,socket,threading,ipaddress,ctypes
def tidy(a):
    """what people type -> //device/share/folder; empty when it is no network address"""
    a=re.sub(r'^(smb|cifs|file):','',str(a or '').strip().strip('"\''),flags=re.I).replace('\\','/'); a='//'+re.sub('/+','/',a).strip('/')
    p=a[2:].split('/'); h=p[0].split('@')[-1]
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}',h) or any(x in('.','..') or re.search(r'[<>:"|?*\x00-\x1f]',x) for x in p[1:]): return ''
    return '//'+'/'.join([h]+p[1:])
def host(p): return p[2:].split('/')[0] if p.startswith('//') else ''
HOME=[ipaddress.ip_network(n) for n in('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','169.254.0.0/16')]     # not is_private: a proxy hands out 198.18.x.x for names in the internet
def home(h):
    """only devices at home: an address out in the internet would be given the Windows sign-in"""
    try: A={x[4][0] for x in socket.getaddrinfo(h,445,socket.AF_INET,socket.SOCK_STREAM)}
    except OSError: return None
    return A if A and all(any(ipaddress.ip_address(a) in n for n in HOME) for a in A) else set()
def allowed(p): return not p.startswith('//') or bool(home(host(p)))
class _I(ctypes.Structure): _fields_=[('name',ctypes.c_wchar_p),('type',ctypes.c_uint32),('remark',ctypes.c_wchar_p)]
def shares(h):
    n=ctypes.WinDLL('netapi32'); b=ctypes.POINTER(_I)(); k,t,r=ctypes.c_uint32(),ctypes.c_uint32(),ctypes.c_uint32()
    e=n.NetShareEnum(ctypes.c_wchar_p('\\\\'+h),1,ctypes.byref(b),0xFFFFFFFF,ctypes.byref(k),ctypes.byref(t),ctypes.byref(r))
    if e: raise OSError(0,'',None,e)
    try: return sorted((f'//{h}/{b[i].name}' for i in range(k.value) if not b[i].type&0xFFFFFFF and not b[i].name.endswith('$')),key=str.lower)
    finally: n.NetApiBufferFree(b)
def look(a,wait=9):
    """(state, address, folders); state: ok, form, far, home, login, name"""
    p=tidy(a)
    if not p: return 'form','',[]
    h=host(p); o=[('far',p,[])]
    def go():
        A=home(h)
        if A is None: return
        if not A: o[0]=('home',p,[]); return
        try: socket.create_connection((sorted(A)[0],445),2.5).close()
        except OSError: return
        try:
            if p.count('/')==2: L=shares(h)
            else: L=sorted((p+'/'+e.name for e in os.scandir(p+'/') if e.name[0] not in '.@#$' and e.is_dir(follow_symlinks=False)),key=str.lower)[:400]
            o[0]=('ok',p,L)
        except OSError as x: o[0]=('login' if x.winerror in(5,86,1219,1326,1327,1331,1330,1385,1909,1272,2202) else 'name' if x.winerror in(2,3,53,67,161,2310) else 'far',p,[])
    t=threading.Thread(target=go,daemon=True); t.start(); t.join(wait); return o[0]
