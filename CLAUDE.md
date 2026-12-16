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

## Rebrand to fact videos (planned Dec 16, 2026; the user's call)
TikTok `@mediarawcut` and YouTube are switching from blocky stories to **informational fun-fact videos**
(campaign `facts`, `kind: "fact"`, mixed topics: space, animals, the human body, history, science and
more; its rules are in `campaigns.json` → `facts`). Instagram `@autopostmachine.ai` stays the course
promo page. The fact-video tool is being built in another session and will arrive as skill files.
- Until then `facts` is `active: false` and nothing changes: block stories keep posting on TikTok so it
  never goes quiet, and YouTube stays paused.
- The switch happens only when the user says the fact videos are ready: they set `facts.active` true
  (and turn YouTube back on). From then on the factory makes fact videos instead of block stories
  (factory step 2), and the morning job posts fact videos on TikTok, one per slot, and on YouTube, 2 a
  day, with captions from the `facts` caption rules. Block stories still in `queue/` move to
  `queue_paused/` (they stay usable as course reel footage). Never mention the course on TikTok or YouTube.
- Every fact must be verified on a source page opened in the same run, with the URLs in the sidecar's
  `sources` (`facts.fact_rules`). A fact that can't be confirmed is cut.
- Fact video sidecars carry `"campaign": "facts", "kind": "fact"`, `title`, `hook`, `topic`, `duration`
  and `sources`, so posting and learning work unchanged; the ledger features are `{"format": "<the
  tool's format>", "topic": "<topic>", "seconds": n, "post_time": "HH:MM", "caption_style":
  "<tease|question>"}` and the evening job learns with `ledger.py learn --kind fact`.

## Setup outside this repo (decided with the user in chat, Dec 2026; written down Dec 16)
Claude Code is now the only place this system is managed. These live in the user's accounts, not in the
repo; change them only when the user asks.
- **Scheduled tasks** (New York time, all in the cloud environment **Default**): clip factory 3:07 AM,
  morning job 6:07 AM, evening job 10:47 PM (it emails the reports to the address in its run prompt),
  "Laptop on reminder" 6:55 PM (emails only while a `gta6-*` campaign is active). Disabled: GTA clip
  download (7:41 PM), GTA submit-link alert, PC clip top-up, memebot daily report.
- **Cloud environment Default, keys** (never in the repo): the Gemini voice key and, since Dec 16, a
  **Cloudflare Workers AI** token are *network secrets*: the agent proxy adds them to requests for their
  hosts. Workers AI: call `https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/ai/run/<model>`
  with NO Authorization header of your own (the proxy adds `Authorization: Bearer <token>` for
  `api.cloudflare.com`); the account id is the environment variable `CLOUDFLARE_ACCOUNT_ID`. The token
  never appears in the session, so never ask for it or read it from a variable. A chat started before a
  secret was added can't use it; start a new session. Higgsfield was considered (Dec 14: paid API
  balance, $5 minimum, priced per second of video) and is not set up.
- **Course sales** (the user manages these): Payhip store "Auto-Post Machine" (store username
  `autopostmachine`), product $19 with PDF stamping on (each buyer's copy is stamped); coupon `MACHINE`
  25% off, limited to 50 uses, expiry set to Jan 25, 2027 because Payhip expiry is in UTC (so Jan 24
  counts in US time). Payments go to a PayPal business account: public business name "Auto-Post Machine",
  card statement "AUTOPOST" / "AUTOPOSTMACHINE", the course email as the primary email, so buyers never
  see the user's name. Pricing idea (advice, not a decision): consider $29 after 15-20 sales with real
  reviews. Never change the price in captions unless `campaigns.json` changes.
- **Instagram @autopostmachine.ai profile**: name field "Auto-Post Machine · AI Videos"; bio as in
  "Auto-Post Machine promo"; bio link = the Payhip product link, link title "Get the course (25% off)",
  "Get the course" after Jan 24, 2027. Reel downloads and reuse/remix are turned off in the account's
  settings (Dec 16), and TikTok downloads too: posts stay watchable, not downloadable in the app.
- **DM reply the user sends by hand** (Claude never touches DMs): "Hey! Your code is MACHINE: 25% off
  for the first 50 buyers, through Jan 24. Here's the course: <Payhip link>".
- **The course itself** is a Claude Doc in the user's account ("Auto-Post Machine: The Complete Course",
  19 pages); the PDF sold is exported from it with a diagonal image watermark (so copied prompts stay
  clean) and a license line in every page footer. The profile picture options and the Payhip cover
  (navy and lime, gear + play button) are on the user's design canvas. Course reels match that look.
- **Retired reels**: the two "How it really runs" episodes in `queue_paused/` (Dec 15) and the first
  episode posted Dec 14 named the tools and files behind the machine; never post or reuse them (Keep the
  recipe in the course).

## Fixed facts
- Buffer organization: "My organization", id `6ad639a2de0f08ea4b18d4a9` (Free plan).
- Channel IDs are in `config.json` → `buffer.channels`. Platforms with `null` are not connected; skip them.
  - **YouTube is paused since Dec 15, 2026 (the user's call, until they change the content):**
    `youtube` is `null`, so nothing posts there; its channel id is kept in `youtube_paused`. Never move
    it back yourself; only the user turns YouTube back on.
  - TikTok `@mediarawcut`, YouTube "Raw Cut Media". Rawcut's own Instagram (`instagram`) is not connected yet.
  - `instagram_course` = the Instagram account `autopostmachine.ai` (added Dec 14, 2026). It belongs to the
    `course-autopost` campaign alone: Rawcut videos never go there, and course reels never go anywhere else.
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
- `course-autopost` (`kind: "course"`, not paid, no #ad: it's the user's own product) promotes the user's
  course "Auto-Post Machine: The Complete Course" with AI-made Reels on `instagram_course`,
  `posts_per_day` (2, the user's call on Dec 14: 12:30 PM and 6:30 PM) on top of `clips_per_day`. It runs only while `active: true`. The clip factory makes
  the reels (Course factory below) and the morning job posts them. Its facts, the launch offer and its
  rules are in **"Auto-Post Machine promo"** below and in its `campaigns.json` entry. Never set `active`,
  `offer.active` or `product.checkout_url` yourself.

## Auto-Post Machine promo (Instagram @autopostmachine.ai)
Facts (course live since Dec 14, 2026):
- Product: "Auto-Post Machine: The Complete Course", a 19-page watermarked PDF sold on Payhip for **$19**.
  The Payhip link is in the Instagram bio; captions never contain a URL, they say "Link in bio".
- What it covers (use it for promo ideas): account setup; the daily loop (make, post, learn); picking a
  content style; the copy-paste build prompt with add-ons for different video types; making videos people
  watch to the end; scheduled tasks that run on their own; a learning loop that checks views and improves
  the next videos; troubleshooting and account-safety rules; bonuses on clipping and promoting your own
  product. Buyers need a paid Claude plan (Pro or higher), plus free Buffer and GitHub accounts.
- The course includes the entire skill files, ready to copy and paste into Claude. Every reel says so.
- **The mix (the user's call, Dec 14): "How it really runs" is the main format.** Every other course post
  is a How it really runs episode (about half). **Story-first reveal reels** (`reveal`, look `story`; the
  user's call, Dec 15) take about a third of all posts: one of our real block stories plays with its own
  sound, then the turn "Wait. Nobody made this. AI wrote it, animated it, voiced it and posted it while I
  slept.", then the real queue/schedule as proof, so the promo entertains first and never repeats itself.
  The rest (about one post in six) alternate a `blocky` reel (our blocky characters and videos) and an
  `info` promo reel (a smooth AI voiceover over AI-generated pictures). Voices are always smooth and natural, never robotic: Gemini "Algieba"
  or Kokoro af_heart at natural speed, never am_adam.
- Bio: "AI makes your videos. AI posts them. Every day. / Step-by-step course ↓ / First 50 get 25% off:
  DM "MACHINE" by Jan 24", with the Payhip link.
- Look (match it in every reel): navy #0E1220 background, lime #C6F432 accent, white text, Space Grotesk
  headings, Inter body; headline "AI makes your videos. AI posts them. Every day." `tools/course_reel.py`
  draws in this style, and its end card (`course_reel.py endcard <video>`) goes on every explainer.
- Payments go through a PayPal business account under the public name "Auto-Post Machine".

Launch offer: the first 50 buyers get 25% off (about $14.25) with code **MACHINE**, through **Jan 24,
2027**. People DM the account for the code and the user sends it by hand. The coupon is capped at 50 uses
and expires after Jan 24, so the offer is real and may be stated as is.

Call to action (the caption's last line; record it as the `cta` feature in the ledger):
- Posts due **on or before Jan 24, 2027** while `offer.active` is true: alternate post by post (the
  opposite of the last course post's `cta` in the ledger) between
  `offer`: "First 50 get 25% off. DM MACHINE for the code (ends Jan 24)" and
  `link_in_bio`: "Step-by-step course. Link in bio." Small wording changes are fine; the facts are not.
- Posts due **from Jan 25, 2027**, or as soon as the user says the 50 codes ran out (they set
  `offer.active` false): never mention the discount or the code again. Always `price_link`: "The complete
  course is $19. Link in bio."
- The evening job compares `offer` and `link_in_bio` (`ledger.py learn --kind course`). DMs and sales
  aren't in Buffer: when the user reports them, store them with `ledger.py update --post-id <id> --metrics
  '{"dms": n, "sales": n}'` so they count too.

"How it really runs" (3D explainer format, added Dec 14, 2026; `style` `howitruns`, sidecar and ledger
`"format": "explainer"`, look `info`). **Approved Dec 14, 2026 and the main course format: every other
course post** (the user: "make that the highest used theme"). `howitruns_approved` in the campaign; if
the user ever sets it false, make and post none.
- The style: one continuous camera journey, no hard cuts, through clean, soft, slightly glossy toy-like 3D
  stations (calm blue/white, few objects, lots of space), following ONE video card along a track from
  start to end. Opening title top left for ~2 s: the small spaced monospace kicker "HOW IT REALLY RUNS"
  over one huge word with a lime period ("Auto-posting."). Small monospace labels with thin leader lines
  point at stations as they pass; fact badges (rounded, yellow or blue) in the top half for numbers;
  captions 2-3 words at a time, white bold with a soft shadow, the key word in a blue box. Calm,
  confident, fact-dense narration in short sentences: a surprising fact in the first 3 s, a "So what?"
  turn halfway, a punchy last line that names the payoff ("That's the machine. You just set it up
  once."). 40-55 s plus the course end card. One idea per episode.
- Make it with `tools/explainer.py` (its docstring has the JSON: track, stations, beats with `say`, `at`,
  `cam`, `labels`, `badge`, `fact`); `course/2026-12-14/04.json` is the first episode. `check`, then
  `stills` (look at them: stations in shot, labels on the right objects, nothing cut off, captions
  readable), then `make` (adds the end card), then the B6 frame checks. Voice: the smooth course profile
  (af_heart) through block_story's pipeline with speech-checked retakes.
- Episodes (one idea each, told as what happens and why it matters, never how it's built; see "Keep the
  recipe in the course"): what happens while you sleep; how it gets better from its own views; why watch
  time matters more than likes; why posting every day beats posting perfect; why one niche per account;
  what the AI label is and why we keep it on. After those, invent new ones in the same spirit, never
  repeating a topic in `course/log.jsonl`. Done so far (Dec 14-15): one video through the machine, the
  overnight run, the learning loop; those three named tools and files and are retired (Dec 16).
  Station kinds are listed in `tools/explainer.py`; build each journey from them.
- **Every fact and number on screen or spoken must be true**: each beat with a badge or a number carries
  a `fact` naming where it's true (a repo file, the git log, or a real source page you opened and read
  this run); `check` refuses one without. Prefer facts about our own setup. If unsure, cut it.
- Don't copy the reference creator: none of their wording ("HOW IT ACTUALLY WORKS", "so.thats.how"),
  topics or shots; only the general style.
- Higgsfield is not set up (blocked here, needs a paid balance): never call it.
- The caption ends with the current call to action like every course post; the video itself still says
  the skill-files line.

Rules (every course reel, caption and spec):
- **Keep the recipe in the course** (the user's call, Dec 16, 2026: viewers shouldn't be able to have their
  own Claude rebuild it from a reel). Show WHAT the machine does and what comes out (videos made overnight,
  posts going out on schedule, it learns from views, our real results), never HOW it's built: no tool or
  service names behind it (Buffer, GitHub, Claude Code, Gemini, Kokoro), no file, folder or log names, no
  number, times or order of the jobs, no settings or thresholds (how many per run, after how many posts),
  no prompt or rule text, no architecture words (workspace, scheduled task, trigger, API, repo). "AI",
  "Claude" in the skill-files line, and TikTok/YouTube/Instagram as where it posts are fine. Each explainer
  teases one idea at that level and leaves the how to the course ("The full setup is in the course.").
  `course_reel.py check` and `explainer.py check` refuse a reel that names any of these. Captions follow
  the same rule.
- Honest claims only: no income, follower or view promises, no "guaranteed" or "passive income" language.
  Results vary, so leave views out (no promises, no disclaimers). Numbers only from our own ledger.
- No fake reviews, testimonials or invented buyers (the FTC fake-reviews rule bans AI-written
  testimonials). Only real quotes, with permission, that the user provides.
- State the offer as is ("first 50", "ends Jan 24"). Never invent urgency ("only 3 left", "ends tonight")
  or claim how many spots remain: we can't see how many codes have been used.
- No #ad: it's the user's own product.
- Label AI content: `isAiGenerated: true` on every course reel (each has an AI voice or AI-made visuals).
- Never claim affiliation with TikTok, YouTube, Instagram, Buffer or Anthropic (naming them as tools is fine).
- The user stays anonymous: never their real name, personal email or face in captions, videos, bios or
  this public repo. The seller is "Auto-Post Machine".
- DMs are answered by the user by hand. Never try to read, send or automate DMs.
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
   "course_need": n, "course_made": n, "step_failed": "<B1..B8, C1..C7 or null>", "error": "<the exact error text or null>"}` and commit and push it
   (with the videos when there are any). A failed run must still push this file so the problem can be
   seen and fixed.
2. If `facts` is active, make fact videos with the fact-video tool and its skill (steps to be added with
   it; until they exist, record "facts active but no fact factory steps yet" in the trace and make block
   stories instead). Otherwise, if `block-stories` is active, make block stories (steps B1–B8). Otherwise, if `sim-battles` is
   active, make simulations (steps S1–S5). Otherwise, if `scary-stories` is active and not paused,
   follow "Story factory" below. If none, stop and say "No active campaign to make videos for."
3. Then, separately, if `course-autopost` is active, make course reels (steps C1–C7). A full Rawcut queue
   ("Queue is full") doesn't skip this step, and a course failure doesn't undo the block stories: commit
   what's good and record the failed step.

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

### Course factory (while `course-autopost` is active)
Reels promoting the user's course on `instagram_course`. They sell one idea, never a single format: use
AI to manage your social media accounts, one system that makes and posts AI content every day on
autopilot, whatever the niche (story animations,
physics simulations, AI-narrated stories, faceless explainers, clips). Our own videos are the proof.
C1. need = `min_queue_days` × `posts_per_day` (from the campaign) − `course_queue_clips` (from
    `ledger.py summary`), at most 3 per run. If need is 0, skip to the trace. The renderers need the B1
    setup (do it once even when the block-story queue is full).
C2. Learn first: read the `course-autopost` entry in `campaigns.json` in full (`pitch`, `true_claims`,
    `styles`, `looks`, `caption_rules`, `clip_rules`), the `## Course reels` section of `insights.md` if
    there is one, and the last 30 lines of `course/log.jsonl` (hooks, styles and looks already used).
    **The mix (the user's call, Dec 14): How it really runs is the main format.** Keep the queue at about
    half How it really runs episodes (`howitruns`, next topic from the episode list in "Auto-Post Machine
    promo"), about a third `reveal` reels (story first, reveal last), and the rest alternating `blocky`
    (`blocky_explainer`, `hooks`, `sleep`: our blocky characters and videos; rotate the least recently
    used) and `info` promo reels (a smooth AI voiceover over AI-generated pictures, no blocky characters).
    When need is 1, make whichever kind the queue is short of. Write a new first-person hook every time, as short and bold as the user's: "I haven't uploaded a
    video by hand in weeks", "Pick any AI niche. This posts it for you every day.", "Here's what runs while
    I sleep." Never reuse a hook from the log.
C3. Honest claims only, in the video and its spec: only what `true_claims` says or the repo's real data
    shows. Don't promise views and don't talk about view guarantees either way (leave it out). No income
    or earnings, no "goes viral", no testimonials, no students or
    results we don't have, no #ad. Any number on screen comes from our own ledger (course_reel.py's panels
    read it for you; never type a number into a spec).
C4. Write the reel as `course/<YYYY-MM-DD>/<NN>.json` (NN continues the day's numbering):
    - `blocky_explainer`: a block story JSON (`tools/BLOCK_STORY_PROMPT.txt` for the JSON, cast, sets, shots and
      physics; not its story rules) with `"style": "blocky_explainer"`, `"format": "explainer"` (block_story's word range 90-190,
      30-55 s), the hook as `headline`. The voice comes from `block_story.profiles.explainer` (af_heart,
      natural speed: smooth, never the robotic block-story delivery; don't change it). A blocky creator
      shows the machine: several content types, the morning scheduling, posts going out while she sleeps,
      learning from views, AI running her social media accounts ("AI runs my social media accounts
      now."), the step-by-step course, the skill files line, and the last beat names the course ("It's
      called Auto-Post Machine."). `course/2026-12-14/01.json` is the approved pattern. Then check,
      physics and stills exactly as B3-B4, and `python tools/course_reel.py check <file>` (skill files and
      honesty).
    - `info`: a `tools/course_reel.py` spec with `"style": "info"` and 6-9 `beats`, each `{"say": "one or
      two spoken sentences", "title": "3-7 words on screen", "image": "what the AI picture shows"}`
      (80-140 words, 30-50 s; `course/2026-12-14/03.json` is the pattern). Teach one useful thing about
      letting AI make and post your videos, in plain words, then the course and the skill files. Image
      prompts describe objects and scenes (phones, calendars, dashboards, production lines, documents),
      never text, logos, real people or blocky characters; the cover colours are added for you. The
      voice is Gemini's smooth "Algieba" at a natural pace (config `course_reel`); if Gemini's voice is
      unreachable it falls back to Kokoro af_heart, and the sidecar's `voice` says which. If the AI
      pictures can't be made (the error names each model), make a `blocky` reel instead and record the
      error in the trace.
    - `hooks` or `sleep`: a `tools/course_reel.py` spec (scene types in its docstring;
      `course/2026-12-14/02.json` is the approved pattern). `python tools/course_reel.py examples` lists
      the only videos a reel may show. `hooks`: the hook over an example, then 3+ different content types
      (labelled example scenes), "You pick the content type. Claude builds the machine.", one or two of
      the queue/schedule/report panels, the end card. `sleep`: the hook ("Here's what runs while I
      sleep"), the queue, schedule and report panels in that order with short captions, 1-2 example
      scenes of what it made, the end card. A report `lesson` must be a line `insights.md` states. 15-30 s.
    - `reveal` (story first, reveal last; `course/2026-12-15/04.json` is the approved pattern): a
      `tools/course_reel.py` spec. Scene 1 `story`: one of our block stories or, after the rebrand, one of
      our fact videos from `examples` (kind `blockstory` or `fact`; a `short` or a `part` 1 with a strong opening works best; never one used in an earlier
      reveal reel in `course/log.jsonl`), `start` 0 so its own headline and hook play, 15-22 s, cut at a
      moment of suspense (before the twist, never showing the ending). Scene 2 `reveal` on the same video
      at the cut point: "Wait. *Nobody* made this." with a spoken `say` in your own words that AI wrote,
      animated, voiced and posted it (vary the wording each time). Then `queue` and/or `schedule` with
      short spoken lines, a `text` scene with the skill-files line spoken, and `end`. 25-45 s. The story
      keeps its own sound; the music only comes in after the reveal.
    For `hooks`, `sleep`, `reveal` and `info`: run `python tools/course_reel.py check <file>` until no errors or
    warnings, then `python tools/course_reel.py stills <file> --out $CLIPKIT_WORK/stills/c<NN>` and look
    at them (for `info` this makes the AI pictures; redo a beat whose picture has garbled text, a face, a
    logo or nothing to do with the line).
    **Every reel says the course includes the entire skill files, ready to copy and paste into Claude**
    (the user's call, Dec 14): spoken in explainers and info reels ("And I include the entire skill
    files, ready to copy and paste into Claude."), on screen in hooks and sleep reels ("I include the
    entire skill files. Copy, paste into Claude."). `check` refuses a reel without it.
    No price, code, offer or link on screen (queued reels would go stale); the end card shows the cover
    headline, the course name, the handle and "Link in bio".
C5. Render: blocky explainers with `python tools/block_story.py make <file> --out queue --campaign course-autopost
    --kind course`, then `python tools/course_reel.py endcard queue/<that video>.mp4`; the others with
    `python tools/course_reel.py make <file> --out queue` (hooks and sleep under a minute; info a few
    minutes: one voice call and one picture per beat, cached).
C6. Quality check every new reel as in B6 (frames at 1 s, 25 %, 50 %, 75 % and the last second): text
    readable and not cut off, the hook on screen in the first second, nothing black, the end card or the
    course name at the end, no footage other than ours, 12-60 s. Delete a broken reel and its `.json`, fix
    the spec and render it once more.
C7. Append one line per reel to `course/log.jsonl`: `{"date": "...", "file": "...", "style": "...",
    "look": "<blocky|info|story>", "title": "...", "hook": "...", "voice": "<the sidecar's voice, info and reveal>",
    "duration": n, "video": "queue/<name>.mp4"}`, then
    `git add queue course && git commit -m "Factory: <n> course reels" && git push origin HEAD:main`
    (one commit with the block stories is fine). Final message: reels added (style, hook, length).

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
   - **Course reels** (`kind: "course"`, campaign `course-autopost`, only while it is active): on top of
     `clips_per_day`, up to the campaign's `posts_per_day` (2) a day, oldest first, but every other course
     post is a How it really runs episode: if the last course post in the ledger wasn't one (feature
     `format` not `explainer`), post the oldest queued reel whose sidecar `format` is `explainer`; if it
     was, post the oldest other reel: a `reveal` (sidecar `style`), unless the last two non-explainer course
    posts were both reveals, then a `blocky` or `info` reel (the other look from the last one of those). If
     the kind it's due for isn't queued, post what is. They go **only** to `instagram_course`, at its slot
     from `next_slots.py`, and nothing else ever goes to `instagram_course`.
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
    - Instagram (Rawcut's own `instagram`, once connected): `metadata.instagram = {"type": "reel",
      "shouldShareToFeed": true, "isAiGenerated": <ai_generated>}`.
    - Course Instagram (`instagram_course`, course reels only): `channelId` =
      `config.buffer.channels.instagram_course`, `text` = the course caption (Caption rules → Course
      reels), `metadata.instagram = {"type": "reel", "shouldShareToFeed": true, "isAiGenerated": true}`
      (always true: Instagram's AI label stays on for every course reel).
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
    For course reels (`--platform instagram_course --campaign course-autopost`) add `--features
    '{"style": "<blocky_explainer|hooks|sleep|info|howitruns|reveal>", "format": "<explainer|promo>" (the sidecar's
    `format`: explainer = How it really runs, promo = every other course reel), "look": "<blocky|info|story>", "hook": "<the reel's hook>",
    "seconds": <duration>, "post_time": "<HH:MM>", "cta": "<offer|link_in_bio|price_link>"}'`.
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
- Course reels (`kind: "course"`, Instagram `autopostmachine.ai`): follow "Auto-Post Machine promo"
  above and the campaign's `caption_rules`. Line 1 = the hook (the sidecar's `hook` or a close variant,
  under 80 characters). Then 1-2 short lines of the pitch from `pitch`/`true_claims`/`product.covers`: AI
  makes your videos and posts them every day, naming a few content types (never just one format). Then
  the hashtags on their own line (`hashtags.how_to_use`: `#aiautomation`, 2 rotated `core` tags and the
  style's `by_topic` tag). Reveal reels (`reveal`): line 1 = the story's own hook (the sidecar `hook`),
  line 2 = the turn in new words ("Nobody made this by hand. AI wrote, animated, voiced and posted it."),
  then the pitch line. The very last line is the call to action from "Auto-Post Machine promo" (offer
  / link in bio alternating through Jan 24, 2027; the $19 price line after); never a URL. At most 2
  emojis. Example (lines separated by blank lines): "I haven't uploaded a video by hand in weeks 😴 /
  AI makes my videos and posts them every day: story animations, physics sims, AI-narrated stories, on
  TikTok, YouTube and Instagram. / #aiautomation #contentautomation #aitools #aianimation / First 50 get
  25% off. DM MACHINE for the code (ends Jan 24)"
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
   (`%USERPROFILE%\Videos\RawcutGTA`, the Windows user folder; in `device_bash` it's
   `~/mnt/Videos/RawcutGTA`). Twitch is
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
   under `%USERPROFILE%\Videos\RawcutGTA\inbox\`, expanded to the real path first; ≤50 per call; if a call fails, stage fewer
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
     the user's account, campaign status "Joined"). Click the orange **Submit clip** button, paste the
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
   Course posts (`instagram_course`) are left out of this email: they get their own (5b).
5b. **Auto-Post Machine daily email** (every evening while `course-autopost` is active; the user's call,
   Dec 14, 2026). Send a second plain-text email with the Gmail connector to the same recipient, even on
   a day with no course post (then say so and why: empty queue, failed post, campaign paused).
   - Subject: `Auto-Post Machine daily: <n> posted today, <views> views this week`.
   - **Posted today**: each `instagram_course` post due today: time, hook/title, style and look, which
     CTA it ended with (`offer` / `link_in_bio` / `price_link`), status (sent or the Buffer error) and its
     Instagram link.
   - **How they did**: for each of today's posts, every metric Buffer returned (views or plays, reach,
     likes/reactions, comments, shares, saves, average watch time); "no numbers yet" if Buffer has none.
     Say plainly that numbers a few hours after posting are early.
   - **Last 7 days**: course posts, total views, the best post (title, views, link), and views and
     interaction rate by CTA and by look (posts per bucket next to each; call it too early below 3 posts
     a bucket). Only numbers from the ledger and Buffer; never estimates of sales or income.
   - **DMs and sales**: Buffer can't see them. Repeat any the user has reported (ledger `dms`/`sales`
     metrics) and remind them in one line that telling Claude the numbers lets the CTA comparison use them.
   - **Offer**: "Launch offer runs through Jan 24, 2027 (<n> days left)" while it applies; from Jan 25,
     "Offer ended; captions now say $19 / Link in bio." On Jan 25, 2027 also remind the user to change
     the Instagram bio's last line and the link title ("Get the course"), which only they can edit.
   - **Tomorrow**: the scheduled course post (time, title) and course reels left in `queue/` with days
     covered (`course_queue_clips`, `course_days_left`); flag it if under 2 days.
   - **Problems**: failed course posts, factory errors for course reels from `log/factory_last.json`,
     and info reels that fell back to the Kokoro voice (sidecar `voice` starting `kokoro:`).
6. **Learn (every day, block stories):** run `python scripts/ledger.py learn --kind blockstory`. When
   it says `"enough_data": true` (8+ block story posts at least a day old), rewrite the
   `## Block stories` section of `insights.md` (12 lines or fewer, leave other sections alone): what
   wins and loses by format, theme, mood, length, words, posting time, caption style, cliffhanger and
   hashtag (watched % first: it decides whether TikTok pushes a video), with average views, watched %, interaction rate and the post counts behind each (ignore
   buckets with fewer than 3 posts); then 3–5 concrete rules for tomorrow's factory (which format to
   make more of, which moods and premise families, the best length, hook styles to drop). Only state what the
   numbers show; before there's enough data, leave the section as is. Add one line to the email: the
   single biggest lesson so far.
   **Course reels (only while `course-autopost` is active):** run `python scripts/ledger.py learn --kind
   course`. When it says `"enough_data": true`, rewrite the `## Course reels` section of `insights.md` (8
   lines or fewer, leave other sections alone): what wins by look, style, length, posting time and `cta`
   (`offer` vs `link_in_bio`), with average views, interaction rate and, where the user reported them, DMs
   and sales, plus the post counts behind each (ignore buckets with fewer than 3 posts); then 2-3 rules for
   the course factory. Only state what the numbers show. Add one line to the email.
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
- Never post anything but `course-autopost` reels to `instagram_course` (autopostmachine.ai), and never
  post a course reel to any other channel. Never list `instagram_course` in another campaign's platforms.
- Course reels: never promise income, earnings or views (and no view disclaimers either), never invent testimonials, students or results,
  never #ad, and never show footage that isn't ours (`course_reel.py examples` is the list).
- Never submit a story video (AI-narrated) to a streamer campaign, and never add AI voice or AI
  visuals to a stream clip: campaigns like Reach ban accounts for AI content.
