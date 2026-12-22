#!/usr/bin/env python3
"""HoopDeck scheduler: publishes due posts to Instagram, TikTok and Pinterest.

Run by GitHub Actions. Standard library only, so nothing to install.

Modes:
  publish          publish every post in data/posts.json that is due (default)
  check            test the Instagram and TikTok connections, write data/status.json
  refresh          renew the Instagram token (run weekly), then check
  tiktok-connect   swap the TikTok login code for a long-lived token, then check

Secrets (set from the web page, stored as GitHub Actions secrets):
  IG_ACCESS_TOKEN, TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN,
  TIKTOK_AUTH_CODE (only during connect), NTFY_TOPIC (optional), GH_PAT,
  ZERNIO_API_KEY + ZERNIO_TIKTOK_ACCOUNT_ID (optional: public TikTok posting via Zernio)
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

# Two kinds of Instagram token:
#  - "Unified login" system-user tokens (start with EAA, never expire) -> graph.facebook.com
#    This is the only option Meta offers to new apps since late 2026.
#  - older "Instagram login" tokens (start with IG, 60 days) -> graph.instagram.com
FB_BASE = "https://graph.facebook.com/v26.0"
IGL_BASE = "https://graph.instagram.com/v25.0"
TT_BASE = "https://open.tiktokapis.com/v2"
POSTS_FILE = "data/posts.json"
STATUS_FILE = "data/status.json"
STATS_FILE = "data/stats.json"
STATS_EVERY = timedelta(minutes=55)
INSIGHTS_FILE = "data/insights.json"   # per-post numbers for the "What's working" view
REPO = os.environ.get("GITHUB_REPOSITORY", "")
MAX_LATE = timedelta(hours=12)  # posts later than this are marked "missed", not posted
STUCK_AFTER = timedelta(minutes=30)  # a post left "posting" this long is retried


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now_utc()).replace(microsecond=0).isoformat()


def log(msg):
    # The repo is public, so logs never include captions or tokens.
    print(f"[{iso()}] {msg}", flush=True)


def mask(value):
    if value:
        print(f"::add-mask::{value}", flush=True)


# ---------------------------------------------------------------- HTTP helpers

class ApiError(Exception):
    pass


def http(method, url, data=None, json_body=None, headers=None, raw=None, timeout=120):
    headers = dict(headers or {})
    body = None
    if json_body is not None:
        body = json.dumps(json_body).encode()
        headers.setdefault("Content-Type", "application/json; charset=UTF-8")
    elif data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif raw is not None:
        body = raw
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode() or "{}"
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")
        raise ApiError(describe_error(text, e.code)) from None
    try:
        return json.loads(text)
    except ValueError:
        return {"_raw": text}


def describe_error(text, code):
    try:
        j = json.loads(text)
    except ValueError:
        return f"HTTP {code}: {text[:300]}"
    err = j.get("error")
    if isinstance(err, dict):
        msg = err.get("error_user_msg") or err.get("message") or ""
        return f"HTTP {code}: {msg} ({err.get('code', '')})".strip()
    if j.get("error_description"):
        return f"HTTP {code}: {j['error_description']}"
    return f"HTTP {code}: {text[:300]}"


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hoopdeck-scheduler"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.read()


# ---------------------------------------------------------------- git + secrets

def git(*args, check=True):
    return subprocess.run(["git", *args], check=check, capture_output=True, text=True)


def sync():
    git("fetch", "--depth=1", "origin", "main")
    git("reset", "--hard", "origin/main")


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def commit_change(path, mutate, message):
    """Re-read the newest file from GitHub, apply mutate(obj), commit and push.

    Retries if the web page saved a change at the same moment.
    """
    for attempt in range(5):
        sync()
        default = {"posts": []} if path == POSTS_FILE else {}
        obj = load(path, default)
        mutate(obj)
        write(path, obj)
        git("add", path)
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return
        git("commit", "-m", message)
        if git("push", "origin", "HEAD:main", check=False).returncode == 0:
            return
        log(f"push rejected, retrying ({attempt + 1})")
        time.sleep(3)
    raise RuntimeError("could not push changes after 5 tries")


def save_secret(name, value):
    """Store a renewed token as a GitHub secret. Needs GH_PAT with Secrets write."""
    pat = os.environ.get("GH_PAT")
    if not pat:
        raise RuntimeError("GH_PAT secret is missing, so renewed tokens can't be saved")
    env = dict(os.environ, GH_TOKEN=pat)
    r = subprocess.run(["gh", "secret", "set", name, "--repo", REPO],
                       input=value, text=True, env=env, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"saving secret {name} failed: {r.stderr.strip()[:200]}")
    log(f"saved renewed secret {name}")


# ---------------------------------------------------------------- Instagram

def ig_token():
    t = os.environ.get("IG_ACCESS_TOKEN")
    if not t:
        raise RuntimeError("Instagram isn't connected (IG_ACCESS_TOKEN secret missing)")
    return t


def ig_is_legacy():
    return ig_token().startswith("IG")


def ig_base():
    return IGL_BASE if ig_is_legacy() else FB_BASE


_ig_account = None


def ig_me():
    """Return {"user_id", "username"} of the HoopDeck Instagram account."""
    global _ig_account
    if _ig_account:
        return _ig_account
    if ig_is_legacy():
        r = http("GET", f"{IGL_BASE}/me?" + urllib.parse.urlencode(
            {"fields": "user_id,username", "access_token": ig_token()}))
        _ig_account = {"user_id": r["user_id"], "username": r.get("username")}
        return _ig_account
    r = http("GET", f"{FB_BASE}/me/assigned_instagram_accounts?" + urllib.parse.urlencode(
        {"fields": "id,username", "access_token": ig_token()}))
    accounts = r.get("data") or []
    if not accounts:
        raise ApiError("the token has no Instagram account attached; generate it again and pick HoopDeck")
    want = (os.environ.get("IG_USERNAME") or "").lstrip("@").lower()
    acct = next((a for a in accounts if want and (a.get("username") or "").lower() == want), accounts[0])
    _ig_account = {"user_id": acct["id"], "username": acct.get("username")}
    return _ig_account


def ig_create(ig_id, params):
    params = dict(params, access_token=ig_token())
    return http("POST", f"{ig_base()}/{ig_id}/media", data=params)["id"]


def ig_wait(container_id, max_wait=600):
    deadline = time.time() + max_wait
    while True:
        r = http("GET", f"{ig_base()}/{container_id}?" + urllib.parse.urlencode(
            {"fields": "status_code,status", "access_token": ig_token()}))
        code = r.get("status_code")
        if code in ("FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise ApiError(f"Instagram couldn't process the media: {r.get('status', code)}")
        if time.time() > deadline:
            raise ApiError("Instagram took more than 10 minutes to process the media")
        time.sleep(10)


def ig_publish_post(post):
    media = post.get("media") or []
    if not media:
        raise RuntimeError("post has no media")
    if len(media) > 10:
        raise RuntimeError("Instagram carousels allow at most 10 items")
    me = ig_me()
    ig_id = me["user_id"]
    caption = post.get("caption", "")

    if len(media) == 1:
        m = media[0]
        if m["type"] == "video":
            params = {"media_type": "REELS", "video_url": m["url"], "caption": caption,
                      "share_to_feed": "true"}
            if m.get("cover"):
                params["cover_url"] = m["cover"]  # custom cover image (public JPEG)
        else:
            params = {"image_url": m["url"], "caption": caption}
        try:
            creation_id = ig_create(ig_id, params)
            ig_wait(creation_id)
        except Exception as e:
            if "cover_url" not in params:
                raise
            print(f"cover image rejected ({e}); posting without it", flush=True)
            params.pop("cover_url")
            creation_id = ig_create(ig_id, params)
            ig_wait(creation_id)
    else:
        children = []
        for m in media:
            if m["type"] == "video":
                p = {"media_type": "VIDEO", "video_url": m["url"], "is_carousel_item": "true"}
            else:
                p = {"image_url": m["url"], "is_carousel_item": "true"}
            children.append(ig_create(ig_id, p))
        for c in children:
            ig_wait(c)
        creation_id = ig_create(ig_id, {"media_type": "CAROUSEL", "caption": caption,
                                        "children": ",".join(children)})
        ig_wait(creation_id)

    media_id = http("POST", f"{ig_base()}/{ig_id}/media_publish",
                    data={"creation_id": creation_id, "access_token": ig_token()})["id"]
    permalink = None
    try:
        permalink = http("GET", f"{ig_base()}/{media_id}?" + urllib.parse.urlencode(
            {"fields": "permalink", "access_token": ig_token()})).get("permalink")
    except ApiError:
        pass
    return {"status": "done", "id": media_id, "permalink": permalink}


def ig_refresh():
    if not ig_is_legacy():
        log("Instagram token is a Unified login token, it doesn't expire")
        return None
    r = http("GET", "https://graph.instagram.com/refresh_access_token?" + urllib.parse.urlencode(
        {"grant_type": "ig_refresh_token", "access_token": ig_token()}))
    new = r.get("access_token")
    if not new:
        raise ApiError("Instagram didn't return a renewed token")
    mask(new)
    save_secret("IG_ACCESS_TOKEN", new)
    os.environ["IG_ACCESS_TOKEN"] = new
    days = int(r.get("expires_in", 0)) // 86400
    log(f"Instagram token renewed, valid {days} days")
    return days


# ---------------------------------------------------------------- TikTok

_tt_access = None


def tt_redirect_uri():
    owner, _, name = REPO.partition("/")
    return f"https://{owner.lower()}.github.io/{name}/"


def tt_client():
    key, secret = os.environ.get("TIKTOK_CLIENT_KEY"), os.environ.get("TIKTOK_CLIENT_SECRET")
    if not key or not secret:
        raise RuntimeError("TikTok app keys missing (TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET)")
    return key, secret


def tt_token_request(params):
    key, secret = tt_client()
    r = http("POST", f"{TT_BASE}/oauth/token/",
             data=dict(params, client_key=key, client_secret=secret))
    if "access_token" not in r:
        raise ApiError(f"TikTok login failed: {r.get('error_description') or r.get('error') or r}")
    mask(r["access_token"])
    mask(r.get("refresh_token"))
    return r


def tt_access_token():
    global _tt_access
    if _tt_access:
        return _tt_access
    refresh = os.environ.get("TIKTOK_REFRESH_TOKEN")
    if not refresh:
        raise RuntimeError("TikTok isn't connected yet (press Connect TikTok on the page)")
    r = tt_token_request({"grant_type": "refresh_token", "refresh_token": refresh})
    if r.get("refresh_token") and r["refresh_token"] != refresh:
        save_secret("TIKTOK_REFRESH_TOKEN", r["refresh_token"])
        os.environ["TIKTOK_REFRESH_TOKEN"] = r["refresh_token"]
    _tt_access = r["access_token"]
    return _tt_access


def tt_api(path, body):
    r = http("POST", f"{TT_BASE}{path}", json_body=body,
             headers={"Authorization": f"Bearer {tt_access_token()}"})
    err = r.get("error") or {}
    if err.get("code") not in (None, "ok"):
        raise ApiError(f"TikTok: {err.get('message') or err.get('code')}")
    return r.get("data") or {}


# ---------------------------------------------------------------- TikTok via Zernio
# TikTok only lets audited apps post publicly, and it won't audit single-user tools.
# Zernio is an audited TikTok partner: when ZERNIO_API_KEY is set, TikTok posts go
# out publicly with their caption through Zernio instead of landing in drafts.

ZERNIO_BASE = "https://zernio.com/api/v1"


def zernio(method, path, body=None):
    return http(method, f"{ZERNIO_BASE}{path}", json_body=body,
                headers={"Authorization": f"Bearer {os.environ['ZERNIO_API_KEY']}"})


def _first(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, ""):
            return d[k]
    return None


_zernio_acct = None


def zernio_tiktok_account():
    global _zernio_acct
    if _zernio_acct:
        return _zernio_acct
    fixed = os.environ.get("ZERNIO_TIKTOK_ACCOUNT_ID")
    r = zernio("GET", "/accounts")
    items = r if isinstance(r, list) else (_first(r, "accounts", "data", "items") or [])
    tiktok = [a for a in items if str(_first(a, "platform", "type") or "").lower() == "tiktok"]
    if fixed:
        match = [a for a in tiktok if fixed in (a.get("_id"), a.get("id"), a.get("accountId"))]
        acct = match[0] if match else {"_id": fixed}
    elif tiktok:
        acct = tiktok[0]
    else:
        raise ApiError("no TikTok account connected in Zernio yet")
    _zernio_acct = {"id": _first(acct, "_id", "id", "accountId"),
                    "name": _first(acct, "username", "displayName", "name")}
    return _zernio_acct


def zernio_post_status(post):
    plats = post.get("platforms") or []
    p = plats[0] if plats else {}
    return (str(_first(p, "status") or _first(post, "status") or "").lower(),
            _first(p, "platformPostUrl", "url") or _first(post, "platformPostUrl"),
            _first(p, "errorMessage", "error") or _first(post, "errorMessage", "error"))


def tt_zernio_post(post):
    media = post.get("media") or []
    if not media:
        raise RuntimeError("post has no media")
    acct = zernio_tiktok_account()
    body = {
        "content": post.get("caption", ""),
        "mediaItems": [{"type": m["type"], "url": m["url"]} for m in media],
        "platforms": [{"platform": "tiktok", "accountId": acct["id"]}],
        "tiktokSettings": {"privacy_level": "PUBLIC_TO_EVERYONE", "allow_comment": True,
                           "allow_duet": True, "allow_stitch": True,
                           "content_preview_confirmed": True, "express_consent_given": True},
        "publishNow": True,
    }
    # TikTok cover: Zernio otherwise uses the frame at 1 second, which skips the
    # cover we bake in as frame 1. Send the same cover JPEG Instagram gets, and
    # point the frame fallback at the very start of the video.
    cover = next((m.get("cover") for m in media if m.get("cover")), None)
    if cover:
        body["tiktokSettings"]["video_cover_image_url"] = cover
        body["tiktokSettings"]["video_cover_timestamp_ms"] = 1
    r = zernio("POST", "/posts", body)
    zpost = _first(r, "post") or r
    post_id = _first(zpost, "_id", "id")
    status, url, err = zernio_post_status(zpost)
    deadline = time.time() + 300
    while status not in ("published", "failed", "error") and post_id and time.time() < deadline:
        time.sleep(15)
        g = zernio("GET", f"/posts/{post_id}")
        status, url, err = zernio_post_status(_first(g, "post") or g)
    if status in ("failed", "error"):
        raise ApiError(f"TikTok (via Zernio) failed: {err or 'no reason given'}")
    if status != "published":
        return {"status": "done", "zernio_id": post_id, "note": f"still {status or 'processing'} at Zernio"}
    return {"status": "done", "zernio_id": post_id, "permalink": url}


def tt_publish(post):
    if os.environ.get("ZERNIO_API_KEY"):
        return tt_zernio_post(post)
    return tt_send_draft(post)


def tt_send_draft(post):
    media = post.get("media") or []
    if len(media) != 1 or media[0]["type"] != "video":
        raise RuntimeError("TikTok drafts need exactly one video (photos aren't supported here)")
    url = media[0]["url"]
    ctype = {"mov": "video/quicktime", "webm": "video/webm"}.get(
        url.rsplit(".", 1)[-1].lower(), "video/mp4")
    video = download(url)
    size = len(video)
    chunk = 10 * 1024 * 1024
    if size <= chunk:
        chunk_size, count = size, 1
    else:
        chunk_size, count = chunk, size // chunk
    data = tt_api("/post/publish/inbox/video/init/", {"source_info": {
        "source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk_size,
        "total_chunk_count": count}})
    publish_id, upload_url = data["publish_id"], data["upload_url"]
    for i in range(count):
        start = i * chunk_size
        end = size - 1 if i == count - 1 else start + chunk_size - 1
        part = video[start:end + 1]
        http("PUT", upload_url, raw=part, timeout=300, headers={
            "Content-Type": ctype, "Content-Length": str(len(part)),
            "Content-Range": f"bytes {start}-{end}/{size}"})
    deadline = time.time() + 300
    status = "PROCESSING_UPLOAD"
    while time.time() < deadline:
        s = tt_api("/post/publish/status/fetch/", {"publish_id": publish_id})
        status = s.get("status", status)
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            break
        if status == "FAILED":
            raise ApiError(f"TikTok rejected the video: {s.get('fail_reason', 'unknown reason')}")
        time.sleep(10)
    notify_tiktok(post)
    return {"status": "sent", "publish_id": publish_id, "tiktok_status": status}


def notify_tiktok(post):
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return
    try:
        http("POST", f"https://ntfy.sh/{topic}", raw=(post.get("caption") or "").encode(),
             headers={"Title": "TikTok draft ready - caption below", "Tags": "basketball"})
    except Exception as e:  # a failed phone alert must not fail the post
        log(f"phone notification failed: {e}")


# ---------------------------------------------------------------- Pinterest

# Pinterest has no login here. It reads https://hoopdeck.app/pins/feed.xml, which the
# site builds from pins/feed.json in the media repo, and turns each new item into a pin
# (usually within a day). So "posting" a pin means adding it to that file.
PIN_REPO = "Lygsie/hoopdeck-media"
PIN_FEED = "pins/feed.json"
PIN_HOSTS = ("payhip.com", "hoopdeck.app")   # the only link targets the site forwards to
PIN_KEEP = 50


def pin_item(post):
    media = post.get("media") or []
    if len(media) != 1 or media[0]["type"] != "image":
        raise RuntimeError("A pin needs exactly one image")
    pin = post.get("pin") or {}
    title = (pin.get("title") or post.get("title") or "").strip()
    link = (pin.get("link") or "").strip()
    if not title:
        raise RuntimeError("A pin needs a title")
    u = urllib.parse.urlparse(link)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not any(host == h or host.endswith("." + h) for h in PIN_HOSTS):
        raise RuntimeError("A pin link must be a https payhip.com or hoopdeck.app page")
    return {"id": post["id"], "title": title[:100], "description": (post.get("caption") or "")[:500],
            "link": link, "image": media[0]["url"], "date": iso()}


def pin_publish(post):
    item = pin_item(post)
    pat = os.environ.get("GH_PAT")
    if not pat:
        raise RuntimeError("GH_PAT secret is missing, so the pin feed can't be updated")
    url = f"https://api.github.com/repos/{PIN_REPO}/contents/{PIN_FEED}"
    headers = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
    for attempt in range(4):
        cur = http("GET", url + "?ref=main", headers=headers)
        feed = json.loads(base64.b64decode(cur["content"]))
        items = feed["items"]   # a missing list should fail loudly, not wipe the feed
        if any(i.get("id") == item["id"] for i in items):
            break   # already added by an earlier try
        items.append(item)
        items.sort(key=lambda i: datetime.fromisoformat(i["date"]))
        feed["items"] = items[-PIN_KEEP:]
        text = json.dumps(feed, indent=2, ensure_ascii=False) + "\n"
        try:
            http("PUT", url, headers=headers, json_body={
                "message": f"Feed: add {item['id']}", "sha": cur["sha"], "branch": "main",
                "content": base64.b64encode(text.encode()).decode()})
            break
        except ApiError as e:
            if attempt == 3 or not str(e).startswith(("HTTP 409", "HTTP 422")):
                raise
            time.sleep(3)   # the file changed at the same moment: read it again
    return {"status": "done", "note": "sent to Pinterest's feed, shows up within about a day"}


# ---------------------------------------------------------------- analytics

def ig_stats():
    acct = ig_me()
    tok = ig_token()
    prof = http("GET", f"{ig_base()}/{acct['user_id']}?" + urllib.parse.urlencode(
        {"fields": "followers_count,media_count", "access_token": tok}))
    media = http("GET", f"{ig_base()}/{acct['user_id']}/media?" + urllib.parse.urlencode(
        {"fields": "timestamp,like_count,comments_count", "limit": 50, "access_token": tok})).get("data") or []
    since = now_utc() - timedelta(days=30)
    recent = [m for m in media if datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00")) >= since]
    return {"followers": prof.get("followers_count"), "posts": prof.get("media_count"),
            "likes_30d": sum(m.get("like_count") or 0 for m in recent),
            "comments_30d": sum(m.get("comments_count") or 0 for m in recent),
            "posts_30d": len(recent)}


def _num(x):
    try:
        return int(x or 0)
    except (TypeError, ValueError):
        return 0


def tiktok_stats():
    acct = zernio_tiktok_account()
    out = {"name": acct.get("name")}
    today = now_utc().date()
    frm = (today - timedelta(days=30)).isoformat()
    try:
        r = zernio("GET", "/accounts/follower-stats?" + urllib.parse.urlencode(
            {"accountIds": acct["id"], "fromDate": frm, "toDate": today.isoformat(), "granularity": "daily"}))
        a = (r.get("accounts") or [{}])[0]
        out["followers"] = a.get("currentFollowers")
        out["followers_growth_30d"] = a.get("growth")
    except Exception as e:
        out["followers_error"] = str(e)[:200]
    try:
        r = zernio("GET", "/analytics?" + urllib.parse.urlencode(
            {"platform": "tiktok", "fromDate": frm, "toDate": today.isoformat(), "limit": 100}))
        posts = r if isinstance(r, list) else (_first(r, "posts", "data", "items") or [])
        an = [(p.get("analytics") or {}) for p in posts]
        out.update({"views_30d": sum(_num(a.get("views")) for a in an),
                    "likes_30d": sum(_num(a.get("likes")) for a in an),
                    "comments_30d": sum(_num(a.get("comments")) for a in an),
                    "shares_30d": sum(_num(a.get("shares")) for a in an),
                    "posts_30d": len(posts)})
    except Exception as e:
        out["posts_error"] = str(e)[:200]
    return out


def ig_post_insights():
    acct = ig_me()
    tok = ig_token()
    fields = "id,caption,timestamp,media_type,media_product_type,like_count,comments_count,permalink,thumbnail_url,media_url"
    url = f"{ig_base()}/{acct['user_id']}/media?" + urllib.parse.urlencode({"fields": fields, "limit": 100, "access_token": tok})
    out = []
    while url and len(out) < 200:
        r = http("GET", url)
        for m in r.get("data") or []:
            out.append({"id": m.get("id"), "caption": m.get("caption") or "",
                        "at": m.get("timestamp", "").replace("+0000", "+00:00"),
                        "type": m.get("media_product_type") or m.get("media_type"),
                        "likes": m.get("like_count"), "comments": m.get("comments_count"),
                        "url": m.get("permalink"),
                        "thumb": m.get("thumbnail_url") or (m.get("media_url") if m.get("media_type") == "IMAGE" else None)})
        url = (r.get("paging") or {}).get("next")
    # Per-reel numbers (views, watch time, shares) for the newest 30 posts.
    # Needs the insights permission on the token; if Instagram refuses, the
    # error is kept on the post and the rest of the run carries on.
    metrics = "views,reach,shares,saved,ig_reels_avg_watch_time"
    for item in out[:30]:
        if item.get("type") != "REELS":
            continue
        try:
            r = http("GET", f"{ig_base()}/{item['id']}/insights?" + urllib.parse.urlencode(
                {"metric": metrics, "access_token": tok}))
            for m in r.get("data") or []:
                vals = m.get("values") or [{}]
                v = (m.get("total_value") or {}).get("value", vals[0].get("value"))
                key = {"saved": "saves", "ig_reels_avg_watch_time": "avg_watch_ms"}.get(m.get("name"), m.get("name"))
                item[key] = v
        except Exception as e:
            item["insights_error"] = str(e)[:150]
    return out


def tt_post_insights():
    today = now_utc().date()
    out, sample = [], None
    page = 1
    while page <= 5:
        r = zernio("GET", "/analytics?" + urllib.parse.urlencode(
            {"platform": "tiktok", "fromDate": (today - timedelta(days=365)).isoformat(),
             "toDate": today.isoformat(), "limit": 100, "page": page}))
        posts = r if isinstance(r, list) else (_first(r, "posts", "data", "items") or [])
        if sample is None and posts:
            sample = {k: (sorted(v.keys()) if isinstance(v, dict) else type(v).__name__) for k, v in posts[0].items()}
        for p in posts:
            a = p.get("analytics") or {}
            plats = p.get("platforms") or []
            pl = plats[0] if plats and isinstance(plats[0], dict) else {}
            media = p.get("mediaItems") or p.get("media") or []
            m0 = media[0] if media and isinstance(media[0], dict) else {}
            out.append({"id": _first(p, "_id", "id", "postId", "platformPostId"),
                        "caption": _first(p, "content", "caption", "text", "title") or "",
                        "at": _first(p, "publishedAt", "createdAt", "scheduledFor") or "",
                        "views": _num(_first(a, "views", "plays", "videoViews")),
                        "likes": _num(a.get("likes")), "comments": _num(a.get("comments")),
                        "shares": _num(a.get("shares")), "saves": _num(_first(a, "saves", "favorites")),
                        "reach": a.get("reach"), "completion": a.get("completionRate"),
                        "engagement": a.get("engagementRate"), "follows": a.get("follows"),
                        "profile_views": a.get("profileViews"), "duration": a.get("videoDurationSeconds"),
                        "url": _first(p, "platformPostUrl", "url", "permalink") or _first(pl, "platformPostUrl", "url"),
                        "thumb": _first(p, "thumbnailUrl", "thumbnail", "coverUrl") or _first(m0, "thumbnail", "thumbnailUrl", "url")})
        pag = r.get("pagination") if isinstance(r, dict) else None
        if not posts or not pag or page >= _num(_first(pag, "pages", "totalPages")):
            break
        page += 1
    return out, sample


def collect_insights():
    data = {"updated_at": iso()}
    if os.environ.get("IG_ACCESS_TOKEN"):
        try:
            data["instagram"] = ig_post_insights()
        except Exception as e:
            data["instagram_error"] = str(e)[:300]
    if os.environ.get("ZERNIO_API_KEY"):
        try:
            data["tiktok"], data["tiktok_fields"] = tt_post_insights()
        except Exception as e:
            data["tiktok_error"] = str(e)[:300]

    def mutate(obj):
        obj.clear()
        obj.update(data)
    commit_change(INSIGHTS_FILE, mutate, "Update post insights")


def collect_stats(force=False):
    old = load(STATS_FILE, {})
    if not force and old.get("updated_at") and \
            now_utc() - datetime.fromisoformat(old["updated_at"]) < STATS_EVERY:
        return
    stats = {"updated_at": iso()}
    for name, fn, needed in (("instagram", ig_stats, "IG_ACCESS_TOKEN"),
                             ("tiktok", tiktok_stats, "ZERNIO_API_KEY")):
        if not os.environ.get(needed):
            continue
        try:
            stats[name] = fn()
        except Exception as e:
            stats[name] = {"error": str(e)[:300]}
            log(f"{name} stats failed: {str(e)[:150]}")

    def mutate(obj):
        obj.clear()
        obj.update(stats)
    commit_change(STATS_FILE, mutate, "Update analytics")
    try:
        collect_insights()
    except Exception as e:
        log(f"insights skipped: {str(e)[:150]}")


# ---------------------------------------------------------------- modes

PLATFORMS = {"instagram": ig_publish_post, "tiktok": tt_publish, "pinterest": pin_publish}


def is_due(p, now):
    status = p.get("status")
    at = datetime.fromisoformat(p["scheduled_at"])
    if status == "scheduled":
        return at <= now
    if status == "posting":
        started = datetime.fromisoformat(p.get("posting_started", p["scheduled_at"]))
        return now - started > STUCK_AFTER
    return False


def set_post(post_id, **fields):
    def mutate(obj):
        for p in obj.get("posts", []):
            if p["id"] == post_id:
                p.update(fields)
    return mutate


def set_result(post_id, platform, result):
    def mutate(obj):
        for p in obj.get("posts", []):
            if p["id"] == post_id:
                p.setdefault("results", {})[platform] = result
    return mutate


def publish():
    sync()
    now = now_utc()
    due = [p for p in load(POSTS_FILE, {"posts": []}).get("posts", []) if is_due(p, now)]
    log(f"{len(due)} post(s) due")
    failures = 0
    for p in due:
        pid = p["id"]
        late = now - datetime.fromisoformat(p["scheduled_at"])
        if p["status"] == "scheduled" and late > MAX_LATE:
            commit_change(POSTS_FILE, set_post(pid, status="missed", finished_at=iso()),
                          f"Missed post {pid} (over 12h late)")
            log(f"{pid}: marked missed, {late} late")
            continue
        commit_change(POSTS_FILE, set_post(pid, status="posting", posting_started=iso()),
                      f"Posting {pid}")
        results = dict(p.get("results") or {})
        for platform in p.get("platforms", []):
            if results.get(platform, {}).get("status") in ("done", "sent"):
                continue
            log(f"{pid}: {platform} ...")
            try:
                res = PLATFORMS[platform](p)
                log(f"{pid}: {platform} {res['status']}")
            except Exception as e:
                res = {"status": "failed", "error": str(e)[:500]}
                log(f"{pid}: {platform} failed: {str(e)[:200]}")
                failures += 1
            res["at"] = iso()
            results[platform] = res
            commit_change(POSTS_FILE, set_result(pid, platform, res), f"{platform} result for {pid}")
        ok = [r.get("status") in ("done", "sent") for r in results.values()]
        final = "done" if all(ok) else ("failed" if not any(ok) else "partial")
        commit_change(POSTS_FILE, set_post(pid, status=final, finished_at=iso()),
                      f"Finished {pid}: {final}")
    return failures


def check(extra=None):
    status = {"checked_at": iso(), "redirect_uri": tt_redirect_uri()}
    status.update(extra or {})
    try:
        me = ig_me()
        status["instagram"] = {"ok": True, "username": me.get("username")}
    except Exception as e:
        status["instagram"] = {"ok": False, "error": str(e)[:300]}
    try:
        if os.environ.get("ZERNIO_API_KEY"):
            acct = zernio_tiktok_account()
            status["tiktok"] = {"ok": True, "name": acct.get("name"), "via": "zernio"}
        else:
            r = http("GET", f"{TT_BASE}/user/info/?fields=display_name",
                     headers={"Authorization": f"Bearer {tt_access_token()}"})
            name = ((r.get("data") or {}).get("user") or {}).get("display_name")
            status["tiktok"] = {"ok": True, "name": name, "via": "drafts"}
    except Exception as e:
        status["tiktok"] = {"ok": False, "error": str(e)[:300]}
    status["gh_pat"] = bool(os.environ.get("GH_PAT"))

    def mutate(obj):
        prev = dict(obj)
        obj.clear()
        if prev.get("ig_renewed_at"):
            obj["ig_renewed_at"] = prev["ig_renewed_at"]
        obj.update(status)
    commit_change(STATUS_FILE, mutate, "Connection check")
    log(f"check: instagram ok={status['instagram']['ok']} tiktok ok={status['tiktok']['ok']}")


def refresh():
    extra = {}
    try:
        days = ig_refresh()
        if days:
            extra = {"ig_renewed_at": iso(), "ig_valid_days": days}
    except Exception as e:
        extra = {"ig_renew_error": str(e)[:300]}
        log(f"Instagram renew failed: {e}")
    check(extra)


def tiktok_connect():
    code = os.environ.get("TIKTOK_AUTH_CODE")
    if not code:
        raise RuntimeError("no TikTok login code found; press Connect TikTok on the page again")
    mask(code)
    r = tt_token_request({"grant_type": "authorization_code",
                          "code": urllib.parse.unquote(code),
                          "redirect_uri": tt_redirect_uri()})
    save_secret("TIKTOK_REFRESH_TOKEN", r["refresh_token"])
    os.environ["TIKTOK_REFRESH_TOKEN"] = r["refresh_token"]
    global _tt_access
    _tt_access = r["access_token"]
    log(f"TikTok connected, scopes: {r.get('scope')}")
    check({"tiktok_connected_at": iso()})


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "publish"
    git("config", "user.name", "hoopdeck-scheduler")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    if mode == "publish":
        failures = publish()
        try:
            collect_stats()
        except Exception as e:
            log(f"stats skipped: {str(e)[:150]}")
        sys.exit(1 if failures else 0)
    elif mode == "stats":
        collect_stats(force=True)
    elif mode == "check":
        check()
    elif mode == "refresh":
        refresh()
    elif mode == "tiktok-connect":
        tiktok_connect()
    else:
        sys.exit(f"unknown mode {mode}")


if __name__ == "__main__":
    main()
