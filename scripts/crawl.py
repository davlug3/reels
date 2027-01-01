#!/usr/bin/env python3
"""
Crawl a public Facebook page / share link and collect structured metadata
about its Reels/posts. Designed to run on a GitHub Actions (ubuntu) runner,
where plain unauthenticated HTTP from Termux/phone IPs is login-walled.

Strategies, in order (each is best-effort, failures are recorded, never fatal):
  1. Resolve the share URL (follow redirects; also try the
     facebookexternalhit bot UA, which Facebook serves rich OG previews to).
  2. Fetch the resolved page with several UA/host variants
     (www, m, mbasic; desktop / mobile / bot UA) and parse OpenGraph,
     JSON-LD and embedded-JSON for page identity + reel/post links.
  3. yt-dlp (if available) --dump-json / --flat-playlist on the page,
     its /reels tab, and every discovered reel URL. Metadata only,
     media is NOT downloaded into this public repo.
  4. For every discovered reel URL: fetch OG tags (title / description /
     image / video) and save the thumbnail for visual-style analysis.
  5. Web-search fallback (DuckDuckGo HTML): once the page name/id is known,
     search for the same creator's reels and their YouTube/TikTok/Instagram
     presence — cross-platform posts often reveal format even when FB walls us.

Optional: set secret FB_COOKIE (raw Cookie header, e.g. "c_user=...; xs=...;")
or FB_COOKIES_FILE (Netscape cookies.txt) to crawl logged-in. Never commit these.

Outputs (under --out, default data/):
  page.json      page identity + resolution log
  posts.json     one record per discovered reel/post (metadata only)
  search.json    web-search fallback hits
  raw/           fetched HTML snapshots (uploaded as Actions artifact only)
  thumbs/        reel thumbnails (small; committed for visual analysis)
Exit code is 0 even if Facebook login-walls us, as long as a report can be
written — the analyzer then explains exactly what was/wasn't reachable.
"""
import argparse, html as htmlmod, json, os, re, sys, urllib.request, urllib.parse, urllib.error
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

UA_DESKTOP = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
UA_MOBILE = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36")
UA_BOT = "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"

def now_iso(): return datetime.now(timezone.utc).isoformat()

def fetch(url, ua=UA_DESKTOP, cookie=None, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": ua, "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    if cookie: req.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return {"url": url, "final_url": r.geturl(), "status": r.status,
                    "content_type": r.headers.get("Content-Type",""),
                    "text": body.decode("utf-8", "replace"), "error": None}
    except urllib.error.HTTPError as e:
        try: text = e.read().decode("utf-8", "replace")
        except Exception: text = ""
        return {"url": url, "final_url": e.geturl() if hasattr(e,'geturl') else url,
                "status": e.code, "content_type": e.headers.get("Content-Type","") if e.headers else "",
                "text": text, "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"url": url, "final_url": url, "status": None, "content_type": "",
                "text": "", "error": f"{type(e).__name__}: {e}"}

def og_tags(html):
    out = {}
    for m in re.finditer(r'<meta[^>]+(?:property|name)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']', html, re.I):
        out[m.group(1).lower()] = m.group(2)
    for m in re.finditer(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']([^"\']+)["\']', html, re.I):
        out.setdefault(m.group(2).lower(), m.group(1))
    return out

def title_of(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""

REEL_RE = re.compile(r'https?://(?:www\.|m\.|mbasic\.)?facebook\.com/(?:reel/\d+|[^"\'\s<>]+/(?:reel|videos?)/\d+|watch/\?v=\d+|[^"\'\s<>]+/posts/pfbid[0-9A-Za-z]+)[^"\'\s<>\\]*')

RESERVED = {"people","profile.php","reel","reels","watch","share","login","login.php",
            "groups","pages","events","marketplace","gaming","photo","photos","videos","help"}

def parse_identity(url):
    """Return (id, handle) from a facebook URL. Handles /people/<slug>/<id>/,
    profile.php?id=<id>, /<slug>/... and /<id>/videos/<vid>/ forms."""
    if not url: return None, None
    m = re.search(r"/people/([^/?#]+)/(\d+)", url)
    if m: return m.group(2), m.group(1)
    m = re.search(r"[?&]id=(\d+)", url)
    if m: return m.group(1), None
    m = re.search(r"facebook\.com/(\d+)(?:/|$)", url)
    if m: return m.group(1), None
    m = re.search(r"facebook\.com/([^/?#]+)", url)
    if m and m.group(1) not in RESERVED: return None, m.group(1)
    return None, None

def parse_embedded(html_text):
    """Parse Comet embedded JSON in the (bot-UA) page HTML: permalinks,
    captions (message.text), play/view counts, shares, timestamps, durations,
    thumbnails. Association caption<->permalink is by nearest position
    (observed constant ~698 chars in practice; window-guarded)."""
    u = html_text.replace('\\"', '"').replace('\\/', '/')
    def jstr(s):
        try: return json.loads('"' + s + '"')
        except Exception: return s
    perms = [(m.start(), m.group(1)) for m in
             re.finditer(r'"permalink_url":"(https://www\.facebook\.com/[^"]+)"', u)]
    posts = {url: {"url": url, "source": "embedded-json"} for _, url in perms}
    # captions
    for m in re.finditer(r'"message":\{"text":"((?:[^"\\]|\\.)*)"', u):
        if not perms: break
        pos, url = min(perms, key=lambda x: abs(x[0] - m.start()))
        if abs(pos - m.start()) < 3000:
            posts[url]["description"] = jstr(m.group(1))
    # per-video metrics via associated_video blocks
    for m in re.finditer(r'"associated_video":\{[^}]*"id":"(\d+)"\}', u):
        vid = m.group(1); win = u[max(0, m.start()-2000):m.start()+3000]
        cand = [k for k in posts if k.rstrip('/').endswith('/' + vid)]
        rec = posts[cand[0]] if cand else None
        if rec is None: continue
        for field, pat in [("play_count", r'"play_count":(\d+)'), ("view_count", r'"video_view_count":(\d+)'),
                           ("share_count", r'"i18n_share_count":"(\d+)"'),
                           ("comment_count", r'"total_count":(\d+)')]:
            mm = re.search(pat, win)
            if mm: rec[field] = int(mm.group(1))
    # timestamps: feed order is reverse-chronological and there is (observed)
    # exactly one creation_time per story — assign sorted-descending times to
    # permalinks in first-appearance document order.
    ordered_urls = list(dict.fromkeys(url for _, url in perms))
    ctimes = sorted({int(x) for x in re.findall(r'"creation_time":(\d+)', u)}, reverse=True)
    if len(ctimes) >= len(ordered_urls) // 2:
        for url, ts in zip(ordered_urls, ctimes):
            posts[url].setdefault("timestamp", ts)
    # duration + thumbnail anchored to the Video node itself ("id":"<vid>")
    for url in ordered_urls:
        rec = posts[url]
        vm = re.search(r"/(\d+)/?$", url)
        if not vm: continue
        vid = vm.group(1)
        for nm in re.finditer(r'"__typename":"Video"[^}]{0,80}"id":"%s"' % vid, u):
            win = u[nm.start():nm.start()+3500]
            if "duration" not in rec:
                mm = re.search(r'"playable_duration_in_ms":(\d+)', win)
                if mm: rec["duration"] = round(int(mm.group(1)) / 1000, 1)
            if not rec.get("thumbnail"):
                mm = re.search(r'(https://[^"\s]+scontent[^"\s]+/v/t39\.[^"\s]+)', win)
                if mm: rec["thumbnail"] = mm.group(1)
            if "duration" in rec and rec.get("thumbnail"): break
    return list(posts.values())
VIDEO_ID_RE = re.compile(r'"video_id":"(\d+)"|/reel/(\d+)|"top_level_post_id":"([^"]+)"')

def discover_links(html, base="https://www.facebook.com/"):
    links = []
    for m in REEL_RE.finditer(html):
        u = m.group(0)
        # unescape JSON-escaped slashes common in FB payloads
        u = u.replace("\\/", "/").replace("&amp;", "&").rstrip('"),]}')
        u = re.sub(r'\?.*$', '', u) if '/reel/' in u else u
        if u not in links: links.append(u)
    return links

def jsonld(html):
    blocks = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.I | re.S):
        try: blocks.append(json.loads(m.group(1)))
        except Exception: pass
    return blocks

def fetch_binary(url, ua=UA_DESKTOP, timeout=30, limit=2_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit + 1)[:limit]

def yt_dlp_dump(url, cookie_file=None, flat=True, timeout_note=""):
    """Return list of yt-dlp info dicts (metadata only) or [] if unavailable/fails."""
    import shutil, subprocess
    if not shutil.which("yt-dlp"): return []
    cmd = ["yt-dlp", "--dump-json", "--no-warnings", "-J"]
    if flat: cmd.append("--flat-playlist")
    if cookie_file: cmd += ["--cookies", cookie_file]
    cmd.append(url)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        entries = []
        data = None
        try: data = json.loads(p.stdout) if p.stdout.strip() else None
        except Exception: data = None
        if isinstance(data, dict):
            if data.get("_type") == "playlist" and isinstance(data.get("entries"), list):
                entries = [e for e in data["entries"] if e]
            elif data: entries = [data]
        return entries
    except Exception as e:
        print(f"  yt-dlp failed for {url}: {e}", file=sys.stderr); return []

def ddg_search(query, limit=10):
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    r = fetch(url, ua=UA_DESKTOP)
    hits = []
    for m in re.finditer(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>', r["text"], re.S):
        link = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlparse(m.group(1)).query).get("uddg", [m.group(1)])[0])
        title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        hits.append({"title": title, "url": link})
        if len(hits) >= limit: break
    return {"query": query, "engine": "duckduckgo", "status": r["status"], "error": r["error"], "hits": hits}

def bing_search(query, limit=10):
    url = "https://www.bing.com/search?" + urllib.parse.urlencode({"q": query, "count": limit})
    r = fetch(url, ua=UA_DESKTOP)
    hits = []
    for m in re.finditer(r'<li class="b_algo".*?<h2><a href="([^"]+)"[^>]*>(.*?)</a>', r["text"], re.S):
        hits.append({"title": htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip(),
                     "url": htmlmod.unescape(m.group(1))})
        if len(hits) >= limit: break
    return {"query": query, "engine": "bing", "status": r["status"], "error": r["error"], "hits": hits}

def brave_search(query, limit=10):
    url = "https://search.brave.com/search?" + urllib.parse.urlencode({"q": query, "source": "web"})
    r = fetch(url, ua=UA_DESKTOP)
    hits = []
    for m in re.finditer(r'class="[^"]*snippet-title[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r["text"], re.S):
        hits.append({"title": htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip(),
                     "url": htmlmod.unescape(m.group(1))})
        if len(hits) >= limit: break
    return {"query": query, "engine": "brave", "status": r["status"], "error": r["error"], "hits": hits}

def mojeek_search(query, limit=10):
    url = "https://www.mojeek.com/search?" + urllib.parse.urlencode({"q": query})
    r = fetch(url, ua=UA_DESKTOP)
    hits = []
    for m in re.finditer(r'<a class="ob"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r["text"], re.S):
        hits.append({"title": htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip(),
                     "url": htmlmod.unescape(m.group(1))})
        if len(hits) >= limit: break
    return {"query": query, "engine": "mojeek", "status": r["status"], "error": r["error"], "hits": hits}

def web_search(query):
    """Try engines in order until one returns hits (DDG/Brave often 202/429 datacenter IPs)."""
    for fn in (mojeek_search, bing_search, ddg_search, brave_search):
        res = fn(query)
        if res["hits"]: return res
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=os.environ.get("FB_TARGET_URL", "https://www.facebook.com/share/1Efq2pdotA/"))
    ap.add_argument("--out", default="data")
    ap.add_argument("--max-reels", type=int, default=30)
    ap.add_argument("--cookie-env", default="FB_COOKIE", help="env var holding raw Cookie header (secret)")
    ap.add_argument("--skip-yt-dlp", action="store_true")
    args = ap.parse_args()

    out = Path(args.out); (out / "raw").mkdir(parents=True, exist_ok=True); (out / "thumbs").mkdir(exist_ok=True)
    cookie = os.environ.get(args.cookie_env, "").strip() or None
    cookie_file = "cookies.txt" if Path("cookies.txt").exists() else None
    if cookie_file: print("Using cookies.txt (logged-in mode)")
    elif cookie: print("Using FB_COOKIE secret (logged-in mode)")
    else: print("No FB cookie secret set — public/unauthenticated mode (may hit login wall)")

    log = []
    def note(msg): print(msg); log.append(msg)

    # 1. Resolve share link -------------------------------------------------
    resolved = args.target
    page = {"target_url": args.target, "resolved_url": None, "name": None,
            "id": None, "og": {}, "title": None, "fetched_at": now_iso(),
            "attempts": [], "json_ld": []}
    variants = []
    for ua_name, ua in [("desktop", UA_DESKTOP), ("bot", UA_BOT)]:
        r = fetch(args.target, ua=ua, cookie=cookie)
        page["attempts"].append({"url": args.target, "ua": ua_name, "status": r["status"],
                                 "final_url": r["final_url"], "error": r["error"],
                                 "bytes": len(r["text"])})
        note(f"[resolve:{ua_name}] status={r['status']} final={r['final_url']} err={r['error']}")
        if r["final_url"] and "share" not in r["final_url"]:
            resolved = r["final_url"]; variants.append(r); break
        if r["text"]:
            og = og_tags(r["text"])
            if og.get("og:url") and "share" not in og["og:url"]:
                resolved = og["og:url"]
            variants.append(r)
    page["resolved_url"] = resolved
    note(f"Resolved target: {resolved}")

    # canonical page slug/id from resolved URL (handles /people/<slug>/<id>/)
    page["id"], page["handle"] = parse_identity(resolved)

    # 2. Fetch page variants -----------------------------------------------
    urls_to_try = [resolved]
    if page.get("id") and page.get("handle"):
        urls_to_try += [f"https://www.facebook.com/people/{page['handle']}/{page['id']}/",
                        f"https://www.facebook.com/{page['id']}/videos/",
                        f"https://www.facebook.com/profile.php?id={page['id']}"]
    elif page.get("handle"):
        urls_to_try += [f"https://www.facebook.com/{page['handle']}/reels/",
                        f"https://mbasic.facebook.com/{page['handle']}"]
    elif page.get("id"):
        urls_to_try.append(f"https://www.facebook.com/profile.php?id={page['id']}&sk=reels")
    seen_html = []
    for u in dict.fromkeys(urls_to_try):
        for ua_name, ua in [("desktop", UA_DESKTOP), ("mobile", UA_MOBILE), ("bot", UA_BOT)]:
            r = fetch(u, ua=ua, cookie=cookie)
            page["attempts"].append({"url": u, "ua": ua_name, "status": r["status"],
                                     "final_url": r["final_url"], "error": r["error"], "bytes": len(r["text"])})
            note(f"[page:{ua_name}] {u} -> status={r['status']} bytes={len(r['text'])} err={r['error']}")
            if r["text"]:
                slug = re.sub(r"[^A-Za-z0-9]+", "_", f"{ua_name}_{len(seen_html)}")[:60]
                (out / "raw" / f"{slug}.html").write_text(r["text"][:6_000_000], encoding="utf-8", errors="replace")
                seen_html.append(r["text"])
                og = {k: htmlmod.unescape(v) for k, v in og_tags(r["text"]).items()}
                cand = og.get("og:title") or title_of(r["text"])
                bad = {"", "error", "facebook", "log into facebook"}
                big = len(r["text"]) > 50_000
                if og and big and not page.get("_big_og_set"):
                    page["og"] = og; page["_big_og_set"] = True
                elif og and not page["og"]:
                    page["og"] = og
                if cand and cand.lower() not in bad and big and not page.get("_big_name_set"):
                    page["name"] = cand; page["_big_name_set"] = True
                elif cand and cand.lower() not in bad and not page["name"]:
                    page["name"] = cand
                for b in jsonld(r["text"]):
                    if b not in page["json_ld"]: page["json_ld"].append(b)
            if "login" in (r["final_url"] or "") or (r["status"] in (400, 403)):
                continue
            break  # got something usable for this URL

    # page extras from OG description + public contact/links in page HTML
    desc = (page.get("og") or {}).get("og:description", "")
    mf = re.search(r"([\d,]+)\s+followers", desc); mt = re.search(r"([\d,]+)\s+talking about this", desc)
    page["followers"] = mf.group(1) if mf else None
    page["talking_about_this"] = mt.group(1) if mt else None
    page["about"] = desc
    emails, extlinks = set(), set()
    for h in seen_html:
        hn = h.replace('\\"', '"').replace('\\u0040', '@').replace('\\u00b7', '·').replace('\\/', '/')
        for e in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", hn):
            if "facebook" not in e and "fbcdn" not in e: emails.add(e)
        for mm in re.finditer(r'l\.php\?u=([^&"\s]+)', hn):
            try: extlinks.add(urllib.parse.unquote(mm.group(1).rstrip('"),]}')))
            except Exception: pass
        for mm in re.finditer(r'\b(?:ko-fi\.com|youtube\.com|tiktok\.com|instagram\.com|x\.com|twitter\.com)/[^\s"\\]{2,60}', hn):
            extlinks.add("https://" + mm.group(0))
    page["public_emails"] = sorted(emails)[:10]
    clean_links = set()
    for x in extlinks:
        for _ in range(2):
            try: x = urllib.parse.unquote(x)
            except Exception: break
        parts = x.split("/")
        if x.startswith("http") and len(x) > 12 and len(parts) > 2 and "." in parts[2] and "facebook" not in x:
            clean_links.add(x)
    page["public_links"] = sorted(clean_links)[:20]
    for h in seen_html:
        hn = h.replace('\\"', '"').replace('\\u00b7', '·').replace('\\u0026', '&')
        mm = re.search(r'"Page · ([^"]+)"', hn)
        if mm: page["category"] = mm.group(1); break
    page.pop("_big_og_set", None); page.pop("_big_name_set", None)

    # 3. Discover reels ------------------------------------------------------
    reel_urls = []
    for html in seen_html:
        for u in discover_links(html):
            if u not in reel_urls: reel_urls.append(u)
    embedded = []
    for html in seen_html:
        embedded.extend(parse_embedded(html))
    posts = {}  # url -> record
    for rec in embedded:
        u = rec["url"]
        if u not in posts: posts[u] = rec
        # fill identity if embedded HTML reveals page id (e.g. /<id>/videos/<vid>)
        pid, _ = parse_identity(u)
        if pid and not page.get("id"): page["id"] = pid
        if u not in reel_urls: reel_urls.append(u)
    note(f"Discovered {len(reel_urls)} reel/post URLs in page HTML ({len(posts)} from embedded JSON)")
    def add_post(url, rec):
        rec.setdefault("url", url); rec.setdefault("source", "html")
        posts.setdefault(url, rec)

    # yt-dlp on page / reels tab / profile
    if not args.skip_yt_dlp:
        for u in dict.fromkeys(urls_to_try):
            for e in yt_dlp_dump(u, cookie_file=cookie_file, flat=True):
                url = e.get("webpage_url") or e.get("url") or u
                add_post(url, {"title": e.get("title"), "description": e.get("description"),
                    "duration": e.get("duration"), "view_count": e.get("view_count"),
                    "like_count": e.get("like_count"), "comment_count": e.get("comment_count"),
                    "upload_date": e.get("upload_date"), "timestamp": e.get("timestamp"),
                    "thumbnail": e.get("thumbnail"), "extractor": e.get("extractor"),
                    "source": "yt-dlp", "id": e.get("id")})
                note(f"[yt-dlp] {url} :: {(e.get('title') or '')[:80]}")

    # 4. Per-reel OG fetch + thumbnail (merge into embedded records, don't replace)
    for u in reel_urls[:args.max_reels]:
        existing = posts.get(u, {})
        if existing.get("title") and existing.get("thumbnail_file"): continue
        r = fetch(u, ua=UA_BOT, cookie=cookie)
        og = {k: htmlmod.unescape(v) for k, v in og_tags(r["text"]).items()} if r["text"] else {}
        thumb_path = existing.get("thumbnail_file")
        img = og.get("og:image") or og.get("twitter:image") or existing.get("thumbnail")
        if img and not thumb_path:
            try:
                data = fetch_binary(img, ua=UA_BOT)
                mvid = re.findall(r"/(\d+)/?$", u) or re.findall(r"[/?v=](\d+)", u)
                vid = mvid[0] if mvid else "x"
                fname = f"{vid}.jpg"; (out / "thumbs" / fname).write_bytes(data); thumb_path = f"data/thumbs/{fname}"
            except Exception as e:
                note(f"[thumb] failed {img}: {e}")
        merged = dict(existing)
        for k, v in {"title": og.get("og:title"), "description": og.get("og:description"),
                     "thumbnail": img, "thumbnail_file": thumb_path,
                     "type": og.get("og:type"), "fetch_status": r["status"],
                     "fetch_error": r["error"]}.items():
            if v and not merged.get(k): merged[k] = v
        if og.get("og:video:duration") and not merged.get("duration"):
            try: merged["duration"] = float(og["og:video:duration"])
            except Exception: pass
        merged.setdefault("url", u)
        merged["source"] = (merged.get("source", "") + "+og") if merged.get("source") else "og"
        posts[u] = merged

    # also yt-dlp each discovered reel not yet enriched
    if not args.skip_yt_dlp:
        for u in list(posts)[:args.max_reels]:
            if posts[u].get("duration") is None:
                for e in yt_dlp_dump(u, cookie_file=cookie_file, flat=False):
                    posts[u].update({k: v for k, v in {
                        "title": e.get("title"), "description": e.get("description"),
                        "duration": e.get("duration"), "view_count": e.get("view_count"),
                        "like_count": e.get("like_count"), "comment_count": e.get("comment_count"),
                        "upload_date": e.get("upload_date"), "timestamp": e.get("timestamp"),
                        "thumbnail": e.get("thumbnail"), "extractor": e.get("extractor"),
                        "source": "yt-dlp+" + str(posts[u].get("source"))}.items() if v is not None})
                    break

    post_list = list(posts.values())[:args.max_reels]

    # 5. Search fallback ------------------------------------------------------
    searches = []
    name = page.get("name") or page.get("handle") or page.get("id") or "facebook"
    for q in [f'site:facebook.com "{name}" reel', f'site:facebook.com "{name}" videos',
              f'"{name}" facebook reels creator', f'"{name}" engineering humor animations',
              f'"{name}" youtube shorts', f'"{name}" tiktok', f'"{name}" instagram reels']:
        res = web_search(q)
        searches.append(res)
        note(f"[search:{res.get('engine')}] {q!r} -> {len(res['hits'])} hits status={res['status']}")
        for h in res["hits"]:
            if "facebook.com" in h["url"] and ("/reel" in h["url"] or "/watch" in h["url"]):
                if h["url"] not in posts and len(post_list) < args.max_reels:
                    post_list.append({"url": h["url"], "title": h["title"], "source": "search:" + q})

    page["crawl_log"] = log
    (out / "page.json").write_text(json.dumps(page, indent=2, ensure_ascii=False))
    (out / "posts.json").write_text(json.dumps(post_list, indent=2, ensure_ascii=False))
    (out / "search.json").write_text(json.dumps(searches, indent=2, ensure_ascii=False))
    note(f"DONE page={page['name']!r} resolved={resolved} posts={len(post_list)} searches={len(searches)}")
    # Always exit 0: analyzer explains reachability. Non-zero would hide report.
    return 0

if __name__ == "__main__":
    sys.exit(main())
