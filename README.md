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

## What was learned — Buggyfeatures (share link resolves here)

Source: Actions runs 53092389376 / 53092951880 → `ANALYSIS.md`, `data/posts.json`,
`data/thumbs/` (21 posts). **FACT** = in crawled metadata/thumbnails. **INFERENCE** = production guess.

**Identity (FACT)**
- Page: **Buggyfeatures** — https://www.facebook.com/people/Buggyfeatures/100080696769622/ (74,555 followers, ~822k “talking about this” at crawl time — extremely high engagement for the follower count)
- Bio (FACT): “Buggy Features: Engineering humor + animations | Manufacturing, mechanical & civil engineering stories made simple and funny” · Category: Science, Technology & Engineering · Public links/emails in committed `data/page.json`: ko-fi.com/buggyfeatures, two youtube.com/watch links posted on the page, ads contact austin@buggyfeatures.com (so he does cross-post/host on YouTube)

**Format (FACT)**
- 21 videos collected; durations tightly clustered **32–38s (median 34s**, one 43s) — a fixed-length template, not arbitrary lengths
- Median plays ≈229k (max ≈910k in-sample); one older outlier (“How to identify an unlabelled cable…”) at **7.9M views / 2,527 comments**
- Posting cadence (FACT from story timestamps): bursts, median gap ≈1.9h between consecutive sampled posts; several posts/day — a scheduled/pipeline release rhythm (verify over longer samples; feed only shows recent posts)
- Captions (FACT): median 2-sentence hook (“Hot coffee goes in. Cold coffee comes out. The prototype works perfectly.”) → optional punchline/`Tag the engineer who…` prompt (33%) or question → **100% end with a hashtag block** (median 5; core: #engineering, #engineeringhumor, #buggyfeatures, #itworkedincad, #engineertok)
- No follow/like/subscribe CTAs in captions (0%) — engagement is driven by the tag-a-coworker prompt and the gag itself

**Visual production (FACT from `data/thumbs/` frames; INFERENCE on tooling)**
- FACT: low-poly 3D cartoon frames, vertical 9:16 — blocky/voxel-style characters with simple faces, flat-shaded simple geometry, reused sets (factory floor, lab bench, warehouse, street/crosswalk, server rack close-ups), labelled props (PUMP / CHILLER / “240 mL”)
- FACT: recurring cast across episodes — Eli plus departments-as-characters (Mechanical, Chemical, Finance, Sales, Quality, Maintenance, Industrial Engineering, Parts…)
- FACT: title cards on some frames: navy rectangle, white + yellow bold text (“ICED COFFEE”, “THE REPAIR BUDGET”); `@buggyfeatures` watermark bottom-right
- INFERENCE: this is **real 3D animation with reusable models/rigs/sets** (Blender-style low-poly pipeline) — characters and props are too consistent/model-based to read as photoreal generative AI video (no morphing faces/hands in sampled frames). AI may still assist scripting, voices, or asset generation; **voice/TTS cannot be determined from metadata** — that needs audio analysis of an actual video file, which this metadata crawl deliberately does not download.
- INFERENCE (pipeline): templated ~34s episode = written gag script (2-line hook → visual payoff → tag prompt) + stock character/set library + title-card template + scheduled posting. The near-identical duration/caption structure across 21 posts is the strongest evidence of a template/assembly workflow, human or AI-assisted.

**Not yet known (honest gaps)**: voice actor vs TTS, exact software (Blender vs other), cross-platform presence (search engines returned 0/blocked from Actions runners in run 2; Mojeek retry added), older catalogue beyond the feed window. Next step if wanted: add an audio/transcript step (yt-dlp + Whisper in Actions) or an `FB_COOKIE` secret for deeper logged-in data.

## Limits

Public pages/posts only. Respect Facebook's terms and copyright: this repo
stores metadata and small thumbnails for analysis, not redistributed video files.
