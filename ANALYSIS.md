# Facebook Reels — Creator Analysis

_Generated 2027-01-01T05:07:42.779854+00:00 by GitHub Actions from `data/page.json` + `data/posts.json`. FACT = present in crawled metadata (source URL per post). INFERENCE = format/AI-tooling guess from text/thumbnails; treat as hypothesis._

## 1. Who / what was crawled

- Target (share link): https://www.facebook.com/share/1Efq2pdotA/
- Resolved URL: https://www.facebook.com/people/Buggyfeatures/100080696769622/
- Page name/title (OG): Error
- Handle / ID: people
- OG description: None
- Reachability: 11 fetch attempts, 5 usable 200s, 4 login redirects; status counts: {'400': 6, '200': 5}

## ⚠️ Facebook login-walled this crawl — no posts retrieved

This is expected for unauthenticated datacenter IPs (GitHub runners). It is **not** evidence the page has no reels. To get real reel data, add the cookies of a Facebook account that can view the page:

```bash
gh secret set FB_COOKIE --repo davlug3/reels   # paste: c_user=...; xs=...; (from your browser, facebook.com)
```

Then re-run: `gh workflow run crawl-fb-reels.yml --repo davlug3/reels`


## 8. Search fallback — same creator off-Facebook (FACT: search-result titles/URLs)

- Query `site:facebook.com "Error" reel` → 0 hits
- Query `site:facebook.com/reel "Error"` → 0 hits
- Query `"Error" facebook reels creator` → 0 hits
- Query `"Error" youtube shorts` → 0 hits
- Query `"Error" tiktok creator` → 0 hits
- Query `"Error" instagram reels` → 0 hits

## 9. Method & limits

- Sources: share-link redirect resolution, OG/bot-UA parsing, mbasic/www variants, yt-dlp metadata, DuckDuckGo fallback. Media files are NOT redistributed in this repo (metadata + small thumbnails only).
- Public pages only. Add `FB_COOKIE`/`FB_COOKIES_FILE` secret for logged-in crawling of public content; never commit cookies.
- Raw HTML snapshots are in the Actions run artifact (`raw crawl`), not committed (truncated, may contain signed URLs).

