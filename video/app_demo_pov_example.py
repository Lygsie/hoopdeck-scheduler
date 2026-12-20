import sys, math, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
DUR = 19.5
ANTON = "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
INTB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
INTS = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
RED = (204, 0, 0); WOOD = (228, 185, 127); BG = (16, 16, 16); WHITE = (255, 255, 255)
GREEN = (43, 211, 138); YEL = (255, 204, 0)
_f = {}
def F(p, s):
    k = (p, s)
    if k not in _f: _f[k] = ImageFont.truetype(p, s)
    return _f[k]

def clamp(x, a=0., b=1.): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return 3*x*x - 2*x*x*x
def back(x):
    x = clamp(x); c1 = 1.9; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def seg(t, a, b): return clamp((t - a) / (b - a))
def lerp(a, b, u): return a + (b - a) * u

# ---------- app states ----------
S = [cv2.cvtColor(cv2.imread(f"s{i}.png"), cv2.COLOR_BGR2RGB) for i in range(7)]
APPBG = tuple(int(v) for v in S[0][650, 400])
for im in S: im[:, 762:] = APPBG
COLX = [322, 380, 428, 474, 522, 572, 621, 667]
ROWY = {"Jake": 336, "Ryan": 373, "Tom": 410, "Liam": 447, "Noah": 484, "Ethan": 521, "Max": 558}
MINX = 718
STEPS = [  # (off: row,col) , (on: row,col)
    (("Jake", 2), ("Ethan", 2)), (("Jake", 1), ("Max", 1)), (("Noah", 0), ("Max", 0)),
    (("Noah", 4), ("Ethan", 4)), (("Ryan", 5), ("Max", 5)), (("Ryan", 6), ("Ethan", 6))]
ETH = [10, 15, 15, 15, 20, 20, 25]; MAX = [10, 10, 15, 20, 20, 25, 25]

def half_state(k):
    (r, c), _ = STEPS[k]
    img = S[k].copy(); x, y = COLX[c], ROWY[r]
    img[y-17:y+18, x-30:x+31] = S[k+1][y-17:y+18, x-30:x+31]
    img[y-17:y+18, MINX-26:MINX+27] = S[k+1][y-17:y+18, MINX-26:MINX+27]
    return img
HALF = [half_state(k) for k in range(6)]

PX, PY, PW, PH = 40, 640, 1000, 860  # panel on canvas

def sharpen(a):
    b = cv2.GaussianBlur(a, (0, 0), 1.2)
    return cv2.addWeighted(a, 1.5, b, -0.5, 0)

def view(img, cx, cy, sw):
    s = PW / sw
    M = np.float32([[s, 0, PW/2 - s*cx], [0, s, PH/2 - s*cy]])
    out = cv2.warpAffine(img, M, (PW, PH), flags=cv2.INTER_CUBIC, borderValue=APPBG)
    return sharpen(out), (s, cx, cy)

def to_canvas(cam, x, y):
    s, cx, cy = cam
    return PX + PW/2 + s*(x - cx), PY + PH/2 + s*(y - cy)

# panel mask + shadow (static)
mask = Image.new("L", (PW, PH), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, PW-1, PH-1), 40, fill=255)
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(shadow).rounded_rectangle((PX+6, PY+22, PX+PW+6, PY+PH+22), 44, fill=(0, 0, 0, 170))
shadow = shadow.filter(ImageFilter.GaussianBlur(26))

# backgrounds
def make_dark():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    for i in range(0, W, 72): d.line([(i, 0), (i, H)], fill=(22, 22, 22), width=2)
    g = Image.new("L", (W, H)); gd = ImageDraw.Draw(g)
    gd.ellipse((-300, -500, W+300, 900), fill=60); g = g.filter(ImageFilter.GaussianBlur(160))
    red = Image.new("RGB", (W, H), (120, 0, 0)); im = Image.composite(red, im, g)
    return im
def make_wood():
    rng = np.random.default_rng(3)
    a = np.zeros((H, W, 3), np.float32) + np.array(WOOD, np.float32)
    for i in range(0, W, 64):
        a[:, i:i+64] *= 0.97 + 0.05 * rng.random()
        a[:, i:i+2] *= 0.9
    a += rng.normal(0, 3, (H, W, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
DARK = make_dark(); WOODBG = make_wood()

def text_w(d, s, font): return d.textlength(s, font=font)

def pop_words(base, lines, y0, t0, t, size, colors=None, per=0.07, cx=W//2, gap=1.08, stroke=0, default=WHITE):
    """kinetic words: each word pops from scale 1.35 -> 1 with fade"""
    font = F(ANTON, size); d = ImageDraw.Draw(base); i = 0; y = y0
    for li, line in enumerate(lines):
        words = line.split(" "); sp = text_w(d, " ", font)
        ws = [text_w(d, w, font) for w in words]; tot = sum(ws) + sp*(len(words)-1)
        x = cx - tot/2
        for w, wd in zip(words, ws):
            u = seg(t, t0 + i*per, t0 + i*per + 0.22)
            if u > 0:
                col = (colors or {}).get(w, default)
                sc = lerp(1.35, 1.0, back(u)); a = int(255*clamp(u*2))
                tw, th = int(wd) + 40, int(size*1.5)
                layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
                ImageDraw.Draw(layer).text((20, 0), w, font=font, fill=col + (255,),
                                           stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
                if sc != 1: layer = layer.resize((int(tw*sc), int(th*sc)), Image.BICUBIC)
                if a < 255: layer.putalpha(layer.getchannel("A").point(lambda v: v*a//255))
                base.alpha_composite(layer, (int(x + wd/2 - layer.width/2), int(y + size*0.55 - layer.height/2 + size*0.15)))
            x += wd + sp; i += 1
        y += size*gap

def bubble(base, x, y, sender, msg, u, wmax=900):
    if u <= 0: return
    sc = lerp(0.5, 1.0, back(u)); a = clamp(u*3)
    fs, fm = F(INTS, 38), F(INTB, 58)
    d0 = ImageDraw.Draw(base)
    words = msg.split(); lines = []; cur = ""
    for w in words:
        tst = (cur + " " + w).strip()
        if text_w(d0, tst, fm) > wmax - 80 and cur: lines.append(cur); cur = w
        else: cur = tst
    lines.append(cur)
    bw = int(max(text_w(d0, l, fm) for l in lines + [sender]) + 80); bh = 80 + 72*len(lines) + 34
    L = Image.new("RGBA", (bw + 20, bh + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle((0, 0, bw, bh), 44, fill=(44, 44, 48, 255))
    d.text((44, 28), sender, font=fs, fill=(255, 120, 120, 255))
    for i, l in enumerate(lines): d.text((44, 84 + i*72), l, font=fm, fill=(255, 255, 255, 255))
    L = L.resize((int(L.width*sc), int(L.height*sc)), Image.BICUBIC)
    if a < 1: L.putalpha(L.getchannel("A").point(lambda v: int(v*a)))
    base.alpha_composite(L, (int(x), int(y + (1-sc)*bh/2)))

def chip(base, x, y, name, val, prev, since, done):
    w, h = 470, 150
    col = GREEN if done else ((255, 90, 90) if val <= 10 else WHITE)
    u = seg(since, 0, 0.3); sc = 1 + 0.08*math.sin(math.pi*u) if since < 0.3 else 1
    L = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle((0, 0, w-1, h-1), 30, fill=(30, 30, 32, 235), outline=col + (255,), width=4)
    d.text((32, 22), name.upper(), font=F(INTX, 34), fill=(200, 200, 200, 255))
    d.text((32, 64), "MINUTES", font=F(INTS, 26), fill=(140, 140, 140, 255))
    num = str(val); fn = F(ANTON, 104)
    d.text((w - 32 - text_w(d, num, fn), 4), num, font=fn, fill=col + (255,))
    if sc != 1: L = L.resize((int(w*sc), int(h*sc)), Image.BICUBIC)
    base.alpha_composite(L, (int(x + w/2 - L.width/2), int(y + h/2 - L.height/2)))

def ripple(d, p, u):
    if not (0 < u < 1): return
    r = lerp(14, 70, eo(u)); a = int(220*(1-u))
    d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), outline=(255, 255, 255, a), width=6)
    rr = 26*(1-0.4*u); d.ellipse((p[0]-rr, p[1]-rr, p[0]+rr, p[1]+rr), fill=(255, 255, 255, int(150*(1-u))))

def brand(base, dark=True):
    d = ImageDraw.Draw(base); f = F(ANTON, 44)
    s = "HOOPDECK"; x = 60; y = 1830
    d.text((x, y), s, font=f, fill=WHITE if dark else (20, 20, 20))
    d.text((x + text_w(d, s, f) + 10, y + 12), ".APP", font=F(INTX, 26), fill=RED)

T_B, T_C, T_D, T_E = 3.0, 5.8, 13.0, 16.0
ctr_last = min(max((COLX[6] + MINX) / 2 - 20, 300), 490)
STEP_T = 1.15

def frame(t):
    if t >= T_E: return endcard(t - T_E)
    base = DARK.copy().convert("RGBA")
    if t < T_B:  # ---- hook
        pop_words(base, ["POV: YOU COACH", "UNDER 12s"], 250, 0.0, t, 130, {"12s": RED, "UNDER": RED})
        shake = 10*math.sin(t*90)*clamp(1 - (t - 1.25)/0.25) if 1.25 < t < 1.5 else 0
        bubble(base, 70 + shake, 700, "Ethan's Mum", "Why did Ethan only get 10 minutes??", seg(t, 0.35, 0.75))
        bubble(base, 70 + shake, 1040, "Max's Dad", "Max too. Every single week.", seg(t, 1.25, 1.65))
        bubble(base, 70, 1310, "Ethan's Mum", "Starters played the whole game", seg(t, 2.05, 2.45))
        out = base
    else:
        # camera + state
        full = (415, 440, 700)
        if t < T_C:
            img = S[0]; u = eio(seg(t, T_B + 0.5, T_B + 1.4))
            cam_c = (lerp(full[0], 600, u), lerp(full[1], 447, u), lerp(full[2], 470, u))
            pop_words(base, ["THEY'RE NOT WRONG."], 230, T_B, t, 120, {"WRONG.": RED})
            pop_words(base, ["40 MINUTES VS 10 MINUTES"], 400, T_B + 0.6, t, 64, {"10": (255, 90, 90)}, per=0.05)
            k_state = 0
        elif t < T_D:
            tt = t - T_C; k = int(tt // STEP_T); lt = tt - k*STEP_T
            if k >= 6: img = S[6]; k_state = 6
            elif lt < 0.3: img = S[k]; k_state = k
            elif lt < 0.75: img = HALF[k]; k_state = k
            else: img = S[k+1]; k_state = k + 1
            u = eio(seg(t, T_C, T_C + 0.5)); push = seg(t, T_C + 0.5, T_D)
            cam_c = (lerp(600, 418, u), lerp(447, 445, u), lerp(470, lerp(690, 650, push), u))
            pop_words(base, ["SORTED IN 12 TAPS"], 230, T_C, t, 120, {"12": RED})
            pop_words(base, ["HOOPDECK ROTATION PLANNER"], 400, T_C + 0.5, t, 56, per=0.05)
        else:
            img = S[6]; k_state = 6; u = eio(seg(t, T_D, T_D + 0.8))
            cam_c = (lerp(418, 600, u), lerp(445, 447, u), lerp(650, 470, u))
            pop_words(base, ["EVERYONE PLAYS."], 200, T_D, t, 120, {"PLAYS.": GREEN})
            pop_words(base, ["NO ANGRY TEXTS."], 350, T_D + 0.9, t, 96, per=0.09)
        pv, cam = view(img, *cam_c)
        base.alpha_composite(shadow)
        pim = Image.fromarray(pv).convert("RGBA"); pim.putalpha(mask)
        # panel entrance
        ent = back(seg(t, T_B, T_B + 0.45))
        if ent < 1:
            sc = lerp(0.85, 1, ent); pim2 = pim.resize((int(PW*sc), int(PH*sc)), Image.BICUBIC)
            base.alpha_composite(pim2, (int(PX + PW/2 - pim2.width/2), int(PY + PH/2 - pim2.height/2 + (1-ent)*200)))
        else:
            base.alpha_composite(pim, (PX, PY))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.rounded_rectangle((PX, PY, PX+PW, PY+PH), 40, outline=(60, 60, 60, 255), width=3)
        if t < T_C:  # red circles on 10s and 40s
            for i, nm in enumerate(["Ethan", "Max"]):
                uu = eo(seg(t, T_B + 1.5 + 0.25*i, T_B + 1.9 + 0.25*i))
                if uu > 0:
                    cx, cy = to_canvas(cam, MINX, ROWY[nm]); r = 58
                    d.arc((cx-r, cy-r*0.8, cx+r, cy+r*0.8), -90, -90 + 360*uu, fill=(255, 60, 60, 255), width=8)
        if T_C <= t < T_D:
            tt = t - T_C; k = int(tt // STEP_T); lt = tt - k*STEP_T
            if k < 6:
                (r1, c1), (r2, c2) = STEPS[k]
                ripple(d, to_canvas(cam, COLX[c1], ROWY[r1]), seg(lt, 0.22, 0.62))
                ripple(d, to_canvas(cam, COLX[c2], ROWY[r2]), seg(lt, 0.67, 1.07))
                for (rr, tt0) in ((r1, 0.3), (r2, 0.75)):
                    hu = seg(lt, tt0, tt0 + 0.5)
                    if 0 < hu < 1:
                        cx, cy = to_canvas(cam, MINX, ROWY[rr]); a = int(255*(1-hu))
                        d.rounded_rectangle((cx-38, cy-24, cx+38, cy+24), 10, outline=YEL + (a,), width=5)
        if t >= T_D:
            uu = seg(t, T_D + 0.9, T_D + 1.3)
            if uu > 0:
                x0, y0 = to_canvas(cam, MINX - 26, 318); x1, y1 = to_canvas(cam, MINX + 26, 576)
                d.rounded_rectangle((x0, y0, x1, y1), 16, outline=GREEN + (int(255*uu),), width=7)
        base.alpha_composite(ov)
        # chips
        if t >= T_B + 0.8:
            done = t >= T_D
            if T_C <= t < T_D:
                tt = t - T_C; k = min(int(tt // STEP_T), 6); lt = tt - k*STEP_T
                since = lt - 0.75 if (k < 6 and lt >= 0.75) else 9
            else: since = 9
            if t >= T_D: since = t - T_D - 0.9 if t > T_D + 0.9 else 9
            cu = back(seg(t, T_B + 0.8, T_B + 1.2)); yy = 1560 + (1-cu)*300
            who = None
            if T_C <= t < T_D:
                kk = min(int((t - T_C) // STEP_T), 5); who = STEPS[kk][1][0]
            chip(base, 50, yy, "Ethan", ETH[k_state], 0, since if who in (None, "Ethan") else 9, done)
            chip(base, 560, yy, "Max", MAX[k_state], 0, since if who in (None, "Max") else 9, done)
        out = base
    brand(out)
    # progress bar
    d = ImageDraw.Draw(out); d.rectangle((0, H-10, int(W*t/DUR), H), fill=RED)
    return out

def endcard(t):
    base = WOODBG.copy().convert("RGBA"); d = ImageDraw.Draw(base)
    # red key at bottom
    u = eo(seg(t, 0, 0.5))
    d.rectangle((300, int(lerp(H, 1620, u)), 780, H), fill=RED)
    d.arc((300, int(lerp(H, 1620, u)) - 240, 780, int(lerp(H, 1620, u)) + 240), 180, 360, fill=WHITE, width=8)
    pop_words(base, ["FAIR MINUTES."], 230, 0.05, t, 150, colors={"FAIR": RED}, per=0.1, default=(20, 20, 20))
    # recolor to dark text: draw dark version over (pop_words is white) -> overlay dark copy
    pop_words(base, ["PLANNED BEFORE", "TIP-OFF."], 430, 0.35, t, 130, per=0.08, default=(20, 20, 20))
    d = ImageDraw.Draw(base)
    if t > 0.9:
        a = int(255*eo(seg(t, 0.9, 1.3)))
        txt = "Rotation Planner is free. Try it without signing up."
        f = F(INTB, 46); lines = ["Rotation Planner is free.", "Try it without signing up."]
        for i, l in enumerate(lines):
            d.text((W/2 - text_w(d, l, f)/2, 790 + i*62), l, font=f, fill=(25, 25, 25, a))
    bu = back(seg(t, 1.3, 1.7))
    if bu > 0:
        bw, bh = int(720*bu), int(150*bu)
        d.rounded_rectangle((W/2 - bw/2, 990 - bh/2 + 75, W/2 + bw/2, 990 + bh/2 + 75), 28, fill=(20, 20, 20))
        if bu > 0.8:
            f = F(ANTON, 86); s = "HOOPDECK.APP"
            d.text((W/2 - text_w(d, s, f)/2, 1000), s, font=f, fill=WHITE)
    if t > 2.0:
        a = int(255*eo(seg(t, 2.0, 2.4)))
        f = F(INTX, 44)
        for i, l in enumerate(["Equal minutes in juniors:", "yes or no? Tell us below."]):
            d.text((W/2 - text_w(d, l, f)/2, 1210 + i*60), l, font=f, fill=(25, 25, 25, a))
    out = base
    return out

def dark_text_fix(img, t):
    return img

if __name__ == "__main__":
    if sys.argv[1] == "stills":
        for ts in sys.argv[2:]:
            frame(float(ts)).convert("RGB").save(f"still_{ts}.jpg", quality=90)
    else:
        n = int(DUR * FPS)
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                              "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                              "-pix_fmt", "yuv420p", "silent.tmp.mp4"], stdin=subprocess.PIPE)
        for i in range(n):
            p.stdin.write(np.asarray(frame(i / FPS).convert("RGB")).tobytes())
        p.stdin.close(); p.wait(); print("rc", p.returncode)
