#!/usr/bin/env python3
"""
Analyze data/page.json + data/posts.json + data/search.json into ANALYSIS.md
and data/analysis.json.

Everything here distinguishes FACT (in crawled metadata) from INFERENCE
(format/AI-tooling guesses). If Facebook login-walled the crawl (no posts),
the report says so plainly, lists every attempt/status, what the search
fallback found, and the exact next step (add FB_COOKIE secret) — it never
invents reel titles, hooks or tools.
"""
import argparse, json, re, statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HASHTAG_RE = re.compile(r"#(\w+)")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF☀-➿\u2600-\u27BF]")
CTA_PATTERNS = {
    "follow": r"\b(follow|subscribe)\b", "comment": r"\b(comment|tell me|let me know)\b",
    "share": r"\bshare\b", "like": r"\blike\b", "watch_next": r"\b(watch|part \d|next video)\b",
    "save": r"\bsave\b", "link_in_bio": r"\b(link in bio|link below)\b",
}
HOOK_PATTERNS = {
    "question": r"\?", "number_list": r"^\s*\d+\b|top \d+|\d+ (ways|tips|things|reasons|seconds)",
    "you": r"\byou\b", "stop_dont": r"\b(stop|don't|never|mistake)\b",
    "secret": r"\b(secret|nobody tells|they don't want)\b", "howto": r"\bhow (to|i)\b",
    "pov": r"\bpov\b", "result_first": r"\b(result|watch till|watch until|wait for)\b",
}
FORMAT_KEYWORDS = {
    "tutorial/how-to": ["how to", "tutorial", "step by step", "guide", "tips", "way to"],
    "listicle/ranking": ["top ", "best ", "ranking", "ranked", " vs "],
    "storytime": ["story", "when i", "my life", "i was", "happened"],
    "AI/voiceover narration (suspected)": ["ai voice", "text to speech", "voiceover", "narration"],
    "POV roleplay": ["pov"],
    "before/after or transformation": ["before and after", "transformation", "glow up", "day 1"],
    "challenge/series": ["day 1", "day 2", "challenge", "part 2", "part 3", "episode"],
    "finance/business": ["money", "business", "side hustle", "invest", "income", "rich"],
    "fitness": ["workout", "gym", "weight", "exercise"],
    "food/cooking": ["recipe", "cook", "food", "eat"],
    "comedy/skit": ["funny", "comedy", "skit", "pov:"],
    "news/facts": ["fact", "history", "did you know", "science"],
}

def caption_of(p): return (p.get("description") or p.get("title") or "").strip()

def analyze(posts):
    caps = [caption_of(p) for p in posts]
    durations = [p["duration"] for p in posts if isinstance(p.get("duration"), (int, float))]
    views = [p["view_count"] for p in posts if isinstance(p.get("view_count"), (int, float))]
    def pct(pred): return round(100 * sum(1 for c in caps if pred(c)) / len(caps), 1) if caps else 0
    first_lines = [c.split("\n")[0] for c in caps if c]
    hashtags = Counter(h.lower() for c in caps for h in HASHTAG_RE.findall(c))
    formats = Counter()
    for c in caps:
        low = c.lower()
        for name, kws in FORMAT_KEYWORDS.items():
            if any(k in low for k in kws): formats[name] += 1
    return {
        "post_count": len(posts),
        "with_caption": sum(1 for c in caps if c),
        "caption_word_stats": ({"median": statistics.median([len(c.split()) for c in caps if c])} if any(caps) else {}),
        "duration_seconds": ({"count": len(durations), "median": statistics.median(durations),
                              "min": min(durations), "max": max(durations)} if durations else {"count": 0}),
        "views": ({"count": len(views), "median": statistics.median(views), "max": max(views)} if views else {"count": 0}),
        "cta": {k: pct(lambda c, p=pat: re.search(p, c, re.I)) for k, pat in CTA_PATTERNS.items()},
        "hooks_percent_of_captions": {k: pct(lambda c, p=pat: re.search(p, c, re.I)) for k, pat in HOOK_PATTERNS.items()},
        "top_hashtags": hashtags.most_common(20),
        "formats_suspected_from_text": formats.most_common(),
        "hooks_first_line_samples": first_lines[:15],
        "emoji_caption_percent": pct(lambda c: EMOJI_RE.search(c)),
    }

def reachability(page):
    attempts = page.get("attempts", [])
    ok = [a for a in attempts if a.get("status") == 200 and a.get("bytes", 0) > 5000]
    login = [a for a in attempts if "login" in (a.get("final_url") or "")]
    return {"attempts": len(attempts), "ok_200": len(ok), "redirected_to_login": len(login),
            "statuses": Counter(str(a.get("status")) for a in attempts)}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--data", default="data"); ap.add_argument("--out", default="ANALYSIS.md")
    args = ap.parse_args()
    d = Path(args.data)
    page = json.loads((d / "page.json").read_text()) if (d / "page.json").exists() else {}
    posts = json.loads((d / "posts.json").read_text()) if (d / "posts.json").exists() else []
    searches = json.loads((d / "search.json").read_text()) if (d / "search.json").exists() else []
    stats = analyze(posts); reach = reachability(page)
    result = {"generated_at": datetime.now(timezone.utc).isoformat(), "page": page, "reachability": reach, "stats": stats, "posts": posts}
    (d / "analysis.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))

    L = []
    L.append("# Facebook Reels — Creator Analysis\n")
    L.append(f"_Generated {result['generated_at']} by GitHub Actions from `data/page.json` + `data/posts.json`. "
             "FACT = present in crawled metadata (source URL per post). INFERENCE = format/AI-tooling guess from text/thumbnails; treat as hypothesis._\n")
    L.append("## 1. Who / what was crawled\n")
    L.append(f"- Target (share link): {page.get('target_url')}")
    L.append(f"- Resolved URL: {page.get('resolved_url')}")
    L.append(f"- Page name/title (OG): {page.get('name')}")
    L.append(f"- Handle / ID: {page.get('handle') or page.get('id')}")
    L.append(f"- OG description: {(page.get('og') or {}).get('og:description')}")
    L.append(f"- Reachability: {reach['attempts']} fetch attempts, {reach['ok_200']} usable 200s, "
             f"{reach['redirected_to_login']} login redirects; status counts: {dict(reach['statuses'])}\n")

    if not posts:
        L.append("## ⚠️ Facebook login-walled this crawl — no posts retrieved\n")
        L.append("This is expected for unauthenticated datacenter IPs (GitHub runners). It is **not** evidence the page "
                 "has no reels. To get real reel data, add the cookies of a Facebook account that can view the page:\n")
        L.append("```bash\ngh secret set FB_COOKIE --repo davlug3/reels   # paste: c_user=...; xs=...; (from your browser, facebook.com)\n```\n")
        L.append("Then re-run: `gh workflow run crawl-fb-reels.yml --repo davlug3/reels`\n")
    else:
        L.append("## 2. Corpus statistics (FACT)\n")
        L.append(f"- Posts/reels collected: {stats['post_count']} ({stats['with_caption']} with caption/title text)")
        L.append(f"- Duration (where yt-dlp provided it): {stats['duration_seconds']}")
        L.append(f"- Views (where provided): {stats['views']}")
        L.append(f"- Median caption length (words): {stats['caption_word_stats']}")
        L.append(f"- Captions with emoji: {stats['emoji_caption_percent']}%")
        L.append(f"- Top hashtags: {stats['top_hashtags']}\n")
        L.append("## 3. Hooks — first lines & patterns (FACT, from captions)\n")
        for h in stats["hooks_first_line_samples"]: L.append(f"- “{h[:160]}”")
        L.append(f"\nHook-pattern incidence (% of captions): {stats['hooks_percent_of_captions']}\n")
        L.append("## 4. Calls-to-action (FACT)\n")
        L.append(f"% of captions containing each CTA: {stats['cta']}\n")
        L.append("## 5. Suspected formats (INFERENCE from caption keywords — verify against thumbnails/videos)\n")
        for name, n in stats["formats_suspected_from_text"]: L.append(f"- {name}: {n} posts mention it")
        L.append("\n## 6. How are these videos likely made? (INFERENCE — read the caveats)\n")
        L.append("- **From text alone you cannot prove the tooling.** Confirm with: thumbnails in `data/thumbs/` "
                 "(AI-image look? consistent character/style? text-overlay style?), duration/view patterns above, "
                 "and — if you add `FB_COOKIE` — yt-dlp metadata (formats/resolution) plus optional transcripts in a follow-up run.")
        L.append("- Signals to check in this corpus: templated first-line hooks (§3) reused across posts → script template; "
                 "series markers (`part N`/`day N`) → serialized production; uniform caption length/hashtag block → scheduled/template pipeline; "
                 "AI/voiceover keywords (§5) → synthetic narration suspected. Each is scored in `data/posts.json` per post.\n")
        L.append("## 7. Every post collected (FACT)\n")
        for p in posts:
            L.append(f"- [{(p.get('title') or caption_of(p))[:120]}]({p.get('url')}) "
                     f"— source: {p.get('source')}, duration: {p.get('duration')}, views: {p.get('view_count')}, "
                     f"thumb: {p.get('thumbnail_file') or p.get('thumbnail')}")

    L.append("\n## 8. Search fallback — same creator off-Facebook (FACT: search-result titles/URLs)\n")
    for s in searches:
        L.append(f"- Query `{s.get('query')}` → {len(s.get('hits', []))} hits")
        for h in s.get("hits", [])[:5]: L.append(f"  - [{h['title'][:100]}]({h['url']})")
    L.append("\n## 9. Method & limits\n")
    L.append("- Sources: share-link redirect resolution, OG/bot-UA parsing, mbasic/www variants, yt-dlp metadata, DuckDuckGo fallback. Media files are NOT redistributed in this repo (metadata + small thumbnails only).")
    L.append("- Public pages only. Add `FB_COOKIE`/`FB_COOKIES_FILE` secret for logged-in crawling of public content; never commit cookies.")
    L.append("- Raw HTML snapshots are in the Actions run artifact (`raw crawl`), not committed (truncated, may contain signed URLs).\n")
    Path(args.out).write_text("\n".join(L) + "\n")
    print(f"Wrote {args.out} + {d}/analysis.json  posts={stats['post_count']} reach={reach}")

if __name__ == "__main__": main()
