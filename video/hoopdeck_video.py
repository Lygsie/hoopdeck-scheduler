"""HoopDeck video maker (new style, Dec 2026).

    python3 hoopdeck_video.py check SPEC.json            # rule checks only
    python3 hoopdeck_video.py stills SPEC.json OUT_DIR   # key frames to look at
    python3 hoopdeck_video.py render SPEC.json OUT.mp4   # checks, then full render with music

Spec (court coords in metres, FIBA half court: x 0..15 across, y 0 = baseline at top .. 14 = halfway):
{
  "hook": "Kids passing straight to the defender?",      # big headline over scene 1, <= 10 words
  "accent": ["defender?"],                                # optional words drawn in red
  "scenes": [
    {"text": "Two passers, one defender", "body": "optional small line under the court",
     "offense": {"1": [4.8, 6], "2": [10.2, 6]}, "defense": {"1": [6.3, 6]}, "ball": "1",
     "arrows": [{"from": [4.8, 6], "to": [10.2, 6], "type": "pass"}],   # pass | cut | dribble | screen
     "seconds": 3.2, "court": true},
    ...                                                   # positions carry forward; list only who moves
    {"text": "Deflect it? Swap in", "body": "...", "court": false}     # text card
    {"text": "Pick one", "court": false, "timer": 3, "versus": {"a": [["PTS", 18]], "b": [["PTS", 8]], "win": "b"}}  # A or B stat cards, OK as scene 1
    {"text": "Here's the full 60", "court": false, "page": {"image": "app/page.png", "tilt": -3}}  # printable page
  ],
  "cta": {"line1": "Draw your own plays free", "line2": "hoopdeck.app", "question": "optional comment bait"},
  "music_seed": 3
}
"""
import sys, json, math, subprocess, os, wave, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, SR = 1080, 1920, 30, 44100
FD = "/usr/share/fonts"
ANTON = FD + "/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
INTB = FD + "/opentype/inter/Inter-Bold.otf"
INTX = FD + "/opentype/inter/Inter-ExtraBold.otf"
INTS = FD + "/opentype/inter/Inter-SemiBold.otf"
RED = (204, 0, 0); WOOD = (228, 185, 127); BG = (16, 16, 16); WHITE = (255, 255, 255)
INK = (20, 20, 20); GREEN = (43, 211, 138); ORANGE = (245, 130, 32)
_f = {}
def F(p, s):
    if (p, s) not in _f: _f[(p, s)] = ImageFont.truetype(p, s)
    return _f[(p, s)]
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return 3*x*x - 2*x*x*x
def back(x):
    x = clamp(x); c1 = 1.9; return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2
def seg(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def lerp(a, b, u): return a + (b - a) * u

# ------------------------------------------------------------------ rule checks
def resolve(spec):
    """carry positions forward; returns per-scene full state"""
    off, dfn, ball = {}, {}, None; out = []
    for sc in spec["scenes"]:
        start = (dict(off), dict(dfn), ball)
        if not out and "ball_from" in sc: start = (start[0], start[1], sc["ball_from"])
        for k, v in sc.get("offense", {}).items():
            if v is None: off.pop(k, None)
            else: off[k] = v
        for k, v in sc.get("defense", {}).items():
            if v is None: dfn.pop(k, None)
            else: dfn[k] = v
        for k in sc.get("remove", []): off.pop(k, None); dfn.pop(k, None)
        if "ball" in sc: ball = sc["ball"]
        out.append((start, (dict(off), dict(dfn), ball)))
    return out

def check(spec):
    errs, warns = [], []
    sc = spec.get("scenes", [])
    if not spec.get("hook"): errs.append("no hook")
    elif len(spec["hook"].split()) > 12: warns.append("hook over 12 words")
    total = 2.6 + sum(s.get("seconds", 3.2) for s in sc)
    lo = 8 if spec.get("meme") else 14  # memes are short loops
    if not lo <= total <= 26: errs.append(f"length {total:.1f}s (want {lo+1}-25s)")
    if not sc or not (sc[0].get("court", True) or sc[0].get("versus")): errs.append("scene 1 must be a court scene (hook goes over it)")
    for i, (st, en) in enumerate(resolve(spec)):
        if not sc[i].get("court", True): continue
        o, d, b = en
        if len(o) > 5: errs.append(f"scene {i+1}: {len(o)} offensive players on court (max 5)")
        if len(d) > 5: errs.append(f"scene {i+1}: {len(d)} defenders on court (max 5)")
        if len(d) > len(o) + 1: warns.append(f"scene {i+1}: more defenders than attackers")
        if b is not None and b not in o: errs.append(f"scene {i+1}: ball holder {b} is not on court")
        pts = [("O" + k, v) for k, v in o.items()] + [("X" + k, v) for k, v in d.items()]
        for n, (x, y) in pts:
            if n.startswith("O"):
                d3 = math.hypot(x - 7.5, y - 1.575) if y > 2.99 else min(abs(x - 0.9), abs(x - 14.1)) + (0 if 0.9 < x < 14.1 else -9)
                if y > 2.99 and abs(d3 - 6.75) < 0.35: warns.append(f"scene {i+1}: {n} is sitting on the 3-point line; put shooters clearly outside it (wing ~(1.9,6.3), top ~(7.5,8.9))")
                if y <= 2.99 and (0.55 < x < 1.25 or 13.75 < x < 14.45): warns.append(f"scene {i+1}: {n} is on the corner 3-point line; corner spots are (0.5,1.0) and (14.5,1.0)")
            if not (0.3 <= x <= 14.7 and 0.3 <= y <= 13.7): errs.append(f"scene {i+1}: {n} at {x},{y} is off the court")
        for a in range(len(pts)):
            for c in range(a + 1, len(pts)):
                (na, pa), (nc, pc) = pts[a], pts[c]
                dist = math.dist(pa, pc)
                if dist < 1.2: errs.append(f"scene {i+1}: {na} and {nc} overlap on screen ({dist:.2f}m apart, need 1.2m)")
        for ar in sc[i].get("arrows", []):
            if ar.get("type") not in ("pass", "cut", "dribble", "screen"): errs.append(f"scene {i+1}: arrow type {ar.get('type')}")
            for p in (ar["from"], ar["to"]):
                if not (0 <= p[0] <= 15 and 0 <= p[1] <= 14): errs.append(f"scene {i+1}: arrow point {p} off court")
            if ar.get("type") == "pass" and b is None: warns.append(f"scene {i+1}: pass arrow but no ball holder")
        if len(sc[i].get("text", "")) > 44: warns.append(f"scene {i+1}: headline long ({len(sc[i]['text'])} chars)")
    fl = spec.get("flash")
    if fl:
        if not (HOOK_T + 1 <= fl.get("at", 0) <= total - 1): errs.append("flash frame must sit inside the video, after the hook")
        if not 2 <= fl.get("frames", 4) <= 6: warns.append("flash frame should be 2-6 frames so it's catchable on replay")
    return errs, warns

# ------------------------------------------------------------------ music (original, synthesised)
def _env(n, a, d):
    t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)
def make_music(seconds, seed=0, bpm=98):
    rng = np.random.default_rng(seed); n = int(seconds * SR) + SR
    L = np.zeros(n); R = np.zeros(n); beat = 60 / bpm; s16 = beat / 4
    keys = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 66]]  # Am7 Fmaj7 Cmaj7 G(ish)
    roots = [45, 41, 36, 43]
    prog = [keys, [[50, 53, 57, 60], [53, 57, 60, 64], [48, 52, 55, 59], [52, 55, 59, 62]]][seed % 2]
    rts = [roots, [38, 41, 36, 40]][seed % 2]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    def add(sig, t, g=1.0, pan=0.0):
        i = int(t * SR); j = min(n, i + len(sig))
        if i >= n: return
        L[i:j] += sig[:j-i] * g * (1 - max(0, pan)); R[i:j] += sig[:j-i] * g * (1 + min(0, pan))
    kick_n = int(0.35 * SR); tk = np.arange(kick_n) / SR
    kick = np.sin(2*np.pi*(45*tk + 90*(1 - np.exp(-tk*30))/30)) * np.exp(-tk*9)
    sn_n = int(0.25 * SR); tsn = np.arange(sn_n) / SR
    snare = (rng.normal(0, 1, sn_n) * np.exp(-tsn*22) * 0.6 + np.sin(2*np.pi*190*tsn) * np.exp(-tsn*30) * 0.5)
    clap = rng.normal(0, 1, sn_n) * (np.exp(-tsn*40) + 0.6*np.exp(-np.maximum(0, tsn-0.012)*40)*(tsn > 0.012))
    hat_n = int(0.06 * SR); th = np.arange(hat_n) / SR
    hn = rng.normal(0, 1, hat_n); hn = hn - np.convolve(hn, np.ones(6)/6, "same")
    hat = hn * np.exp(-th*70)
    bars = int(seconds / (beat * 4)) + 2
    pump = np.ones(n)
    for bar in range(bars):
        t0 = bar * beat * 4; ch = prog[bar % 4]; rt = rts[bar % 4]
        intro = bar == 0
        for b4 in range(4):
            tb = t0 + b4 * beat
            if not intro or b4 >= 2:
                add(kick, tb if b4 in (0, 2) else -9, 0.9)
                i = int(tb * SR); m = min(n, i + int(0.18*SR))
                if b4 in (0, 2) and i < n: pump[i:m] = np.minimum(pump[i:m], 0.55 + 0.45*np.linspace(0, 1, m-i))
            if b4 in (1, 3) and not intro: add(snare, tb, 0.45); add(clap, tb, 0.25, 0.1)
        if not intro and bar % 2 == 1: add(kick, t0 + 3.5*beat, 0.6)
        for k in range(16):
            if intro and k < 8: continue
            g = 0.13 if k % 2 == 0 else 0.07
            if k in (7, 15) and bar % 2: add(hat, t0 + k*s16 + s16/2, 0.06, -0.3)
            add(hat, t0 + k*s16, g, 0.3 if k % 4 else -0.2)
        # bass: root on 1, octave pops
        for pos, mul, dur in ((0, 1, 0.55), (1.5, 1, 0.25), (2, 1, 0.5), (3.5, 2, 0.2)):
            if intro: break
            nn = int(dur * SR); tt = np.arange(nn) / SR; f = hz(rt) * mul
            sig = (np.sin(2*np.pi*f*tt) + 0.25*np.sin(2*np.pi*2*f*tt)) * _env(nn, 0.005, dur*0.7)
            add(sig, t0 + pos*beat, 0.5)
        # chord stabs (offbeat), soft pad
        for pos in (0.5, 1.75, 2.5, 3.25):
            nn = int(0.22 * SR); tt = np.arange(nn) / SR
            sig = sum(np.sign(np.sin(2*np.pi*hz(m+12)*tt)) * 0.3 + np.sin(2*np.pi*hz(m+12)*tt) for m in ch) / 6
            sig = np.convolve(sig, np.ones(14)/14, "same") * _env(nn, 0.004, 0.08)
            add(sig, t0 + pos*beat, 0.22, (-0.25 if pos % 1 else 0.25))
        nn = int(beat * 4 * SR); tt = np.arange(nn) / SR
        pad = sum(np.sin(2*np.pi*hz(m)*tt + 0.3*np.sin(2*np.pi*0.3*tt)) for m in ch) / 4
        pad *= np.minimum(1, tt / 0.4) * np.minimum(1, (beat*4 - tt) / 0.3)
        add(pad, t0, 0.09)
        # pluck motif every bar from bar 2
        if bar >= 2:
            mel = [ch[3] + 12, ch[2] + 12, ch[1] + 24, ch[2] + 12][::1 if bar % 2 else -1]
            for q, m in enumerate(mel):
                nn = int(0.3 * SR); tt = np.arange(nn) / SR
                sig = (np.sin(2*np.pi*hz(m)*tt) + 0.4*np.sin(4*np.pi*hz(m)*tt)) * _env(nn, 0.002, 0.09)
                add(sig, t0 + (q*0.75 + 0.25)*beat, 0.12, 0.35 if q % 2 else -0.35)
    pad_mask = pump
    L *= pad_mask; R *= pad_mask
    st = np.stack([L, R], 1)[:int(seconds * SR)]
    st = np.tanh(st * 1.4) / np.tanh(1.4)
    fo = int(0.9 * SR); st[-fo:] *= np.linspace(1, 0, fo)[:, None]
    st /= max(1e-6, np.abs(st).max()); return st * 0.5

def tone(f, d, decay, amp):
    t = np.arange(int(SR*d)) / SR; return amp*np.sin(2*np.pi*f*t)*np.exp(-t*decay)
def write_audio(path, music, sfx_events):
    a = music.copy()
    for t, kind in sfx_events:
        if kind == "whoosh":
            nn = int(0.35*SR); tt = np.arange(nn)/SR; z = np.random.default_rng(int(t*100)).normal(0, 1, nn)
            sig = np.convolve(z, np.ones(30)/30, "same") * np.sin(np.pi*tt/0.35)**2 * 0.22
        elif kind == "pop": sig = tone(880, 0.12, 30, 0.18) + tone(1320, 0.12, 40, 0.1)
        elif kind == "ding": sig = tone(1320, 0.6, 7, 0.3) + tone(1760, 0.6, 9, 0.18)
        elif kind == "click": sig = tone(2200, 0.05, 90, 0.3)
        elif kind == "chime":
            sig = np.zeros(int(1.0*SR))
            for i, f in enumerate([784, 988, 1175, 1568]):
                tn = tone(f, 0.7, 5, 0.18); o = int(i*0.08*SR); sig[o:o+len(tn)] += tn
        else: continue
        i = int(t*SR); j = min(len(a), i + len(sig))
        if i < len(a): a[i:j] += sig[:j-i, None]
    a = np.clip(a, -1, 1)
    w = wave.open(path, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((a*32000).astype(np.int16).tobytes()); w.close()

# ------------------------------------------------------------------ drawing helpers
def make_dark():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    for i in range(0, W, 72): d.line([(i, 0), (i, H)], fill=(22, 22, 22), width=2)
    g = Image.new("L", (W, H)); ImageDraw.Draw(g).ellipse((-300, -500, W+300, 900), fill=60)
    g = g.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(Image.new("RGB", (W, H), (120, 0, 0)), im, g)
def make_wood(w, h, seed=3):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.float32) + np.array(WOOD, np.float32)
    for i in range(0, w, 56):
        a[:, i:i+56] *= 0.965 + 0.06*rng.random(); a[:, i:i+2] *= 0.9
    a += rng.normal(0, 3, (h, w, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def tw(d, s, f): return d.textlength(s, font=f)
def wrap(d, text, font, width):
    out, cur = [], ""
    for w_ in text.split():
        t2 = (cur + " " + w_).strip()
        if tw(d, t2, font) > width and cur: out.append(cur); cur = w_
        else: cur = t2
    if cur: out.append(cur)
    return out

def pop_words(base, text, y0, t0, t, size, accent=(), default=WHITE, per=0.06, width=960, gap=1.06, accent_col=RED):
    font = F(ANTON, size); d = ImageDraw.Draw(base)
    while True:
        lines = wrap(d, text.upper(), font, width)
        if len(lines) <= 3 or size < 70: break
        size -= 8; font = F(ANTON, size)
    acc = {a.upper().strip(".,?!") for a in accent}
    i = 0; y = y0
    for line in lines:
        words = line.split(" "); sp = tw(d, " ", font); ws = [tw(d, w_, font) for w_ in words]
        x = W/2 - (sum(ws) + sp*(len(words)-1))/2
        for w_, wd in zip(words, ws):
            u = seg(t, t0 + i*per, t0 + i*per + 0.22)
            if u > 0:
                col = accent_col if w_.strip(".,?!") in acc else default
                sc = lerp(1.35, 1.0, back(u)); a = int(255*clamp(u*2))
                lw, lh = int(wd) + 40, int(size*1.5)
                layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
                ImageDraw.Draw(layer).text((20, 0), w_, font=font, fill=col + (255,))
                if sc != 1: layer = layer.resize((max(1, int(lw*sc)), max(1, int(lh*sc))), Image.BICUBIC)
                if a < 255: layer.putalpha(layer.getchannel("A").point(lambda v: v*a//255))
                base.alpha_composite(layer, (int(x + wd/2 - layer.width/2), int(y + size*0.7 - layer.height/2)))
            x += wd + sp; i += 1
        y += size*gap
    return y

def brand(base, dark=True):
    d = ImageDraw.Draw(base); f = F(ANTON, 44); s = "HOOPDECK"
    d.text((60, 1830), s, font=f, fill=WHITE if dark else INK)
    d.text((60 + tw(d, s, f) + 10, 1842), ".APP", font=F(INTX, 26), fill=RED)

# court geometry
CW = 1000; CS = CW / 15.0; CH = int(14*CS); CX0 = (W - CW)//2; CY0 = 600
def pill(base, text, y, u, bg=RED, fg=WHITE, size=52, plus=False):
    """Centred rounded label. u = 0..1 pop-in."""
    if u <= 0: return
    d0 = ImageDraw.Draw(base); f = F(ANTON, size); txt = text.upper(); h = int(size*1.62); px = int(size*0.75) if plus else 0
    w = int(tw(d0, txt, f)) + h + px; L = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle((4, 4, w + 4, h + 4), h//2, fill=bg + (255,), outline=WHITE + (255,), width=4); x = 4 + h//2
    if plus:
        r_ = size*0.24; cx, cy = x + r_, 4 + h/2; d.line((cx - r_, cy, cx + r_, cy), fill=fg, width=8); d.line((cx, cy - r_, cx, cy + r_), fill=fg, width=8)
    bb = f.getbbox(txt); d.text((x + px, 4 + h/2 - (bb[1] + bb[3])/2), txt, font=f, fill=fg + (255,))
    k = back(u)
    if k != 1: L = L.resize((max(1, int(L.width*k)), max(1, int(L.height*k))), Image.BICUBIC)
    base.alpha_composite(L, (int(W/2 - L.width/2), int(y + h/2 - L.height/2)))

SERIES_DY = 30  # headlines sit this much lower when a series badge is above them
def dy(spec): return SERIES_DY if spec.get("series") else 0

def follow_from(spec, tl):
    """The follow pill comes in on the second-last scene (after any reveal) and stays until the end card."""
    ok = lambda sc: not (sc.get("timer") or sc.get("chat") or sc.get("stats"))
    n = len(tl); k = n - 2 if n >= 3 and ok(spec["scenes"][n-2]) else n - 1
    return tl[k][0] + 0.7

def overlays(base, spec, tl, t):
    """Series badge (whole video) and follow pill, set by "series": "Coaches Debate #2" and "follow": "Follow for debate #3"."""
    if spec.get("series"): pill(base, spec["series"], 98, 1, bg=WHITE, fg=RED, size=46)
    if spec.get("follow"):
        t0 = follow_from(spec, tl); u = seg(t, t0, t0 + 0.35)
        pill(base, spec["follow"], 486, u, plus=True)

def P(x, y): return CX0 + x*CS, CY0 + y*CS
def court_layer():
    im = make_wood(CW, CH).convert("RGBA"); d = ImageDraw.Draw(im); lw = 6
    p = lambda x, y: (x*CS, y*CS)
    d.rectangle([p(5.05, 0), p(9.95, 5.8)], fill=(204, 0, 0, 255))
    d.rectangle([p(5.05, 0), p(9.95, 5.8)], outline=WHITE, width=lw)
    fx, fy = p(7.5, 5.8); r = 1.8*CS
    d.arc([fx-r, fy-r, fx+r, fy+r], 0, 180, fill=WHITE, width=lw)
    for a0 in range(180, 360, 24): d.arc([fx-r, fy-r, fx+r, fy+r], a0, a0+12, fill=WHITE, width=lw)
    bx, by = p(7.5, 1.575); r3 = 6.75*CS
    yy = 1.575 + math.sqrt(6.75**2 - 6.6**2)
    d.line([p(0.9, 0), p(0.9, yy)], fill=WHITE, width=lw); d.line([p(14.1, 0), p(14.1, yy)], fill=WHITE, width=lw)
    ang = math.degrees(math.asin((yy - 1.575)/6.75))
    d.arc([bx-r3, by-r3, bx+r3, by+r3], ang, 180-ang, fill=WHITE, width=lw)
    rr = 1.25*CS; d.arc([bx-rr, by-rr, bx+rr, by+rr], 0, 180, fill=WHITE, width=lw)
    d.line([p(6.6, 1.2), p(8.4, 1.2)], fill=WHITE, width=8)
    ri = 0.3*CS; d.ellipse([bx-ri, by-ri, bx+ri, by+ri], outline=ORANGE, width=6)
    hx, hy = p(7.5, 14); rc = 1.8*CS
    d.arc([hx-rc, hy-rc, hx+rc, hy+rc], 180, 360, fill=WHITE, width=lw)
    d.rectangle([0, 0, CW-1, CH-1], outline=WHITE, width=lw)
    m = Image.new("L", (CW, CH), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, CW-1, CH-1), 34, fill=255)
    im.putalpha(m); return im

def arrow(d, a, b, kind, frac):
    if frac <= 0: return
    (x1, y1), (x2, y2) = P(*a), P(*b); L = math.hypot(x2-x1, y2-y1)
    if L < 5: return
    ux, uy = (x2-x1)/L, (y2-y1)/L; ex, ey = x1 + (x2-x1)*frac, y1 + (y2-y1)*frac
    x1s, y1s = x1 + ux*40, y1 + uy*40; endL = max(0, L*frac - 40)
    col = (20, 20, 20, 255) if kind != "pass" else (255, 255, 255, 255)
    if endL <= 0: return
    ex2, ey2 = x1s + ux*(endL - 30), y1s + uy*(endL - 30)
    if kind == "pass":
        n = int(endL // 34)
        for k in range(n):
            s0 = k*34; s1 = min(s0 + 20, endL - 30)
            if s1 > s0: d.line([(x1s+ux*s0, y1s+uy*s0), (x1s+ux*s1, y1s+uy*s1)], fill=col, width=9)
    elif kind == "dribble":
        pts = []; steps = max(2, int(endL/10))
        for k in range(steps+1):
            s = (endL - 30)*k/steps; off = math.sin(s/22)*16
            pts.append((x1s + ux*s - uy*off, y1s + uy*s + ux*off))
        d.line(pts, fill=col, width=8)
    else:
        d.line([(x1s, y1s), (ex2, ey2)], fill=col, width=9)
    tipx, tipy = x1s + ux*endL, y1s + uy*endL
    if kind == "screen":
        d.line([(tipx - uy*30, tipy + ux*30), (tipx + uy*30, tipy - ux*30)], fill=col, width=10)
    else:
        d.polygon([(tipx, tipy), (tipx - ux*34 - uy*18, tipy - uy*34 + ux*18), (tipx - ux*34 + uy*18, tipy - uy*34 - ux*18)], fill=col)

def player(d, pos, label, offense):
    x, y = P(*pos); r = 40
    d.ellipse([x-r+4, y-r+8, x+r+4, y+r+8], fill=(0, 0, 0, 70))
    if offense:
        d.ellipse([x-r, y-r, x+r, y+r], fill=RED + (255,), outline=WHITE, width=5); col = WHITE; txt = label
    else:
        d.ellipse([x-r, y-r, x+r, y+r], fill=(25, 25, 25, 255), outline=WHITE, width=5); col = WHITE; txt = "X" + label
    f = F(INTX, 34 if len(txt) < 2 else 28); d.text((x - tw(d, txt, f)/2, y - 21), txt, font=f, fill=col)

def ball(d, x, y):
    r = 17; d.ellipse([x-r, y-r, x+r, y+r], fill=ORANGE, outline=INK, width=3)
    d.line([x-r+3, y, x+r-3, y], fill=INK, width=2); d.arc([x-r, y-r*2, x+r, y], 60, 120, fill=INK, width=2)

# ------------------------------------------------------------------ timeline + render
HOOK_T = 2.6
def build(spec):
    res = resolve(spec); tl = []; t = HOOK_T * 0  # hook overlays scene 1
    t = 0.0
    for i, sc in enumerate(spec["scenes"]):
        dur = sc.get("seconds", 3.2) + (HOOK_T if i == 0 else 0)
        tl.append((t, t + dur, i)); t += dur
    return res, tl, t

def render_frame(spec, ctx, t):
    res, tl, end, COURT, DARK, WOODBG = ctx
    total = end + 3.2
    if t >= end: return endcard(spec, t - end, WOODBG, total, t)
    fl = spec.get("flash")
    if fl and fl["at"] <= t < fl["at"] + fl.get("frames", 4) / FPS:
        base = Image.new("RGBA", (W, H), RED + (255,)); d = ImageDraw.Draw(base)
        y = 700
        for line in wrap(d, fl["text"].upper(), F(ANTON, 150), 940):
            f = F(ANTON, 150); d.text((W/2 - tw(d, line, f)/2, y), line, font=f, fill=WHITE); y += 175
        if fl.get("sub"):
            f = F(INTX, 56)
            for line in wrap(d, fl["sub"], f, 900): d.text((W/2 - tw(d, line, f)/2, y + 40), line, font=f, fill=WHITE); y += 70
        brand(base); return base
    i = [k for k, (a, b, _) in enumerate(tl) if a <= t < b][0]; a0, b0, si = tl[i]; sc = spec["scenes"][si]
    lt = t - a0; mv0 = HOOK_T*0.35 if si == 0 else 0.0  # scene 1 movement starts once hook is read
    base = DARK.copy().convert("RGBA")
    if sc.get("court", True):
        ent = back(seg(t, 0, 0.4)) if si == 0 else 1
        cl = COURT
        if ent < 1:
            sc_ = lerp(0.9, 1, ent); cl = COURT.resize((int(CW*sc_), int(CH*sc_)), Image.BICUBIC)
        base.alpha_composite(cl, (int(W/2 - cl.width/2), int(CY0 + CH/2 - cl.height/2)))
        d = ImageDraw.Draw(base)
        (so, sd, sb), (eo_, ed, eb) = res[si]
        u_arrow = seg(lt, mv0 + 0.15, mv0 + 0.9); u_move = eio(seg(lt, mv0 + 0.35, mv0 + 1.25))
        for ar in sc.get("arrows", []): arrow(d, ar["from"], ar["to"], ar.get("type", "cut"), eo(u_arrow))
        def pos(team_s, team_e, k):
            e = team_e[k]; s = team_s.get(k, e)
            return (lerp(s[0], e[0], u_move), lerp(s[1], e[1], u_move))
        for k in ed: player(d, pos(sd, ed, k), k, False)
        for k in eo_: player(d, pos(so, eo_, k), k, True)
        if eb is not None:
            hx, hy = P(*pos(so, eo_, eb))
            if sb is not None and sb != eb and sb in so:
                ub = eio(seg(lt, mv0 + 0.9, mv0 + 1.45))
                sx, sy = P(*so.get(sb) if sb not in eo_ else pos(so, eo_, sb))
                bx, by = lerp(sx + 30, hx + 30, ub), lerp(sy - 30, hy - 30, ub) - math.sin(math.pi*ub)*40
            else: bx, by = hx + 30, hy - 30
            ball(d, bx, by)
        for ar in sc.get("arrows", []):
            if ar.get("label") and u_arrow > 0.5:
                a_ = P(*ar["from"]); b_ = P(*ar["to"]); dx_, dy_ = b_[0]-a_[0], b_[1]-a_[1]; nn = math.hypot(dx_, dy_) or 1; lx, ly = a_[0] + dx_*0.32 - dy_/nn*ar.get("label_off", 52), a_[1] + dy_*0.32 + dx_/nn*ar.get("label_off", 52)
                rl = int(36*back(seg(u_arrow, 0.5, 1.0))) if u_arrow < 1 else 36
                if rl > 4:
                    d.ellipse([lx-rl, ly-rl, lx+rl, ly+rl], fill=WHITE, outline=INK, width=4)
                    f = F(ANTON, max(10, int(rl*1.3))); d.text((lx - tw(d, ar["label"], f)/2, ly - rl*0.95), ar["label"], font=f, fill=INK)
        hk = sc.get("highlight")  # "4" = attacker 4, "X3" = defender 3
        hpos = (pos(sd, ed, hk[1:]) if hk and hk.startswith("X") and hk[1:] in ed else
                pos(so, eo_, hk) if hk and hk in eo_ else None)
        if hpos:
            hx_, hy_ = P(*hpos); ph = seg(lt, 0.1, 0.5)
            rr = 58 + 10*math.sin(lt*7) ; w_ = 9
            hc = {"red": (255, 40, 40), "green": GREEN}.get(sc.get("highlight_color", "green"), GREEN)
            if ph > 0:
                d.ellipse([hx_-rr, hy_-rr, hx_+rr, hy_+rr], outline=hc + (int(255*ph),), width=w_)
                d.ellipse([hx_-rr-22, hy_-rr-22, hx_+rr+22, hy_+rr+22], outline=hc + (int(110*ph),), width=4)
        for sh in sc.get("shouts", []):  # crowd / sideline speech bubbles
            u = seg(lt, sh["at"], sh["at"] + 0.28)
            if u <= 0: continue
            sx_, sy_ = P(*sh["pos"]); f = F(ANTON, 58); txt = sh["text"].upper()
            bw_ = tw(d, txt, f) + 56; bh_ = 96; k = back(u)
            lay = Image.new("RGBA", (int(bw_) + 40, bh_ + 50), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            ld.rounded_rectangle((4, 4, bw_ + 4, bh_ + 4), 30, fill=WHITE + (255,), outline=INK + (255,), width=6)
            tx = 40 if sh.get("tail", "left") == "left" else bw_ - 40
            ld.polygon([(tx - 18, bh_), (tx + 18, bh_), (tx + (-10 if tx < 60 else 10), bh_ + 40)], fill=WHITE + (255,))
            ld.line([(tx - 18, bh_ + 2), (tx + (-10 if tx < 60 else 10), bh_ + 40), (tx + 18, bh_ + 2)], fill=INK + (255,), width=6)
            ld.text((32, 14), txt, font=f, fill=RED + (255,))
            if k != 1: lay = lay.resize((max(1, int(lay.width*k)), max(1, int(lay.height*k))), Image.BICUBIC)
            base.alpha_composite(lay, (int(sx_ - lay.width/2), int(sy_ - lay.height/2)))
            d = ImageDraw.Draw(base)
        if sc.get("timer") and (si != 0 or lt >= HOOK_T):
            tt = t - (a0 + (HOOK_T if si == 0 else 0)); n = int(sc["timer"]) - int(tt)
            if 0 <= tt < sc["timer"] and n > 0:
                fr = tt - int(tt); sc2 = 1 + 0.25*(1 - eo(fr*4)); cx, cy = (150 if sc.get('timer_side') == 'left' else W - 150), CY0 + 110; r = int(78*sc2)
                d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=WHITE + (255,), outline=RED, width=10)
                f = F(ANTON, int(100*sc2)); txt = str(n); d.text((cx - tw(d, txt, f)/2, cy - int(72*sc2)), txt, font=f, fill=RED)
        # headline
        if si == 0 and lt < HOOK_T:
            pop_words(base, spec["hook"], 170 + dy(spec), 0.0, t, 112, spec.get("accent", []))
        else:
            tt0 = a0 + (HOOK_T if si == 0 else 0)
            pop_words(base, sc.get("text", ""), 190 + dy(spec), tt0, t, 100, sc.get("accent", []))
        if sc.get("body") and (si != 0 or lt >= HOOK_T):
            tt0 = a0 + (HOOK_T if si == 0 else 0) + 0.45; al = int(255*eo(seg(t, tt0, tt0 + 0.3)))
            if al > 0:
                f = F(INTB, 44); d = ImageDraw.Draw(base)
                for j, line in enumerate(wrap(d, sc["body"], f, 960)[:2]):
                    d.text((W/2 - tw(d, line, f)/2, CY0 + CH + 40 + j*58), line, font=f, fill=(235, 235, 235, al))
    elif sc.get("chat"):  # group chat: [{"who", "text", "at", "me": bool}]
        y = pop_words(base, sc.get("text", ""), 200 + dy(spec), a0, t, 96, sc.get("accent", []), per=0.06)
        d = ImageDraw.Draw(base); y = max(y, 330) + 110; fb = F(INTB, 60); fn = F(INTX, 36)
        for m in sc["chat"]:
            u = seg(t - a0, m["at"], m["at"] + 0.25)
            lines = wrap(d, m["text"], fb, 760); bw = max(tw(d, l, fb) for l in lines) + 60
            bh = 72*len(lines) + 34 + (40 if not m.get("me") else 0)
            if u > 0:
                k = back(u); x0 = W - 60 - bw if m.get("me") else 60
                lay = Image.new("RGBA", (int(bw) + 8, int(bh) + 8), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
                ld.rounded_rectangle((0, 0, bw, bh), 34, fill=(RED if m.get("me") else (44, 44, 46)) + (255,))
                ty = 18
                if not m.get("me"): ld.text((30, 14), m["who"], font=fn, fill=(255, 150, 150, 255)); ty = 56
                for j, l in enumerate(lines): ld.text((30, ty + j*72), l, font=fb, fill=WHITE + (255,))
                if k != 1: lay = lay.resize((max(1, int(lay.width*k)), max(1, int(lay.height*k))), Image.BICUBIC)
                base.alpha_composite(lay, (int(x0 + (0 if not m.get("me") else bw - lay.width)), int(y)))
            y += bh + 40
    elif sc.get("stats"):  # stat card: {"title", "rows": [[label, value], ...]}
        st = sc["stats"]; d = ImageDraw.Draw(base)
        y = pop_words(base, sc.get("text", ""), 200 + dy(spec), a0, t, 96, sc.get("accent", []), per=0.06)
        top = max(y, 330) + 40; rows = st["rows"]; ch_ = 150 + 112*len(rows)
        u = back(seg(t - a0, 0.2, 0.6))
        if u > 0:
            d.rounded_rectangle((80, top, W - 80, top + ch_), 40, fill=(250, 247, 240))
            d.rounded_rectangle((80, top, W - 80, top + 120), 40, fill=RED); d.rectangle((80, top + 80, W - 80, top + 120), fill=RED)
            f = F(ANTON, 64); d.text((W/2 - tw(d, st["title"].upper(), f)/2, top + 22), st["title"].upper(), font=f, fill=WHITE)
            for j, (lab, val) in enumerate(rows):
                ry = top + 150 + j*112; rt = 0.6 + j*0.35
                if t - a0 < rt: continue
                fl = F(INTB, 50); d.text((130, ry + 18), lab, font=fl, fill=INK)
                cnt = int(round(val * eo(seg(t - a0, rt, rt + 0.5)))) if isinstance(val, (int, float)) else val
                fv = F(ANTON, 80); sv = str(cnt); d.text((W - 130 - tw(d, sv, fv), ry), sv, font=fv, fill=RED)
                if j < len(rows) - 1: d.line((130, ry + 106, W - 130, ry + 106), fill=(225, 220, 210), width=3)
    elif sc.get("versus"):  # A or B stat lines: {"a": [[label, value], ...], "b": [...], "win": "a"|"b" (optional)}
        v_ = sc["versus"]; d = ImageDraw.Draw(base); lt0 = t - a0
        for q, (side, cx_) in enumerate((("a", 290), ("b", W - 290))):
            rows = v_[side]; top = 640; ch_ = 190 + 150*len(rows); win = v_.get("win") == side
            lose = v_.get("win") and not win
            d.rounded_rectangle((cx_-240, top, cx_+240, top+ch_), 36, fill=(250, 247, 240) if not lose else (150, 146, 140))
            hc = RED if not v_.get("win") else ((30, 150, 95) if win else (90, 90, 90))
            d.rounded_rectangle((cx_-240, top, cx_+240, top+150), 36, fill=hc); d.rectangle((cx_-240, top+90, cx_+240, top+150), fill=hc)
            f = F(ANTON, 110); d.text((cx_ - tw(d, side.upper(), f)/2, top + 2), side.upper(), font=f, fill=WHITE)
            for j, (lab, val) in enumerate(rows):
                ry = top + 172 + j*150; fv = F(ANTON, 92 if len(str(val)) < 4 else 76); fl = F(INTX, 34)
                d.text((cx_ - tw(d, str(val), fv)/2, ry), str(val), font=fv, fill=RED if not lose else (70, 70, 70))
                d.text((cx_ - tw(d, lab, fl)/2, ry + 108), lab, font=fl, fill=INK)
            if win:
                o = 14 + 6*math.sin(lt0*7); d.rounded_rectangle((cx_-240-o, top-o, cx_+240+o, top+ch_+o), 44, outline=GREEN, width=10)
        hooking = si == 0 and lt0 < HOOK_T; tt0 = a0 + (HOOK_T if si == 0 else 0)
        if hooking: pop_words(base, spec["hook"], 170 + dy(spec), 0.0, t, 112, spec.get("accent", []))
        else: pop_words(base, sc.get("text", ""), 190 + dy(spec), tt0, t, 100, sc.get("accent", []))
        d = ImageDraw.Draw(base)
        if sc.get("timer") and not hooking:
            tt = t - tt0; n = int(sc["timer"]) - int(tt)
            if 0 <= tt < sc["timer"] and n > 0:
                rr_ = 84; cy = 520; f = F(ANTON, 104); d.ellipse((W/2-rr_, cy-rr_, W/2+rr_, cy+rr_), fill=WHITE, outline=RED, width=10); d.text((W/2 - tw(d, str(n), f)/2, cy-76), str(n), font=f, fill=RED)
        if sc.get("body") and not hooking:
            f = F(INTB, 44)
            for j, line in enumerate(wrap(d, sc["body"], f, 960)[:3]): d.text((W/2 - tw(d, line, f)/2, 1490 + j*58), line, font=f, fill=(235, 235, 235))
    elif sc.get("page"):  # printable page sliding in: {"image": path from video/, "tilt": degrees}
        pg_ = sc["page"]; key = ("page", pg_["image"])
        if key not in _f:
            im_ = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), pg_["image"])).convert("RGBA")
            w_ = pg_.get("width", 860); _f[key] = im_.resize((w_, int(im_.height*w_/im_.width)), Image.LANCZOS)
        im_ = _f[key]; u = eo(seg(t - a0, 0.1, 0.7)); z = 1 + 0.05*seg(t - a0, 0.7, b0 - a0)
        im_ = im_.resize((int(im_.width*z), int(im_.height*z)), Image.BICUBIC).rotate(pg_.get("tilt", -3)*u, resample=Image.BICUBIC, expand=True)
        base.alpha_composite(im_, (int(W/2 - im_.width/2), int(lerp(H + 20, 540, u)))) if u > 0.02 else None
        pop_words(base, sc.get("text", ""), 150, a0, t, 120, sc.get("accent", []))
        d = ImageDraw.Draw(base); d.rectangle((0, 1790, W, H), fill=BG)
    else:
        tt0 = a0
        y = pop_words(base, sc.get("text", ""), 640, tt0, t, 130, sc.get("accent", []), per=0.08)
        if sc.get("body"):
            al = int(255*eo(seg(t, tt0 + 0.5, tt0 + 0.8))); d = ImageDraw.Draw(base); f = F(INTB, 52)
            for j, line in enumerate(wrap(d, sc["body"], f, 900) if al > 90 else []):
                d.text((W/2 - tw(d, line, f)/2, y + 50 + j*70), line, font=f, fill=(230, 230, 230, al))
    overlays(base, spec, tl, t)
    brand(base)
    ImageDraw.Draw(base).rectangle((0, H-10, int(W*t/total), H), fill=RED)
    return base

def endcard(spec, t, WOODBG, total, T):
    base = WOODBG.copy().convert("RGBA"); d = ImageDraw.Draw(base); cta = spec.get("cta", {})
    u = eo(seg(t, 0, 0.5)); top = int(lerp(H, 1640, u))
    d.rectangle((300, top, 780, H), fill=RED); d.arc((300, top - 240, 780, top + 240), 180, 360, fill=WHITE, width=8)
    y = pop_words(base, cta.get("line1", "Try it free"), 300, 0.05, t, 130, cta.get("accent", []), default=INK, per=0.08)
    bu = back(seg(t, 0.7, 1.1)); d = ImageDraw.Draw(base)
    line2 = cta.get("line2", "hoopdeck.app").upper()
    if bu > 0:
        bw, bh = int(760*bu), int(150*bu); cy = y + 140
        d.rounded_rectangle((W/2 - bw/2, cy - bh/2, W/2 + bw/2, cy + bh/2), 28, fill=INK)
        if bu > 0.8:
            f = F(ANTON, 80 if len(line2) < 16 else 62)
            d.text((W/2 - tw(d, line2, f)/2, cy - 56 if len(line2) < 16 else cy - 44), line2, font=f, fill=WHITE)
    qy = y + 330
    if cta.get("sub"): qy = y + 250 + 58*len(wrap(d, cta["sub"], F(INTB, 44), 900)) + 50
    if cta.get("sub") and t > 1.1:
        al = int(255*eo(seg(t, 1.1, 1.4))); f = F(INTB, 44)
        for j, line in enumerate(wrap(d, cta["sub"], f, 900)):
            d.text((W/2 - tw(d, line, f)/2, y + 250 + j*58), line, font=f, fill=INK + (al,))
    if cta.get("question") and t > 1.5:
        al = int(255*eo(seg(t, 1.5, 1.9))); f = F(INTX, 46)
        for j, line in enumerate(wrap(d, cta["question"], f, 900)):
            d.text((W/2 - tw(d, line, f)/2, qy + j*62), line, font=f, fill=INK + (al,))
    if spec.get("follow"):
        nq = len(wrap(d, cta["question"], F(INTX, 46), 900)) if cta.get("question") else 0
        pill(base, spec["follow"], qy + 62*nq + 44, seg(t, 1.2, 1.55), plus=True)
    brand(base, dark=False)
    ImageDraw.Draw(base).rectangle((0, H-10, int(W*T/total), H), fill=RED)
    return base

def context(spec):
    res, tl, end = build(spec)
    return (res, tl, end, court_layer(), make_dark(), make_wood(W, H))

def render(spec, out):
    ctx = context(spec); end = ctx[2]; total = end + 3.2
    tmpd = tempfile.mkdtemp(); vid = os.path.join(tmpd, "v.mp4"); aud = os.path.join(tmpd, "a.wav")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
    cover_img = None
    if spec.get("cover"):  # first frame = the cover, so TikTok and the grid show it
        import cover as _cv; cpath = os.path.join(tmpd, "cover.jpg"); _cv.make(spec, cpath)
        cover_img = np.asarray(Image.open(cpath).convert("RGB")).tobytes()
    for k in range(int(total*FPS)):
        if k == 0 and cover_img: p.stdin.write(cover_img); continue
        p.stdin.write(np.asarray(render_frame(spec, ctx, k/FPS).convert("RGB")).tobytes())
    p.stdin.close(); p.wait()
    if p.returncode: raise SystemExit("ffmpeg video failed")
    ev = [(a + (HOOK_T if i == 0 else 0), "whoosh") for (a, b, i) in ctx[1] if i > 0] + [(end, "whoosh"), (end + 0.8, "pop")]
    for (a, b, i) in ctx[1]:
        sc = spec["scenes"][i]; m0 = a + (HOOK_T*0.35 if i == 0 else 0)
        if any(ar.get("type") == "pass" for ar in sc.get("arrows", [])): ev.append((m0 + 1.4, "click"))
        if sc.get("timer"):
            t0_ = a + (HOOK_T if i == 0 else 0)
            ev += [(t0_ + k, "click") for k in range(int(sc["timer"]))]
        if sc.get("highlight"): ev.append((a + 0.1, "ding"))
        ev += [(a + (HOOK_T if i == 0 else 0)*0 + sh["at"], "pop") for sh in sc.get("shouts", []) if sh["at"] >= 0]
        ev += [(a + m["at"], "pop") for m in sc.get("chat", [])]
        ev += [(a + 0.6 + j*0.35, "click") for j, _ in enumerate((sc.get("stats") or {}).get("rows", []))]
    if spec.get("follow"): ev.append((follow_from(spec, ctx[1]), "pop"))
    write_audio(aud, make_music(total, spec.get("music_seed", 0)), ev)
    tmp = out[:-4] + ".tmp.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", aud, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", tmp])
    if r.returncode: raise SystemExit("mux failed")
    os.replace(tmp, out); return total

if __name__ == "__main__":
    cmd, sp = sys.argv[1], json.load(open(sys.argv[2]))
    if sp.get("cover"): sp["cover"]["_dir"] = os.path.dirname(os.path.abspath(sys.argv[2]))  # cover images sit relative to the spec
    errs, warns = check(sp)
    for w_ in warns: print("WARN", w_)
    for e in errs: print("ERROR", e)
    if cmd == "check": sys.exit(1 if errs else 0)
    if errs: sys.exit("fix the errors above before rendering")
    if cmd == "stills":
        od = sys.argv[3]; os.makedirs(od, exist_ok=True); ctx = context(sp); end = ctx[2]
        ts = [0.8, 2.4]
        for (a, b, i) in ctx[1]:
            m0 = a + (HOOK_T if i == 0 else 0); ts += [m0 + 0.3, m0 + 1.6]
        ts += [end + 2.5]
        if sp.get("flash"): ts.append(sp["flash"]["at"] + 0.01)
        for t in ts: render_frame(sp, ctx, t).convert("RGB").save(f"{od}/t{t:05.1f}.jpg", quality=88)
        print("stills:", len(ts))
    elif cmd == "render":
        print("rendered", sys.argv[3], f"{render(sp, sys.argv[3]):.1f}s")
