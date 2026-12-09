# Rawcut Media: automated posting (instructions for Claude)

This repo runs the Rawcut Media accounts. Since Dec 6, 2026 (the user's call) the content is
**blocky 3D storyline videos** (campaign `block-stories`): original "In this town..." stories with
toy-like blocky characters, a fast narrator, one-word pop captions, a pinned hook headline and a twist,
the format that is exploding on TikTok and Reels. Since Dec 9 (the user asked for more entertaining
videos after the 2-minute stories held viewers only 13-18 s) they come in three formats: `huss`
(15-30 s "everybody... except me" trend shorts), `short` (45-75 s high-stakes rule stories) and
`part` (two-part series, 40-70 s each). The clip factory writes the stories (`tools/BLOCK_STORY_PROMPT.txt`)
and renders them entirely in the cloud with `tools/block_story.py`; the morning job posts them.
Earlier formats are paused: physics-simulation races (`sim-battles`, paused Dec 6; the sim rules
below only apply if it is turned back on), scary stories, Clix GTA clips. Scheduled Claude
runs (the "clip factory job", the "morning job" and the "evening job") follow this file exactly. They run unattended: don't ask questions, make the safe
choice, and report what you did in the final message and the email.

## Fixed facts
- Buffer organization: "My organization", id `6ad639a2de0f08ea4b18d4a9` (Free plan).
- Channel IDs are in `config.json` → `buffer.channels`. Platforms with `null` are not connected; skip them.
  - TikTok `@mediarawcut`, YouTube "Raw Cut Media". Instagram not connected yet.
- Timezone: `America/New_York`. Every `dueAt` must carry the correct offset (EDT -04:00 / EST -05:00);
  `scripts/next_slots.py` already does this.
- Buffer Free plan: max 10 scheduled posts per channel. Never go over `max_scheduled_per_channel`.
- Media must be a public direct link. Files under `media/` are served at
  `https://raw.githubusercontent.com/rawcutsmedia/rawcut-clips/main/<path>`.
  **Always commit and push to `main`** (`git push origin HEAD:main`), never a `claude/` branch,
  or the links won't exist.
- `config.json` → `test_mode: true` means: create Buffer posts as **drafts** (`saveToDraft: true`)
  instead of scheduling them. Never change `test_mode` yourself.
- `block-stories` (not paid; no #ad; `kind: "blockstory"`) is the **active** campaign since Dec 6,
  2026. The clip factory job writes and renders the videos and the morning job posts them on TikTok
  and YouTube Shorts (`clips_per_day` = 4). Nothing needs the user's laptop. The 8 old-style
  2-minute stories made before Dec 9 are parked in `queue_paused/` (not posted).
- `sim-battles` (`kind: "sim"`) is **paused** since Dec 6, 2026 (`active: false`); its finished
  videos are parked in `queue_paused/`. The sim steps below only apply if the user turns it back on.
- `scary-stories` (not paid; no #ad) is **paused** since Nov 17, 2026 (`paused: true`); its
  finished videos are parked in `queue_paused/`. `boxabl` is retired (`active: false`).
- GTA VI streamer campaigns (from contentrewards.com) are `gta6-<streamer>` entries with
  `kind: "stream"` and `paid: true`; `gta6-template` shows the fields. `gta6-clix` (Clix GTA VI
  marathon pool) is **paused** since Nov 27, 2026 (`active: false`). The GTA clip job below only
  applies while a `gta6-*` campaign is active. The morning job never posts stream clips.
- Background gameplay lives in `assets/gameplay/` with credits in `assets/gameplay/credits.json`.
  It's free-to-use footage that requires credit. Never delete it.

## Clip factory job (make the videos)
Goal: keep at least `factory.min_queue_days` × `clips_per_day` videos in `queue/` (3 × 4 = 12).
1. `git pull --rebase origin main`, then `python scripts/ledger.py summary`. need = target −
   `queue_clips`, at most `block_story.max_per_run` (6) for block stories (renders take ~8 min each)
   or `factory.max_clips_per_run` for sims. If need is 0, stop and say "Queue is full" (for sims:
   still do S2 and make the game-day videos for the next 2 days first).
   **Always leave a trace:** before finishing, whatever happened (success, "Queue is full", or a
   failure at any step), write `log/factory_last.json` = `{"run_at": "<ISO time>", "need": n, "made": n,
   "step_failed": "<B1..B8 or null>", "error": "<the exact error text or null>"}` and commit and push it
   (with the videos when there are any). A failed run must still push this file so the problem can be
   seen and fixed.
2. If `block-stories` is active, make block stories (steps B1–B8). Otherwise, if `sim-battles` is
   active, make simulations (steps S1–S5). Otherwise, if `scary-stories` is active and not paused,
   follow "Story factory" below. If none, stop and say "No active campaign to make videos for."

### Block story factory (while `block-stories` is active)
B1. Set up: `pip install -q --break-system-packages moderngl glcontext pygame-ce numpy scipy
    imageio-ffmpeg soundfile sherpa-onnx kokoro-onnx==0.6.1`, then (the renderer needs Mesa's EGL, which a
    fresh workspace lacks) `ldconfig -p | grep -q libEGL.so.1 || (apt-get update -qq && apt-get install -y -qq
    libegl1 libegl-mesa0 libgl1-mesa-dri)` (with `sudo` if not root), and `export CLIPKIT_WORK=$HOME/rawcut-work`.
    (sherpa-onnx is the speech recogniser that checks every narrated line and re-records slurred ones;
    its model downloads from GitHub once.)
    The renderer draws with the workspace's software OpenGL (Mesa llvmpipe, no GPU). Check it with
    `python tools/block_story.py doctor` (it tests OpenGL, the voice and ffmpeg, and prints what's
    wrong). If it reports a problem, try its suggested fix once; if it still fails, record the exact
    error in `log/factory_last.json` (see above), push, and stop. The narrator voice downloads from GitHub on first use (keep kokoro-onnx pinned).
B2. Learn first: read `tools/BLOCK_STORY_PROMPT.txt` (the writing rules, WHAT WINS, the formats and
    the JSON format) in full, the `## Block stories` section of `insights.md` (what gets views; it
    overrides the prompt when it has data), and the last 60 lines of `stories3d/log.jsonl` (premises
    already used). One quick web search for this week's viral "in this town" / storytime animation
    trends is welcome for inspiration (a new "everybody ___ except me" twist, a seasonal hook); never
    copy one. Pick the format mix for `need` stories: about half `huss`, at least one `short`, and when
    need is 3 or more one two-part series (`part` 1 + `part` 2, both written and rendered this run,
    Part 1 first). If insights show one format clearly winning (watched % and views, 3+ posts), shift
    up to two thirds of the run to it. A Part 2 of one of our own recent posts that got the most views
    or likes is always a good pick (it needs only one file: `part` 2 with a one-line recap, the same
    `series` and `"part1_posted": "<date> <TikTok link>"` from the ledger).
B3. Write `need` new stories as `stories3d/<YYYY-MM-DD>/<NN>.json` (NN continues the day's
    numbering). Every story a different premise and mood than the last few in the log, following the
    prompt's shape for its format (rule and price in the first line, a pinned `headline`, a named boy
    narrator for short/part: the narrator voice is fixed, `am_adam`, the closest match to the sample
    the user picked, with the slower, emphasized delivery he asked for on Dec 7; huss shorts instead
    get the trend's own voice and cadence automatically (Dec 9, the user: the slow voice sounded robotic
    there): the same voice sped up 1.33x with the pitch rising, fast and deadpan, and each "Huss. Huss.
    Huss." beat plays the trend's real huss sound the user supplied (`assets/sfx/huss.json`, one breathy
    trio per beat, on the beat, with the music silent under it) (`config.json` → `block_story.profiles.huss`; don't change
    either); a new turn every few
    beats, a twist from a planted detail, a sting or cliffhanger). Run the prompt's self-check and
    `python tools/block_story.py check <file>` until there are no errors or warnings.
B4. Physics first: `python tools/block_story.py physics <file>` (seconds). The renderer itself puts
    feet on real surfaces, spaces people out (arms included), keeps crowds off furniture, walls and the
    named cast, and adds a chair under anyone written as sitting on nothing; `auto_fixed` lists those.
    `fix_in_json` lists what only the story can fix: someone standing in the lava, nothing to stand on,
    people who still overlap, crowd members left out for lack of space. Fix the JSON (move them onto a
    prop, add a prop under them, a smaller crowd or a more open spot) until it prints `"ok": true`.
    Then look before rendering: `python tools/block_story.py stills <file> --no-voice --res 360 --out
    $CLIPKIT_WORK/stills/<NN>` writes one picture per shot (it also swaps shots that would show a
    blank wall). Put them on one contact sheet (pygame or ffmpeg hstack/vstack) and look at it. Fix
    the JSON where someone is missing or hidden, floats, sinks into something or overlaps someone, the
    wrong set shows, or a shot is dull, then check again.
B5. Render: `python tools/block_story.py make <file> --out queue` (about 2 minutes for a huss short,
    5 for a 60-second story; prints JSON with the video path and duration). Render a series' Part 1
    before its Part 2 so the file names keep them in posting order. Run them one after another in the
    background with a single command and a log file, and check the log every few minutes (never a
    foreground sleep).
B6. Quality check every new video: frames at 1 s, 25 %, 50 %, 75 % and the last second
    (`-ss <t> -i <video> -frames:v 1 <png>` with the imageio ffmpeg) and look at them: caption word
    readable, characters visible and standing on something (no floating, no overlapping bodies), nothing
    black or blank, the headline readable at the top, the duration right for its format (huss 12-35 s,
    short and part 40-80 s, never over 95 s). Delete a broken video
    and its `.json`, fix the story and render it once more.
B7. Append one line per story to `stories3d/log.jsonl`: `{"date": "...", "file": "...", "title": "...",
    "premise": "...", "theme": "...", "mood": "...", "format": "...", "duration": n, "video": "queue/<name>.mp4"}`.
B8. `git add queue stories3d && git commit -m "Factory: <n> block stories" && git push origin HEAD:main`.
    Final message: stories added (title, mood, length) and the queue total with days covered.

### Simulation factory (only while `sim-battles` is active)

S1. Set up: `pip install -q pygame-ce numpy imageio-ffmpeg pymunk`.
S2. Learn first: read the `## Simulations` section of `insights.md`. **Current topics are what
    get views** (Nov 28: the two posted on game day got 1,741 and 461 views; evergreen matchups got
    0–281). Every run, also web-search what's in the news this week and keep 4–6 non-game topical
    matchups active in `sims/matchups.json` (with an `until` date): politicians making headlines
    (a balanced pack, never just one party), big releases and premieres, awards shows, viral
    debates, big tech news. Retire ones whose moment has passed. Verify every fact on a news page.
    Also web-search the biggest games of the next 3 days (NFL, college football and
    basketball, NBA, big soccer matches; also big game launches and holidays) and add each one not
    yet in `sims/matchups.json` as a game-day matchup: `event_date` (YYYY-MM-DD, local),
    `kickoff` (HH:MM, local), team names and colors, `tag` (e.g. `#nfl`), `priority` 3, following
    its `_how_to_use` rules. Only add games a schedule page confirms (who plays, the date, the time).
    Aim for 3–5 games a day when the schedule has them; prefer the most-watched ones.
S3. Make them: `python tools/sim_maker.py auto --count <need>` (about 30 s each). It makes one video
    for each game in the next 2 days first, then the least recently used evergreen matchups,
    alternating categories. Formats cycle race, battle, race, escape, so about half are
    **obstacle-course ball races** (`tools/race_sim.py`, the user's pick on Nov 30: a pack of flag or
    team-colour balls through pegs, ramps, spinners, funnels, bumpers and sliders, first across the
    finish wins; 2-3 sides become team races with several balls each). Race packs (`country-race`,
    `nfl-race`, `nba-race`, `fast-food-race`, `video-game-race`) draw 8 sides from a pool each time. When insights say a format
    or category wins, make up to half of them on purpose with
    `python tools/sim_maker.py make --matchup <id> --format <race|battle|escape>`.
    Never choose, re-roll or edit a seed to get a particular winner: the physics decides.
S4. Quality check every new video: frames at 1 s, at half of the sidecar's `winner_at`, and at
    `winner_at` + 1.5 s (`-ss <t> -i <video> -frames:v 1 <png>` with the imageio ffmpeg), and look
    at them: title and question readable, balls and their names visible in the arena, winner card
    readable. Delete a broken video and its `.json` and make a replacement.
S5. `git add queue sims && git commit -m "Factory: <n> sims" && git push origin HEAD:main`.
    Final message: videos added (title, format, length) and the queue total with days covered.

### Story factory (only while `scary-stories` is active and not paused)
2. Set up: `pip install -q kokoro-onnx==0.6.1 soundfile piper-tts imageio-ffmpeg numpy pillow` and
   `export CLIPKIT_WORK=$HOME/rawcut-work`. The narrator voice (Kokoro, set in `config.json` → `story`) downloads from GitHub on first use.
   Keep kokoro-onnx pinned to 0.6.1: story_maker uses its word timings.
3. Read `tools/STORY_PROMPT.txt` (the writing rules), `insights.md` (what gets views), and the last
   60 lines of `stories/log.jsonl` (premises already used).
4. Write `need` new stories as `stories/<YYYY-MM-DD>/<NN>.json`, following STORY_PROMPT exactly:
   - original fiction, 160–210 words, an 8–16 word hook title, and a final line of 2–8 words;
   - thrilling, not just creepy: a frightening first line, something worse every few sentences,
     every paragraph ending on a pull, and a twist built on a detail planted early;
   - every story a different theme and premise, none repeating the log.
   Then run STORY_PROMPT's self-check on each one and rewrite it until every answer is yes. Also
   rewrite it if it is under 160 words, gives the twist away in the title, or breaks a content rule.
5. Render each story:
   `python tools/story_maker.py make stories/<date>/<NN>.json --out queue` (about 1.5 minutes each;
   run them in the background with a single command when there are several). It prints JSON with
   the duration. Append one line per story to `stories/log.jsonl`:
   `{"date": "...", "file": "...", "title": "...", "premise": "...", "theme": "...", "duration": n}`.
6. Quality check every new video: grab frames at 2 s and at the midpoint with the imageio ffmpeg
   (`-ss <t> -i <video> -frames:v 1 <png>`) and look at them. The title card must be readable at
   2 s, captions centered mid-video, gameplay visible. Delete a video and its `.json` if it's broken
   or under 61 s, and write a longer replacement.
7. `git add queue stories && git commit -m "Factory: <n> stories" && git push origin HEAD:main`.
8. Final message: stories added (title, length, theme) and the queue total with days covered.

## Morning job (schedule today's posts)
1. `git pull --rebase origin main`.
2. Read `config.json` and `campaigns.json`.
3. List `queue/*.mp4`, oldest first (by filename). If there are none, stop and say so. If the
   `scary-stories` campaign has `paused: true` and there is nothing else to post, stop and say only
   "Stories are paused; nothing to post."
4. Work out which clips are allowed, up to `clips_per_day` (currently 4, so one clip per slot;
   every clip goes to every connected platform in its campaign's `platforms`). **Skip GTA stream
   clips** (sidecar `kind: "stream"`): the GTA clip job posts those in the evening.
   - The clip's sidecar `queue/<same name>.json` names a `campaign`. If the sidecar or the campaign
     is missing, or the campaign isn't `active`, **don't post it**. Leave it in the queue and list it
     as "needs a campaign" in your summary.
   - Respect the campaign's `platforms`, `min_seconds` and `max_seconds`.
   - **Game-day sims first.** A sim whose sidecar `post_on` is today goes out about 2 hours before
     its `kickoff` (a custom `dueAt`, not a slot; if that's under 15 minutes from now, 15 minutes
     from now). Leave sims whose `post_on` is later in the queue: they wait for their day. Move sims
     whose `post_on` has passed to `queue_paused/` with their `.json` (an old game is no use). Fill
     the remaining slots with evergreen sims (no `post_on`), oldest first, and keep every TikTok post
     at least 45 minutes from the next. YouTube's 2 a day go to the day's game-day videos first.
   - **Block stories** (`kind: "blockstory"`): oldest first, one per slot from `next_slots.py`, every
     TikTok post at least 2 hours from the next. YouTube's 2 a day go to the day's first 2 stories.
     Never post a Part 2 (sidecar `part: 2`) before its Part 1 (same `series`) has gone out or is in an
     earlier slot the same day (a sequel to an older post names it in the sidecar's `part1_posted`).
     YouTube only gets a Part 2 if its Part 1 went to YouTube; otherwise its YouTube slot goes to the
     next story.
5. Voiceover: only when `config.voiceover.enabled` is true **and** the campaign's `voiceover_allowed`
   is true. Write a spoken hook of 12 words or fewer that teases the clip without spoiling it.
   (Story videos already have narration; their campaign doesn't allow an extra voiceover.)
6. For each allowed clip run
   `python scripts/prepare_clip.py queue/<file>.mp4 [--voiceover-text "<hook>"]`.
   It moves the clip to `media/<date>/` and prints JSON with `raw_url`, `title`, `transcript`,
   `ai_generated`, `credit` and `warnings`. If it fails, leave the clip and report the error.
7. `git add -A && git commit -m "Stage clips <date>" && git push origin HEAD:main`.
   Optionally check `curl -sI <raw_url>` for HTTP 200. If the network blocks it, carry on.
8. `python scripts/next_slots.py --count <number of clips>` gives the next free times per platform.
9. Before creating posts, call Buffer `list_posts` (organizationId above, status `scheduled`,
   per channel). Skip a platform if it would exceed `max_scheduled_per_channel`.
10. For each clip and each connected platform in the campaign's `platforms`, create one Buffer post
    with `create_post`:
    - `channelId` from config, `schedulingType: "automatic"`, `mode: "customScheduled"`,
      `dueAt` from step 8, `assets: [{"video": {"url": "<raw_url>"}}]`,
      plus `saveToDraft: true` when `test_mode` is true.
    - TikTok: `text` = TikTok caption; `metadata.tiktok.isAiGenerated` = the `ai_generated` value.
    - YouTube: `text` = description; `metadata.youtube` =
      `{"title": "<YouTube title>", "categoryId": "<config.youtube_category_id>", "privacy": "public",
      "madeForKids": false, "isAiGenerated": <ai_generated>, "type": "short"}` (Buffer requires
      `type`). Buffer allows only **2 scheduled YouTube posts per day**: give YouTube the day's
      first 2 clips only and don't try more (it fails with "Limit reached").
    - Instagram (once connected): `metadata.instagram = {"type": "reel", "shouldShareToFeed": true,
      "isAiGenerated": <ai_generated>}`.
11. Record every post, successful or failed:
    `python scripts/ledger.py add --platform <p> --post-id <id> --due-at <dueAt> --media <media_path>
    --campaign <key> --title "<title>" --tags "<the hashtags used, space-separated>"
    --status <scheduled|draft|error> [--error "..."]`.
    For simulation videos also add, from the sidecar, `--features '{"format": "<race|battle|escape>",
    "category": "<category>", "matchup": "<matchup>", "sides": <number of sides>, "seconds":
    <duration>, "post_time": "<HH:MM>", "caption_style": "<question|take>", "game_day": <true if
    the sidecar has post_on, else false>}'` so the evening job can
    learn what wins. For block stories add, from the sidecar, `--features '{"format": "<huss|short|part>",
    "part": <1|2|null>, "theme": "<theme>", "mood": "<mood>", "seconds": <duration>, "words": <words>,
    "beats": <beats>, "post_time": "<HH:MM>", "caption_style": "<teaser|question>",
    "cliffhanger": <true if the story ends on an open question>}'`.
12. `git add -A && git commit -m "Log posts <date>" && git push origin HEAD:main`.
13. Final message: what was scheduled (platform, time, title), anything skipped and why, and how
    many clips are left in `queue/` (`python scripts/ledger.py summary`).

### Caption rules
- If `insights.md` exists, read it first and apply its lessons about hooks, titles and topics.
- Line 1 is the hook, and a bold hook beats a descriptive one. Use one of two forms:
  - the most unsettling concrete detail, stated flatly ("The footage shows an empty porch.");
  - a question that makes the viewer stay ("Would you have opened the door?").
  Never give away the ending. Never claim a story is true or that it came from Reddit or a real
  person. Never mock anyone, never use politics or rage bait about groups of people.
  Use different wording on each platform; never paste the same caption twice.
- Use the clip's `title` and `transcript` for context. If prepare_clip printed a `credit`, end the
  caption (TikTok) or description (YouTube) with it exactly as given. The gameplay license requires
  this.
- Paid campaigns (`paid: true`) must include **#ad** and every item in `required_text` and
  `required_mentions`, word for word. Unpaid campaigns never use #ad.
- Follow every item in the campaign's `caption_rules`.
- Hashtags: 4–5 per post, all lowercase, picked from the campaign's `hashtags` bank in
  `campaigns.json`:
  - all of `always`;
  - 1–2 from `core`, rotated so clips in a row don't repeat the same set;
  - 1 from `by_topic` that matches what the clip is about.
  - YouTube also gets everything in `youtube_only` (`#shorts`).
  - Never use anything in `avoid`.
  - If `insights.md` names hashtags that do better or worse, follow it.
  - Campaigns without a `hashtags` bank: 3–5 relevant niche hashtags. Never #fyp, #foryou or #viral.
- At most 2 emojis. No engagement bait ("comment YES", "like for part 2").
- TikTok caption: under 150 characters before the credit and hashtags. Hashtags go at the end.
- YouTube title: 90 characters max, with no hashtags in it. For stories, use a punchy version of the
  story title. YouTube description: 1–2 lines, then the credit, then the hashtags in this order:
  `#ad` first for paid campaigns only, then the campaign's `always` tags, a `core` tag, the rest,
  and `#shorts` last.
- Simulation videos (`kind: "sim"`): short and made for picking a side. TikTok caption = one line
  of 8 words or fewer that names the sides and invites a pick, then the hashtags. Alternate two
  styles and record which one in the features: `question` ("GTA 6 or GTA 5, who's your pick?") and
  `take` ("Pineapple on pizza is about to be settled 🍍"). Game-day sims name the game and when
  ("Chiefs or Rams tonight, who's your pick? 🏈"). Political sims stay neutral and playful
  ("8 names, one finish line. Who's your pick? 🏁"), never "who will win" an election, never a
  dig at a person or party. Never reveal the winner, never claim the
  result is rigged, predicted or "scientific", and keep it a friendly rivalry (campaign
  `caption_rules`). Hashtags: `#simulation`, 1–2 rotated `core` tags, and the sidecar's `topic_tag`
  (e.g. `#gta6`, `#nfl`, `#countryballs`); YouTube adds `#shorts` last. YouTube title:
  "<sidecar title> | Ball Battle" for battles, "<sidecar title> | Escape Race" for escapes, or
  "<sidecar title> | Marble Race" for races (90 characters max, no hashtags). Race captions name the
  pack ("Which country takes it? 🏁", "8 NFL teams, one finish line"). `isAiGenerated` is false: the videos are drawn by code from
  physics, with no AI imagery or voice. No credit line.
- Block story videos (`kind: "blockstory"`): TikTok caption = ONE hook line under 60 characters,
  then the hashtags. Alternate two styles and record which one in the features: `teaser` (the rule or
  the stakes, flatly, ideally the headline itself: "In this town, every lie darkens your shadow",
  "Everybody copies Leo's homework. Except me 📚") and `question` ("Would you touch the water?",
  "Would you stay awake at 3 AM?"). The sidecar's `caption_hint` is a starting idea; vary it. Never
  spoil the twist or the ending, never say the story is true. A Part 1 (or any cliffhanger) ends the
  line with "Part 2?"; a Part 2 starts with "Part 2:". Hashtags: `#storytime` and `#inthistown`
  (the campaign's `always`), 1 rotated `core` tag, and the sidecar's `topic_tag` (`#huss` for huss
  shorts) or the mood's `by_topic` tag; YouTube adds `#shorts` last. YouTube title: the sidecar `title` (90 characters max, no hashtags; one emoji is fine).
  YouTube description: the hook line, then the hashtags. `isAiGenerated` is true (the narrator voice
  is synthetic). No credit line. Never #roblox or the word Roblox: these are our own animations.
- GTA stream clips: short and a little controversial, to get people arguing in the comments (the
  user's call, Nov 20). Start the caption with `#ad` (the disclosure must come first), then ONE
  brief hot take, 8 words or fewer and under 60 characters, saying GTA VI is way better than GTA V,
  tied to what the clip shows, with the streamer's name in it (for Clix: the word "Clix" must be in
  the caption). Examples of the tone: "Clix just made GTA 5 look ancient", "GTA 5 cops could
  never. Clix 😭", "Clix in GTA 6 > all of GTA 5". New wording every post, never a repeat. The
  argument is about the games only: never negative about the streamer, other creators or any
  group of people, no insults, nothing false about the game or the clip. Never spoil GTA VI
  story missions, never portray the streamer negatively, never promise something the clip doesn't
  show. Add every `required_text` item exactly as written (e.g. `#Clix` with its capital C, even
  though other hashtags are lowercase), every `required_mentions` item and every `caption_rules`
  item. English only. No credit line. `isAiGenerated` is always false for stream clips.

## GTA clip job (evening, uses the user's computer; only while a `gta6-*` campaign is active)
Downloads the streamers' most-viewed Twitch clips on the user's computer (Twitch is blocked in the
cloud), edits them into vertical clips, posts them on the main `@mediarawcut` TikTok and submits
each link on Content Rewards within 30 minutes. Runs unattended; the user does nothing.
1. `git pull --rebase origin main`. Active GTA campaigns are the `campaigns.json` entries with
   `kind: "stream"` and `active: true`; each names a `twitch` login. If there are none, stop and say
   "No active GTA campaigns yet." Read every `clip_rules` and `caption_rules` item first: one
   rule break (above all anything AI-generated) can ban the account from every Reach campaign.
2. **Post at least `gta.min_posts_per_day` (4) clips tonight; the user wants no fewer.** Use stream
   clips already in `queue/` (sidecar `kind: "stream"`, oldest first) that still meet the rules,
   then make new ones for the rest. Then, if more good clips are available, make up to
   `gta.buffer_clips` extra and leave them in `queue/` unposted as insurance for a night when the
   download fails. If there aren't 4 good new clips, use unused ones from the last 3 days, then
   relax the Twitch-views bar; only post fewer than 4 when there is truly nothing usable, and say so.
   **Learn first:** read the `## GTA clips` section of `insights.md` and follow its rules (which
   moments, hook styles, lengths and hashtags win). Make exactly one clip per night an
   **experiment**: change one thing the insights haven't tested enough (a different hook style,
   length bucket, moment type or hashtag), so the system keeps discovering what works. Mark it
   `"experiment": true` in its features (step 8).
3. Reach the computer with `get_device_info`. If it can't be reached, don't stop yet: the laptop
   may just be waking up. Check again every 5 minutes (a background `sleep` or Monitor, never a
   foreground sleep) until 9:30 PM. Only then stop and say so in one plain line ("Your computer
   wasn't on with the Claude app open, so no GTA clips tonight").
   **Work fast:** the laptop is only promised until 10:30 PM. Start the speech-model setup
   (`pip install ...` and a first `stream_clips.py transcript` call, which downloads the model) in
   the background right away, while you stage and look at clips. Post each clip as soon as it
   passes the quality check instead of waiting for all of them, so the first one goes out around
   8:15 PM. After 10:00 PM, post only what's ready and finish.
4. The downloading already happened on Windows: the Windows scheduled task "Rawcut GTA clips"
   (daily 7:20 PM, Python 3.13) runs `pc_gta_daily.py` in `gta.pc_folder`
   (`C:\Users\Declan\Videos\RawcutGTA`; in `device_bash` it's `~/mnt/Videos/RawcutGTA`). Twitch is
   blocked in this cloud workspace and in `device_bash` too, so never try to download here or
   there. Read `last_run.log` and `inbox/manifest.json` with `device_bash` (`cat`), or by staging
   them if `device_bash` isn't ready yet.
   - Keep the laptop's script current: with `device_bash`, download
     `https://raw.githubusercontent.com/rawcutsmedia/rawcut-clips/main/tools/pc_gta_daily.py` over
     `<pc_folder>/pc_gta_daily.py` (overwriting is fine; it fixes tomorrow's run).
   - If the log is from today but has no `exit` line yet, the download is still running (the laptop
     woke late). Post any stream clips already in `queue/` meanwhile, then re-read the log every
     2 minutes until it shows `exit` or an error, up to 9:30 PM.
   - If the log is missing, older than today 7:00 PM, or shows an error (for example a timeout
     because the laptop had just woken up), say so in the final message (quote the error), then
     **don't give up**: use the clips in `inbox/` that aren't in `streams/used.json` and are from
     the last 3 days, as long as they still meet the campaign's rules.
   Never delete or move anything on the computer.
5. Stage `inbox/manifest.json` and every part it lists with `device_stage_files` (Windows paths
   under `C:\Users\Declan\Videos\RawcutGTA\inbox\`; ≤50 per call; if a call fails, stage fewer
   files at a time and retry once). Then set up here:
   `pip install -q sherpa-onnx soundfile imageio-ffmpeg numpy pillow`,
   `export CLIPKIT_WORK=$HOME/rawcut-work`, and run
   `python tools/stream_clips.py assemble /mnt/user-data/uploads/Videos/RawcutGTA/inbox/manifest.json`.
   Skip clips already in `streams/used.json`.
6. For each ready clip, most views first, until tonight's 4 plus the buffer are made:
   - `python tools/stream_clips.py frame <path>` and look at the PNG. Skip the clip unless it shows
     the campaign's `game_filter` in real gameplay from the campaign's period (not menus, loading
     screens, another game or another creator's content), the streamer is the main focus, and it
     breaks no `clip_rules`.
   - Facecam: check the campaign's `facecam` box against the PNG every time (sources are
     1280x720). If the webcam isn't there (new layout, IRL camera, no cam), read the new box (X,Y,W,H
     in source pixels, the camera image only, never sponsor overlays or logos) and save it as
     `"facecam": [X, Y, W, H]`, or `[]` for no webcam (blurred layout).
   - `python tools/stream_clips.py transcript <path>`. Skip clips with no real moment, clips
     where the streamer comes off badly, and clips built around slurs or sexual jokes. (On-screen
     captions mask strong swearing automatically; keep the hook and the post caption clean.)
   - Write the on-screen hook: 3–8 words that make someone stop scrolling (the wildest or funniest
     moment, a question, the streamer's reaction), with the streamer's name in it (e.g. "Clix
     can't stop crashing"). Positive or neutral about the streamer. No GTA VI story spoilers,
     nothing the clip doesn't show.
   - Cut for watch time: start on the peak, not the setup (the funniest or wildest moment, or the
     start of it, within the first 2 seconds), drop dead air and the slow ending. Aim for 10–30
     seconds; never longer than the campaign's `max_seconds`.
   - `python tools/stream_clips.py make <path> --campaign <key> --hook "<hook>" --clip-id <id>
     --clip-title "<twitch title>" --clip-url <url> --views <views> --streamer "<streamer>"`.
     Use `--start`/`--end` (seconds) to cut a slow start or a dead ending, staying within the
     campaign's `min_seconds`/`max_seconds`.
7. Quality check every new clip: frames at 1.5 s and the midpoint (`-ss <t> -i <video> -frames:v 1`).
   Hook readable and naming the streamer, webcam not cut off, captions readable, no added logo or
   badge (unless the campaign sets `disclosure_badge`). Delete a broken clip and its `.json`.
8. Stage and post 4 of them now (buffer clips stay in `queue/`), on the channel in
   `gta.post_channel` (`tiktok` = `@mediarawcut`):
   - `python scripts/prepare_clip.py queue/<file>.mp4` for each clip, then
     `git add -A && git commit -m "GTA clips <date>" && git push origin HEAD:main` (the raw URL must
     exist before Buffer fetches it). Check `curl -sI <raw_url>` returns 200 if the network allows.
   - Buffer `list_posts` (status `scheduled`) for that channel: stay within
     `max_scheduled_per_channel`, and keep every GTA post at least 10 minutes away from a scheduled
     story post.
   - `create_post` for each clip: `schedulingType: "automatic"`, `mode: "customScheduled"`, the
     first `dueAt` about 5 minutes from now, then `gta.spacing_minutes` apart; `assets` = the
     `raw_url` video; `text` = the caption (Caption rules → GTA stream clips);
     `metadata.tiktok.isAiGenerated: false`. Never `saveToDraft` unless `test_mode` is true (then
     stop after drafting; nothing to submit).
   - Record each post with what it tried, so the evening job can learn from it:
     `python scripts/ledger.py add --platform tiktok --post-id <id> --due-at <dueAt>
     --media <media_path> --campaign <key> --title "<hook>" --tags "<hashtags>" --status scheduled
     --features '{"hook": "<hook>", "hook_style": "<question|reaction|statement|quote|stakes>",
     "moment": "<funny|fail|glitch|chase|clutch|rage|wholesome|chat>", "seconds": <length>,
     "post_time": "<HH:MM>", "source_views": <twitch views>, "caption_style": "hot_take",
     "experiment": <true|false>}'`.
     Use only those labels so posts can be compared.
9. Submit each link on Content Rewards within `submit_within_minutes` (30) of its post going live:
   - Wait until its `dueAt` (use a background `sleep` or Monitor; never a foreground sleep), then
     call Buffer `get_post` every 2 minutes until it is sent and has the public TikTok link
     (`externalLink` / `serviceLink`). Give up on a post after 20 minutes and list it as a problem.
   - Open the campaign's `campaign_url` in the Claude desktop app's built-in browser on the user's
     computer (Claude_Browser tools; contentrewards.com is already allowed there and signed in as
     Declan Kennedy, campaign status "Joined"). Click the orange **Submit clip** button, paste the
     TikTok link, pick TikTok / @mediarawcut if asked, submit, and read back the confirmation. Then
     open `https://contentrewards.com/c/submissions` and check the link is listed. Don't touch
     anything else in the account (settings, payouts, other campaigns).
   - Then `python scripts/ledger.py update --post-id <id> --status sent --link <url> --submitted`.
   - While `/c/submissions` is open, also read the review status and views of every earlier GTA
     submission listed there and record them:
     `python scripts/ledger.py update --post-id <id> --cr-status <approved|rejected|pending>
     --cr-views <n> [--cr-note "<rejection reason>"]` (match rows by TikTok link).
   - Submit only clips made for that campaign, each link once. Never submit a story video.
   - If no browser is available or it isn't signed in, don't stop the job: put every unsubmitted
     link at the top of the final message as "Submit now: <link> → <campaign_url>" (the final
     message reaches the user's phone), and say which one-time step is missing.
10. `git add -A && git commit -m "GTA posts <date>" && git push origin HEAD:main`.
11. Final message (it is sent to the user's phone): first any links that still need submitting,
    then clips posted (hook, time, Twitch views, submitted yes/no), clips skipped and why.

## Evening job (daily report)
1. `git pull --rebase origin main`.
2. `python scripts/ledger.py pending` lists posts whose time has passed.
3. For each one, call Buffer `get_post`. Update the ledger:
   `python scripts/ledger.py update --post-id <id> --status <sent|error> [--link <url>] [--error "..."]`.
   Use the post's public link if the response has one (fields such as `externalLink`/`serviceLink`).
   Otherwise use the channel's profile URL and say the exact link needs copying from the app.
4. Views: make one Buffer `execute_query` call for the posts sent in the last 7 days:
   `query { posts(first: 100, input: {organizationId: "6ad639a2de0f08ea4b18d4a9", filter: {status: [sent],
   dueAt: {start: "<7 days ago, ISO>", end: "<now, ISO>"}}}) { edges { node { id metrics { type value } } } } }`.
   For each post that's in the ledger, store every metric Buffer returned:
   `python scripts/ledger.py update --post-id <id> --metrics '{"views": n, "likes": n, "comments": n,
   "shares": n, ...}'` (use the metric `type` names as keys; views fall back to plays/impressions).
   Skip posts with no metrics yet.
   If `execute_query` isn't available, use `list_posts` with `includeMetrics: true` instead.
   Then run `python scripts/ledger.py stats` and `python scripts/ledger.py summary`, and call
   `list_posts` with status `scheduled` for tomorrow.
5. Send **one** plain-text email with the Gmail connector to the recipient named in the run prompt:
   - Subject: `Rawcut daily: <n> live, <views> views this week` (add `[TEST MODE]` when test_mode is
     true)
   - **Submit these links**: only paid-campaign posts whose ledger row has `submitted: false` and
     that went live less than 30 minutes ago (Content Rewards refuses older ones; list those under
     Problems as "missed the submit window" instead), grouped by campaign → platform, with link,
     title and posted time. Leave this section out when
     there are none. (The GTA clip job submits its own links; list how many it submitted.)
   - **Today's posts**: platform, title, link.
   - **Views (last 7 days)**: total views, and the top 3 posts with their views. For paid campaigns
     only, also give posts over the minimum payout and estimated earnings, labelled as an estimate.
     For stories, add progress toward TikTok Creator Rewards (10,000 followers and 100,000 views in
     30 days) if Buffer reports followers.
   - **Problems**: failed posts with Buffer's error; clips waiting for a campaign.
   - **Queue**: clips left and roughly how many days that covers. If fewer than 2 days are left,
     say so.
   - **Tomorrow**: scheduled posts.
6. **Learn (every day, block stories):** run `python scripts/ledger.py learn --kind blockstory`. When
   it says `"enough_data": true` (8+ block story posts at least a day old), rewrite the
   `## Block stories` section of `insights.md` (12 lines or fewer, leave other sections alone): what
   wins and loses by format, theme, mood, length, words, posting time, caption style, cliffhanger and
   hashtag (watched % first: it decides whether TikTok pushes a video), with average views, watched %, interaction rate and the post counts behind each (ignore
   buckets with fewer than 3 posts); then 3–5 concrete rules for tomorrow's factory (which format to
   make more of, which moods and premise families, the best length, hook styles to drop). Only state what the
   numbers show; before there's enough data, leave the section as is. Add one line to the email: the
   single biggest lesson so far.
   **Simulations (only while `sim-battles` is active):** run `python scripts/ledger.py learn --kind sim`. When it says
   `"enough_data": true` (8+ sim posts at least a day old), rewrite the `## Simulations` section of
   `insights.md` (12 lines or fewer, leave other sections alone): what wins and loses by format,
   category, matchup, number of sides, length, posting time, caption style and hashtag, with
   average views, watched %, interaction rate and the post counts behind each (ignore buckets with
   fewer than 3 posts); then 3–5 concrete rules for tomorrow's clip factory (which formats and
   categories to make more of, which matchups to retire, one new kind of matchup to try). Only
   state what the numbers show; before there's enough data, leave the section as is. Add one line
   to the email: the single biggest lesson so far.
   **GTA clips (only while a `gta6-*` campaign is active):** run `python scripts/ledger.py learn --kind stream`. When it says
   `"enough_data": true` (8+ GTA posts at least a day old), rewrite the `## GTA clips` section of
   `insights.md` (12 lines or fewer, leave other sections alone):
   - what wins and what loses by moment type, hook style, length, posting time and hashtag, with
     average views, interaction rate and Content Rewards approval, and the post counts behind
     each (ignore buckets with fewer than 3 posts);
   - any rejection reasons from Content Rewards, as a rule to avoid them;
   - then 3–5 concrete rules for tomorrow's GTA clip job, including what tonight's experiment
     should test next.
   Only state what the numbers show. Before there's enough data, leave the section as is.
   Add one line to the email: the single biggest lesson so far.
7. **GTA top-up (only while a `gta6-*` campaign is active; keeps the 4-a-day minimum):** count today's GTA posts in the ledger (campaign
   `gta6-*`, `due_at` today). If fewer than `gta.min_posts_per_day` went out (for example the laptop
   was off) and stream clips wait in `queue/`, post the missing number now on `@mediarawcut`:
   `prepare_clip.py`, commit and push, `create_post` (first `dueAt` 5 minutes from now, then 10
   minutes apart; caption per Caption rules → GTA stream clips; `isAiGenerated: false`), and
   `ledger.py add` with `--features` built from the sidecar. Wait until each is sent, get its
   TikTok link, and put the links at the very top of the email and of your final message (it
   reaches the user's phone) as "Submit now (within 30 min): <link> → <campaign_url>", because this
   job can't use the laptop's browser to submit them.
8. Cleanup: `python scripts/cleanup.py` deletes videos whose posts all finished more than
   `cleanup_after_days` ago (Buffer has already uploaded them to the platforms).
   **On Sundays only, and only while stories are not paused**, first update the `## Scary stories`
   section of `insights.md` from `python scripts/ledger.py stats --days 14` (leave the GTA section
   alone). Keep that section to 15 lines or fewer:
   - which story themes, title styles, posting times and hashtags (`hashtag_avg_views`) got the most
     views and which got the fewest;
   - then 3–5 concrete rules for the next week.
   Only state what the numbers show, and once there are at least 20 measured posts.
   **On the first Sunday of each month**, also refresh each active campaign's `hashtags` bank in
   `campaigns.json`. Search the web for this month's popular TikTok and YouTube Shorts hashtags in the
   campaign's niche. Add clearly relevant ones, drop tags `insights.md` shows doing badly, keep `always`
   and `avoid` as they are, and update `researched`.
   **Every Sunday, as the very last step**, run `bash scripts/squash_history.sh`. It commits
   and pushes today's changes, then replaces the git history with one commit, so deleted videos
   stop taking up space. Don't skip it: without it the repo grows by about 1 GB a week. If it fails,
   say so with the error in your final message (that summary is sent to the user as a notification).
   On other days just commit and push to `main`.

## Never
- Never post a clip that isn't in `queue/` or has no active campaign.
- Never delete or move anything in `media/` except through `scripts/cleanup.py` (scheduled posts
  depend on those links), and never delete `assets/`.
- Never commit anything from `$CLIPKIT_WORK` (finished videos written to `queue/` are the one
  exception).
- Never put API keys, emails or tokens in this repo. It's public.
- Never retry a failed Buffer call more than once. Log it and move on.
- Never present a story as true, as a real Reddit post, or as about a real person.
- Never delete or move files on the user's computer.
- Never post a GTA clip for a streamer without an active `gta6-*` campaign for that streamer.
- Never choose, re-roll or edit a simulation to get a particular winner, and never say a result was
  rigged or predicted.
- Block stories: original fiction with original characters only. Never present one as true, never
  name or tag Roblox (they are not made in Roblox), and never use real people, brands, games, songs or
  known characters. Kid-safe: spooky is fine; gore, romance beyond a crush, bullying for laughs,
  self-harm and real tragedies are not.
- Real people in simulations (politicians, celebrities, streamers, athletes; the user's call, Dec 1):
  names and colours only, never photos, likenesses or logos; race or escape formats only, never a
  battle where they damage each other; no insults, fake quotes or claims about them. Political
  matchups are balanced (equal numbers per party via `pick_by_group`), carry the on-screen note "Just
  for fun · random physics", and are never framed as a poll, a prediction, or anything about how,
  when or whether to vote. Never wars, attacks, tragedies, religion, ethnic groups or private
  individuals.
- Never submit a story video (AI-narrated) to a streamer campaign, and never add AI voice or AI
  visuals to a stream clip: campaigns like Reach ban accounts for AI content.
