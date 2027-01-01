# Facebook Reels — Creator Analysis

_Generated 2027-01-01T05:20:06.233464+00:00 by GitHub Actions from `data/page.json` + `data/posts.json`. FACT = present in crawled metadata (source URL per post). INFERENCE = format/AI-tooling guess from text/thumbnails; treat as hypothesis._

## 1. Who / what was crawled

- Target (share link): https://www.facebook.com/share/1Efq2pdotA/
- Resolved URL: https://www.facebook.com/people/Buggyfeatures/100080696769622/
- Page name/title (OG): Buggyfeatures
- Handle / ID: Buggyfeatures
- About/followers (OG): Buggyfeatures. 74,577 followers · 839,088 talking about this. Buggy Features: Engineering humor + animations | Manufacturing, mechanical & civil engineering stories made simple and funny...
- Followers: 74,577 · Talking about this: 839,088
- Category: Science, Technology & Engineering
- Public emails on page: ['austin@buggyfeatures.com']
- Public external links: ['https://ko-fi.com/buggyfeatures', 'https://youtube.com/watch?v=6xt7nTuO85A', 'https://youtube.com/watch?v=f1J38FlDKxo']
- OG description: Buggyfeatures. 74,577 followers · 839,088 talking about this. Buggy Features: Engineering humor + animations | Manufacturing, mechanical & civil engineering stories made simple and funny...
- Reachability: 11 fetch attempts, 4 usable 200s, 1 login redirects; status counts: {'400': 7, '200': 4}

## 2. Corpus statistics (FACT)

- Posts/reels collected: 21 (21 with caption/title text)
- Duration (where yt-dlp provided it): {'count': 20, 'median': 34.0, 'min': 32.0, 'max': 43.0}
- Views (where provided): {'count': 21, 'median': 110139, 'max': 7935944}
- Plays (FB play_count): {'count': 20, 'median': 229567.0, 'max': 910061, 'min': 35138}
- Shares per post: [2, 8, 94, 5, 9, 1, 76, 15, 65, 21, 6, 15, 51, 22, 41, 10, 44, 188, 228, 131]
- Posting cadence: {'posts_with_timestamp': 20, 'median_gap_hours': 1.93, 'min_gap_hours': 0.03, 'max_gap_hours': 16.17, 'gaps_hours': [0.03, 8.54, 4.27, 4.37, 1.09, 13.37, 1.82, 1.82, 0.7, 1.51, 1.67, 16.17, 1.18, 8.56, 1.04, 9.61, 1.93, 3.93, 2.3]}
- Caption template: {'tag_person_prompt_percent': 33.3, 'question_prompt_percent': 9.5, 'ends_with_hashtag_block_percent': 100.0, 'hashtags_per_caption_median': 5, 'hook_sentences_median': 2}
- Recurring capitalized entities in captions (approx. characters/departments): [('Sales', 2), ('Eli', 2), ('New', 2), ('Finance', 2), ('Mechanical', 2), ('Maintenance', 2), ('Everybody', 2), ('Three', 2), ('Mix', 1), ('Unmix', 1), ('Film', 1), ('Send', 1), ('There', 1), ('Happy', 1), ('Year', 1)]
- Median caption length (words): {'median': 24}
- Captions with emoji: 0.0%
- Top hashtags: [('engineering', 16), ('engineeringhumor', 11), ('buggyfeatures', 8), ('manufacturing', 6), ('itworkedincad', 5), ('maintenance', 4), ('engineertok', 4), ('machinist', 4), ('engineerhumor', 2), ('chemicalengineering', 2), ('mechanicalengineering', 2), ('surveying', 2), ('construction', 2), ('electricvehicle', 1), ('workhumor', 1), ('fluidmechanics', 1), ('nightshift', 1), ('newyearseve', 1), ('happynewyear', 1), ('unscented', 1)]

## 3. Hooks — first lines & patterns (FACT, from captions)

- “We tested four pedestrian warning sounds. Number four cleared the crosswalk in under a second. ”
- “Mix it. Unmix it. Film it. Send it to Sales. ”
- “There’s one guy on nights. Eli scheduled the test anyway. ”
- “Finance would like to know why we spent $86,000 on fragrance for the unscented hand lotion. ”
- “Hot coffee goes in. Cold coffee comes out. The prototype works perfectly. ”
- “It lands itself, right back where it took off. ”
- “he wanted to see it spinning so we got it spinning”
- “It measured perfectly flat. Then Quality asked for one more thing.”
- “Mechanical drew it in inches. The laser reads millimeters. Easy fix.”
- “Maintenance gets one take to install a heated bearing. Eli just needs to fix the camera angle real quick. ”
- “the first person to ever mow around the survey stakes”
- “Current: 359°”
- “Industrial Engineering found 20 feet of unnecessary movement and moved the button closer.”
- “One in four leaks, so management doubled the inspections”
- “Step 1: Hear a rattle.”

Hook-pattern incidence (% of captions): {'question': 14.3, 'number_list': 4.8, 'you': 4.8, 'stop_dont': 0.0, 'secret': 0.0, 'howto': 4.8, 'pov': 0.0, 'result_first': 0.0}

## 4. Calls-to-action (FACT)

% of captions containing each CTA: {'follow': 0.0, 'comment': 0.0, 'share': 0.0, 'like': 4.8, 'watch_next': 0.0, 'save': 0.0, 'link_in_bio': 0.0}

## 5. Suspected formats (INFERENCE from caption keywords — verify against thumbnails/videos)

- comedy/skit: 13 posts mention it
- tutorial/how-to: 1 posts mention it

## 6. How are these videos likely made? (INFERENCE — read the caveats)

- **From text alone you cannot prove the tooling.** Confirm with: thumbnails in `data/thumbs/` (AI-image look? consistent character/style? text-overlay style?), duration/view patterns above, and — if you add `FB_COOKIE` — yt-dlp metadata (formats/resolution) plus optional transcripts in a follow-up run.
- Signals to check in this corpus: templated first-line hooks (§3) reused across posts → script template; series markers (`part N`/`day N`) → serialized production; uniform caption length/hashtag block → scheduled/template pipeline; AI/voiceover keywords (§5) → synthetic narration suspected. Each is scored in `data/posts.json` per post.
- Template evidence in this corpus: “Tag the …” prompt in 33.3% of captions, hashtag-block ending in 100.0%, median 5 hashtags/caption, median 2 hook sentences before the prompt. That consistency points to a written caption template applied per episode (hook → audience-tag/question prompt → hashtag block), independent of how the video itself was rendered.
- Recurring entities (§2) appearing across many captions indicate a fixed cast/world reused episode-to-episode — consistent with a produced animated series (same characters/departments), not one-off clips. Verify character/visual consistency in `data/thumbs/`.

## 7. Every post collected (FACT)

- 2027-01-01 02:28 — [We tested four pedestrian warning sounds. Number four cleared the crosswalk in under a second. 

Which coworker are you: the bush, the sprint, or the signpost?
](https://www.facebook.com/100080696769622/videos/1915888236209725/) — duration: 35.2s, plays: 35138, views: 13409, shares: 2, comments: 1, source: embedded-json+og, thumb: data/thumbs/1915888236209725.jpg
- 2027-01-01 00:10 — [Mix it. Unmix it. Film it. Send it to Sales. 

What could possibly go wrong? 

Tag the person in Sales who has already promised this to a customer. 

#engineeri](https://www.facebook.com/100080696769622/videos/1793090978457358/) — duration: 35.0s, plays: 98791, views: 41122, shares: 8, comments: 1, source: embedded-json+og, thumb: data/thumbs/1793090978457358.jpg
- 2026-12-31 20:15 — [There’s one guy on nights. Eli scheduled the test anyway. 

To everyone working tonight: Happy New Year.

#nightshift #newyearseve #engineering #happynewyear #b](https://www.facebook.com/100080696769622/videos/1870280770949875/) — duration: 34.0s, plays: 116606, views: 52311, shares: 94, comments: 25, source: embedded-json+og, thumb: data/thumbs/1870280770949875.jpg
- 2026-12-31 18:19 — [Finance would like to know why we spent $86,000 on fragrance for the unscented hand lotion. 

Chemical would like to see their hands. 

#engineering #chemicalen](https://www.facebook.com/100080696769622/videos/1742972390895410/) — duration: 32.0s, plays: 76451, views: 20214, shares: 5, comments: 6, source: embedded-json+og, thumb: data/thumbs/1742972390895410.jpg
- 2026-12-31 08:42 — [Hot coffee goes in. Cold coffee comes out. The prototype works perfectly. 

Now somebody please ask Mechanical where his is.

Tag the engineer who would overbui](https://www.facebook.com/100080696769622/videos/1083805574732420/) — duration: 38.0s, plays: 113269, views: 52421, shares: 9, comments: 11, source: embedded-json+og, thumb: data/thumbs/1083805574732420.jpg
- 2026-12-31 07:39 — [It lands itself, right back where it took off. 

One touch and we repeat the whole test.

Tag the engineer who trusts the autopilot a little too much.

#enginee](https://www.facebook.com/100080696769622/videos/2696206407473315/) — duration: 34.0s, plays: 44599, views: 14510, shares: 1, comments: 2, source: embedded-json+og, thumb: data/thumbs/2696206407473315.jpg
- 2026-12-30 23:06 — [he wanted to see it spinning so we got it spinning

#engineering #controlsengineer #machinevision #engineertok #itworkedincad](https://www.facebook.com/100080696769622/videos/1218064590577348/) — duration: 33.0s, plays: 665766, views: 283399, shares: 76, comments: 52, source: embedded-json+og, thumb: data/thumbs/1218064590577348.jpg
- 2026-12-30 21:55 — [It measured perfectly flat. Then Quality asked for one more thing.

Tag the welder who already knows where this is going. 

#welding #fabrication #engineeringhu](https://www.facebook.com/100080696769622/videos/1315115464166392/) — duration: 34.0s, plays: 343081, views: 150989, shares: 15, comments: 23, source: embedded-json+og, thumb: data/thumbs/1315115464166392.jpg
- 2026-12-30 05:45 — [Mechanical drew it in inches. The laser reads millimeters. Easy fix.

#engineering #machinist #lasercutting #mechanicalengineering #buggyfeatures](https://www.facebook.com/100080696769622/videos/1702998774536416/) — duration: 34.0s, plays: 273552, views: 110139, shares: 65, comments: 30, source: embedded-json+og, thumb: data/thumbs/1702998774536416.jpg
- 2026-12-30 04:05 — [Maintenance gets one take to install a heated bearing. Eli just needs to fix the camera angle real quick. 

#engineering #maintenance #bearing #mechanic #engine](https://www.facebook.com/100080696769622/videos/1981866996127530/) — duration: 33.0s, plays: 249305, views: 114910, shares: 21, comments: 8, source: embedded-json+og, thumb: data/thumbs/1981866996127530.jpg
- 2026-12-30 02:34 — [the first person to ever mow around the survey stakes

#surveying #landsurveying #construction #engineertok #itworkedincad](https://www.facebook.com/100080696769622/videos/1830441434676937/) — duration: 33.0s, plays: 119199, views: 53742, shares: 6, comments: 6, source: embedded-json+og, thumb: data/thumbs/1830441434676937.jpg
- 2026-12-30 01:52 — [Current: 359°
Target: 1°
Shortest move: +2°
Commanded move: −358°

That’s his third neck motor this month. 

Tag the person who would’ve blamed the motor.

#eng](https://www.facebook.com/100080696769622/videos/1730369192035962/) — duration: 35.0s, plays: 182807, views: 79819, shares: 15, comments: 4, source: embedded-json+og, thumb: data/thumbs/1730369192035962.jpg
- 2026-12-30 00:03 — [Industrial Engineering found 20 feet of unnecessary movement and moved the button closer.

The machine had other plans.

Tag the operator who already knew.

#ma](https://www.facebook.com/100080696769622/videos/1196070469449636/) — duration: 34.0s, plays: 524884, views: 214333, shares: 51, comments: 25, source: embedded-json+og, thumb: data/thumbs/1196070469449636.jpg
- 2026-12-29 22:14 — [One in four leaks, so management doubled the inspections

#engineering #manufacturing #qualitycontrol #engineertok #itworkedincad](https://www.facebook.com/100080696769622/videos/1179483148003617/) — duration: 32.0s, plays: 332684, views: 144642, shares: 22, comments: 36, source: embedded-json+og, thumb: data/thumbs/1179483148003617.jpg
- 2026-12-29 08:52 — [Step 1: Hear a rattle.
Step 2: Remove the dashboard.
Step 3: Still hear the rattle.

#engineering #mechaniclife #automotive #engineerhumor #buggyfeatures](https://www.facebook.com/100080696769622/videos/4615431122053847/) — duration: 34.0s, plays: 209829, views: 84642, shares: 41, comments: 14, source: embedded-json+og, thumb: data/thumbs/4615431122053847.jpg
- 2026-12-29 07:46 — [We hit 100K and Finance still called him in

#engineering #engineeringstudent #machinist #engineertok #itworkedincad](https://www.facebook.com/100080696769622/videos/1641054978060617/) — duration: 43.0s, plays: 102651, views: 48888, shares: 10, comments: 9, source: embedded-json+og, thumb: data/thumbs/1641054978060617.jpg
- 2026-12-29 03:24 — [Maintenance needs one replacement cylinder. Parts has already sent three.

Everybody did their job. Everybody was happy to help. The part is still in transit.

](https://www.facebook.com/100080696769622/videos/1841192270328347/) — duration: 34.0s, plays: 308685, views: 131884, shares: 44, comments: 16, source: embedded-json+og, thumb: data/thumbs/1841192270328347.jpg
- 2026-12-28 23:08 — [No service. Dead radio. Truck won’t start. 

Luckily, he brought a stake.

#surveying #landsurveyor #construction #heavyequipment #bulldozer](https://www.facebook.com/100080696769622/videos/1136884426101509/) — duration: 32.0s, plays: 415270, views: 176130, shares: 188, comments: 33, source: embedded-json+og, thumb: data/thumbs/1136884426101509.jpg
- 2026-12-28 14:36 — [Three requests for a $29.99 fan. Three denials.

New equipment has to wait until next quarter. Repairs, however, can be approved today.

#engineering #engineeri](https://www.facebook.com/100080696769622/videos/2085571498822758/) — duration: 35.0s, plays: 910061, views: 390613, shares: 228, comments: 72, source: embedded-json+og, thumb: data/thumbs/2085571498822758.jpg
- 2026-12-28 14:34 — [40 seconds to check a hole? He got it down to six. 

#engineering #metrology #manufacturing #engineeringhumor #machinist](https://www.facebook.com/100080696769622/videos/1206988735001153/) — duration: 34.0s, plays: 380588, views: 165831, shares: 131, comments: 50, source: embedded-json+og, thumb: data/thumbs/1206988735001153.jpg
- ? — [How to identify an unlabelled cable without asking anyone a single question

#networkengineer #sysadmin #ithumor #techsupport #itworkedincad](https://www.facebook.com/100080696769622/videos/1561434579139155/) — duration: Nones, plays: None, views: 7935944, shares: None, comments: 2528, source: embedded-json+og, thumb: data/thumbs/1561434579139155.jpg

## 8. Search fallback — same creator off-Facebook (FACT: search-result titles/URLs)

- Query `site:facebook.com "Buggyfeatures" reel` → 0 hits
- Query `site:facebook.com "Buggyfeatures" videos` → 0 hits
- Query `"Buggyfeatures" facebook reels creator` → 0 hits
- Query `"Buggyfeatures" engineering humor animations` → 0 hits
- Query `"Buggyfeatures" youtube shorts` → 0 hits
- Query `"Buggyfeatures" tiktok` → 0 hits
- Query `"Buggyfeatures" instagram reels` → 0 hits

## 9. Method & limits

- Sources: share-link redirect resolution, OG/bot-UA parsing, mbasic/www variants, yt-dlp metadata, DuckDuckGo fallback. Media files are NOT redistributed in this repo (metadata + small thumbnails only).
- Public pages only. Add `FB_COOKIE`/`FB_COOKIES_FILE` secret for logged-in crawling of public content; never commit cookies.
- Raw HTML snapshots are in the Actions run artifact (`raw crawl`), not committed (truncated, may contain signed URLs).

