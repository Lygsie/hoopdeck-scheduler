#!/usr/bin/env python3
"""Make a HoopDeck video from an idea (AI writes the scenes) or from an edited spec.

Run by .github/workflows/render.yml:  python scripts/generate.py <job_id>

Job file data/videos/<job_id>.json, written by the web page:
  {"id", "idea", "mode": "write" | "render", "spec"?, "status", ...}
"write": Claude turns the idea into scenes + caption, then it renders.
"render": renders job["spec"] as is (after you edit scenes in the page).
Result fields: status (writing/rendering/done/failed), spec, caption, title, video_url, error.
"""
import base64
import json
import os
import re
import sys
import traceback
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import publish as P          # noqa: E402  (git helpers, commit_change, http, log)
import render as R           # noqa: E402

MODEL = "claude-opus-5-5"
MEDIA_REPO = "Lygsie/hoopdeck-media"

SPOT_NAMES = ", ".join(R.SPOTS)

SYSTEM = f"""You write short vertical coaching videos for HoopDeck (hoopdeck.app), an app for junior basketball
coaches (U8 to U16, mostly Australian volunteer and parent coaches). The videos are animated half-court
diagrams with a bold headline and one line of explanation per scene, about 15 to 25 seconds long.

Voice: a coach talking to a coach. Plain words, Australian spelling (defence, practise as a verb), no hype,
no emojis in scene text. Start with a hook that names a real problem coaches recognise, usually as a
question ("Your defence goes quiet when the ball moves?"). Then teach one idea in 2 to 5 court scenes.
End with a short call to action scene that mentions hoopdeck.app only when it fits naturally.

Scenes:
- headline: at most 8 words. sub: at most 14 words, or "".
- court: false for the hook card and the closing card, true for diagram scenes.
- First court scene must set offense (and the ball). Later scenes carry positions over, so only list
  players in offense when you want to reset them.
- Positions are named spots ({SPOT_NAMES}) or "x,y" in feet, x 0-50 across, y 0-47 out from the
  baseline (hoop at 25,5.25). Keep players at least 4 feet apart.
- Offensive players are "1" to "5". Defenders are "X1" to "X5". defense_mode "auto" puts each defender
  between their player and the hoop and has them follow; use "none" for offense-only teaching, or
  "custom" with explicit defense spots.
- actions: step 1, 2, 3... run in order, actions with the same step run together. Types:
  cut / dribble / screen (who + to, optional via for a curved path), move (defender or player moves
  with no line), pass (from + to), shot (who), call (who + text, a short shout like "Ball!").
  Use 1 to 4 steps per scene. The ball holder must be the one who dribbles or passes.
- Unused string fields are "".

Also write the post caption: a hook line, 2 to 4 short lines teaching the idea, then a soft line about
HoopDeck, then 4 or 5 hashtags (#juniorbasketball #basketballcoach #youthbasketball ...). Under 1,000
characters.
"""

SPOT = {"type": "string", "description": "named spot or 'x,y' in feet"}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["title", "slug", "caption", "scenes"],
    "properties": {
        "title": {"type": "string"},
        "slug": {"type": "string", "description": "2-4 lowercase words joined by hyphens"},
        "caption": {"type": "string"},
        "scenes": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["headline", "sub", "court", "offense", "defense_mode", "defense", "ball", "actions"],
            "properties": {
                "headline": {"type": "string"}, "sub": {"type": "string"}, "court": {"type": "boolean"},
                "offense": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                            "required": ["id", "at"], "properties": {"id": {"type": "string"}, "at": SPOT}}},
                "defense_mode": {"type": "string", "enum": ["auto", "none", "custom", "keep"]},
                "defense": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                            "required": ["id", "at"], "properties": {"id": {"type": "string"}, "at": SPOT}}},
                "ball": {"type": "string"},
                "actions": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["step", "type", "who", "from", "to", "via", "text"],
                    "properties": {
                        "step": {"type": "integer"},
                        "type": {"type": "string", "enum": ["cut", "dribble", "screen", "move", "pass", "shot", "call"]},
                        "who": {"type": "string"}, "from": {"type": "string"}, "to": SPOT,
                        "via": SPOT, "text": {"type": "string"}}}},
            }}},
    },
}


def parse_spot(v):
    v = str(v or "").strip()
    m = re.match(r"^\[?\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]?$", v)
    return [float(m.group(1)), float(m.group(2))] if m else v


def to_spec(ai):
    """Turn the AI's flat schema into the renderer's spec format."""
    scenes = []
    for s in ai["scenes"]:
        sc = {"headline": s["headline"], "sub": s["sub"], "court": bool(s["court"])}
        if s["offense"]:
            sc["offense"] = {o["id"].strip(): parse_spot(o["at"]) for o in s["offense"] if o["id"].strip()}
        mode = s["defense_mode"]
        if mode == "custom" and s["defense"]:
            sc["defense"] = {d["id"].strip().upper(): parse_spot(d["at"]) for d in s["defense"]}
        elif mode in ("auto", "none"):
            sc["defense"] = mode
        if s["ball"]:
            sc["ball"] = s["ball"]
        acts = []
        for a in s["actions"]:
            x = {"step": a["step"], "type": a["type"]}
            for k in ("who", "from", "text"):
                if a[k]:
                    x[k] = a[k]
            if a["to"]:
                x["to"] = a["to"] if a["type"] == "pass" else parse_spot(a["to"])
            if a["via"]:
                x["via"] = parse_spot(a["via"])
            acts.append(x)
        if acts:
            sc["actions"] = acts
        scenes.append(sc)
    return {"title": ai["title"], "scenes": scenes}


def insights_brief():
    """Top and bottom TikTok hooks, so the writer leans into what works."""
    try:
        d = json.load(open("data/insights.json"))
    except Exception:
        return ""
    rows = [p for p in d.get("tiktok") or [] if p.get("caption")]
    if len(rows) < 5:
        return ""
    rows.sort(key=lambda p: p.get("views") or 0, reverse=True)
    first = lambda c: re.split(r"(?<=[.?!])\s|\n", c.strip())[0][:140]
    top = "\n".join(f"- {p['views']} views: {first(p['caption'])}" for p in rows[:6])
    low = "\n".join(f"- {p['views']} views: {first(p['caption'])}" for p in rows[-4:])
    return (f"\n\nHow recent HoopDeck TikToks did (use this to pick a stronger hook, don't copy them):\n"
            f"Best:\n{top}\nWeakest:\n{low}")


def write_spec(idea):
    import anthropic
    client = anthropic.Anthropic()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": f"Video idea: {idea}{insights_brief()}"}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError("The AI declined this idea. Try wording it differently.")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("The AI ran out of room. Try a simpler idea.")
    text = "".join(b.text for b in msg.content if b.type == "text")
    ai = json.loads(text)
    u = msg.usage
    cost = (u.input_tokens * 4 + u.output_tokens * 20) / 1e6
    return ai, round(cost, 3)


def upload(path, name):
    """Put the MP4 in the public media repo (or this repo if GH_PAT is missing)."""
    data = base64.b64encode(open(path, "rb").read()).decode()
    pat = os.environ.get("GH_PAT")
    repo, token, folder = (MEDIA_REPO, pat, "videos") if pat else (P.REPO, os.environ["GH_TOKEN"], "media/videos")
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/contents/{folder}/{name}", method="PUT",
        data=json.dumps({"message": f"Add {name} (video maker)", "content": data}).encode(),
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        r.read()
    return f"https://raw.githubusercontent.com/{repo.lower()}/main/{folder}/{name}"


def update(job_id, **fields):
    path = f"data/videos/{job_id}.json"

    def mutate(obj):
        obj.update(fields)
        obj["updated_at"] = P.iso()
    P.commit_change(path, mutate, f"Video {job_id}: {fields.get('status', 'update')}")


def main(job_id):
    P.git("config", "user.name", "hoopdeck-scheduler")
    P.git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    P.sync()
    job = P.load(f"data/videos/{job_id}.json", {})
    if not job:
        sys.exit(f"no job {job_id}")
    try:
        spec, extra = job.get("spec"), {}
        if job.get("mode", "write") == "write":
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise RuntimeError("Add your Claude API key in Settings first.")
            update(job_id, status="writing", error=None)
            ai, cost = write_spec(job.get("idea", ""))
            spec = to_spec(ai)
            extra = {"caption": ai["caption"], "title": ai["title"], "slug": ai["slug"], "ai_cost_usd": cost}
        update(job_id, status="rendering", spec=spec, error=None, **extra)
        out = Path("/tmp") / f"{job_id}.mp4"
        secs = R.render(spec, str(out))
        slug = re.sub(r"[^a-z0-9-]+", "-", (extra.get("slug") or job.get("slug") or spec.get("title") or "video").lower()).strip("-")[:40]
        name = f"{datetime.now(timezone.utc):%Y%m%d-%H%M}-{slug or 'video'}.mp4"
        url = upload(str(out), name)
        update(job_id, status="done", video_url=url, video_name=name, seconds=round(secs, 1))
        P.log(f"video ready: {url}")
    except Exception as e:
        traceback.print_exc()
        update(job_id, status="failed", error=str(e)[:400])
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1])
