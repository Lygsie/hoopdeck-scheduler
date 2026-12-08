#!/usr/bin/env python3
"""Render a HoopDeck court-diagram video (1080x1920 MP4) from a scene spec.

Usage: python scripts/render.py spec.json out.mp4

Spec (all positions are named spots or [x, y] in feet: x 0-50 across the court,
y 0-47 out from the baseline, hoop at [25, 5.25]):
{
  "title": "Three defensive calls",
  "scenes": [
    {"headline": "Silent defence?", "sub": "Ball at the top, defence set",
     "court": true,                      # false = big text card (hook / call to action)
     "offense": {"1": "top", "2": "left_wing", "3": "right_wing"},   # optional, carries over
     "defense": "auto",                  # "auto" (guard their number), "none", or {"X1": [24, 24], ...}
     "ball": "1",
     "actions": [
        {"step": 1, "type": "cut", "who": "2", "to": "left_block", "via": "left_elbow"},
        {"step": 1, "type": "dribble", "who": "1", "to": [32, 24]},
        {"step": 2, "type": "pass", "from": "1", "to": "2"},
        {"step": 2, "type": "screen", "who": "5", "to": "right_elbow"},
        {"step": 1, "type": "move", "who": "X1", "to": [30, 22]},
        {"step": 3, "type": "shot", "who": "2"},
        {"step": 1, "type": "call", "who": "X1", "text": "Ball!"}
     ]}
  ]
}
"""
import json
import math
import os
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H, FPS, SS = 1080, 1920, 30, 2          # SS = supersampling factor

BG = (11, 11, 14)
COURT = (28, 31, 36)
PAINT = (43, 20, 22)
LINE = (225, 225, 228)
RED = (225, 29, 42)
GREY = (154, 156, 163)
WHITE = (255, 255, 255)
BALL = (245, 158, 11)
DARK = (17, 18, 22)

MARGIN = 80
COURT_X0, COURT_Y0 = 80, 720
FT = (W - 2 * MARGIN) / 50.0                # px per foot (1x)
COURT_H = 47 * FT
HOOP = (25.0, 5.25)

SPOTS = {
    "top": (25, 28), "left_slot": (15, 25), "right_slot": (35, 25),
    "left_wing": (8, 19), "right_wing": (42, 19),
    "left_corner": (3.5, 3), "right_corner": (46.5, 3),
    "left_block": (17, 7), "right_block": (33, 7),
    "left_elbow": (17, 19), "right_elbow": (33, 19), "high_post": (25, 19),
    "left_short_corner": (11, 6), "right_short_corner": (39, 6),
    "left_dunker": (20, 3), "right_dunker": (30, 3), "rim": (25, 6.5),
    "half_court": (25, 45), "left_half": (12, 42), "right_half": (38, 42),
    "free_throw": (25, 19), "left_lane": (12, 34), "right_lane": (38, 34),
}


def font(name, size):
    return ImageFont.truetype(str(FONTS / f"Poppins-{name}.ttf"), int(size * SS))


def ft2px(p):
    x, y = p
    return ((COURT_X0 + x * FT) * SS, (COURT_Y0 + y * FT) * SS)


def spot(v, fallback=(25, 25)):
    if v is None:
        return fallback
    if isinstance(v, str):
        key = v.strip().lower().replace(" ", "_").replace("-", "_")
        return SPOTS.get(key, fallback)
    try:
        x, y = float(v[0]), float(v[1])
        return (max(1.5, min(48.5, x)), max(1.5, min(46, y)))
    except Exception:
        return fallback


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def bez(a, c, b, t):
    u = 1 - t
    return (u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1])


def wrap(draw, text, fnt, width):
    lines, cur = [], ""
    for word in str(text or "").split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- static layers

def draw_court(d):
    s = SS
    x0, y0 = COURT_X0 * s, COURT_Y0 * s
    x1, y1 = (W - MARGIN) * s, (COURT_Y0 + COURT_H) * s
    lw = int(3 * s)
    d.rounded_rectangle([x0 - 6 * s, y0 - 6 * s, x1 + 6 * s, y1 + 6 * s], radius=10 * s, fill=(22, 24, 28))
    d.rectangle([x0, y0, x1, y1], fill=COURT, outline=LINE, width=lw)
    # paint
    px0, py0 = ft2px((17, 0))
    px1, py1 = ft2px((33, 19))
    d.rectangle([px0, py0, px1, py1], fill=PAINT, outline=LINE, width=lw)
    # free-throw circle (top half solid)
    cx, cy = ft2px((25, 19))
    r = 6 * FT * s
    d.arc([cx - r, cy - r, cx + r, cy + r], 0, 180, fill=LINE, width=lw)
    # three-point line: straight corners to y=14, arc radius 23.75 around hoop
    hx, hy = ft2px(HOOP)
    for x in (3, 47):
        a, b = ft2px((x, 0)), ft2px((x, 14))
        d.line([a, b], fill=LINE, width=lw)
    R = 23.75 * FT * s
    ang = math.degrees(math.acos(22 / 23.75))
    d.arc([hx - R, hy - R, hx + R, hy + R], ang, 180 - ang, fill=LINE, width=lw)
    # restricted area, backboard, rim
    ra = 4 * FT * s
    d.arc([hx - ra, hy - ra, hx + ra, hy + ra], 0, 180, fill=LINE, width=int(2 * s))
    bb0, bb1 = ft2px((22, 4)), ft2px((28, 4))
    d.line([bb0, bb1], fill=LINE, width=lw)
    rr = 0.9 * FT * s
    d.ellipse([hx - rr, hy - rr, hx + rr, hy + rr], outline=RED, width=lw)
    # half-court circle
    cx, cy = ft2px((25, 47))
    r = 6 * FT * s
    d.arc([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=LINE, width=lw)


def draw_text_block(d, scene):
    s = SS
    d.rectangle([MARGIN * s, 120 * s, (MARGIN + 56) * s, 126 * s], fill=RED)
    width = (W - 2 * MARGIN) * s
    if scene.get("court", True):
        hf, sf = font("Bold", 70), font("Medium", 40)
        y = 250 * s
        for line in wrap(d, scene.get("headline"), hf, width)[:4]:
            d.text((MARGIN * s, y), line, font=hf, fill=WHITE)
            y += 84 * s
        y += 8 * s
        for line in wrap(d, scene.get("sub"), sf, width)[:3]:
            d.text((MARGIN * s, y), line, font=sf, fill=GREY)
            y += 54 * s
    else:
        hf, sf = font("Bold", 92), font("Medium", 46)
        hl = wrap(d, scene.get("headline"), hf, width)[:5]
        sl = wrap(d, scene.get("sub"), sf, width)[:4]
        total = len(hl) * 108 + (30 + len(sl) * 62 if sl else 0)
        y = (H / 2 - total / 2 - 60) * s
        for line in hl:
            d.text((MARGIN * s, y), line, font=hf, fill=WHITE)
            y += 108 * s
        y += 30 * s
        for i, line in enumerate(sl):
            col = RED if "hoopdeck" in line.lower() else GREY
            d.text((MARGIN * s, y), line, font=sf, fill=col)
            y += 62 * s


def draw_footer(d):
    s = SS
    d.text((MARGIN * s, 1630 * s), "HOOPDECK.APP", font=font("SemiBold", 30), fill=(200, 200, 205))
    d.rectangle([MARGIN * s, 1688 * s, (W - MARGIN) * s, 1692 * s], fill=(42, 42, 46))


# ---------------------------------------------------------------- scene model

STEP = 1.05       # seconds per action step
LEAD = 0.55       # pause before first step


class Scene:
    def __init__(self, spec, prev_state, index):
        self.spec = spec
        self.court = spec.get("court", True) is not False
        st = prev_state
        off = dict(st["off"])
        if isinstance(spec.get("offense"), dict):
            off = {str(k): spot(v) for k, v in spec["offense"].items()}
        dmode = spec.get("defense", st.get("dmode_raw", "auto"))
        self.def_fixed = {}
        if isinstance(dmode, dict):
            self.def_fixed = {str(k).upper(): spot(v) for k, v in dmode.items()}
            self.def_auto = False
        else:
            self.def_auto = dmode != "none"
        self.dmode_raw = dmode if not isinstance(dmode, dict) else "custom"
        if self.dmode_raw == "custom":
            self.def_fixed = {**st.get("def_fixed", {}), **self.def_fixed}
        self.off0 = off
        self.ball0 = str(spec.get("ball", st.get("ball") or (sorted(off)[0] if off else "")))
        self.actions = []
        for a in spec.get("actions") or []:
            if not isinstance(a, dict) or not a.get("type"):
                continue
            a = dict(a)
            a["step"] = max(1, int(a.get("step") or 1))
            for k in ("who", "from", "to"):
                if k in a and isinstance(a[k], (int, float)):
                    a[k] = str(int(a[k]))
            self.actions.append(a)
        self.steps = max([a["step"] for a in self.actions] or [0])
        words = len(f"{spec.get('headline', '')} {spec.get('sub', '')}".split())
        need = max(LEAD + self.steps * STEP + 0.9, 0.9 + words / 3.8)
        dur = spec.get("duration")
        self.dur = min(9.0, max(2.2, float(dur) if dur else need, LEAD + self.steps * STEP + 0.6))
        self.frames = int(round(self.dur * FPS))
        self._precompute()

    def _precompute(self):
        """Work out each player's path per step, and the ball's holder, step by step."""
        pos = dict(self.off0)
        dfix = dict(self.def_fixed)
        ball = self.ball0
        self.plan = []          # (step, action, start, end, via)
        for step in range(1, self.steps + 1):
            order = {"pass": 1, "shot": 2}
            for a in sorted([x for x in self.actions if x["step"] == step], key=lambda x: order.get(x["type"], 0)):
                t = a["type"]
                who = str(a.get("who", "")).upper() if str(a.get("who", "")).upper().startswith("X") else str(a.get("who", ""))
                if t in ("cut", "dribble", "screen", "move"):
                    if who.startswith("X"):
                        start = dfix.get(who) or self.auto_def(who, pos)
                        end = spot(a.get("to"), start)
                        dfix[who] = end
                    else:
                        start = pos.get(who)
                        if start is None:
                            continue
                        end = spot(a.get("to"), start)
                        pos[who] = end
                    via = spot(a["via"]) if a.get("via") else None
                    self.plan.append((step, {**a, "who": who}, start, end, via))
                elif t == "pass":
                    frm, to = str(a.get("from") or ball), str(a.get("to"))
                    if frm not in pos or to not in pos:
                        continue
                    self.plan.append((step, {**a, "from": frm, "to": to}, pos[frm], pos[to], None))
                    ball = to
                elif t == "shot":
                    w = str(a.get("who") or ball)
                    if w in pos:
                        self.plan.append((step, {**a, "who": w}, pos[w], None, None))
                elif t == "call":
                    self.plan.append((step, {**a, "who": who}, None, None, None))
        self.end_state = {"off": pos, "ball": ball, "dmode_raw": self.dmode_raw, "def_fixed": dfix}

    @staticmethod
    def auto_def(xwho, pos):
        n = xwho[1:]
        p = pos.get(n)
        if p is None:
            return None
        dx, dy = HOOP[0] - p[0], HOOP[1] - p[1]
        dist = math.hypot(dx, dy) or 1
        k = min(3.2, dist * 0.35)
        return (p[0] + dx / dist * k, p[1] + dy / dist * k)

    def state_at(self, t):
        """Positions of everyone and the ball at scene time t (seconds)."""
        pos = dict(self.off0)
        dfix = dict(self.def_fixed)
        ball_holder, ball_pt, shot = self.ball0, None, None
        trails, calls = [], []
        for step, a, start, end, via in self.plan:
            t0 = LEAD + (step - 1) * STEP
            k = ease((t - t0) / (STEP * 0.85))
            if t < t0:
                continue
            typ = a["type"]
            if typ in ("cut", "dribble", "screen", "move"):
                p = bez(start, via, end, k) if via else lerp(start, end, k)
                if a["who"].startswith("X"):
                    dfix[a["who"]] = p
                else:
                    pos[a["who"]] = p
                if typ != "move":
                    trails.append((typ, start, via, end, k))
            elif typ == "pass":
                a_pt, b_pt = start, end
                if k < 1:
                    ball_pt = lerp(a_pt, b_pt, k)
                    trails.append(("pass", a_pt, None, ball_pt, 1.0))
                    ball_holder = None
                else:
                    ball_holder = a["to"]
                    trails.append(("pass", a_pt, None, b_pt, 1.0))
            elif typ == "shot":
                shot = (start, k)
                ball_holder = None
            elif typ == "call":
                calls.append((a["who"], a.get("text", "")))
        defs = {}
        if self.def_auto or dfix:
            nums = sorted(set([n for n in pos] if self.def_auto else []) | {k[1:] for k in dfix})
            for n in nums:
                xk = "X" + n
                p = dfix.get(xk) or (self.auto_def(xk, pos) if self.def_auto else None)
                if p:
                    defs[xk] = p
        return pos, defs, ball_holder, ball_pt, shot, trails, calls


# ---------------------------------------------------------------- dynamic drawing

def arrow_head(d, tip, frm, col, size=16):
    s = SS
    ang = math.atan2(tip[1] - frm[1], tip[0] - frm[0])
    L = size * s
    p1 = (tip[0] - L * math.cos(ang - 0.45), tip[1] - L * math.sin(ang - 0.45))
    p2 = (tip[0] - L * math.cos(ang + 0.45), tip[1] - L * math.sin(ang + 0.45))
    d.polygon([tip, p1, p2], fill=col)


def path_points(start, via, end, k, n=40):
    pts = []
    for i in range(n + 1):
        t = k * i / n
        pts.append(ft2px(bez(start, via, end, t) if via else lerp(start, end, t)))
    return pts


def draw_trail(d, typ, start, via, end, k):
    s = SS
    if k <= 0.02:
        return
    col = RED if typ != "pass" else (235, 235, 238)
    w = int(4 * s)
    pts = path_points(start, via, end, k)
    # stop the line short of the player disc
    if typ == "dribble":
        zig = []
        total = 0
        for i in range(1, len(pts)):
            total += math.dist(pts[i - 1], pts[i])
        acc = 0
        for i, p in enumerate(pts):
            if i:
                acc += math.dist(pts[i - 1], p)
            if i == 0 or i == len(pts) - 1:
                zig.append(p)
                continue
            dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            L = math.hypot(dx, dy) or 1
            off = math.sin(acc / (14 * s) * math.pi) * 7 * s
            zig.append((p[0] - dy / L * off, p[1] + dx / L * off))
        d.line(zig, fill=col, width=w, joint="curve")
    elif typ == "pass":
        for i in range(0, len(pts) - 1, 2):
            d.line([pts[i], pts[i + 1]], fill=col, width=int(3 * s))
    else:
        d.line(pts, fill=col, width=w, joint="curve")
    if k >= 0.98 and len(pts) > 2:
        tip, back = pts[-1], pts[-4]
        ang = math.atan2(tip[1] - back[1], tip[0] - back[0])
        if typ == "screen":
            L = 16 * s
            px, py = -math.sin(ang) * L, math.cos(ang) * L
            d.line([(tip[0] + px, tip[1] + py), (tip[0] - px, tip[1] - py)], fill=col, width=int(6 * s))
        elif typ != "pass":
            arrow_head(d, tip, back, col)


def draw_player(d, p, label, offense):
    s = SS
    x, y = ft2px(p)
    if offense:
        r = 27 * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=RED, outline=WHITE, width=int(3 * s))
        f = font("Bold", 28)
        d.text((x, y + 1 * s), label, font=f, fill=WHITE, anchor="mm")
    else:
        r = 22 * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=DARK, outline=WHITE, width=int(3 * s))
        f = font("SemiBold", 19)
        d.text((x, y + 1 * s), label, font=f, fill=WHITE, anchor="mm")


def draw_ball(d, pt_px):
    s = SS
    x, y = pt_px
    r = 10 * s
    d.ellipse([x - r, y - r, x + r, y + r], fill=BALL, outline=(120, 70, 0), width=int(2 * s))


def draw_call(d, p, text):
    s = SS
    x, y = ft2px(p)
    f = font("Bold", 30)
    tw = d.textlength(text, font=f)
    bx0, by1 = x - tw / 2 - 16 * s, y - 34 * s
    bx0 = max(MARGIN * s, min(bx0, (W - MARGIN) * s - tw - 32 * s))
    box = [bx0, by1 - 52 * s, bx0 + tw + 32 * s, by1]
    d.rounded_rectangle(box, radius=12 * s, fill=WHITE)
    tx = max(box[0] + 12 * s, min(x, box[2] - 12 * s))
    d.polygon([(tx - 10 * s, by1 - 1), (tx + 10 * s, by1 - 1), (x, y - 24 * s)], fill=WHITE)
    d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, font=f, fill=DARK, anchor="mm")


# ---------------------------------------------------------------- render

def music_track(seconds, out_wav):
    """A soft royalty-free bed made from scratch (chords + light beat)."""
    chords = "if(lt(mod(t,9.6),4.8),{a},{b})"
    def tri(f1, f2, f3):
        return f"(sin(2*PI*{f1}*t)+sin(2*PI*{f2}*t)+0.7*sin(2*PI*{f3}*t))"
    pad = chords.format(a=tri(220.0, 261.63, 329.63), b=tri(196.0, 246.94, 293.66))
    expr = (f"0.055*{pad}*(0.75+0.25*sin(2*PI*t/2.4))"
            f"+0.35*sin(2*PI*55*t)*exp(-14*mod(t,0.6))"
            f"+0.035*(random(0)*2-1)*exp(-45*mod(t+0.3,0.6))")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"aevalsrc='{expr}':s=48000:d={seconds:.2f}",
                    "-af", f"lowpass=f=5000,afade=t=in:d=0.6,afade=t=out:st={max(0, seconds - 1.2):.2f}:d=1.2,volume=2.6",
                    "-ac", "2", out_wav], check=True)


def render(spec, out_path, music=None):
    scenes, state = [], {"off": {}, "ball": None, "dmode_raw": "auto", "def_fixed": {}}
    for i, sc in enumerate(spec.get("scenes") or []):
        scene = Scene(sc, state, i)
        scenes.append(scene)
        state = scene.end_state
    if not scenes:
        raise SystemExit("spec has no scenes")
    total_frames = sum(s.frames for s in scenes)
    seconds = total_frames / FPS

    tmp_wav = str(Path(out_path).with_suffix(".wav"))
    if music and os.path.exists(music):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", music, "-t", f"{seconds:.2f}", "-af",
                        f"afade=t=in:d=0.5,afade=t=out:st={max(0, seconds - 1.2):.2f}:d=1.2", "-ar", "48000", "-ac", "2", tmp_wav], check=True)
    else:
        music_track(seconds, tmp_wav)

    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", tmp_wav, "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_path],
                           stdin=subprocess.PIPE)
    done = 0
    for scene in scenes:
        base = Image.new("RGB", (W * SS, H * SS), BG)
        bd = ImageDraw.Draw(base)
        draw_footer(bd)
        if scene.court:
            draw_court(bd)
        with_text = base.copy()
        draw_text_block(ImageDraw.Draw(with_text), scene.spec)
        for f in range(scene.frames):
            t = f / FPS
            fade = min(1.0, t / 0.3)
            frame = with_text.copy() if fade >= 1 else Image.blend(base, with_text, fade)
            d = ImageDraw.Draw(frame)
            if scene.court:
                pos, defs, holder, ball_pt, shot, trails, calls = scene.state_at(t)
                for tr in trails:
                    draw_trail(d, *tr)
                for k, p in defs.items():
                    draw_player(d, p, k, False)
                for k, p in sorted(pos.items()):
                    draw_player(d, p, k, True)
                if shot:
                    sp, k = shot
                    a, b = ft2px(sp), ft2px(HOOP)
                    mid = ((a[0] + b[0]) / 2, min(a[1], b[1]) - 90 * SS)
                    draw_ball(d, bez(a, mid, b, k) if k < 1 else b)
                elif ball_pt:
                    draw_ball(d, ft2px(ball_pt))
                elif holder and holder in pos:
                    x, y = ft2px(pos[holder])
                    draw_ball(d, (x + 22 * SS, y - 20 * SS))
                for who, text in calls:
                    p = pos.get(who) or defs.get(who)
                    if p and text:
                        draw_call(d, p, text)
            # progress bar
            prog = (done + f + 1) / total_frames
            d.rectangle([MARGIN * SS, 1688 * SS, (MARGIN + (W - 2 * MARGIN) * prog) * SS, 1692 * SS], fill=RED)
            enc.stdin.write(frame.reduce(SS).tobytes())
        done += scene.frames
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg failed")
    os.remove(tmp_wav)
    return seconds


def poster(spec, out_png, scene_index=0):
    """First frame of a scene, for previews."""
    scenes, state = [], {"off": {}, "ball": None, "dmode_raw": "auto", "def_fixed": {}}
    for i, sc in enumerate(spec["scenes"]):
        s = Scene(sc, state, i)
        scenes.append(s)
        state = s.end_state
    sc = scenes[scene_index]
    img = Image.new("RGB", (W * SS, H * SS), BG)
    d = ImageDraw.Draw(img)
    draw_footer(d)
    if sc.court:
        draw_court(d)
    draw_text_block(d, sc.spec)
    if sc.court:
        pos, defs, holder, ball_pt, shot, trails, calls = sc.state_at(sc.dur)
        for tr in trails:
            draw_trail(d, *tr)
        for k, p in defs.items():
            draw_player(d, p, k, False)
        for k, p in sorted(pos.items()):
            draw_player(d, p, k, True)
        if holder and holder in pos:
            x, y = ft2px(pos[holder])
            draw_ball(d, (x + 22 * SS, y - 20 * SS))
        for who, text in calls:
            p = pos.get(who) or defs.get(who)
            if p and text:
                draw_call(d, p, text)
    img.reduce(SS).save(out_png)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    if len(sys.argv) > 3 and sys.argv[3] == "--poster":
        poster(spec, sys.argv[2], int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    else:
        secs = render(spec, sys.argv[2], spec.get("music"))
        print(f"rendered {secs:.1f}s -> {sys.argv[2]}")
