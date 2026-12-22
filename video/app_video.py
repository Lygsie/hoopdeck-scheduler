"""HoopDeck app-footage video maker (real hoopdeck.app screenshots + kinetic text + music).

    python3 app_video.py stills SPEC.json OUT_DIR
    python3 app_video.py render SPEC.json OUT.mp4

Spec:
{
  "hook": {"text": "POV: a parent corners you after the game", "accent": ["parent"],
           "bubbles": [{"sender": "Mia's Mum", "msg": "How's Mia actually going?"}], "seconds": 3.0},
  "scenes": [
    {"img": "mia.png", "cam": [[cx, cy, width], [cx, cy, width]],   # camera in image pixels, eased start -> end
     "swap": [[1.2, "other.png"]],                                    # optional image swaps at scene time t
     "taps": [[0.9, x, y]], "boxes": [[t0, t1, x0, y0, x1, y1, "green"]],
     "paint": [[x0, y0, x1, y1, sx, sy]],                             # cover a box with the colour at (sx, sy)
     "text": "Pull up her numbers", "accent": ["numbers"], "body": "small line", "seconds": 3.0},
    {"card": true, "text": "Facts, not feelings.", "body": "...", "seconds": 2.4}
  ],
  "cta": {...same as hoopdeck_video...}, "music_seed": 8
}
Images are read from the spec's folder. Only use real hoopdeck.app screenshots with demo data.
"""
import sys, os, json, math, subprocess, tempfile
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hoopdeck_video as hv
from hoopdeck_video import W, H, FPS, F, ANTON, INTB, INTS, INTX, RED, WHITE, GREEN, tw, wrap, pop_words, eo, eio, back, seg, lerp, clamp

PX, PY, PW, PH = 40, 600, 1000, 940
COLS = {"green": GREEN, "red": (255, 70, 70), "yellow": (255, 204, 0), "white": WHITE}

def load(spec_dir, name, paints, cache):
    k = (name, json.dumps(paints))
    if k not in cache:
        a = cv2.cvtColor(cv2.imread(os.path.join(spec_dir, name)), cv2.COLOR_BGR2RGB)
        for x0, y0, x1, y1, sx, sy in paints: a[y0:y1, x0:x1] = a[sy, sx]
        cache[k] = a
    return cache[k]

def view(img, cx, cy, sw):
    s = PW / sw; bg = tuple(int(v) for v in img[min(img.shape[0]-1, 5), img.shape[1]//2])
    M = np.float32([[s, 0, PW/2 - s*cx], [0, s, PH/2 - s*cy]])
    out = cv2.warpAffine(img, M, (PW, PH), flags=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA, borderValue=bg)
    if s > 1.05:
        b = cv2.GaussianBlur(out, (0, 0), 1.1); out = cv2.addWeighted(out, 1.45, b, -0.45, 0)
    return out, (s, cx, cy)

def to_canvas(cam, x, y):
    s, cx, cy = cam; return PX + PW/2 + s*(x - cx), PY + PH/2 + s*(y - cy)

def bubble(base, x, y, sender, msg, u, wmax=900):
    if u <= 0: return
    sc = lerp(0.5, 1.0, back(u)); a = clamp(u*3)
    fs, fm = F(INTS, 38), F(INTB, 58); d0 = ImageDraw.Draw(base)
    lines = wrap(d0, msg, fm, wmax - 80)
    bw = int(max(tw(d0, l, fm) for l in lines + [sender]) + 88); bh = 80 + 72*len(lines) + 34
    L = Image.new("RGBA", (bw + 20, bh + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle((0, 0, bw, bh), 44, fill=(44, 44, 48, 255))
    d.text((44, 28), sender, font=fs, fill=(255, 120, 120, 255))
    for i, l in enumerate(lines): d.text((44, 84 + i*72), l, font=fm, fill=(255, 255, 255, 255))
    L = L.resize((max(1, int(L.width*sc)), max(1, int(L.height*sc))), Image.BICUBIC)
    if a < 1: L.putalpha(L.getchannel("A").point(lambda v: int(v*a)))
    base.alpha_composite(L, (int(x), int(y + (1-sc)*bh/2)))
    return bh

class Ctx:
    def __init__(self, spec, spec_dir):
        self.spec, self.dir = spec, spec_dir; self.cache = {}
        self.dark = hv.make_dark(); self.wood = hv.make_wood(W, H)
        mask = Image.new("L", (PW, PH), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, PW-1, PH-1), 40, fill=255)
        self.mask = mask
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((PX+6, PY+22, PX+PW+6, PY+PH+22), 44, fill=(0, 0, 0, 170))
        self.shadow = sh.filter(ImageFilter.GaussianBlur(26))
        self.tl = []; t = spec["hook"].get("seconds", 3.0)
        for i, sc in enumerate(spec["scenes"]):
            self.tl.append((t, t + sc.get("seconds", 3.0), i)); t += sc.get("seconds", 3.0)
        self.end = t; self.total = t + 3.2

def frame(ctx, t):
    sp = ctx.spec
    if t >= ctx.end: return hv.endcard(sp, t - ctx.end, ctx.wood, ctx.total, t)
    base = ctx.dark.copy().convert("RGBA")
    hk = sp["hook"]
    if t < hk.get("seconds", 3.0):
        y = pop_words(base, hk["text"], 210, 0.0, t, 118, hk.get("accent", []))
        by = max(y + 90, 640)
        for j, b in enumerate(hk.get("bubbles", [])):
            t0 = 0.45 + j*0.8
            shake = 10*math.sin(t*90)*clamp(1 - (t - t0 - 0.35)/0.25) if t0 + 0.35 < t < t0 + 0.6 and j else 0
            h_ = bubble(base, 70 + shake, by, b["sender"], b["msg"], seg(t, t0, t0 + 0.4))
            by += (h_ or 200) + 50
    else:
        a0, b0, i = [x for x in ctx.tl if x[0] <= t < x[1]][0]; sc = sp["scenes"][i]; lt = t - a0
        if sc.get("card"):
            y = pop_words(base, sc["text"], 700, a0, t, 130, sc.get("accent", []), per=0.08)
            if sc.get("body"):
                al = int(255*eo(seg(lt, 0.5, 0.8))); d = ImageDraw.Draw(base); f = F(INTB, 52)
                for j, line in enumerate(wrap(d, sc["body"], f, 900) if al > 90 else []):
                    d.text((W/2 - tw(d, line, f)/2, y + 50 + j*70), line, font=f, fill=(230, 230, 230, al))
        else:
            name = sc["img"]
            for ts, nm in sc.get("swap", []):
                if lt >= ts: name = nm
            img = load(ctx.dir, name, sc.get("paint", []), ctx.cache)
            c0, c1 = sc["cam"][0], sc["cam"][-1]; u = eio(seg(lt, 0.15, sc.get("seconds", 3.0) - 0.2))
            cam_c = [lerp(c0[k], c1[k], u) for k in range(3)]
            pv, cam = view(img, *cam_c)
            base.alpha_composite(ctx.shadow)
            pim = Image.fromarray(pv).convert("RGBA"); pim.putalpha(ctx.mask)
            ent = eo(seg(lt, 0, 0.3)) if (i == 0 or sp["scenes"][i-1].get("card") or sc.get("enter")) else 1
            if ent < 1:
                base.alpha_composite(pim, (int(PX + (1-ent)*W), PY))
            else:
                base.alpha_composite(pim, (PX, PY))
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
            d.rounded_rectangle((PX, PY, PX+PW, PY+PH), 40, outline=(60, 60, 60, 255), width=3)
            for bx in sc.get("boxes", []):
                t0, t1, x0, y0, x1, y1, col = bx; uu = seg(lt, t0, t0 + 0.3)
                if uu > 0 and lt < t1:
                    p0 = to_canvas(cam, x0, y0); p1 = to_canvas(cam, x1, y1)
                    d.rounded_rectangle((p0[0], p0[1], p1[0], p1[1]), 18, outline=COLS.get(col, GREEN) + (int(255*uu),), width=7)
            for tp in sc.get("taps", []):
                t0, x, y = tp; uu = seg(lt, t0, t0 + 0.45)
                if 0 < uu < 1:
                    p = to_canvas(cam, x, y); r = lerp(14, 74, eo(uu)); a = int(230*(1-uu))
                    d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), outline=(255, 255, 255, a), width=6)
                    rr = 28*(1-0.4*uu); d.ellipse((p[0]-rr, p[1]-rr, p[0]+rr, p[1]+rr), fill=(255, 255, 255, int(160*(1-uu))))
            base.alpha_composite(ov)
            pop_words(base, sc.get("text", ""), 200, a0, t, 108, sc.get("accent", []))
            if sc.get("body"):
                al = int(255*eo(seg(lt, 0.45, 0.75)))
                if al > 0:
                    d = ImageDraw.Draw(base); f = F(INTB, 44)
                    for j, line in enumerate(wrap(d, sc["body"], f, 960)[:2]):
                        d.text((W/2 - tw(d, line, f)/2, PY + PH + 36 + j*56), line, font=f, fill=(235, 235, 235, al))
    hv.overlays(base, sp, ctx.tl, t)
    hv.brand(base)
    ImageDraw.Draw(base).rectangle((0, H-10, int(W*t/ctx.total), H), fill=RED)
    return base

def check(spec, spec_dir):
    errs = []
    total = spec["hook"].get("seconds", 3.0) + sum(s.get("seconds", 3.0) for s in spec["scenes"]) + 3.2
    if not 12 <= total <= 26: errs.append(f"length {total:.1f}s")
    for i, s in enumerate(spec["scenes"]):
        for nm in [s.get("img")] + [x[1] for x in s.get("swap", [])]:
            if nm and not os.path.exists(os.path.join(spec_dir, nm)): errs.append(f"scene {i+1}: missing {nm}")
        if len(s.get("text", "")) > 40: errs.append(f"scene {i+1}: headline too long")
    return errs

def render(spec, spec_dir, out):
    ctx = Ctx(spec, spec_dir)
    tmpd = tempfile.mkdtemp(); vid = os.path.join(tmpd, "v.mp4"); aud = os.path.join(tmpd, "a.wav")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
    cover_img = None
    if spec.get("cover"):  # first frame = the cover, so TikTok and the grid show it
        import cover as _cv; cp = os.path.join(tmpd, "cover.jpg"); _cv.make(dict(spec, cover=dict(spec["cover"], _dir=spec_dir)), cp)
        cover_img = np.asarray(Image.open(cp).convert("RGB")).tobytes()
    for k in range(int(ctx.total*FPS)):
        if k == 0 and cover_img: p.stdin.write(cover_img); continue
        p.stdin.write(np.asarray(frame(ctx, k/FPS).convert("RGB")).tobytes())
    p.stdin.close(); p.wait()
    if p.returncode: raise SystemExit("video encode failed")
    ev = [(0.45 + j*0.8, "ding") for j in range(len(spec["hook"].get("bubbles", [])))]
    for a0, b0, i in ctx.tl:
        sc = spec["scenes"][i]; ev.append((a0, "whoosh"))
        ev += [(a0 + tp[0], "click") for tp in sc.get("taps", [])]
        if sc.get("chime"): ev.append((a0 + 0.3, "chime"))
    ev += [(ctx.end, "whoosh"), (ctx.end + 0.8, "pop")]
    if spec.get("follow"): ev.append((hv.follow_from(spec, ctx.tl), "pop"))
    hv.write_audio(aud, hv.make_music(ctx.total, spec.get("music_seed", 0)), ev)
    tmp = out[:-4] + ".tmp.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", aud, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", tmp])
    if r.returncode: raise SystemExit("mux failed")
    os.replace(tmp, out); return ctx.total

if __name__ == "__main__":
    cmd, path = sys.argv[1], sys.argv[2]; spec = json.load(open(path)); sd = os.path.dirname(os.path.abspath(path))
    errs = check(spec, sd)
    for e in errs: print("ERROR", e)
    if errs: sys.exit(1)
    if cmd == "stills":
        od = sys.argv[3]; os.makedirs(od, exist_ok=True); ctx = Ctx(spec, sd)
        ts = [1.6, spec["hook"].get("seconds", 3.0) - 0.2] + [a + min(1.4, (b-a)*0.6) for a, b, i in ctx.tl] + [ctx.end + 2.6]
        for t in ts: frame(ctx, t).convert("RGB").save(f"{od}/t{t:05.1f}.jpg", quality=88)
        print("stills", len(ts))
    elif cmd == "render":
        print("rendered", sys.argv[3], f"{render(spec, sd, sys.argv[3]):.1f}s")
