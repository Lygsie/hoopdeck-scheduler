"""Image meme video: caption on top, reaction image, stat line, then the HoopDeck end card.
python3 stat_meme.py IMAGE OUT.mp4 COVER.jpg
"""
import sys, os, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, "/home/claude/hoopdeck-scheduler/video")
import hoopdeck_video as hv
from hoopdeck_video import W, H, FPS, SR, F, ANTON, INTB, INTX, RED, WHITE, INK, GREEN, seg, eo, back, lerp, tw

IMG, OUT, COVER = sys.argv[1:4]
CAP1 = "When I drop 20 PTS, 6 REB, 5 AST"
CAP2 = "but we lose on a buzzer beater"
MEME_END = 9.6
spec = {"cta": {"line1": "Count your stats", "accent": ["stats"], "line2": "hoopdeck.app",
                "question": "Worst way you've ever lost a game?"}}

src = Image.open(IMG).convert("RGB")
mw = 820; mh = int(src.height * mw / src.width)
meme = src.resize((mw, mh), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 60, 2))
DARK = hv.make_dark(); WOODBG = hv.make_wood(W, H)
MY = 690  # top of the image

def stat_card(base, t):
    d = ImageDraw.Draw(base); y = MY + mh + 50
    chips = [("20", "PTS"), ("6", "REB"), ("5", "AST")]
    cw = 250; gap = 30; x0 = W/2 - (3*cw + 2*gap)/2
    for i, (v, lab) in enumerate(chips):
        u = back(seg(t, 4.6 + i*0.25, 4.95 + i*0.25))
        if u <= 0: continue
        x = x0 + i*(cw + gap); w_ = cw*u; cx = x + cw/2
        d.rounded_rectangle((cx - w_/2, y, cx + w_/2, y + 170*u), 28, fill=(250, 247, 240))
        if u > 0.8:
            f = F(ANTON, 96); d.text((cx - tw(d, v, f)/2, y + 2), v, font=f, fill=RED)
            f2 = F(INTX, 34); d.text((cx - tw(d, lab, f2)/2, y + 118), lab, font=f2, fill=INK)
    u = back(seg(t, 5.7, 6.05))
    if u > 0:  # the L stamp
        f = F(ANTON, int(150*u)); s = "L"; ly = y + 200
        d.rounded_rectangle((W/2 - 210, ly, W/2 + 210, ly + 150), 26, fill=RED)
        f3 = F(ANTON, 96); txt = "L  58-59"; d.text((W/2 - tw(d, txt, f3)/2, ly + 18), txt, font=f3, fill=WHITE)

def frame(t):
    total = MEME_END + 3.2
    if t >= MEME_END:
        return hv.endcard(spec, t - MEME_END, WOODBG, total, t)
    base = DARK.copy().convert("RGBA")
    y = hv.pop_words(base, "When I drop", 140, 0.0, t, 100, [], per=0.07)
    y = hv.pop_words(base, "20 PTS, 6 REB, 5 AST", y, 0.25, t, 100, ["20", "6", "5"], per=0.07, width=1040)
    hv.pop_words(base, CAP2, y + 6, 1.5, t, 100, ["buzzer"], per=0.07)
    u = 1.0
    if True:
        z = 1.0 + 0.07*clamp01(t / MEME_END)
        im = meme.resize((int(mw*z*u), int(mh*z*u)), Image.BICUBIC)
        frame_ = Image.new("RGBA", (im.width + 16, im.height + 16), WHITE + (255,))
        frame_.paste(im, (8, 8))
        base.alpha_composite(frame_, (int(W/2 - frame_.width/2), int(MY + mh/2 - frame_.height/2)))
    if 3.05 <= t < 3.2:  # buzzer flash
        ov = Image.new("RGBA", (W, H), RED + (120,)); base.alpha_composite(ov)
    stat_card(base, t)
    hv.brand(base)
    ImageDraw.Draw(base).rectangle((0, H-10, int(W*t/total), H), fill=RED)
    return base

def clamp01(x): return max(0.0, min(1.0, x))

def sad_music(seconds):
    """Slow minor piano + soft strings, original."""
    n = int(seconds*SR) + SR; L = np.zeros(n); R = np.zeros(n)
    hz = lambda m: 440*2**((m-69)/12); beat = 60/64
    def piano(m, dur, g):
        nn = int(dur*SR); tt = np.arange(nn)/SR; f = hz(m)
        sig = (np.sin(2*np.pi*f*tt) + 0.5*np.sin(4*np.pi*f*tt)*np.exp(-tt*3) + 0.25*np.sin(6*np.pi*f*tt)*np.exp(-tt*5))
        return sig * np.minimum(1, tt/0.006) * np.exp(-tt*1.6) * g
    def add(sig, t, pan=0.0):
        i = int(t*SR); j = min(n, i+len(sig))
        if i < n: L[i:j] += sig[:j-i]*(1-max(0, pan)); R[i:j] += sig[:j-i]*(1+min(0, pan))
    chords = [(45, [57, 60, 64]), (41, [57, 60, 65]), (48, [55, 60, 64]), (40, [56, 59, 64])]  # Am F C E
    melody = [[76, 74, 72, 71], [72, 69, 72, 74], [76, 79, 76, 72], [71, 68, 71, 69]]
    for bar in range(int(seconds/(beat*4)) + 1):
        t0 = bar*beat*4; root, ch = chords[bar % 4]
        add(piano(root, 3.5, 0.35), t0, -0.2); add(piano(root+12, 3.0, 0.18), t0, -0.2)
        for k, m in enumerate(ch + [ch[1]]):
            add(piano(m, 2.2, 0.16), t0 + k*beat, 0.15*(k-1.5))
        if bar >= 1:
            for k, m in enumerate(melody[bar % 4]):
                add(piano(m, 2.5, 0.22), t0 + k*beat + (0.5*beat if k == 3 else 0), 0.25)
        nn = int(beat*4*SR); tt = np.arange(nn)/SR
        pad = sum(np.sin(2*np.pi*hz(m-12)*tt + 0.4*np.sin(2*np.pi*4.5*tt)*0.02) for m in ch)/3
        add(pad*np.minimum(1, tt/1.2)*np.minimum(1, (beat*4-tt)/0.8)*0.10, t0)
    st = np.stack([L, R], 1)
    d = int(0.23*SR); wet = np.zeros_like(st)  # simple echo for a roomy sound
    for k, g in ((1, 0.35), (2, 0.18), (3, 0.08)): wet[k*d:] += st[:-k*d]*g
    st = (st + wet)[:int(seconds*SR)]
    fo = int(1.2*SR); st[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return st/np.abs(st).max()*0.5

def buzzer(dur=0.9):
    n = int(dur*SR); tt = np.arange(n)/SR
    sig = np.sign(np.sin(2*np.pi*220*tt)) * 0.5 + np.sign(np.sin(2*np.pi*223*tt)) * 0.5
    sig = np.convolve(sig, np.ones(8)/8, "same") * np.minimum(1, tt/0.01) * np.minimum(1, (dur-tt)/0.05)
    return sig * 0.22

if __name__ == "__main__":
    total = MEME_END + 3.2
    frame(6.6).convert("RGB").save(COVER, quality=92)
    cover = np.asarray(Image.open(COVER).convert("RGB")).tobytes()
    tmpd = tempfile.mkdtemp(); vid = os.path.join(tmpd, "v.mp4"); aud = os.path.join(tmpd, "a.wav")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
    for k in range(int(total*FPS)):
        p.stdin.write(cover if k == 0 else np.asarray(frame(k/FPS).convert("RGB")).tobytes())
    p.stdin.close(); p.wait()
    music = sad_music(total)
    b = buzzer(); i = int(3.0*SR); music[i:i+len(b)] += b[:, None]*0.8
    ev = [(4.6, "click"), (4.85, "click"), (5.1, "click"), (5.75, "pop"), (MEME_END, "whoosh"), (MEME_END + 0.8, "pop")]
    hv.write_audio(aud, music, ev)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", aud, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", OUT], check=True)
    print("rendered", OUT, total)
