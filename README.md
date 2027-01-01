# reels — Facebook page crawl & Reels creator analysis

Public repo whose **GitHub Actions workflow is the crawler**. Facebook
login-walls Termux/phone/datacenter IPs, so the crawling happens on
`ubuntu-latest` runners and results are committed back here.

- **Target (default):** https://www.facebook.com/share/1Efq2pdotA/
- **Workflow:** `.github/workflows/crawl-fb-reels.yml` — manual dispatch or weekly (Mon 06:00 UTC)
- **Output:** `ANALYSIS.md` (committed) + tracking Issue “FB Reels Crawl Analysis”,
  structured data in `data/{page,posts,search,analysis}.json`, reel
  thumbnails in `data/thumbs/`, raw HTML snapshots as a 90-day Actions artifact.

## Run it (meant to be driven by an agent via `gh`, but works by hand too)

```bash
gh workflow run crawl-fb-reels.yml --repo davlug3/reels \
  -f target_url="https://www.facebook.com/share/1Efq2pdotA/" -f max_reels=30
gh run watch --repo davlug3/reels
```

## How the crawl works (`scripts/crawl.py`)

1. Resolve the share link (desktop + `facebookexternalhit` bot UA → canonical page).
2. Fetch page variants (`www` / `m` / `mbasic`, `/reels`, `profile.php?id=…&sk=reels`)
   and parse OpenGraph, JSON-LD and embedded reel links.
3. `yt-dlp --dump-json` metadata on the page, reels tab and each discovered reel
   (media itself is **not** downloaded/redistributed here — metadata + thumbnails only).
4. Per-reel OG fetch + thumbnail download for visual-style analysis.
5. DuckDuckGo search fallback: `site:facebook.com "<name>" reel` plus the same
   creator on YouTube Shorts / TikTok / Instagram.

`scripts/analyze.py` turns that into `ANALYSIS.md`: corpus stats, hook and CTA
patterns, hashtags, suspected formats — with **FACT vs INFERENCE** clearly
separated. It never invents reels, hooks or AI tools.

## Logged-in crawling (optional, usually required for full data)

Unauthenticated Actions crawls often hit Facebook's login wall — the report
will say so explicitly. To crawl logged-in, add a secret (never commit cookies):

```bash
# Raw Cookie header from a browser session on facebook.com:
gh secret set FB_COOKIE --repo davlug3/reels
# …or a Netscape cookies.txt:
gh secret set FB_COOKIES_FILE --repo davlug3/reels < cookies.txt
gh workflow run crawl-fb-reels.yml --repo davlug3/reels
```

## Local (Termux) use

```bash
python3 scripts/crawl.py --target "https://www.facebook.com/share/1Efq2pdotA/"
python3 scripts/analyze.py
```

Expect a login wall locally — that's the reason Actions does the real crawling.

## Limits

Public pages/posts only. Respect Facebook's terms and copyright: this repo
stores metadata and small thumbnails for analysis, not redistributed video files.
