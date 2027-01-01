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

## Actually watched — 3 sampled videos in Actions (run 53100303545)

Yes, this time literally: `watch-videos.yml` downloaded 3 FB videos in-runner (720×1280, 30fps, ~34s; YouTube links failed — YouTube now demands cookies, FB did not), extracted frames every 3s (`watch/contact-sheets/`), measured scene cuts, and transcribed audio with Whisper (`watch/transcripts/`, `WATCHING.md`). I inspected those frames + transcripts. Videos themselves are not committed.

**Per-video (FACT from frames/transcripts/cut lists)**
- *Pedestrian warning sounds* (newest; 23 cuts/35s — fastest editing): in-car two-shot → tablet UI insert (“ACOUSTIC VEHICLE ALERT SYSTEM… 04 — CUSTOM”) → pedestrian launched off the crosswalk → reaction close-ups (recurring pencil-in-ear gag on Mechanical) → finale gag: whole crew piled in the truck bed, dashboard “MAXIMUM PAYLOAD EXCEEDED”. Dialogue ends with callback repeat of Management's “I'm gonna need a couple people to come in Saturday” (spoken ~7s and again ~30s).
- *Unlabelled cable* (most-viewed, 7.9M views; 19 cuts/34s): mostly one locked IT-desk set (cable wall, wall clock, “IT DEPARTMENT” sign) — rapid phone-call dialogue (“IT.” / “What department?” / “Try it now.” ×3), hand/phone insert close-ups between calls, silent visual payoff in the last ~14s as a crowd of employees marches through the door. Only ~30 spoken words; ~90 wpm.
- *Dashboard rattle / NVH* (10 cuts/34s — slowest): single locked car-interior two-shot; the joke is blocking — “Switch seats with me” → they literally swap driver/passenger while the road scrolls past → “It's on the driver's side now” → “…in the report?” Long speech pauses (median 5s) while the swap plays out in silence. Badge insert close-up (“NVH ENGINEERING”).

**Production system (FACT across all three; INFERENCE marked)**
- Burned-in dialogue system on every line: speaker-role chip (MECHANICAL / MANAGEMENT / NETWORK ENGINEER / NVH ENGINEER…) + navy subtitle box, white text with the key word highlighted yellow, `@buggyfeatures` watermark bottom-right. The audience can watch muted — captions carry the scene.
- No narrator: all dialogue is in-world character speech (Whisper transcripts: 30–52 words/video, clean studio-like audio, loudness normalized to ≈ −21…−23 dB mean / ≈ −1.5 dB max in all three). **INFERENCE:** voices could be one/few actors pitch-shifted per role or TTS casting — audio here cannot prove either; anyone claiming “AI voice” from these files alone is guessing. What *is* proven is a templated render+mix pipeline (identical caption/watermark/loudness treatment).
- Animation (FACT from frames): rigged low-poly characters with simple mouth-flap/eye/head animation performing whole-body gags (seat swap, launched pedestrian, crowd pile-on, door invasion) — keyframed 3D, consistent character models and reusable sets (car interior reused in 2 of 3). Camera grammar is templated too: locked two-shot → reaction close-up → prop/UI insert → wide payoff, cut on dialogue turns; editing pace varies by gag (10 vs 23 cuts).
- **INFERENCE:** Blender-style low-poly 3D assembly-line: gag script (~35s: setup → escalation → silent/visual callback button) + character/set library + caption template + scheduled posting (see cadence above). Generative-AI video would struggle to keep these exact characters/sets/props consistent across cuts; AI assistance in scripting/voices remains possible but unproven.

## Recreating the format (original episode, same system)

We cloned the *format/system* — not his name, characters, or scripts (copyright/authorial work stays his):

- `episodes/thermostat_war.json` — original “Workbug” characters (Sam/Priya/Leo/Nia), office-thermostat gag script (~34s, 2-line hook → escalation → payoff → tag prompt in the post caption)
- `scripts/render_episode.py` — PIL pseudo-3D block characters (cube heads, flat shading), role-chip dialogue captions with yellow keyword highlight, title card, watermark, TTS dialogue (edge-tts → gTTS → espeak fallback), ffmpeg mp4 + contact sheet
- `.github/workflows/recreate.yml` — renders in Actions and commits `recreated/episode1.mp4`, contact sheet, timeline report and post caption back (also uploaded as artifact)

```bash
gh workflow run recreate.yml --repo davlug3/reels
# local silent preview of first seconds:
python3 scripts/render_episode.py --spec episodes/thermostat_war.json --tts none --preview-seconds 7
```

What transfers and what doesn't: episode length, shot grammar (wide → close-up → prop insert → payoff), caption system, posting format and TTS voices transfer directly. His exact 3D models, character designs, writing voice and channel equity don't — and shouldn't be copied. To make your own channel from this: keep the template, invent your own cast/world/gags, batch-render a week of episodes, schedule them, and iterate on hook/share data the same way `scripts/analyze.py` measures his.

## Limits

Public pages/posts only. Respect Facebook's terms and copyright: this repo
stores metadata and small thumbnails for analysis, not redistributed video files.
