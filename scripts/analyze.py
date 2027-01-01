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
    "comedy/skit": ["funny", "comedy", "skit", "pov:", "engineeringhumor", "engineerhumor", "workhumor", "tag the engineer", "tag the operator", "tag the welder"],
    "news/facts": ["did you know", "history of", "science behind"],
}

def caption_of(p): return (p.get("description") or p.get("title") or "").strip()

def analyze(posts):
    caps = [caption_of(p) for p in posts]
    durations = [p["duration"] for p in posts if isinstance(p.get("duration"), (int, float))]
    views = [p["view_count"] for p in posts if isinstance(p.get("view_count"), (int, float))]
    plays = [p["play_count"] for p in posts if isinstance(p.get("play_count"), (int, float))]
    stamps = sorted(p["timestamp"] for p in posts if isinstance(p.get("timestamp"), (int, float)))
    gaps_h = [round((b-a)/3600, 2) for a, b in zip(stamps, stamps[1:])]
    def pct(pred): return round(100 * sum(1 for c in caps if pred(c)) / len(caps), 1) if caps else 0
    first_lines = [c.split("\n")[0] for c in caps if c]
    hashtags = Counter(h.lower() for c in caps for h in HASHTAG_RE.findall(c))
    formats = Counter()
    for c in caps:
        low = c.lower()
        for name, kws in FORMAT_KEYWORDS.items():
            if any(re.search(r"\b" + re.escape(k), low) for k in kws): formats[name] += 1
    return {
        "post_count": len(posts),
        "with_caption": sum(1 for c in caps if c),
        "caption_word_stats": ({"median": statistics.median([len(c.split()) for c in caps if c])} if any(caps) else {}),
        "duration_seconds": ({"count": len(durations), "median": statistics.median(durations),
                              "min": min(durations), "max": max(durations)} if durations else {"count": 0}),
        "views": ({"count": len(views), "median": statistics.median(views), "max": max(views)} if views else {"count": 0}),
        "plays": ({"count": len(plays), "median": statistics.median(plays), "max": max(plays), "min": min(plays)} if plays else {"count": 0}),
        "posting_cadence": ({"posts_with_timestamp": len(stamps), "median_gap_hours": statistics.median(gaps_h),
                             "min_gap_hours": min(gaps_h), "max_gap_hours": max(gaps_h), "gaps_hours": gaps_h} if gaps_h else {"posts_with_timestamp": len(stamps)}),
        "shares": [p.get("share_count") for p in posts if isinstance(p.get("share_count"), (int, float))],
        "comments_sample": [p.get("comment_count") for p in posts if isinstance(p.get("comment_count"), (int, float))][:20],
        "template": {
            "tag_person_prompt_percent": pct(lambda c: re.search(r"Tag the ", c)),
            "question_prompt_percent": pct(lambda c: "?" in c.split("\n\n")[-2] if "\n\n" in c else "?" in c),
            "ends_with_hashtag_block_percent": pct(lambda c: bool(c.strip()) and c.strip().split("\n")[-1].strip().startswith("#")),
            "hashtags_per_caption_median": (statistics.median([len(HASHTAG_RE.findall(c)) for c in caps if c]) if any(caps) else 0),
            "hook_sentences_median": (statistics.median([len(re.findall(r"[.!?](\s|$)", c.split("\n\n")[0])) for c in caps if c]) if any(caps) else 0),
        },
        "recurring_capitalized_entities": Counter(w for c in caps for w in re.findall(r"\b[A-Z][a-z]{2,}\b", c)
                                                  if w not in {"Tag", "Number", "The", "This", "That", "Which", "What", "Now", "Then", "One", "Two", "Step"}).most_common(15),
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
    if page.get("about"): L.append(f"- About/followers (OG): {page['about']}")
    if page.get("followers"): L.append(f"- Followers: {page['followers']} · Talking about this: {page.get('talking_about_this')}")
    if page.get("category"): L.append(f"- Category: {page['category']}")
    if page.get("public_emails"): L.append(f"- Public emails on page: {page['public_emails']}")
    if page.get("public_links"): L.append(f"- Public external links: {page['public_links']}")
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
        L.append(f"- Plays (FB play_count): {stats['plays']}")
        L.append(f"- Shares per post: {stats['shares']}")
        L.append(f"- Posting cadence: {stats['posting_cadence']}")
        L.append(f"- Caption template: {stats['template']}")
        L.append(f"- Recurring capitalized entities in captions (approx. characters/departments): {stats['recurring_capitalized_entities']}")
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
                 "AI/voiceover keywords (§5) → synthetic narration suspected. Each is scored in `data/posts.json` per post.")
        t = stats["template"]
        L.append(f"- Template evidence in this corpus: “Tag the …” prompt in {t['tag_person_prompt_percent']}% of captions, "
                 f"hashtag-block ending in {t['ends_with_hashtag_block_percent']}%, median {t['hashtags_per_caption_median']} hashtags/caption, "
                 f"median {t['hook_sentences_median']} hook sentences before the prompt. That consistency points to a written caption template "
                 "applied per episode (hook → audience-tag/question prompt → hashtag block), independent of how the video itself was rendered.")
        L.append(f"- Recurring entities (§2) appearing across many captions indicate a fixed cast/world reused episode-to-episode — "
                 "consistent with a produced animated series (same characters/departments), not one-off clips. Verify character/visual "
                 "consistency in `data/thumbs/`.\n")
        L.append("## 7. Every post collected (FACT)\n")
        for p in posts:
            when = datetime.fromtimestamp(p["timestamp"], timezone.utc).strftime("%Y-%m-%d %H:%M") if isinstance(p.get("timestamp"), (int, float)) else "?"
            L.append(f"- {when} — [{caption_of(p)[:160]}]({p.get('url')}) "
                     f"— duration: {p.get('duration')}s, plays: {p.get('play_count')}, views: {p.get('view_count')}, "
                     f"shares: {p.get('share_count')}, comments: {p.get('comment_count')}, source: {p.get('source')}, "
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
