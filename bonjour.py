"""Tells the phones in the home network that there is an AirPlay receiver here (multicast DNS, RFC 6762/6763).

Only the names of this one service are answered. No Bonjour or iTunes has to be installed; where they are, both share port 5353."""
import re, socket, struct, threading, time

GROUP, PORT = "224.0.0.251", 5353
A, PTR, TXT, SRV, ANY = 1, 12, 16, 33, 255
KINDS = "_services._dns-sd._udp.local"


def split(name):
    """'a.b.local' -> [b'a', b'b', b'local']; a dot inside the first label is written as '\\.'."""
    return [x.replace("\\.", ".").encode() for x in re.split(r"(?<!\\)\.", name.rstrip("."))]


def pack(labels):
    return b"".join(bytes([len(x)]) + x for x in labels) + b"\0"


def read(d, p):
    """One name at position p -> (labels, position behind it); broken or looping packets raise ValueError."""
    out, end, hops = [], None, 0
    while True:
        if p >= len(d):
            raise ValueError("short")
        n = d[p]
        if n & 0xC0 == 0xC0:
            if p + 1 >= len(d) or hops > 20:
                raise ValueError("loop")
            end = p + 2 if end is None else end
            p, hops = (n & 0x3F) << 8 | d[p + 1], hops + 1
        elif n & 0xC0:
            raise ValueError("label")
        elif n == 0:
            return out, p + 1 if end is None else end
        else:
            if p + 1 + n > len(d) or len(out) > 40:
                raise ValueError("short")
            out.append(d[p + 1:p + 1 + n])
            p += 1 + n


def same(a, b):
    return [x.lower() for x in a] == [x.lower() for x in b]


class Teller:
    """service like '_raop._tcp', name = what is written before it, txt = list of 'key=value'."""

    def __init__(self, ip, host, service, name, port, txt, log=print, net=(GROUP, PORT), local=lambda a: True):
        self.ip, self.net, self.log, self.local, self.stop, self.lock = ip, net, log, local, False, threading.Lock()
        self.host, self.kind = split(host + ".local"), split(service + ".local")
        self.name = [name.encode()[:63]] + self.kind
        t = b"".join(bytes([len(x.encode())]) + x.encode() for x in txt if len(x.encode()) < 256) or b"\0"
        self.all = {                                       # (labels, type, may be cached exclusively, lifetime, content)
            "ptr": (self.kind, PTR, False, 4500, pack(self.name)),
            "srv": (self.name, SRV, True, 120, struct.pack(">HHH", 0, 0, port) + pack(self.host)),
            "txt": (self.name, TXT, True, 4500, t),
            "a": (self.host, A, True, 120, socket.inet_aton(ip)),
            "kind": (split(KINDS), PTR, False, 4500, pack(self.kind))}
        self.sock = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def message(self, names, more=(), life=None, qid=0, ask=b"", unique=True):
        def rec(k):
            n, t, one, ttl, d = self.all[k]
            return pack(n) + struct.pack(">HHIH", t, 0x8001 if one and unique else 1, ttl if life is None else life, len(d)) + d
        return struct.pack(">HHHHHH", qid, 0x8400, 1 if ask else 0, len(names), 0, len(more)) + ask + b"".join(rec(k) for k in [*names, *more])

    def answer(self, d):
        """Question packet -> (answer packet or None, ask for a private answer)."""
        if len(d) < 12:
            return None, False
        qid, fl, nq, na, _, _ = struct.unpack(">HHHHHH", d[:12])
        if fl & 0x8000 or nq > 60:
            return None, False
        p, want, quiet = 12, [], nq > 0
        for _ in range(nq):
            n, p = read(d, p)
            t, c = struct.unpack(">HH", d[p:p + 4])
            p += 4
            hit = [k for k, r in self.all.items() if same(r[0], n) and t in (r[1], ANY) and c & 0x7FFF in (1, 255)]
            want += [k for k in hit if k not in want]
            quiet = quiet and bool(c & 0x8000)
        for _ in range(min(na, 200)):                      # what the asker already knows is left out
            n, p = read(d, p)
            t, c, ttl, ln = struct.unpack(">HHIH", d[p:p + 10])
            if t == PTR and "ptr" in want and same(n, self.kind) and ttl > 2250 and same(read(d, p + 10)[0], self.name):
                want.remove("ptr")
            p += 10 + ln
        if not want:
            return None, False
        more = [k for k in (("srv", "txt", "a") if "ptr" in want else ("a",) if "srv" in want else ()) if k not in want]
        return (want, more, qid, d[12:p]), quiet

    def open(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("", self.net[1]))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(self.ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, struct.pack("4s4s", socket.inet_aton(self.net[0]), socket.inet_aton(self.ip)))
            s.settimeout(1)
        except OSError:
            s.close()
            raise
        return s

    def tell(self, life=None):
        s = self.sock
        if s:
            try:
                s.sendto(self.message(["ptr", "srv", "txt", "a", "kind"], life=life), self.net)
            except OSError:
                pass

    def run(self):
        bad = 0
        while not self.stop:
            try:
                self.sock = s = self.open()
            except OSError as e:
                if time.time() - bad > 600:
                    bad = time.time()
                    self.log("AirPlay announcement:", e)
                time.sleep(5)
                continue
            t0, due = time.time(), [0, 1, 3, 10]
            try:
                while not self.stop and time.time() - t0 < 900:      # joins again now and then, networks change
                    while due and time.time() - t0 >= due[0]:
                        due.pop(0)
                        self.tell()
                    try:
                        d, a = s.recvfrom(9000)
                    except socket.timeout:
                        continue
                    if not self.local(a[0]):
                        continue
                    try:
                        r, quiet = self.answer(d)
                    except (ValueError, struct.error, IndexError):
                        continue
                    if r:
                        w, m, qid, ask = r
                        old = a[1] != self.net[1]                    # a simple asker: answer goes to it alone, with its question
                        s.sendto(self.message(w, m, 10 if old else None, qid if old else 0, self.first(ask) if old else b"", not old), a if old or quiet else self.net)
            except OSError:
                time.sleep(2)
            finally:
                self.sock = None
                s.close()

    @staticmethod
    def first(ask):
        try:
            d = b"\0" * 12 + ask
            return ask[:read(d, 12)[1] - 12 + 4]
        except ValueError:
            return b""

    def close(self):
        """Take the name back, so that the phones forget it at once."""
        self.tell(0)
        self.stop = True
        self.thread.join(2)
