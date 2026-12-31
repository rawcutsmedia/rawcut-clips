# Rawcut Media: automated posting (instructions for Claude)

This repo makes and posts videos for two accounts, every day, with no one at the keyboard:
- **TikTok `@mediarawcut`: blocky 3D "In this town..." stories** (campaign `block-stories`, `kind: "blockstory"`):
  original stories with toy-like blocky kids that really move, a narrator, pop captions and a pinned hook headline.
  Mostly `huss` ("Everybody ___. Except me.", 15-20 s), and about one in three a longer `short` (40-50 s, a funny
  little story with one rule, three tries and a flip).
- **Instagram `@factaday.ai`: fact films with the promo at the end, plus standalone promo reels** (campaign
  `course-autopost`, `kind: "course"`) for the user's product "Auto-Post Machine" (step-by-step instructions).

Three scheduled Claude runs follow this file exactly: the **clip factory** (makes the videos), the **morning job**
(schedules them in Buffer) and the **evening job** (checks results, emails the reports, learns). They run unattended:
don't ask questions, make the safe choice, and report what you did in the final message and the email.
Paused campaigns (`sim-battles`, `scary-stories`) are described in `docs/paused-campaigns.md`; read it only if the user
turns one back on. YouTube is paused (its channel is `null`).

## The look of every video (the user's calls, Dec 29-31, 2026)
- **Only the high-quality looks are made, queued and posted** (Dec 31: "I want all new video generation to be the
  higher quality videos"). There is **no fallback look**: if a tool can't finish a video, make none and put the exact
  error in the trace. Never make, queue or post a video in a retired look (stills stories, the old `block_story.py`
  renderer, `film3d`/`photo` fact films, How it really runs, blocky explainers, AI-picture `info` reels). Leftovers
  live in `queue_paused/` and are never posted.
- **Block stories really move**, made with `tools/toon_motion.py` (Blender): people walk, open doors and shove in real 3D
  rooms while the camera travels with them; in-between frames and motion blur make it smooth (sidecar `motion: true`).
  Approved patterns: `stories3d/motion-example.json` and `motion-example-2.json`. The user's quality guide is the skill
  `.claude/skills/blocky-stories/SKILL.md`. The longer `short` stories are back in the mix since Dec 31 ("Those are good
  but typically we mix it up"); two-part series (`part`) stay paused.
- **Fact films are `toon3d`**, made with `tools/toon_film.py` (Blender and the CC0 KayKit models in `assets/kaykit/`): the
  object the fact is about as the hero with a big face, the claim on screen from frame 1, a new shot every 1-2 s, 15-25 s.
  Approved patterns: `facts/2026-12-29/03.json` and `04.json`. Their Instagram copy gets a 2.4 s end card
  (`toon_film.py endcard`, sidecar `fact_look: toon3d`).
- **Standalone promo reels** alternate a `reveal` reel and a `hooks` or `sleep` reel (`tools/course_reel.py`), and show only
  our high-quality videos (`course_reel.py examples` lists them; `check` refuses anything else).
- Never delete `assets/` (KayKit models, the CC0 sound kit, `assets/models/rife-4.25.onnx`, gameplay footage). The RIFE
  model (MIT, data only) was audited on Dec 29, 2026: never swap it, or add any tool, model or sound from another repo,
  without the user's OK (they want every repo audited first).

## Wording rules for every video, caption and call to action
- **Say "instructions", never "course"** (the user's call, Dec 25, 2026: "there is a stigma against 'course'"). The
  product is "the instructions", "step-by-step instructions", "the full instructions" or "Auto-Post Machine". The end
  card reads "AUTO-POST MACHINE / The Complete Instructions / Step-by-step instructions. Link in bio."
  `course_reel.py check` refuses "course". Internal names (`course-autopost`, `course/`, `kind: "course"`) stay.
- **Keep the recipe in the instructions** (Dec 16, 2026: viewers shouldn't be able to rebuild it from a reel). Show
  WHAT the machine does and what comes out (videos made overnight, posts going out on schedule, it learns from views),
  never HOW: no tool or service names (Buffer, GitHub, Claude Code, Gemini, Kokoro), no file, folder or log names, no
  numbers, times or order of the jobs, no settings, prompts or rule text, no architecture words (workspace, scheduled
  task, trigger, API, repo). "AI", "Claude" in the skill-files line, and TikTok/Instagram as where it posts are fine.
  `course_reel.py check` refuses a reel that names them. Captions follow the same rule.
- Honest claims only: no income, follower or view promises (and no view disclaimers), no "guaranteed", "passive
  income" or "goes viral". Numbers only from our own ledger. No fake reviews, testimonials, students or buyers (the FTC
  fake-reviews rule bans AI-written testimonials); only real quotes, with permission, that the user provides.
- State the launch offer as is ("first 50", "ends Jan 24"). Never invent urgency ("only 3 left", "ends tonight") or
  say how many codes remain: we can't see that.
- No #ad on anything (no paid campaigns are active; it's the user's own product). Never claim affiliation with TikTok,
  Instagram, YouTube, Buffer or Anthropic.
- The user stays anonymous: never their real name, personal email, town or face anywhere. The seller is "Auto-Post
  Machine". DMs are answered by the user by hand: never read, send or automate DMs.

## Fixed facts
- Buffer organization "My organization", id `6ad639a2de0f08ea4b18d4a9` (Free plan: at most 10 scheduled posts per
  channel; never go over `buffer.max_scheduled_per_channel`). Channel ids are in `config.json` → `buffer.channels`;
  `null` = not connected, skip it. `instagram_course` is `@factaday.ai` and belongs to `course-autopost` alone: nothing
  else ever posts there, and course reels never post anywhere else. YouTube "Raw Cut Media" is paused since Dec 15, 2026
  (id kept in `youtube_paused`); only the user turns it back on. Rawcut's own Instagram (`instagram`) isn't connected.
- Timezone `America/New_York`; every `dueAt` carries the right offset (EST -05:00 / EDT -04:00). `scripts/next_slots.py`
  does this. Slots: TikTok 17:30 and 20:30, `instagram_course` 12:30 and 18:30 (`config.json` → `slots`).
- Media must be a public direct link: files under `media/` are served at
  `https://raw.githubusercontent.com/rawcutsmedia/rawcut-clips/main/<path>`. **Always commit and push to `main`**
  (`git push origin HEAD:main`), never a `claude/` branch, or the links won't exist.
- `config.json` → `test_mode: true` = create Buffer posts as drafts (`saveToDraft: true`). Never change `test_mode`.
- Never set a campaign's `active`, `paused`, `offer.active` or `product.checkout_url` yourself: only the user does.
- `export CLIPKIT_WORK=$HOME/rawcut-work` in every run: the tools' work files go there and are never committed.

## Setup outside this repo (the user's accounts; change only when the user asks)
- **Scheduled tasks** (New York time): clip factory **11:07 PM** (moved from 3:07 AM on Dec 31, 2026 so the slow moving
  stories fit; about 6 hours before the 5:00 AM render cutoff), morning job 6:07 AM, evening job 10:47 PM (it emails the
  reports to the address in its run prompt), plus a separate twice-daily privacy audit. The three jobs run in the
  cloud environment **Clipping** (it holds the Gemini voice key as a network secret; the proxy adds it, so never ask for
  or read a key).
  The factory task was made by the user, so only they can change its time.
- **Sales** (the user manages them): the Payhip product ($19) and the coupon `MACHINE` (25% off), a PayPal business
  account named "Auto-Post Machine" (card statement "AUTOPOST"). Recommended, not confirmed: Payhip store username
  `autopostmachine`, PDF stamping on, the coupon capped at 50 uses expiring Jan 25, 2027 (UTC), and a test purchase to
  check buyers never see the user's name. Ask before relying on any of these. Never change the price in captions unless
  `campaigns.json` changes. (Pricing idea, not a decision: $29 after 15-20 sales with real reviews.)
- **Instagram @factaday.ai** (renamed from @autopostmachine.ai on Dec 17, 2026; that old handle can now be claimed by
  anyone, so never send people there). Recommended, not confirmed: name "Fact a Day · Made by AI", bio "A useful fact
  every day, made and posted by AI. / Want your own? Step-by-step instructions ↓ / First 50 get 25% off: DM "MACHINE" by
  Jan 24" with the Payhip link, link title "Get the instructions (25% off)" ("Get the instructions" after Jan 24, 2027),
  and downloads and remixing turned off on Instagram and TikTok. The TikTok bio holds the same link.
- **The DM reply the user sends by hand**: "Hey! Your code is MACHINE: 25% off for the first 50 buyers, through Jan 24.
  Here are the instructions: <Payhip link>".
- **The product** is a Claude Doc in the user's account (19 pages, "Auto-Post Machine"), sold as a watermarked PDF with a
  license line in every footer. Its look (navy and lime, gear + play button) is on the user's design canvas.
- **Open items**: the repo is public, so the whole machine can be read for free and both accounts are linked here (moving
  video hosting off GitHub so the repo can go private was suggested, not decided). GitHub may still serve old pre-Dec 16
  commits by exact link; the user asked GitHub Support to purge them. The first "How it really runs" reel (posted
  Dec 14) names the tools; the user may archive it. Never post or reuse the retired How it really runs reels.

## Auto-Post Machine promo (Instagram @factaday.ai)
- The product: "Auto-Post Machine", step-by-step instructions as a 19-page watermarked PDF on Payhip, **$19**; the link
  is in the bio, so captions say "Link in bio", never a URL. It covers: account setup; the daily loop (make, post,
  learn); picking a content style; the copy-paste build prompt with add-ons for different video types; making videos
  people watch to the end; scheduled runs that work on their own; a learning loop that checks views and improves the next
  videos; troubleshooting and account-safety rules; bonuses on clipping and promoting your own product. Buyers need a
  paid Claude plan (Pro or higher) and free Buffer and GitHub accounts. **The instructions include the entire skill files,
  ready to copy and paste into Claude**: every reel says so (`check` refuses one that doesn't).
- **The mix** (Dec 17, 2026): three of every four Instagram posts are fact copies (style `fact`); every fourth is a
  standalone reel, alternating `reveal` (one of our moving stories plays with its own sound, cut before the twist, then
  "Wait. Nobody made this." and the real queue/schedule as proof) and `hooks` or `sleep` (fast text over our videos; or
  "here's what runs while I sleep" with the real queue, schedule and report panels).
- The look: navy #0E1220, lime #C6F432, white text, Space Grotesk headings, Inter body; headline "AI makes your videos.
  AI posts them. Every day." `course_reel.py` and `toon_film.py endcard` draw it. Voices are smooth and natural (Gemini
  "Algieba", or Kokoro af_heart), never robotic.
- **Launch offer**: the first 50 buyers get 25% off (about $14.25) with code **MACHINE**, through **Jan 24, 2027**. People
  DM for the code and the user sends it by hand. The coupon is capped and expires, so the offer may be stated as is.
- **Call to action** (the caption's last line; record it as the `cta` feature):
  - Posts due on or before Jan 24, 2027 while `offer.active` is true: alternate post by post (the opposite of the last
    course post's `cta` in the ledger) between `offer`: "First 50 get 25% off. DM MACHINE for the code (ends Jan 24)"
    and `link_in_bio`: "Step-by-step instructions. Link in bio." Small wording changes are fine; the facts are not.
  - From Jan 25, 2027, or once the user sets `offer.active` false: never mention the discount or code again. Always
    `price_link`: "The complete instructions are $19. Link in bio."
  - DMs and sales aren't in Buffer: when the user reports them, store them with
    `python scripts/ledger.py update --post-id <id> --metrics '{"dms": n, "sales": n}'`.
- Label AI content: `isAiGenerated: true` on every course reel.

## Clip factory job (make the videos)
Goal: keep `factory.min_queue_days` × `clips_per_day` (3 × 2 = 6) block stories in `queue/` for TikTok, and enough fact
copies and standalone reels for Instagram.
1. `git pull --rebase origin main`; `export CLIPKIT_WORK=$HOME/rawcut-work`; check you can push
   (`git push --dry-run origin HEAD:main`); if refused, write the trace with the exact error and stop. Then
   `python scripts/ledger.py summary`.
2. **Always leave a trace**: before finishing, whatever happened (success, a full queue, or a failure at any step), write
   `log/factory_last.json` = `{"run_at": "<ISO time>", "need": n, "made": n, "fact_need": n, "fact_made": n,
   "course_need": n, "course_made": n, "step_failed": "<B1..B7, F1..F6, C1..C5 or null>", "error": "<exact error or
   null>", "note": "<anything worth knowing, e.g. short due, no time>"}` and commit and push it (with the videos).
3. Set up once: `pip install -q --break-system-packages pygame-ce numpy scipy imageio-ffmpeg soundfile sherpa-onnx
   kokoro-onnx==0.6.1 onnxruntime "tokenizers<1" huggingface_hub pillow opencv-python-headless`, then
   `python tools/toon_film.py setup` (gets Blender, about a minute; try twice). Keep kokoro-onnx pinned. If Blender can't
   be set up, make no videos that need it (no fallback), record the error, and still do the course reels (C).
4. Make, in this order: block stories (B), fact films (F), standalone reels (C). A failure in one doesn't stop the
   others: commit what's good and record the failed step. **Commit and push after each finished video**
   (`python scripts/privacy_scan.py` first), so a run that stops early loses nothing. **Start no new render after
   5:00 AM New York time** (the morning job starts at 6:07). Render one film at a time, never two side by side, and
   always in the background with a log; check the log with waits of a few minutes and don't end the run while a render
   is going (the workspace stops soon after). A stopped render continues when run again.

### Block stories (B)
B1. need = 6 − `queue_clips`, at most `block_story.max_per_run` (3). If need is 0, skip to F. **Which**: mostly `huss`;
    **a `short` is due** when neither of the last 2 stories in `stories3d/log.jsonl` was a `short`. Make it only if the
    run started before 1:00 AM New York time (a short needs about 2 hours: 90 min render, 25 min make), and then as
    story 1; otherwise make huss only and note "short due, no time". Never start a two-part series (`part` is paused).
B2. Learn first: the skill `.claude/skills/blocky-stories/SKILL.md` (the user's quality guide), `tools/BLOCK_STORY_PROMPT.txt`
    in full, the `## Block stories` section of `insights.md` (it overrides the prompt when it has data), the last 60
    lines of `stories3d/log.jsonl` (premises already used), and the docstring of `tools/toon_motion.py` (the JSON). One
    quick web search for this week's "in this town" / "everybody ___ except me" trends is welcome; never copy one.
B3. Write each story as `stories3d/<YYYY-MM-DD>/<NN>.json` (NN continues the day's numbering), copying the shape of
    `stories3d/motion-example.json` and `motion-example-2.json`. Every story a different premise and mood than the last
    few; the rule (and price) in the first line; a `short` has a named boy narrator, a `"mystery"` (the one simple
    question the viewer stays for) and passes the prompt's one-sentence test. The music stays quietly steady: no "music"
    marks. The voices are fixed in config (huss: the trend voice and the real "Huss. Huss. Huss." sound; short: the
    Chatterbox narrator in the timbre of `am_fenrir`, which downloads about 3 GB from Hugging Face on first use; if it
    can't load, the tool falls back to Kokoro: note it). Run the prompt's SELF-CHECK and `python tools/toon_motion.py
    check <file>` until there are no errors and no warnings (it makes the voice first, about a minute).
B4. Look: `python tools/toon_motion.py preview <file> --out $CLIPKIT_WORK/pv/<NN>` (about 3 minutes) and look at
    sheet.png (two pictures a second, in order). Fix the JSON and preview again until every item of "LOOK AT THE SHEET"
    in the prompt is right (unchanged scenes are kept, so a second preview is quick). At most 4 rounds.
B5. Render: `python tools/toon_motion.py render <file>` (about 2 minutes per second of film), then
    `python tools/toon_motion.py make <file> --out queue` (10-25 minutes; the video only appears in `queue/` when it's
    whole). While story 1 renders, write story 2 (no preview needed while waiting; preview it before its render).
B6. Check every new video: `python tools/video_qa.py <video> --out $CLIPKIT_WORK/qa/<NN>` and frames at 1 s, 25 %, 50 %,
    75 % and the last second (`-ss <t> -i <video> -frames:v 1 <png>` with the imageio ffmpeg). Look at them: headline
    readable and covering no head, faces visible, nobody floating, sunk in or walking through anyone, nothing black,
    the length right (huss 15-25 s, short 40-55 s). Go through the skill's final checklist. A broken video: delete it and
    its `.json`, fix the story and make it once more.
B7. Append one line per story to `stories3d/log.jsonl`: `{"date", "file", "title", "premise", "theme", "mood", "format",
    "duration", "video": "queue/<name>.mp4", "look": "toon3d", "motion": true}`, then
    `git add queue stories3d log && git commit -m "Factory: <title>" && git push origin HEAD:main`.

### Fact films for Instagram (F)
F1. need = ceil(0.75 × `min_queue_days` × `posts_per_day` of `course-autopost`) − `course_fact_clips` (= 5 − copies), at
    most `fact_video.max_per_run` (2; about 20 minutes each). If `course_fact_clips` is 2 or less, make one fact film
    before block story 2. If need is 0, skip to C.
F2. Learn first: `campaigns.json` → `facts` in full, `tools/FACT_VIDEO_PROMPT.txt` in full, the docstring of
    `tools/toon_film.py` (the JSON), and the last 60 lines of `facts/log.jsonl` (never repeat a fact or hook; rotate
    topics and moods).
F3. Research: per video a topic the log hasn't used lately and 3-4 candidate facts. Verify each on at least two reliable,
    independent pages opened in this run; keep only confirmed facts and take the most surprising and useful. The skill
    `.claude/skills/rawcut-video/SKILL.md` has the research and verifier subagent prompts (use subagents if the Agent
    tool is available).
F4. Write `facts/<YYYY-MM-DD>/<NN>.json` (copy the shape of `facts/2026-12-29/03.json`), with every claim and its sources
    in `facts`. `python tools/toon_film.py check <file>` until ok with no warnings. Then
    `python tools/toon_film.py stills <file> --out $CLIPKIT_WORK/stills/<NN>` and look at sheet.png: the hero big with its
    whole face and the right mood, every shot clearly different, nothing sunk in, cut off or behind the captions or badge,
    the claim readable. Fix and look again until right: the good render is slow.
F5. `python tools/toon_film.py render <file>` (1-3 minutes a shot), then `python tools/toon_film.py make <file> --out
    $CLIPKIT_WORK/facts_out` (the fact film never mentions the product), then `python tools/video_qa.py <video> --out
    $CLIPKIT_WORK/qa/<NN> --target <seconds>` and look at grid.jpg and hook.jpg. Fix and remake at most twice, else drop it.
    Then the Instagram copy: `python tools/toon_film.py endcard $CLIPKIT_WORK/facts_out/<video>.mp4 --out queue` and look
    at a frame from its last second.
F6. Append one line per queued copy to `facts/log.jsonl` (`{"date", "file", "video", "topic", "format", "look": "toon3d",
    "title", "hook", "facts": [claims], "mood", "shots"}`) and to `course/log.jsonl` (`"style": "fact"`, `"look": "fact"`,
    the hook, `"voice": null`), then commit and push the spec, both logs and the queue files.

### Standalone promo reels (C, while `course-autopost` is active)
C1. need = ceil(0.25 × `min_queue_days` × `posts_per_day`) (= 2) − `course_standalone_clips`, at most 2. If 0, skip to the
    trace. A full TikTok queue doesn't skip this.
C2. Learn first: `campaigns.json` → `course-autopost` in full, `## Course reels` in insights.md, the last 30 lines of
    `course/log.jsonl`. Make the kind the last standalone reel in the log wasn't (`reveal` ↔ `hooks`/`sleep`; rotate hooks
    and sleep). Write a new first-person hook every time, short and bold ("I haven't uploaded a video by hand in
    weeks", "Here's what runs while I sleep."); never reuse one from the log.
C3. Write `course/<YYYY-MM-DD>/<NN>.json` (scene types in the docstring of `tools/course_reel.py`; patterns:
    `course/2026-12-14/02.json` for hooks, `course/2026-12-15/04.json` for reveal), using only videos from
    `python tools/course_reel.py examples`.
    - `hooks`: the hook over an example, then our 2 content types (story animations, fact films) as labelled example
      scenes, "You pick the content type. Claude builds the machine.", one or two of the queue/schedule/report panels,
      the skill-files line on screen, the end card. 15-30 s.
    - `sleep`: "Here's what runs while I sleep", the queue, schedule and report panels in that order (a report `lesson`
      must be a line insights.md states), 1-2 example scenes, the skill-files line, the end card. 15-30 s.
    - `reveal`: scene 1 `story` = one of our moving stories never used in an earlier reveal (`start` 0, cut before the
      twist: a huss at its last "Except me", 10-14 s in), scene 2 `reveal` at the cut ("Wait. *Nobody* made this." with a
      spoken `say` in new words that AI wrote, animated, voiced and posted it), then `queue` and/or `schedule` with short
      spoken lines, a `text` scene with the skill-files line spoken, and `end`. 25-45 s.
    No price, code, offer or link on screen (queued reels would go stale). Any number on screen comes from the panels,
    which read our real data; never type one in.
C4. `python tools/course_reel.py check <file>` until no errors or warnings, `python tools/course_reel.py stills <file>
    --out $CLIPKIT_WORK/stills/c<NN>` and look, then `python tools/course_reel.py make <file> --out queue` (under a
    minute). Check frames at 1 s, 25 %, 50 %, 75 % and the last second: text readable and not cut off, the hook in the
    first second, nothing black, the end card at the end, 12-60 s. A broken reel: delete it and its `.json`, fix, remake.
C5. Append one line per reel to `course/log.jsonl` (`{"date", "file", "style", "look": "<blocky|story>", "title", "hook",
    "voice": "<the sidecar's voice>", "duration", "video"}`), commit and push.
Final message: what was made (title, format, length), what failed and why, and the queue totals with days covered.

## Morning job (schedule today's posts)
1. `git pull --rebase origin main`. Read `config.json`, `campaigns.json` and `insights.md`.
2. List `queue/*.mp4`, oldest first (by file name). If there are none, stop and say so.
3. Pick today's posts:
   - A video's sidecar (`queue/<same name>.json`) names a `campaign`. If the sidecar or campaign is missing or the
     campaign isn't `active`, don't post it: leave it and list it as "needs a campaign". Respect the campaign's
     `platforms`, `min_seconds` and `max_seconds`.
   - **High-quality looks only**: post a block story only if its sidecar has `"motion": true`, and a fact copy only if
     its `fact_look` is `toon3d`; a standalone reel only if its style is `reveal`, `hooks` or `sleep`. Move anything else
     in `queue/` to `queue_paused/` with its `.json` and say so in the summary. Never post `kind: "stream"`.
   - **TikTok**: block stories, oldest first, `clips_per_day` (2) a day, one per slot, at least 2 hours apart. Never
     post a Part 2 before its Part 1 (same `series`) has gone out or is in an earlier slot. Fact videos never post on
     TikTok (any `facts`-campaign video in `queue/` goes to `queue_paused/`).
   - **Instagram `instagram_course`** (while `course-autopost` is active): `posts_per_day` (2) a day. If fewer than 3 of the
     last 3 course posts in the ledger (feature `style`) were `fact`, post the oldest fact copy; otherwise post the oldest
     standalone reel. If the kind that's due isn't queued, post what is.
4. For each picked video: `python scripts/prepare_clip.py queue/<file>.mp4`. It moves the video to `media/<date>/` and
   prints `raw_url`, `title`, `transcript`, `ai_generated` and `warnings`. If it fails, leave the video and report it.
   Then `git add -A && git commit -m "Stage clips <date>" && git push origin HEAD:main`.
5. `python scripts/next_slots.py --count <n>` gives the next free times per platform. Call Buffer `list_posts`
   (status `scheduled`, per channel) first and skip a channel that would go over `max_scheduled_per_channel`.
6. Create one Buffer post per video and channel with `create_post`: the `channelId` from config,
   `schedulingType: "automatic"`, `mode: "customScheduled"`, `dueAt` from step 5,
   `assets: [{"video": {"url": "<raw_url>"}}]`, plus `saveToDraft: true` when `test_mode` is true.
   - TikTok: `text` = the TikTok caption, `metadata.tiktok.isAiGenerated` = `ai_generated` (true for stories). Leave the
     "Your brand" label off (`isBrandOrganic` false; the user's call, Dec 19, 2026).
   - Course Instagram: `text` = the course caption, `metadata.instagram = {"type": "reel", "shouldShareToFeed": true,
     "isAiGenerated": true}`.
   - If YouTube is ever connected again: `metadata.youtube = {"title": "<title>", "categoryId":
     "<config.youtube_category_id>", "privacy": "public", "madeForKids": false, "isAiGenerated": <ai_generated>, "type":
     "short"}`, and only the day's first 2 videos (Buffer allows 2 scheduled YouTube posts a day).
7. Record every post, successful or not: `python scripts/ledger.py add --platform <p> --post-id <id> --due-at <dueAt>
   --media <media path> --campaign <key> --title "<title>" --tags "<hashtags used>" --status <scheduled|draft|error>
   [--error "..."] --features '<json>'`, with the features from the sidecar:
   - block stories: `{"format", "part": <1|2|null>, "theme", "mood", "seconds", "words", "beats", "post_time": "HH:MM",
     "caption_style": "<teaser|question>", "cliffhanger": <bool>, "motion": <bool>}`;
   - course posts: `{"style": "<fact|reveal|hooks|sleep>", "fact_look": "<toon3d, fact copies only>", "format": "promo",
     "look": "<fact|story|blocky>", "hook", "seconds", "post_time": "HH:MM", "cta": "<offer|link_in_bio|price_link>"}`.
8. `git add -A && git commit -m "Log posts <date>" && git push origin HEAD:main`. Never retry a failed Buffer call more
   than once: log it and move on.
Final message: what was scheduled (platform, time, title), anything skipped and why, and the queue left
(`python scripts/ledger.py summary`).

### Caption rules
- Read `insights.md` first and apply its lessons about hooks and captions. Line 1 is the hook: a bold, concrete detail
  stated flatly, or a question that makes the viewer stay. Never spoil the ending or twist, never say a story is true,
  never mock anyone, no politics or rage bait. Different wording on every post. At most 2 emojis. No engagement bait
  ("comment YES", "like for part 2"), never #fyp, #foryou or #viral, and nothing in a campaign's `avoid` list.
- Hashtags: 4-5, lowercase, from the campaign's `hashtags` bank: all of `always`, 1-2 rotated `core` tags, and 1
  `by_topic` tag that fits; follow insights.md where it names better or worse tags.
- **Block stories (TikTok)**: ONE hook line under 60 characters, alternating `teaser` (the rule or the stakes, ideally the
  headline: "Everybody copies Leo's homework. Except me 📚") and `question` ("Would you touch the water?"); the sidecar's
  `caption_hint` is a starting idea. A Part 2 starts with "Part 2:". Then the hashtags (`#storytime`, `#inthistown`, a
  rotated `core` tag, and the sidecar's `topic_tag`, `#huss` for huss). **The very last line** (the user's call, Dec 19,
  2026) is "Want to know how this is made? Full instructions in bio." (small changes are fine: "How this channel runs
  itself: full instructions in bio."), always "in bio", never "course", a URL, price, code or the product name. Never
  #roblox or the word Roblox: these are our own animations.
- **Course posts (Instagram)**: follow the wording rules above and the campaign's `caption_rules`.
  - Fact copies: line 1 = the fact's hook in new words (a tease or a question, never the answer), line 2 = "Made and
    posted by AI, start to finish." (vary it), then the hashtags (`#aiautomation`, `#didyouknow`, a rotated `core` tag,
    one `facts` tag for the topic), then the call to action.
  - Reveal reels: line 1 = the story's own hook, line 2 = the turn in new words ("Nobody made this by hand. AI wrote,
    animated, voiced and posted it."), then a pitch line, the hashtags, the call to action.
  - Hooks and sleep reels: line 1 = the hook (under 80 characters), then 1-2 short pitch lines (AI makes your videos and
    posts them every day: story animations, fact films), the hashtags (`#aiautomation`, 2 rotated `core` tags and the
    style's `by_topic` tag), the call to action.
  - The very last line is always the call to action ("Auto-Post Machine promo"); never a URL.

## Evening job (daily report)
1. `git pull --rebase origin main`. `python scripts/ledger.py pending` lists posts whose time has passed; for each, Buffer
   `get_post`, then `python scripts/ledger.py update --post-id <id> --status <sent|error> [--link <url>] [--error "..."]`
   (the post's public link if the response has one, else the channel's profile URL, noting the exact link needs copying).
2. Views: one Buffer `execute_query` for the posts sent in the last 7 days:
   `query { posts(first: 100, input: {organizationId: "6ad639a2de0f08ea4b18d4a9", filter: {status: [sent], dueAt: {start:
   "<7 days ago, ISO>", end: "<now, ISO>"}}}) { edges { node { id metrics { type value } } } } }` (or `list_posts` with
   `includeMetrics: true`). For each post in the ledger store every metric: `python scripts/ledger.py update --post-id
   <id> --metrics '{"views": n, "likes": n, ...}'` (metric `type` names as keys; views fall back to plays/impressions).
   Then `python scripts/ledger.py stats`, `python scripts/ledger.py summary`, and `list_posts` (scheduled) for tomorrow.
3. **Rawcut email** (plain text, Gmail connector, to the recipient in the run prompt). Subject
   `Rawcut daily: <n> live, <views> views this week` (add `[TEST MODE]` when test_mode is true). Sections: Today's posts
   (platform, title, link); Views (last 7 days: total and the top 3; progress toward TikTok Creator Rewards, 10,000
   followers and 100,000 views in 30 days, if Buffer reports followers); Problems (failed posts with Buffer's error,
   videos needing a campaign, and the factory's `step_failed`/`error`/`note` from `log/factory_last.json`); Queue (videos
   left and days covered; say so if under 2); Tomorrow (scheduled posts). Course posts get their own email.
4. **Auto-Post Machine email** (every evening while `course-autopost` is active, even with no post today: then say why).
   Subject `Auto-Post Machine daily: <n> posted today, <views> views this week`. Sections: Posted today (time, hook,
   style and look, CTA, status, link); How they did (every metric Buffer returned, or "no numbers yet"; early numbers
   are early); Last 7 days (posts, total views, the best post, and views and interaction rate by CTA and by look, with
   the post counts; "too early" under 3 posts a bucket; never estimates of sales or income); DMs and sales (repeat any
   the user reported; one line reminding them that telling Claude the numbers lets the comparison use them); Offer
   ("Launch offer runs through Jan 24, 2027 (<n> days left)"; from Jan 25 "Offer ended; captions now say $19 / Link in
   bio", and on Jan 25 remind the user to update the Instagram bio and link title); Tomorrow (the scheduled post and
   course videos left, `course_queue_clips`, `course_days_left`; flag under 2 days); Problems.
5. **Learn**: `python scripts/ledger.py learn --kind blockstory`. When it says `"enough_data": true`, rewrite the
   `## Block stories` section of `insights.md` (12 lines or fewer, other sections untouched): what wins and loses by
   format, theme, mood, length, words, posting time, caption style, cliffhanger, motion and hashtag (watched % first: it
   decides whether TikTok pushes a video), with average views, watched %, interaction rate and post counts (ignore
   buckets under 3 posts), then 3-5 concrete rules for the factory. Then `python scripts/ledger.py learn --kind course`
   and the same for `## Course reels` (8 lines or fewer, by look, style, length, posting time and cta, with DMs and
   sales where reported; 2-3 rules). Only state what the numbers show. Add one line per section to the emails: the
   biggest lesson so far.
6. Cleanup: `python scripts/cleanup.py` deletes videos whose posts all finished more than `cleanup_after_days` ago.
   **On the first Sunday of each month**, refresh each active campaign's `hashtags` bank in `campaigns.json` (search
   this month's popular TikTok and Instagram tags in the niche; add clearly relevant ones, drop ones insights.md shows
   doing badly, keep `always` and `avoid`, update `researched`). **Every Sunday, as the very last step**, run
   `bash scripts/squash_history.sh` (it commits, pushes, then replaces the git history with one commit so deleted videos
   stop taking space; without it the repo grows about 1 GB a week). If it fails, put the error in the final message; if
   it prints a NOTE about `claude/*` branches, put that line in the email so the user can delete them. Other days just
   commit and push to `main`.

## Never
- Never post a video that isn't in `queue/`, has no active campaign, or is in a retired look.
- Never delete or move anything in `media/` except through `scripts/cleanup.py` (scheduled posts depend on those links),
  and never delete `assets/`.
- Never commit anything from `$CLIPKIT_WORK` (finished videos written to `queue/` are the exception).
- This repo is public. Never put API keys, emails, tokens, the user's name, computer paths (`C:\Users\<name>`,
  `/Users/<name>`, OneDrive folders), town or any other personal detail into any file, commit message, log, caption or
  spec; use placeholders like `~`. **Before every commit and push**, run `python scripts/privacy_scan.py`; if it exits 1,
  remove every finding (never copy one into a commit, trace or log) and run it again. Never write the private search
  terms (the user's name, email...) into the repo, not even into the scanner or a test; they live only in the
  environment and the audit's private settings. The twice-daily privacy audit checks every branch.
- Never push to a `claude/` branch (old branches keep old files public; only the user can delete them, on GitHub).
- Never present a story as true, as a real Reddit post or as about a real person. Block stories are original fiction
  with original characters: never name or tag Roblox, never use real people, brands, games, songs or known characters.
  Kid-safe: spooky is fine; gore, romance beyond a crush, bullying for laughs, self-harm and real tragedies are not.
- Fact films: every fact verified on two reliable pages in the same run; no medical, legal or financial advice; no
  politics, religion, wars, disasters or real tragedies; never mention the product in the film itself.
- Never post anything but `course-autopost` reels to `instagram_course`, and never a course reel anywhere else.
- Never delete or move files on the user's computer. Never make, post or submit GTA or other streamer clips (retired
  Dec 16, 2026).
