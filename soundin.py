"""All sound of an Android phone, for HQPlayer. The app HQP Remote records what the phone plays (YouTube, browser, games ...)
and sends it here as plain samples: 16 bit stereo, low byte first, over one connection that stays open.
Android's own DLNA apps send "L16", high byte first; read the wrong way round that is loud noise. Here nothing has to be guessed.
cast.py hands the sound on like that of an iPhone (airplay.Live), so the volume rule, the card and the Tone Lab work the same."""
import re, threading, time
from airplay import Live

RATES = (44100, 48000)
GAP = 2.0                                    # so long without data and HQPlayer gets silence; a shorter gap is covered by its reserve
NEAR = .35                                   # the same once the reserve is small
FULL, LOW = .9, .8                           # HQPlayer's output buffer: full; below LOW it gets too little, about half a second before a gap is heard
FIRST, STEP, SPARE = .9, .3, .3              # seconds: the first cut of the reserve, every further one, what is kept above the limit found
SEEN = 7                                     # so many looks, .4 s apart, for one decision: HQPlayer renews its figures once a second
IDLE = 90                                    # so long only silence and HQPlayer is stopped, the DAC is free; the next sound starts it again


class Box:
    """on: object with begin(live, app, name), over(live), still(live, bool) and busy() - does something else play?"""

    def __init__(self, on, log=print, idle=IDLE):
        self.on, self.log, self.idle = on, log, idle
        self.me = self.live = None
        self.rate, self.key, self.name, self.word, self.asked = 48000, "", "", "", False
        self.last = self.loud = self.wake = self.look = 0.0
        self.top, self.told, self.quiet, self.stop = 0, 0.0, False, False
        self.owe, self.shift, self.room, self.more, self.fills, self.state, self.hole = 0.0, 0.0, GAP, 0.0, [], "start", False
        self.said = self.dip = 0.0
        self.lock = threading.Lock()
        threading.Thread(target=self.fill, daemon=True).start()
        threading.Thread(target=self.near, daemon=True).start()

    def take(self, h):
        """One connection of the app, in the thread of the web request. Every second the app is told what happens."""
        try:
            rate = int(h.headers.get("X-Rate") or 0)
        except ValueError:
            rate = 0
        if h.headers.get("X-HQP") != "sound" or rate not in RATES:      # the header keeps web pages out
            return h.out(400)
        me = object()
        with self.lock:
            old, self.me = self.me, me
            key = h.headers.get("X-Id") or ""
            same, self.key = bool(key) and key == self.key, key          # the same phone after a gap in the Wi-Fi
        again = same and self.live is not None and self.rate == rate
        if self.live and not again:
            self.end("another phone" if old else "begins anew")
        self.rate, self.name = rate, re.sub(r"[^\w .()+-]", "", h.headers.get("X-Name") or "")[:40].strip()
        self.asked, self.word, self.loud, self.top, self.told = not same, "wait", time.monotonic(), 0, time.monotonic()
        self.log("Android sound:", self.name or "a phone", "connected", f"{rate} Hz", "again" if again else "")
        h.send_response(200)
        h.send_header("Content-Type", "text/plain")
        h.send_header("Connection", "close")
        h.end_headers()
        h.close_connection = True
        h.connection.settimeout(8)
        rest, said = b"", 0.0
        try:
            while self.me is me and not self.stop:
                d = h.rfile.read1(32768)
                if not d:
                    break
                d = rest + d
                n = len(d) // 4 * 4
                rest, d = d[n:], d[:n]
                if d and self.me is me:
                    self.sound(d)
                if time.monotonic() - said > 1:
                    said = time.monotonic()
                    h.wfile.write((self.word + "\n").encode())
                    h.wfile.flush()
        except (OSError, ValueError) as e:
            self.log("Android sound: connection lost,", type(e).__name__)
        with self.lock:
            mine = self.me is me
            if mine:
                self.me = None
        if not mine:
            try:
                h.wfile.write(b"other\n")
            except OSError:
                pass

    def sound(self, d):
        now = time.monotonic()
        some, pause, late = any(d), now - self.loud > 1, now - self.last
        if self.live and late > .25 and now - self.said > 5:
            self.said = now
            self.log("Android sound: nothing came for", f"{late:.2f} s")
        self.last = now
        if some:
            self.loud = now
            if now - self.told < 12:         # for the log: how loud it arrives
                self.top = max(self.top, max(abs(int.from_bytes(d[i:i + 2], "little", signed=True)) for i in range(0, len(d), 26)))
        if now - self.told > 12 and self.top is not None:
            self.log("Android sound: loudest sample of the first seconds", self.top)
            self.top = None
        live = self.live
        if live and live.dead:
            self.live = live = None
        if live is None:
            if not some and (not self.asked or now - self.look < 2):
                self.word = "silent"
                return
            if not some:                     # just switched on: HQPlayer starts now, so that all is ready when the sound comes
                self.look = now
                if self.on.busy():           # what plays now goes on until there is sound
                    self.word = "silent"
                    return
            if not self.asked:               # it was stopped because of silence: never push aside what plays now
                if now - self.look < 2:
                    return
                self.look = now
                if self.on.busy():
                    self.word = "busy"
                    return
            self.asked, self.quiet = False, False
            self.owe, self.shift, self.room, self.more, self.fills, self.state, self.hole = 0.0, 0.0, GAP, 0.0, [], "start", False
            self.live = live = Live(self.rate, f"pcm_s16le, {self.rate} Hz, stereo, s16")
            self.log("Android sound: begins")
            threading.Thread(target=self.hand, args=(live, self.name), daemon=True).start()
        if some and self.quiet:
            self.quiet = False
            self.say(live, False)
        elif not some and not self.quiet and now - self.loud > 1:
            self.quiet = True
            self.say(live, True)
        if self.hole:                        # the gap was heard: from now on a little more in reserve
            self.hole = False
            if self.room < GAP:
                self.room, self.more = min(GAP, self.room + .3), min(1.7, self.more + .3)
                self.log("Android sound: the Wi-Fi stood still, it now bridges", f"{self.room:.1f} s")
        calm = not some and pause            # only real silence, never a quiet passage of the music
        if some and pause and self.state in ("less", "back"):
            n = int((STEP + SPARE) * live.rate) * live.FB        # the music begins while the reserve is being tried out: back to the safe side, in front of its first note
            d = bytes(n) + d
            self.shift -= n / live.sec
            self.owe, self.fills = 0.0, []
            self.state = "wait" if self.state == "less" else "near"
            if self.state == "near":
                self.room = NEAR
        more = live.end / live.sec + self.shift - (now - live.t0) - self.more      # too much in hand after a gap: the delay must not grow
        tight = self.room < GAP
        if calm and more > (.12 if tight else .3) or more > (.35 if tight else 1.5):
            cut = min(len(d), int((more - (.05 if tight else .2)) * live.rate) * live.FB)
            d = d[cut:]
        elif self.owe > 0 and calm:          # less in reserve: left out where nothing is heard
            cut = min(len(d), int(self.owe * live.rate) * live.FB)
            d = d[cut:]
            self.owe = max(0.0, self.owe - cut / live.sec) if cut else 0.0
            self.shift += cut / live.sec
        elif self.owe < 0 and (calm or self.state == "dry"):
            n = int(-self.owe * live.rate) * live.FB
            self.shift -= n / live.sec
            self.owe = 0.0
            d = bytes(n) + d
        if d:
            live.put(d)
            if live.tap:
                live.tap(d)
        self.word = "quiet" if self.quiet else "plays" if self.live is live else "wait"
        if now - self.loud > self.idle:
            self.end("silent for long")
        elif live.end > live.pcm - 10 * live.sec:
            self.end("the longest time is over")
            self.asked = True

    def say(self, live, yes):
        try:
            self.on.still(live, yes)
        except Exception as e:
            self.log("Android sound:", type(e).__name__)

    def hand(self, live, name):
        try:
            self.on.begin(live, "Android", name)
        except Exception as e:
            self.log("Android sound: not handed over,", type(e).__name__, str(e)[:160])
            self.look = time.monotonic() + 3
            if self.live is live:
                self.live, self.word = None, "refused"
            live.close()

    def fill(self):
        """The Wi-Fi stands still: HQPlayer gets silence in real time, and is stopped when the phone does not come back."""
        while not self.stop:
            time.sleep(.05)
            live, now = self.live, time.monotonic()
            if not live:
                continue
            if now - self.last < self.room:
                continue
            if self.me is None and now - self.last > 6 or now - self.last > 12:
                self.end("phone has gone")
                continue
            a = max(self.last + self.room, self.wake)
            n = int((now - a) * live.rate) * live.FB
            if n > 0:
                self.hole = now - self.loud < 3
                self.wake = now
                live.put(bytes(n))

    def near(self):
        """The delay: HQPlayer starts with more in reserve than it needs. In silence it gets less step by step, until its output
        buffer begins to sink; then a little is given back. Works with every profile and every DAC."""
        cut = 0.0
        while not self.stop:
            time.sleep(.4)
            live = self.live
            if not live or self.state == "off":
                cut = 0.0
                continue
            try:
                f = self.on.fill()
            except (OSError, ValueError, AttributeError):
                f = None
            if f is not None and f < .5 and time.monotonic() - self.dip > 10:
                self.dip = time.monotonic()
                self.log("Android sound: HQPlayer's buffer is down to", f"{100 * f:.0f} %")
            if f is None or self.owe or live is not self.live or self.state not in ("near", "dry") and time.monotonic() - self.loud < 1.5:
                self.fills = []
                continue
            if self.state == "wait":         # silence again: goes on where the music came in between
                self.state, self.owe, self.fills = "less", SPARE, []
                continue
            self.fills = (self.fills + [f])[-SEEN:]
            if self.state == "start":
                if len(self.fills) >= 2 and min(self.fills[-2:]) >= FULL:
                    self.state, self.fills, cut = "less", [], FIRST
                    self.owe = FIRST
                continue
            if len(self.fills) < SEEN:
                continue
            low = sorted(self.fills)[SEEN // 2] < LOW      # one short dip is nothing
            self.fills = []
            if self.state == "less":
                if low:
                    self.owe, self.state = -STEP, "back"
                elif cut > 6:
                    self.room, self.state = NEAR, "near"
                else:
                    self.owe = STEP
                    cut += STEP
            elif self.state == "back":       # until the buffer is full again, then a little more
                self.owe = -STEP if low else -SPARE
                if not low:
                    self.room, self.state = NEAR, "near"
                    self.log("Android sound: reserve", f"{self.shift - SPARE:.1f} s smaller than at the start")
            elif low:                        # the clocks of phone and DAC differ a little, or the computer was busy
                self.state, self.owe = "dry", -.2
                self.log("Android sound: reserve 0.2 s larger")
            elif self.state == "dry":
                self.state = "near"

    def end(self, why):
        live, self.live, self.quiet = self.live, None, False
        if live:
            self.log("Android sound: over,", why)
            live.close()
            try:
                self.on.over(live)
            except Exception as e:
                self.log("Android sound: stop,", type(e).__name__)

    def close(self):
        self.stop = True
        self.end("switched off")
