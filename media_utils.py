"""🖼️ Real pictures + 🎥 YouTube videos instead of AI art.
Pictures: Google Images (Programmable Search - set GOOGLE_API_KEY + GOOGLE_CSE_ID, free 100 searches/day) -> otherwise the free Openverse image library.
Pinterest has no public search API, so Jarvis gives you its search link. Every picture Jarvis saves gets ONLY the Jarvis mark.
Videos: YouTube Data API (YOUTUBE_API_KEY, optional) -> otherwise the public results page; shown with YouTube's own embedded player.
Pictures belong to their owners - Jarvis always shows the source; use them for personal / study purposes."""
import json
import os
import re
import urllib.parse
import urllib.request

import streamlit.components.v1 as components

BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "en-IN,en;q=0.9"}
MAX_IMG = 8 * 1024 * 1024
YT_RE = re.compile(r"^[\w-]{11}$")


def _get(url, headers=None, timeout=10, limit=3_000_000):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or BROWSER), timeout=timeout) as r:
        return r.read(limit)


def _clean(t, n=90):
    return re.sub(r"[\[\]()<>`*_|]", "", str(t or "")).strip()[:n]


def clean_query(text):
    q = re.sub(r"(?i)\b(please|jarvis|show|find|get|search|give|bring|download|me|a|an|the|some|picture|pictures|image|images|photo|photos|pic|pics|wallpaper|of|for|about|from|google|pinterest|youtube|video|videos|play|watch|on|in)\b", " ", text or "")
    return re.sub(r"\s+", " ", q).strip() or (text or "").strip()


def links(q):
    e = urllib.parse.quote(q)
    return {"google": f"https://www.google.com/search?tbm=isch&q={e}", "pinterest": f"https://www.pinterest.com/search/pins/?q={e}"}


# ----------------------------------------------------------------- pictures
def google_images(q, n=6):
    key, cx = os.environ.get("GOOGLE_API_KEY", ""), os.environ.get("GOOGLE_CSE_ID", "")
    if not (key and cx):
        return []
    d = json.loads(_get(f"https://www.googleapis.com/customsearch/v1?key={key}&cx={cx}&searchType=image&safe=active&num={min(n, 10)}&q={urllib.parse.quote(q)}", {"User-Agent": "jarvis"}))
    return [{"url": i["link"], "thumb": i.get("image", {}).get("thumbnailLink", ""), "title": _clean(i.get("title")), "page": i.get("image", {}).get("contextLink", i["link"]), "source": "Google Images", "license": ""}
            for i in d.get("items", [])]


def openverse_images(q, n=6):
    d = json.loads(_get(f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(q)}&page_size={n}&mature=false", {"User-Agent": "jarvis", "Accept": "application/json"}))
    return [{"url": r["url"], "thumb": r.get("thumbnail", ""), "title": _clean(r.get("title") or q), "page": r.get("foreign_landing_url", r["url"]), "source": "Openverse",
             "license": f"{r.get('license', '').upper()} {r.get('license_version', '')}".strip()} for r in d.get("results", []) if r.get("url")]


def find_images(q, n=6):
    """-> list of candidates (best first). Google when keys exist, else Openverse."""
    for fn in (google_images, openverse_images):
        try:
            res = fn(q, n)
            if res:
                return res
        except Exception:
            continue
    return []


def download(url, max_bytes=MAX_IMG):
    if not url.startswith(("http://", "https://")):
        raise ValueError("bad url")
    req = urllib.request.Request(url, headers=BROWSER)
    with urllib.request.urlopen(req, timeout=12) as r:
        if "image" not in (r.headers.get("Content-Type") or "image"):
            raise ValueError("not an image")
        data = r.read(max_bytes + 1)
    if len(data) > max_bytes or len(data) < 2000:
        raise ValueError("bad size")
    return data


# ----------------------------------------------------------------- YouTube
def youtube_search(q, n=4):
    key = os.environ.get("YOUTUBE_API_KEY", "")
    try:
        if key:
            d = json.loads(_get(f"https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&maxResults={n}&q={urllib.parse.quote(q)}&key={key}", {"User-Agent": "jarvis"}))
            return [{"id": i["id"]["videoId"], "title": _clean(i["snippet"]["title"]), "channel": _clean(i["snippet"]["channelTitle"], 50)} for i in d.get("items", []) if YT_RE.match(i["id"].get("videoId", ""))]
    except Exception:
        pass
    try:
        page = _get("https://www.youtube.com/results?hl=en&search_query=" + urllib.parse.quote(q), BROWSER, 10, 1_500_000).decode("utf-8", "ignore")
        out, seen = [], set()
        for m in re.finditer(r'"videoRenderer":\{"videoId":"([\w-]{11})".{0,1500}?"title":\{"runs":\[\{"text":"(.*?)"\}\]', page, re.S):
            if m.group(1) not in seen:
                seen.add(m.group(1))
                ch = re.search(r'"ownerText":\{"runs":\[\{"text":"(.*?)"', page[m.end():m.end() + 2500])
                out.append({"id": m.group(1), "title": _clean(json.loads('"' + m.group(2) + '"') if "\\" in m.group(2) else m.group(2)), "channel": _clean(ch.group(1) if ch else "", 50)})
            if len(out) >= n:
                break
        return out
    except Exception:
        return []


def render_youtube(vid, height=320):
    if YT_RE.match(vid or ""):
        components.html(f'<iframe title="video" src="https://www.youtube.com/embed/{vid}?rel=0" style="width:100%;height:{int(height)}px;border:0;border-radius:14px" '
                        f'allow="accelerometer; autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>', height=int(height) + 8)
