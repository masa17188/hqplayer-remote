"""AirPlay for HQPlayer: iPhone, iPad and Mac play to "HQPlayer Phone" without Roon, Bonjour or iTunes.

airplay/shairport-sync.exe (Shairport Sync, classic AirPlay, 16 bit / 44.1 kHz, lossless) receives the sound and writes
it to its standard output; what it knows about the song comes over a local port. bonjour.py makes the name visible.
cast.py hands the sound to HQPlayer as one long WAV, so the volume rule, the card and the Tone Lab work as for songs.
The receiver sees unchanged samples: the phone's volume turns HQPlayer's own volume, never the sound itself."""
import ctypes, os, socket, struct, subprocess, sys, threading, time, uuid
import bonjour

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(HERE, "airplay", "shairport-sync.exe")
RATE, FB = 44100, 4                          # 16 bit stereo
SEC = RATE * FB
LONG = 3 * 3600                              # HQPlayer needs a length to start quickly, the Tone Lab takes up to 3.2 hours; after that it is handed over anew
LEAD = 1.9                                   # seconds of sound in hand at the most; the receiver gives them at the start
AHEAD = 1.2                                  # seconds that a new reader gets at once, against gaps in the Wi-Fi
WAIT = 60                                    # a pause may last so long before HQPlayer is stopped and the DAC released


class Live:
    """The running sound. Looks to cast.py like a converted song (class Stream there). Kept for a program that opens it again: 40 seconds."""
    FB = FB

    def __init__(self, rate=RATE, src="alac, 44100 Hz, stereo, s16"):
        self.rate, self.src, self.sec = rate, src, rate * FB
        self.dur = float(LONG * RATE // rate)    # the same number of samples at every rate: the Tone Lab has a limit
        self.pcm = int(self.dur) * self.sec
        self.buf, self.base, self.cond, self.dead = bytearray(), 0, threading.Condition(), False
        self.t0 = time.monotonic()
        self.heard = None                    # byte where the music begins; only silence before
        self.main = self
        self.added = self.cut = 0
        self.tap = None                      # cast.py: the outline of the song

    size = property(lambda s: s.pcm + 44)
    end = property(lambda s: s.base + len(s.buf))

    def poll(self):                          # cast.py asks this of its ffmpeg
        return 0 if self.dead else None

    def kill(self):
        pass

    rest = kill

    def put(self, d):
        with self.cond:
            if self.heard is None:
                n = len(d) - len(d.lstrip(b"\0"))
                if n < len(d):
                    self.heard = self.end + n // FB * FB
            self.buf += d
            if len(self.buf) > 44 * self.sec:
                n = len(self.buf) - 40 * self.sec
                del self.buf[:n]
                self.base += n
            self.cond.notify_all()

    def quiet(self, sec):
        """Is the newest part of the sound digital silence?"""
        with self.cond:
            return len(self.buf) >= int(sec * self.sec) and not any(self.buf[-int(sec * self.sec):])

    def head(self):
        return (b"RIFF" + struct.pack("<I", self.pcm + 36) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 2, self.rate, self.sec, FB, 16)
                + b"data" + struct.pack("<I", self.pcm))

    def start(self, pos):
        """Where a new reader begins: never more behind than needed, but no music is left out at the beginning."""
        now, late = self.end, int(AHEAD * self.rate) * FB
        if pos and self.base <= pos <= now and now - pos < 3 * self.sec:
            return pos
        p = max(self.base, now - late)
        if self.heard is not None and self.heard >= self.base and now - self.heard < 15 * self.sec:
            p = min(p, max(self.base, self.heard - self.sec // 4 // FB * FB))
        return p

    def read(self, a, b):
        if a < 44:
            yield self.head()[a:]
        with self.cond:
            p = self.start(max(0, a - 44) // FB * FB)
        left = (self.size if b is None else b + 1) - max(a, 44)
        while left > 0 and not self.dead:
            with self.cond:
                if p < self.base:            # a reader that did not fetch anything for a long time
                    p = self.base
                if p >= self.end:
                    self.cond.wait(.5)
                    continue
                d = bytes(self.buf[p - self.base:p - self.base + min(65536, left)])
            p += len(d)
            left -= len(d)
            yield d

    def close(self):
        with self.cond:
            self.dead = True
            self.cond.notify_all()


def bind(p):
    """Windows ends the receiver together with this program, also when this program is killed."""
    try:
        k, h = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.c_void_p
        k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = h, [h, h]
        k.SetInformationJobObject.argtypes = [h, ctypes.c_int, h, ctypes.c_uint32]
        k.AssignProcessToJobObject.argtypes = [h, h]
        if not bind.job:
            job = k.CreateJobObjectW(None, None)
            size = 144 if struct.calcsize("P") == 8 else 112         # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
            info = ctypes.create_string_buffer(size)
            struct.pack_into("<I", info, 16, 0x2000)                 # KILL_ON_JOB_CLOSE
            if not job or not k.SetInformationJobObject(job, 9, info, size):
                return False
            bind.job = job                                           # stays open as long as this program runs
        return bool(k.AssignProcessToJobObject(bind.job, int(p._handle)))
    except (OSError, AttributeError, ValueError):
        return False


bind.job = None


class Receiver:
    """on: object with begin(live), over(live), told(live, dict), still(live, bool) and turn(decibels or None)."""

    def __init__(self, ip, name, work, on, log=print, port=0, tell=None, exe=EXE, wait=WAIT):
        self.ip, self.name, self.work, self.on, self.log, self.wait = ip, name, work, on, log, wait
        self.exe, self.want, self.teller = exe, port, tell or bonjour.Teller
        self.stop, self.live, self.last, self.p, self.b, self.parts = False, None, 0.0, None, None, {}
        self.gone = 0.0                      # since when the phone has let go
        self.wake = 0.0
        self.song, self.new, self.at = {}, None, {}      # what is known of the song, the message being read, when picture and time came
        self.quiet = False
        for f in (self.keep, self.meta, self.fill):
            threading.Thread(target=f, daemon=True).start()

    # ---- the program
    def number(self):
        """The same device number for ever, its own one: not the network card's."""
        f = os.path.join(self.work, "airplay_id.txt")
        try:
            t = open(f).read().strip()
            if len(t) == 12 and int(t, 16):
                return t
        except (OSError, ValueError):
            pass
        t = f"{0x02 | uuid.uuid4().bytes[0] & 0xFC:02x}{uuid.uuid4().hex[:10]}"
        try:
            open(f, "w").write(t)
        except OSError:
            pass
        return t

    def free(self, first):
        for p in [*([self.want] if self.want else []), *range(first, first + 40)]:
            s = socket.socket()
            try:
                s.bind((self.ip, p))
                return p
            except OSError:
                continue
            finally:
                s.close()
        raise OSError("no free port")

    def keep(self):
        """Start the receiver, start it again when it ends."""
        fails = 0
        while not self.stop:
            t0 = time.time()
            try:
                self.run()
            except OSError as e:
                self.log("AirPlay:", type(e).__name__, str(e)[:120])
            if self.stop:
                return
            fails = fails + 1 if time.time() - t0 < 20 else 0
            self.log("AirPlay receiver ended, starts again")
            for _ in range(min(60, 2 + 4 * fails) * 5):
                if self.stop:
                    return
                time.sleep(.2)

    def run(self):
        self.m = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.m.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
        self.m.bind(("127.0.0.1", 0))
        q = lambda t: '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'
        conf = os.path.join(self.work, "airplay.conf")
        with open(conf, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"""general = {{ name = {q(self.name)}; mdns_backend = "metadata"; output_backend = "stdout"; address = "{self.ip}"; port = {self.free(18030)};
 udp_port_base = {(self.want or 18030) + 10}; udp_port_range = 10; ignore_volume_control = "yes"; audio_backend_latency_offset_in_seconds = -0.8; }};
metadata = {{ enabled = "yes"; include_cover_art = "yes"; socket_address = "127.0.0.1"; socket_port = {self.m.getsockname()[1]}; socket_msglength = 65000; }};
sessioncontrol = {{ allow_session_interruption = "yes"; session_timeout = 60; }};
""")
        env = {k: v for k, v in os.environ.items() if k in ("SYSTEMROOT", "TEMP", "TMP")}
        env["SPS_DEVICE_ID"] = self.number()
        with open(os.path.join(self.work, "airplay.log"), "wb") as err:
            self.p = p = subprocess.Popen([self.exe, "-c", os.path.basename(conf)], cwd=self.work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err,
                                          env=env, creationflags=0x08000000)
        if not bind(p):
            self.log("AirPlay: the receiver is not tied to this program")
        try:
            odd = b""
            while not self.stop:
                d = p.stdout.read1(65536)
                if not d:
                    break
                d = odd + d
                odd = d[len(d) // FB * FB:]
                self.sound(d[:len(d) - len(odd)])
        finally:
            p.kill()
            p.wait()
            if self.b:
                self.b.close()
                self.b = None
            self.m.close()
            self.end("receiver ended")

    # ---- the sound
    def sound(self, d):
        self.last = now = time.monotonic()   # before a new song is set: fill() must never see it with the time of the one before
        live = self.live
        if self.quiet and any(d):
            self.quiet = False
            self.say(live, False)
        if live is None:
            self.gone = 0.0
            self.live = live = Live()
            self.log("AirPlay: sound arrives")
            threading.Thread(target=self.hand, args=(live,), daemon=True).start()
        more = live.end / SEC - (now - live.t0) - LEAD       # after a pause the receiver sends its silence at once: the delay must not grow
        if more > 0 and not any(d):
            d = d[:max(0, len(d) - int(more * RATE) * FB)]
        if d:
            live.put(d)
            if live.tap:
                live.tap(d)

    def say(self, live, yes):
        try:
            if live:
                self.on.still(live, yes)
        except Exception as e:
            self.log("AirPlay:", type(e).__name__)

    def hand(self, live):
        try:
            self.on.begin(live)
            self.on.told(live, dict(self.song))
        except Exception as e:
            self.log("AirPlay: not handed over,", type(e).__name__, str(e)[:160])

    def fill(self):
        """While the phone pauses HQPlayer gets silence in real time; after a while, or when the phone has gone, it is stopped."""
        while not self.stop:
            time.sleep(.05)
            live, now = self.live, time.monotonic()
            if not live or now - self.last < .35:
                continue
            still = now - self.last
            if still > .8 and not self.quiet:
                self.quiet = True
                self.say(live, True)
            if self.gone and still > 2.5 or still > self.wait or live.end > live.pcm - 10 * SEC:
                self.end("phone has gone" if self.gone else "paused for long")
                continue
            n = int((now - max(self.last, self.wake)) * RATE) * FB
            if self.wake < self.last:        # the gap so far
                self.wake = self.last
                n = int((now - self.last) * RATE) * FB
            if n > 0:
                self.wake = now
                live.put(bytes(n))

    def end(self, why):
        live, self.live, self.quiet = self.live, None, False
        if live:
            self.log("AirPlay: over,", why)
            live.close()
            try:
                self.on.over(live)
            except Exception as e:
                self.log("AirPlay: stop,", type(e).__name__)

    # ---- what the phone says about it
    def meta(self):
        while not self.stop:
            m = getattr(self, "m", None)
            if m is None:
                time.sleep(.05)
                continue
            try:
                d = m.recv(65535)
            except OSError:
                time.sleep(.1)
                continue
            try:
                self.word(d[:8].decode("latin1"), d[8:])
            except Exception as e:
                self.log("AirPlay: message", type(e).__name__, str(e)[:80])

    def word(self, k, d):
        if k == "ssncchnk":                  # a long one (a picture) comes in parts
            i, n = struct.unpack(">II", d[:8])
            if not 0 < n < 400 or i >= n:
                return
            if i == 0:
                self.parts = {}
            self.parts[i] = d[16:]
            if len(self.parts) == n:
                whole, self.parts = b"".join(self.parts[j] for j in range(n)), {}
                self.word(d[8:16].decode("latin1"), whole)
        elif k == "ssncsvrg":
            t = [x.partition("=")[::2] for x in d.decode("utf-8", "replace").split("\n") if x]
            g = dict(x for x in t if x[0] != "txt")
            if g["service"] == "_raop._tcp":
                old, self.b = self.b, None
                if old:
                    old.close()
                self.b = self.teller(self.ip, "hqpr-" + self.number(), g["service"], g["name"], int(g["port"]), [v for a, v in t if a == "txt"], log=self.log)
                self.log("AirPlay: shown as", self.name, "on port", g["port"])
        elif k in ("coreminm", "coreasar", "coreasal"):
            k, v = {"coreminm": "title", "coreasar": "artist", "coreasal": "album"}[k], d.decode("utf-8", "replace")[:200]
            if self.new is None:
                self.names({k: v})
            else:
                self.new[k] = v
        elif k == "ssncmdst":                # title, artist and album come together, in any order
            self.new = {}
        elif k == "ssncmden":
            new, self.new = self.new, None
            if new:
                self.names(new)
        elif k == "ssncPICT":
            t = "image/jpeg" if d[:3] == b"\xff\xd8\xff" else "image/png" if d[:8] == b"\x89PNG\r\n\x1a\n" else ""
            self.fact("img", (t, d) if t and len(d) <= 4_000_000 else None)
        elif k == "ssncprgr":
            a, b, c = (int(x) for x in d.split(b"/"))
            n = (c - a & 0xFFFFFFFF) / RATE
            self.fact("time", ((b - a & 0xFFFFFFFF) / RATE if b != a else 0.0, n if 0 < n < 36000 else 0.0, time.time()))
        elif k == "ssncpvol":
            v = float(d.split(b",")[0])
            self.on.turn(None if v < -100 else max(-30.0, min(0.0, v)))
        elif k == "ssncsnam":
            self.fact("phone", d.decode("utf-8", "replace")[:60])
        elif k in ("ssncpbeg", "ssncprsm", "ssncconn"):
            self.gone = 0.0
        elif k in ("ssncpend", "ssncdisc"):
            self.gone = time.monotonic()

    def names(self, new):
        """A new song: what belongs to the one before goes, but not a picture or a time that came just now, ahead of the title."""
        if all(self.song.get(k) == v for k, v in new.items()):
            return
        if "title" in new and new["title"] != self.song.get("title"):
            now = time.monotonic()
            self.song = {k: v for k, v in self.song.items() if k == "phone" or now - self.at.get(k, -9) < 2}
        self.song.update(new)
        self.log("AirPlay: a song,", ", ".join(k for k in ("title", "artist", "album", "img", "time") if self.song.get(k)))
        if self.live:
            self.on.told(self.live, dict(self.song))

    def fact(self, k, v):
        self.at[k] = time.monotonic()
        if self.song.get(k) == v:
            return
        self.song[k] = v
        if k == "img":
            self.log("AirPlay: picture,", f"{len(v[1])} bytes" if v else "none")
        if self.live:
            self.on.told(self.live, dict(self.song))

    def close(self):
        self.stop = True
        b, self.b = self.b, None
        if b:
            b.close()
        if self.p:
            self.p.kill()
        self.end("switched off")
