"""HoopDeck cover maker.

python3 cover.py SPEC.json OUT.jpg      -> 1080x1920 cover from the spec's "cover" block
The cover keeps everything important inside the middle 1080x1440 (the profile grid crops to 3:4).

cover block:
  bg:      "red" | "wood" | "white" | "dark"
  kicker:  small pill above the title, e.g. "2-SECOND CHALLENGE"
  title:   3-6 huge words
  accent:  title words drawn in the accent colour
  court_at: seconds into the video to grab the court picture from (omit for no court)
  court_crop: [top, bottom] in court pixels to keep (default [0, 640])
  court_box: [x0, y0, x1, y1] in court metres, to zoom in on where the players are
  tag:     big round sticker on the court, e.g. "A B C?" or "2s" (tag_side "left" moves it)
  image:   instead of court_at, an app screenshot (path relative to the spec), optional image_crop [x0,y0,x1,y1]
"""
import sys, json, math
from PIL import Image, ImageDraw, ImageFilter
import hoopdeck_video as hv

W, H = hv.W, hv.H
BGS = {"red": (hv.RED, hv.WHITE, hv.INK), "wood": (None, hv.INK, hv.RED), "white": ((245, 242, 236), hv.INK, hv.RED),
       "dark": (hv.BG, hv.WHITE, hv.RED)}


def background(kind):
    col, _, _ = BGS[kind]
    if kind == "wood":
        return hv.make_wood(W, H).convert("RGBA")
    img = Image.new("RGBA", (W, H), col + (255,))
    if kind == "red":  # soft darker vignette so white text pops
        v = Image.new("L", (W, H), 0); dv = ImageDraw.Draw(v)
        dv.ellipse((-300, -200, W + 300, H + 200), fill=255); v = v.filter(ImageFilter.GaussianBlur(220))
        dark = Image.new("RGBA", (W, H), (120, 0, 0, 255)); img = Image.composite(img, dark, v)
    return img


def title_block(base, text, accent, fg, ac, y):
    d = ImageDraw.Draw(base); size = 190
    while size > 110:
        f = hv.F(hv.ANTON, size); lines = hv.wrap(d, text.upper(), f, 980)
        if len(lines) <= 3: break
        size -= 10
    acc = {a.upper().strip(".,?!") for a in accent}
    for line in lines:
        words = line.split(); x = W/2 - hv.tw(d, line, f)/2
        for w_ in words:
            col = ac if w_.strip(".,?!") in acc else fg
            d.text((x + 6, y + 8), w_, font=f, fill=(0, 0, 0, 70))  # drop shadow
            d.text((x, y), w_, font=f, fill=col)
            x += hv.tw(d, w_ + " ", f)
        y += int(size * 1.02)
    return y


def make(spec, out):
    cv = spec["cover"]; kind = cv.get("bg", "red"); _, fg, ac = BGS[kind]
    base = background(kind); d = ImageDraw.Draw(base)
    y = 300
    if cv.get("kicker"):
        f = hv.F(hv.INTX, 50); k = cv["kicker"].upper(); tw_ = hv.tw(d, k, f)
        pill_bg, pill_fg = (hv.INK, hv.WHITE) if kind in ("wood", "white") else (hv.WHITE, hv.RED)
        d.rounded_rectangle((W/2 - tw_/2 - 36, y, W/2 + tw_/2 + 36, y + 86), 43, fill=pill_bg)
        d.text((W/2 - tw_/2, y + 14), k, font=f, fill=pill_fg); y += 130
    y = title_block(base, cv["title"], cv.get("accent", []), fg, ac, y) + 60
    pic = None
    if cv.get("court_at") is not None:
        ctx = hv.context(spec); fr = hv.render_frame(spec, ctx, cv["court_at"])
        top, bot = cv.get("court_crop", [0, 640])
        bx = cv.get("court_box")  # metres [x0, y0, x1, y1] to zoom in on the players
        if bx: pic = fr.crop((int(hv.CX0 + bx[0]*hv.CS), int(hv.CY0 + bx[1]*hv.CS), int(hv.CX0 + bx[2]*hv.CS), int(hv.CY0 + bx[3]*hv.CS))).convert("RGBA")
        else: pic = fr.crop((hv.CX0, hv.CY0 + top, hv.CX0 + hv.CW, hv.CY0 + bot)).convert("RGBA")
    elif cv.get("image"):
        import os
        pic = Image.open(os.path.join(cv.get("_dir", "."), cv["image"])).convert("RGBA")
        if cv.get("image_crop"): pic = pic.crop(tuple(cv["image_crop"]))
    if pic is not None:
        maxw, maxh_ = 880, 1640 - y - 24
        sc = min(maxw / pic.width, maxh_ / pic.height); court = pic.resize((int(pic.width*sc), int(pic.height*sc)), Image.LANCZOS)
        m = Image.new("L", court.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, *court.size), 34, fill=255)
        court.putalpha(m)
        frame = Image.new("RGBA", (court.width + 24, court.height + 24), (0, 0, 0, 0))
        ImageDraw.Draw(frame).rounded_rectangle((0, 0, *frame.size), 44, fill=hv.WHITE + (255,))
        frame.alpha_composite(court, (12, 12))
        frame = frame.rotate(cv.get("tilt", -3), resample=Image.BICUBIC, expand=True)
        sh = Image.new("RGBA", frame.size, (0, 0, 0, 0)); sh.putalpha(frame.split()[3].point(lambda a: a * 0.45))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        maxh = 1680 - y;
        if frame.height > maxh:
            r = maxh / frame.height; frame = frame.resize((int(frame.width*r), maxh), Image.LANCZOS); sh = sh.resize(frame.size)
        px = int(W/2 - frame.width/2); base.alpha_composite(sh, (px + 10, y + 22)); base.alpha_composite(frame, (px, y))
        if cv.get("tag"):
            d = ImageDraw.Draw(base); r = 125; cx, cy = (170 if cv.get('tag_side') == 'left' else W - 170), y + 120
            d.ellipse((cx - r + 8, cy - r + 12, cx + r + 8, cy + r + 12), fill=(0, 0, 0, 90))
            tagbg, tagfg = (hv.INK, hv.WHITE) if kind == "red" else (hv.RED, hv.WHITE)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=tagbg, outline=hv.WHITE, width=8)
            t = cv["tag"]; f = hv.F(hv.ANTON, 110 if len(t) <= 3 else 72)
            d.text((cx - hv.tw(d, t, f)/2, cy - (82 if len(t) <= 3 else 56)), t, font=f, fill=tagfg)
    hv.brand(base, dark=kind in ("red", "dark"))
    base.convert("RGB").save(out, quality=92)


if __name__ == "__main__":
    import os
    sp = json.load(open(sys.argv[1])); sp["cover"]["_dir"] = os.path.dirname(os.path.abspath(sys.argv[1])); make(sp, sys.argv[2])
