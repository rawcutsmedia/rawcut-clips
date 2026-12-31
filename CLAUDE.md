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
below only apply if it is turned back on) and scary stories. GTA stream clipping was retired on Dec 16,
2026 (the user no longer does it; its tools and campaigns were removed). Scheduled Claude
runs (the "clip factory job", the "morning job" and the "evening job") follow this file exactly. They run unattended: don't ask questions, make the safe
choice, and report what you did in the final message and the email.

## The look of every video since Dec 29, 2026 (the user's call, overrides older notes below)
- **Every new fact video is `toon3d`**, made by `tools/toon_film.py` (the user, on the leftovers remake: "I really
  like this quality ... apply this for all future videos"). It draws real 3D scenes with Blender (free, no GPU
  needed) and the CC0 KayKit models in `assets/kaykit/` (never delete them): a hero with a big glossy face in a
  proper place, the claim on screen from frame 1, a new shot every 1-2 s, 15-25 s, and a 2.4 s end card on the
  Instagram copy. Approved patterns: `facts/2026-12-29/03.json` (leftovers) and `04.json` (thermostat).
- `film3d` and `photo` no longer alternate, and since Dec 31, 2026 there is **no fallback look** (the user: "all new video
  generation to be the higher quality videos"): if `toon_film.py setup` or its render fails, make no fact video that run
  and put the exact error in the trace.
- The rules for the look are in "TOON3D" (section 9) of `tools/FACT_VIDEO_PROMPT.txt`; the JSON format is in the
  docstring of `tools/toon_film.py`; steps F1-F9 below use it.
- **Every new block story is a moving one** (the user, Dec 29, evening: the first toon3d stories "almost look like slide
  shows"; then "Yes, switch them"): the same blocky kids and places, but filmed as real movement by
  `tools/toon_motion.py`, with doors, walking, a travelling camera, in-between frames and motion blur (B0). Approved
  pattern: `stories3d/motion-example.json`. Mostly `huss`, and since Dec 31, 2026 **the longer stories are back in the mix**:
  about one story in three is a moving `short` (40-50 s; the user: "Those are good but typically we mix it up"). A moving
  short renders for about 2 hours, so a run makes one only when it has the time (B0). Two-part series (`part`) stay paused
  (two long renders, and the weakest watch rate). The voices, hooks, captions and posting rules don't change.
- **Only the high-quality looks are made, queued and posted** (the user's call, Dec 31, 2026): block stories are moving
  `toon_motion.py` stories, huss or short (sidecar `motion: true`), fact copies are `toon3d` (sidecar `fact_look: toon3d`). The older
  looks (`toon_film.py` stills stories, `block_story.py` stories, `film3d` and `photo` fact films) are never made again; the
  ones left over were moved to `queue_paused/`. The morning job skips any that turn up in `queue/`.
- **Promo reels too** (the user's "Yes", Dec 31, 2026): the standalone Instagram reels alternate a `reveal` reel and a
  `hooks` or `sleep` reel, and they may show only our high-quality videos (`course_reel.py examples` lists just the moving
  stories and toon3d fact films; `check` refuses anything else). How it really runs (`howitruns_approved` false),
  `blocky_explainer` and `info` reels are no longer made; the ones queued were moved to `queue_paused/`. This overrides the
  older standalone mix in "Auto-Post Machine promo", C2, C4 and the morning job.
- The in-between frames come from `assets/models/rife-4.25.onnx` (RIFE, MIT; only data, audited Dec 29, 2026). Never delete
  it, and never swap it for a tool or model from another repo without the user's OK: they want every repo audited first.
- Fact videos stay pictures (`toon_film.py`) for now; their heroes are objects, which `toon_motion.py` can't animate yet.

## The plan since Dec 17, 2026 (evening; the user's call, overrides older notes below)
- **TikTok `@mediarawcut` = block stories only, for good.** The user: "keep sticking with the Roblox storylines on
  TikTok (make sure they draw the audience in immediately)". The clip factory makes block stories again (B1-B8) to
  keep TikTok's queue full, and every story must pass "THE FIRST SECOND" in `tools/BLOCK_STORY_PROMPT.txt`
  (`block_story.py check` warns about each rule; fix them all). Fact videos never post on TikTok.
- **Instagram `@factaday.ai` = fact videos (with the course promo at the end) + the standalone course reels.**
  (Until Dec 29, 2026; now all `toon3d`, see above) Fact videos alternated one by one between two looks:
  `film3d`: a short animated film in the smooth toy-3D look of the "How it really runs" reels, made by
  `tools/fact_film.py` (the user: "That is much better for the facts videos"; the first one is the kitchen-sponge
  film, `facts/2026-12-17/04.json`), and `photo`: AI pictures by `tools/fact_video.py`, like the chicken video.
  Only the Instagram copy (`course_reel.py factpromo`) is queued; the TikTok copies of the Dec 16-17 fact
  videos were moved to `queue_paused/`.

## TikTok block stories since Dec 19, 2026 (the user's three lessons from a reference video)
- **Mystery hooks** (short and part): beat 1 points at something HIDDEN (a door, a wall, a well, the last
  stop: someone went and never came back), the answer is held to the last ~30% of the beats and flips the
  world, and the end leaves one last small question. Rules: "THE MYSTERY HOOK" in `tools/BLOCK_STORY_PROMPT.txt`;
  every short/part carries `"mystery": {"question", "answer_beat"}` and `block_story.py check` warns without it.
- **Vivid colour**: config `block_story.vivid` grades every block story (deep blue skies, a warm sun with real
  shadows, saturated deep-blue nights with warm lamps, vibrance, gloss, less blur). Prefer `golden`/`day` sets
  for beat 1 (the thumbnail); keep night for the scenes that need it.
- **The narrator** (short and part): Chatterbox-Turbo (`tools/chatterbox_voice.py`, config `engine`), a free
  open model with a human cadence, speaking in the timbre of the `am_fenrir` voice the user approved
  (`narrator_ref`); characters use their own Kokoro voice as the reference. The model (~3.1 GB) downloads from
  Hugging Face on the first render of a run (about 40 s; the Default environment allows huggingface.co and
  us.aws.cdn.hf.co since Dec 19, 2026). If it can't load, the render falls back to Kokoro: say so in the trace.
  short stories are 110-190 words, parts 100-180. Huss keeps its trend voice (`profiles.huss`).
- **The course line** (the user's call, Dec 19, 2026: "include my link to the course" on new TikTok posts;
  Buffer can't post comments): every TikTok block story caption ends with one last line pointing to the
  course link in the bio, after the hashtags (Caption rules). The link itself lives only in the TikTok bio,
  which the user edits.
- **Say "instructions", never "course"** (the user's call, Dec 25, 2026: "there is a stigma against
  'course'"). In every video, end card, spoken line, caption and call to action (TikTok and Instagram) the
  product is "the instructions" / "step-by-step instructions" / "the full instructions" or "Auto-Post
  Machine", never "course". The end card reads "AUTO-POST MACHINE / The Complete Instructions / Step-by-step
  instructions. Link in bio." `course_reel.py check` (and `explainer.py check`) refuse "course". Internal
  names (the `course-autopost` campaign, `course/` folder, `kind: "course"`, these notes) stay as they are.

## Rebrand to fact videos (planned Dec 16, 2026; the user's call; TikTok part replaced on Dec 17, see above)
TikTok `@mediarawcut` is switching from blocky stories to **informational fun-fact videos** (campaign
`facts`, `kind: "fact"`, mixed topics: space, animals, the human body, history, science and more; its rules
are in `campaigns.json` → `facts`). Instagram `@factaday.ai` stays the course promo page.
The fact-video tool is here: `tools/fact_video.py` (renderer), `tools/FACT_VIDEO_PROMPT.txt` (writing rules
and schema), `tools/ai_image.py` (free AI pictures), `tools/video_qa.py` (review), the skill
`.claude/skills/rawcut-video/SKILL.md`, and the steps in "Fact factory" below.
- **Switched on Dec 16, 2026 (the user's call):** `facts` is active, `clips_per_day` 2, TikTok slots 17:30
  and 20:30. YouTube stays paused.
- **Dec 17, 2026 (the user's call): the 12 block stories are back in `queue/`** and post on TikTok first
  (oldest first, so they go out before any fact video, about 6 days), then fact videos take the TikTok slots.
  No new block stories are made. **Instagram `@factaday.ai` now posts the fact videos too**: every
  queued fact video gets an Instagram copy with the course promo at the end (`course_reel.py factpromo`, a
  `course-autopost` reel with style `fact`), and every fourth Instagram post is a standalone course reel
  (Course factory, Morning job). The TikTok copy never mentions the course.
- **Fewer, better videos (the user's call, Dec 16):** fact videos go to TikTok only, **2 a day at 17:30 and
  20:30** (the evening slots win in insights.md). YouTube stays paused. The free AI-picture allowance and the
  run time go into 2 strong videos a day instead of 4 weaker ones.
- The switch happens only when the user says the fact videos are ready (they set `facts.active` true, or
  ask a session to). Then, in the same commit: `clips_per_day` 2 and `slots.tiktok` ["17:30", "20:30"] in
  `config.json`. From then on the factory makes fact videos instead of block stories (factory step 2) and
  the morning job posts them on TikTok, one per slot, with captions from the `facts` caption rules. Block
  stories still in `queue/` move to `queue_paused/` (they stay usable as course reel footage). Never mention
  the course on TikTok or YouTube (since Dec 19, TikTok block story captions end with the course line).
- Every fact must be verified on a source page opened in the same run, with the URLs in the sidecar's
  `sources` (`facts.fact_rules`). A fact that can't be confirmed is cut.
- Fact video sidecars carry `"campaign": "facts", "kind": "fact"`, `title`, `hook`, `topic`, `format`,
  `caption_style`, `duration` and `sources`, so posting and learning work unchanged; the ledger features
  are `{"format": "<sidecar format>", "topic": "<topic>", "seconds": n, "post_time": "HH:MM",
  "caption_style": "<tease|question>", "accent": "<sidecar accent>"}` and the evening job learns with
  `ledger.py learn --kind fact`, writing a `## Fact videos` section in insights.md.

## Setup outside this repo (decided with the user in chat, Dec 2026; written down Dec 16)
Claude Code is now the only place this system is managed. These live in the user's accounts, not in the
repo; change them only when the user asks.
- **Scheduled tasks** (New York time): clip factory 11:07 PM (3:07 AM until Dec 31, 2026; moved by the user so the
  slow moving stories fit, about 6 hours a run), morning job 6:07 AM, evening job 10:47 PM (it
  emails the reports to the address in its run prompt). The morning and evening jobs run in the cloud
  environment **Clipping** (it holds the Gemini key, not the Cloudflare settings). The clip factory ran in
  **Default** from Dec 17 to Dec 24, 2026, but those tasks had no repository and couldn't push, so since Dec 25
  the original factory task runs in **Clipping** again and skips picture-based videos (Clip factory step 0).
  Disabled: memebot daily report. The GTA and Boxabl clipping tasks (laptop reminder, GTA clip
  download, GTA submit-link alert, PC clip top-up) were deleted on Dec 16, 2026.
- **Cloud environment Default, keys** (never in the repo): the Gemini voice key and, since Dec 16, a
  **Cloudflare Workers AI** token are *network secrets*: the agent proxy adds them to requests for their
  hosts. Workers AI: call `https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/ai/run/<model>`
  with NO Authorization header of your own (the proxy adds `Authorization: Bearer <token>` for
  `api.cloudflare.com`); the account id is the environment variable `CLOUDFLARE_ACCOUNT_ID`. The user
  added both on Dec 16; a first test call from a new session hasn't been confirmed yet. The token
  never appears in the session, so never ask for it or read it from a variable. A chat started before a
  secret was added can't use it; start a new session. Higgsfield was considered (Dec 14: paid API
  balance, $5 minimum, priced per second of video) and is not set up.
- **Course sales** (the user manages these). Confirmed done: the Payhip product (with the cover) and
  the coupon `MACHINE` (25% off); PayPal business account with public business name "Auto-Post
  Machine" and card statement short name "AUTOPOST". Recommended to the user but NOT confirmed: Payhip
  store username `autopostmachine`, PDF stamping on, the coupon capped at 50 uses with expiry Jan 25,
  2027 (Payhip expiry is UTC), the course email as PayPal's primary email, and a test purchase to check
  buyers never see the user's name. Ask the user before relying on any of these. Pricing idea (advice, not a decision): consider $29 after 15-20 sales with real
  reviews. Never change the price in captions unless `campaigns.json` changes.
- **Instagram @factaday.ai profile** (renamed from @autopostmachine.ai on Dec 17, 2026, the user's call: the
  page now posts daily fact videos with the course promo at the end; the course keeps the name
  "Auto-Post Machine"; old videos and the first posts still say @autopostmachine.ai, which anyone can now
  claim, so never send people there). Recommended, not confirmed: name field "Fact a Day · Made by AI";
  bio "A useful fact every day, made and posted by AI. / Want your own? Step-by-step course ↓ / First 50 get
  25% off: DM "MACHINE" by Jan 24", with the Payhip link; bio link = the
  Payhip product link, link title "Get the course (25% off)", "Get the course" after Jan 24, 2027; reel
  downloads and reuse/remix turned off, and TikTok downloads off.
- **DM reply the user sends by hand** (Claude never touches DMs): "Hey! Your code is MACHINE: 25% off
  for the first 50 buyers, through Jan 24. Here's the course: <Payhip link>".
- **The course itself** is a Claude Doc in the user's account ("Auto-Post Machine: The Complete Course",
  19 pages); the PDF sold is exported from it with a diagonal image watermark (so copied prompts stay
  clean) and a license line in every page footer. The profile picture options and the Payhip cover
  (navy and lime, gear + play button) are on the user's design canvas. Course reels match that look.
- **Retired reels**: the two "How it really runs" episodes in `queue_paused/` (Dec 15) and the first
  episode posted Dec 14 named the tools and files behind the machine; never post or reuse them (Keep the
  recipe in the course).

## Open items (Dec 16, 2026)
- The fact-video tool and its skill files are coming from the user: add its factory steps (step 2),
  then the user turns on `facts` and YouTube. TikTok/YouTube names, bios and pictures for the fact
  theme aren't made yet.
- This repo is public, so the whole machine (the course's "skill files") can be read for free, and
  both accounts are linked here. Moving video hosting off GitHub so the repo can go private was
  suggested and not decided.
- GitHub may still serve the old pre-Dec 16 commits (which held personal details) by exact link; the
  user is asking GitHub Support to purge them. Never re-add anything personal.
- On the user's laptop: delete the Windows scheduled task "Rawcut GTA clips" (the user does this).
- The first "How it really runs" reel (posted Dec 14) names the tools; the user may archive it on
  Instagram.

## Fixed facts
- Buffer organization: "My organization", id `6ad639a2de0f08ea4b18d4a9` (Free plan).
- Channel IDs are in `config.json` → `buffer.channels`. Platforms with `null` are not connected; skip them.
  - **YouTube is paused since Dec 15, 2026 (the user's call, until they change the content):**
    `youtube` is `null`, so nothing posts there; its channel id is kept in `youtube_paused`. Never move
    it back yourself; only the user turns YouTube back on.
  - TikTok `@mediarawcut`, YouTube "Raw Cut Media". Rawcut's own Instagram (`instagram`) is not connected yet.
  - `instagram_course` = the Instagram account `factaday.ai` (added Dec 14, 2026). It belongs to the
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
- `block-stories` (not paid; no #ad; `kind: "blockstory"`) is TikTok's content (since Dec 6, 2026; briefly
  meant to give way to fact videos on Dec 16, then kept for good on Dec 17, the user's call): the factory
  makes new ones every run (factory step 2). The 12 already rendered went back into `queue/` on Dec 17 (the user's call) and
  post on TikTok before the fact videos. Nothing needs the user's laptop. The 8 old-style
  2-minute stories made before Dec 9 are parked in `queue_paused/` (not posted).
- `course-autopost` (`kind: "course"`, not paid, no #ad: it's the user's own product) promotes the user's
  course "Auto-Post Machine: The Complete Course" with AI-made Reels on `instagram_course`,
  `posts_per_day` (2, the user's call on Dec 14: 12:30 PM and 6:30 PM) on top of `clips_per_day`. It runs only while `active: true`. The clip factory makes
  the reels (Course factory below) and the morning job posts them. Its facts, the launch offer and its
  rules are in **"Auto-Post Machine promo"** below and in its `campaigns.json` entry. Never set `active`,
  `offer.active` or `product.checkout_url` yourself.

## Auto-Post Machine promo (Instagram @factaday.ai)
Facts (course live since Dec 14, 2026):
- Product: "Auto-Post Machine: The Complete Course", a 19-page watermarked PDF sold on Payhip for **$19**.
  The Payhip link is in the Instagram bio; captions never contain a URL, they say "Link in bio".
- What it covers (use it for promo ideas): account setup; the daily loop (make, post, learn); picking a
  content style; the copy-paste build prompt with add-ons for different video types; making videos people
  watch to the end; scheduled tasks that run on their own; a learning loop that checks views and improves
  the next videos; troubleshooting and account-safety rules; bonuses on clipping and promoting your own
  product. Buyers need a paid Claude plan (Pro or higher), plus free Buffer and GitHub accounts.
- The course includes the entire skill files, ready to copy and paste into Claude. Every reel says so.
- **The mix since Dec 17, 2026 (the user's call): three of every four course posts are our fact videos with
  the promo at the end** (style `fact`, look `fact`: the full fact video, then the course end card with one
  spoken line that AI made and posted it and the course has the entire skill files; made by
  `python tools/course_reel.py factpromo`). Every fourth course post is a standalone course reel, mixed as
  follows (the Dec 14-15 mix, now for standalone reels only).
- **Standalone reels: "How it really runs" is the main format.** Every other standalone post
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
  `link_in_bio`: "Step-by-step instructions. Link in bio." Small wording changes are fine; the facts are not.
- Posts due **from Jan 25, 2027**, or as soon as the user says the 50 codes ran out (they set
  `offer.active` false): never mention the discount or the code again. Always `price_link`: "The complete
  instructions are $19. Link in bio."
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
  teases one idea at that level and leaves the how to the course ("The full setup is in the instructions.").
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
  finished videos are parked in `queue_paused/`. Boxabl clipping (Content Rewards) is retired and removed
  (Dec 16, 2026), like GTA clipping.
- GTA stream clipping (Content Rewards streamer campaigns) is **retired** since Dec 16, 2026: never
  make, post or submit stream clips. Old `kind: "stream"` rows stay in the ledger as history only.
- **Sound effects** (since Dec 17, 2026, the user's call) come from a CC0 sound library in `assets/sfx/kit/`
  (137 sounds from Wyzowl's SFX Kit, public domain, no credit needed) through `tools/sfx_kit.py`, which places
  each sound so its hit lands exactly on its moment. Every tool gets them through `block_story.sfx()`. Never
  delete `assets/sfx/kit/`; never add sounds from anywhere else without the user's OK.
- **Motion** in fact videos follows motion-design rules in config `fact_video.motion` (springy entrances just
  before their word, exits instead of vanishing, motion-blur whips on some cuts, a flash only on the reveal).
- Background gameplay lives in `assets/gameplay/` with credits in `assets/gameplay/credits.json`.
  It's free-to-use footage that requires credit. Never delete it.

## Clip factory job (make the videos)
Goal: keep at least `factory.min_queue_days` × `clips_per_day` videos in `queue/` (3 × 2 = 6) for TikTok, and
enough Instagram copies of fact videos for the course queue (F2).
0. Since Dec 25, 2026 the clip factory runs in **Clipping** again (the only factory task that can push; the
   Default copies had no repository and lost their videos). Clipping has no Cloudflare pictures
   (`CLOUDFLARE_ACCOUNT_ID` unset), so in that case make nothing that needs AI pictures: fact videos are
   `toon3d` anyway (F2), standalone course reels are never `info` (C2), and say "no Cloudflare: picture videos
   skipped" in the trace. Block stories, `toon3d` and `film3d` films and the other course reels need no pictures.
   Before rendering anything, check you can push (`git push --dry-run origin HEAD:main`); if refused, write the
   trace with the exact error and stop.
1. `git pull --rebase origin main`, then `python scripts/ledger.py summary`. need = target −
   `queue_clips`, at most `block_story.max_per_run` (3 since Dec 31, 2026; the 5:00 AM render cutoff in B0 sets the real limit: a moving
   huss takes about 45-75 min, a moving short about 2 hours)
   or `factory.max_clips_per_run` for sims. If need is 0, stop and say "Queue is full" (for sims:
   still do S2 and make the game-day videos for the next 2 days first).
   **Always leave a trace:** before finishing, whatever happened (success, "Queue is full", or a
   failure at any step), write `log/factory_last.json` = `{"run_at": "<ISO time>", "need": n, "made": n,
   "course_need": n, "course_made": n, "step_failed": "<F1..F9, B1..B8, C1..C7 or null>", "error": "<the exact error text or null>"}` and commit and push it
   (with the videos when there are any). A failed run must still push this file so the problem can be
   seen and fixed.
2. Since Dec 17: if `block-stories` is active, make block stories for TikTok (steps B1–B8, need from step 1), and
   if `facts` is active, also make fact videos for Instagram (steps F1–F9; their own need, F2). A failure in one
   doesn't stop the other. If neither is active: if `sim-battles` is
   active, make simulations (steps S1–S5). Otherwise, if `scary-stories` is active and not paused,
   follow "Story factory" below. If none, stop and say "No active campaign to make videos for."
3. Then, separately, if `course-autopost` is active, make course reels (steps C1–C7). A full Rawcut queue
   ("Queue is full") doesn't skip this step, and a course failure doesn't undo the block stories: commit
   what's good and record the failed step.

### Block story factory (while `block-stories` is active)
B0. **Read the skill `.claude/skills/blocky-stories/SKILL.md` first** (the user's quality guide, Dec 30, 2026: takes,
    timing, camera, faces, hooks, endings and the final checklist), then follow these steps.
    **The look (since the evening of Dec 29, 2026, the user's call): every story really moves**, made with
    `tools/toon_motion.py`: people walk, open doors, shove and climb in real 3D rooms and the camera travels with them (the
    user on the stills version: "they almost look like slide shows"). Follow B1-B8 with these changes; the steps'
    `block_story.py` commands are no longer used for stories (no fallback since Dec 31, 2026).
    - Setup: B1, plus `pip install -q --break-system-packages pillow opencv-python-headless` and
      `python tools/toon_film.py setup` (Blender; try twice). `block_story.py doctor` (B1) no longer matters for stories:
      if its OpenGL check fails but Blender works, carry on.
    - How many and which: at most `block_story.max_per_run` (3) a run, and no render starts after 5:00 AM. Mostly `huss`
      (15-20 s), and one TikTok story in three is a longer moving `short` (40-50 s, 110-140 words, a mystery hook, the Chatterbox narrator), the user's call, Dec 31, 2026 ("Those are good but typically we mix it up"). **A short is due** when neither of the last 2 stories in `stories3d/log.jsonl` was a
      `short`; make it only if the run started before 1:00 AM New York time (it needs about 2 hours: 90 min render, 25 min
      make), and then as story 1. At a later start (a delayed or re-run factory) make huss only and say "short due, no time" in the
      trace. A short follows THE MYSTERY HOOK and THE VOICE in the prompt, the insights rules (a tight middle, the hook in
      the first second, no "Part 2?" cliffhanger ending), and carries `"mystery"`; the shot rules are the same as huss, with
      more rooms and scenes. Never start a two-part series (`part` stays paused). Skip the old format mix in B2.
    - Write: B2 and B3 for the story itself, but the JSON is the moving format: read the docstring of `tools/toon_motion.py`
      and "SCENES THAT MOVE" at the end of BLOCK_STORY_PROMPT.txt, and copy the shape of `stories3d/motion-example.json` (the
      approved pattern) and `stories3d/motion-example-2.json`. Then `python tools/toon_motion.py check <file>` until there are
      no errors and no warnings (it makes the voice first, about a minute).
    - Look (instead of B4): `python tools/toon_motion.py preview <file> --out $CLIPKIT_WORK/pv/<NN>` (about 3 minutes) and look
      at sheet.png, which shows two pictures a second in order. Fix the JSON and preview again until every item of the
      "LOOK AT THE SHEET" list in the prompt is right; unchanged scenes are kept, so a second preview is quick. At most 4 rounds.
    - Render (instead of B5): `python tools/toon_motion.py render <file>` in the background with a log, one film at a time
      (30-40 minutes). Check the log with waits of a few minutes and don't end the run while it's going, because the workspace
      stops soon after. If it stops, run it again: it continues. Then `python tools/toon_motion.py make <file> --out queue`
      (about 10 minutes, so always in the background, never two at once; run it again if it was cut off. The video only
      appears in `queue/` when it's whole).
    - Check: B6 as it is, plus `python tools/video_qa.py`. Log: B7 with `"look": "toon3d"` and `"motion": true`.
    - Commit and push (B8, privacy scan first) after **each** finished story, so a run that stops early loses nothing.
    - Order of the run: write and preview story 1 (the short when one is due), render it; while it renders, write story 2
      (no preview then); then story 2, then story 3 if there's time; then the fact films (F). If `course_fact_clips` is 2 or less, make one fact film before story 2. The morning job starts
      at 6:07 AM: start no new render after 5:00 AM New York time.
    - **No fallback looks** (the user's call, Dec 31, 2026: "I want all new video generation to be the higher quality videos"):
      if a moving story can't be finished, make no story from it. Never queue a `toon_film.py` stills story or a
      `block_story.py` story; put the exact error in the trace (`step_failed: "B0"`). The queue holds a buffer, and the
      evening email shows the error so it gets fixed.
B1. Set up: `pip install -q --break-system-packages moderngl glcontext pygame-ce numpy scipy
    imageio-ffmpeg soundfile sherpa-onnx kokoro-onnx==0.6.1 onnxruntime "tokenizers<1" huggingface_hub`, then (the renderer needs Mesa's EGL, which a
    fresh workspace lacks) `ldconfig -p | grep -q libEGL.so.1 || (apt-get update -qq && apt-get install -y -qq
    libegl1 libegl-mesa0 libgl1-mesa-dri)` (with `sudo` if not root), and `export CLIPKIT_WORK=$HOME/rawcut-work`.
    (sherpa-onnx is the speech recogniser that checks every narrated line and re-records slurred ones;
    its model downloads from GitHub once.)
    The renderer draws with the workspace's software OpenGL (Mesa llvmpipe, no GPU). Check it with
    `python tools/block_story.py doctor` (it tests OpenGL, the voice and ffmpeg, and prints what's
    wrong). If it reports a problem, try its suggested fix once; if it still fails, record the exact
    error in `log/factory_last.json` (see above), push, and stop. The narrator voice downloads from GitHub on first use (keep kokoro-onnx pinned).
B2. Learn first: read `tools/BLOCK_STORY_PROMPT.txt` (the writing rules, THE FIRST SECOND, THE MYSTERY HOOK, THE VOICE, WHAT WINS, the
    formats and the JSON format) in full, the `## Block stories` section of `insights.md` (what gets views; it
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
    narrator for short/part: the narrator voice is fixed in config, `am_fenrir` since Dec 19, 2026 (the
    user wanted a catchy, human, emotional narrator who never rushes: the most expressive stock voice, about
    2.5 words a second with real pauses; it replaced `am_adam`); huss shorts instead
    get the trend's own voice and cadence automatically (Dec 9, the user: the slow voice sounded robotic
    there): the same voice sped up 1.25x with the pitch rising (1.33x until Dec 17, when the user found it a tad too fast), fast and deadpan, and each "Huss. Huss.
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

### Fact factory (while `facts` is active)
The how-to lives in the skill `.claude/skills/rawcut-video/SKILL.md` (read it first); these are the steps.
F1. Set up: the B1 pip line plus `pillow opencv-python-headless`, `export CLIPKIT_WORK=$HOME/rawcut-work`, then
    `python tools/toon_film.py setup` (gets Blender from PyPI, about a minute, and tests it). If it fails, try
    once more; if it still fails, make no fact video this run (no `film3d` fallback since Dec 31, 2026) and put
    the exact error in the trace (`step_failed: "F1"`).
F2. need (Instagram only since Dec 17: 3 of 4 course posts) = ceil(0.75 × `min_queue_days` × `posts_per_day` of
    `course-autopost`) − `course_fact_clips` (from `ledger.py summary`; today 5 − copies), at most
    `fact_video.max_per_run` (2: a `toon3d` film renders for about 20 minutes). If need is 0, skip to F9.
    **Look:** always `toon3d` (since Dec 29, 2026; no pictures needed). No other look (Dec 31, 2026).
F3. Learn first: read `campaigns.json` → `facts` in full, `## Fact videos` in insights.md (if there is one),
    `tools/FACT_VIDEO_PROMPT.txt` and the last 60 lines of `facts/log.jsonl` (topics, facts, hooks, accents
    already used: never repeat a fact or a hook; rotate topics and accents).
F4. Research: for each video pick a topic the log hasn't used lately and 3-4 candidate facts. Verify each
    candidate on at least two reliable pages opened now (WebFetch). If the Agent tool is available, spawn one
    research subagent per candidate in parallel with the "Research" prompt in the skill; otherwise do it
    yourself. Keep only facts confirmed by two independent sources; take the most surprising.
F5. Write `facts/<YYYY-MM-DD>/<NN>.json` (NN continues the day's numbering). `toon3d`: per section "TOON3D" of
    FACT_VIDEO_PROMPT.txt and the docstring of `tools/toon_film.py`, then `python tools/toon_film.py check <file>`
    until ok (fix the warnings too). Older looks, `photo`: per FACT_VIDEO_PROMPT.txt,
    then `python tools/fact_video.py check <file>` until ok. `film3d`: per the docstring of `tools/fact_film.py`
    and section "FILM3D" of FACT_VIDEO_PROMPT.txt (`facts/2026-12-17/04.json` is the approved pattern), then
    `python tools/fact_film.py check <file>` until ok with no warnings.
F6. `toon3d`: `python tools/toon_film.py stills <file> --out $CLIPKIT_WORK/stills/<NN>` (rough, a few seconds a shot)
    and LOOK at sheet.png: the hero big, its whole face visible and the right mood; every shot a clearly different
    picture; nothing sunk into something else, cut off, or behind the captions or the badge; the claim readable. Fix
    the JSON and look again until it's right, because the good render is slow. Then start the good render in the
    background with a log file: `python tools/toon_film.py render <file>` (1-3 minutes a shot; if it stops, run it
    again, it continues). Render one film at a time, never two side by side (order of the run: B0).
    `film3d`: `python tools/fact_film.py stills <file> --out $CLIPKIT_WORK/stills/<NN>`; put the stills on one
    contact sheet and LOOK: every prop whole, centred and readable, nothing behind the captions or badges, the
    props doing something on every line, no two lines on the same still picture. Fix the JSON and look again.
    `photo` pictures: `python tools/fact_video.py stills <file> --out $CLIPKIT_WORK/stills/<NN>` and LOOK at
    shots.jpg and every beat frame. Wrong subject, text or letters, extra limbs, melted faces, or the subject
    under the captions → `python tools/fact_video.py regen <file> b3s1 ...` (or `--prompt` with a better
    description for one shot). At most 2 regens per shot, then rewrite that beat's picture idea.
    Exit code 3 = today's free pictures are used up: stop making fact videos this run (record it).
F7. Render into the work folder, not the queue (TikTok doesn't take fact videos): `python tools/toon_film.py make
    <file> --out $CLIPKIT_WORK/facts_out` (about 2 min once F6's render is done), `python tools/fact_film.py make
    <file> --out $CLIPKIT_WORK/facts_out` (about 1-2 min) or `python tools/fact_video.py make <file> --out
    $CLIPKIT_WORK/facts_out` (2-4 min). The fact video never mentions the course.
F8. Review: `python tools/video_qa.py <video> --out $CLIPKIT_WORK/qa/<NN> --target <seconds>` and look at
    grid.jpg and hook.jpg; if the Agent tool is available, also spawn a fresh "Verifier" subagent (skill) on
    them. Fix any failure (regen a shot, edit the spec) and make again; max 2 remakes, else delete that video
    from queue/ and record why. Never queue a video made with `AI_IMAGE_MOCK`.
F8b. Instagram copy (while `course-autopost` is active): for every `toon3d` video that passed F8, run
    `python tools/toon_film.py endcard $CLIPKIT_WORK/facts_out/<video>.mp4 --out queue` (2.4 s end card with no spoken
    line, sidecar `fact_look` toon3d, everything else the same as below) and look at a frame from its last second.
    For a `film3d` or `photo` video that passed F8, run
    `python tools/course_reel.py factpromo $CLIPKIT_WORK/facts_out/<video>.mp4 --out queue`. It writes
    `queue/<...>-factpromo-<...>.mp4` (sidecar `fact_look` film3d or photo) (campaign `course-autopost`, kind `course`, style `fact`): the same video
    plus the course end card with a spoken promo line (about 6-7 s; the line rotates, `--say` for your own:
    say AI made and posted it and the course has the entire skill files; follow "Keep the recipe in the
    course"). Look at a frame from the last 2 seconds (the end card, readable). Never make one for a video
    that failed review.
F9. Append one line per queued video to `facts/log.jsonl`: `{"date", "file", "video", "topic", "format", "look",
    "title", "hook", "facts": [claims], "accent", "mood", "shots", "image_models"}` (`look` toon3d, film3d or photo; video =
    the queued Instagram copy). Commit and push the
    specs, `facts/log.jsonl`, `log/ai_images.json` and the queue files (both copies) with the trace. Also append
    one line per Instagram copy to `course/log.jsonl` (`"style": "fact"`, `"look": "fact"`, the fact `hook`,
    `"voice"` the sidecar's `promo_voice`, or null for `toon3d`).

### Course factory (while `course-autopost` is active)
Reels promoting the user's course on `instagram_course`. They sell one idea, never a single format: use
AI to manage your social media accounts, one system that makes and posts AI content every day on
autopilot, whatever the niche (story animations,
physics simulations, AI-narrated stories, faceless explainers, clips). Our own videos are the proof.
C1. Standalone reels are one course post in four (the fact factory makes the other three, F8b), so
    need = ceil(0.25 × `min_queue_days` × `posts_per_day`) (= 2) − `course_standalone_clips` (from
    `ledger.py summary`), at most 2 per run. If need is 0 or less, skip to the trace. The renderers need the B1
    setup (do it once even when the block-story queue is full).
C2. Learn first: read the `course-autopost` entry in `campaigns.json` in full (`pitch`, `true_claims`,
    `styles`, `looks`, `caption_rules`, `clip_rules`), the `## Course reels` section of `insights.md` if
    there is one, and the last 30 lines of `course/log.jsonl` (hooks, styles and looks already used).
    **The standalone mix (Dec 14-15, now for the standalone quarter): How it really runs is the main format.** Keep the standalone reels at about
    half How it really runs episodes (`howitruns`, next topic from the episode list in "Auto-Post Machine
    promo"), about a third `reveal` reels (story first, reveal last), and the rest alternating `blocky`
    (`blocky_explainer`, `hooks`, `sleep`: our blocky characters and videos; rotate the least recently
    used) and `info` promo reels (a smooth AI voiceover over AI-generated pictures, no blocky characters).
    Without Cloudflare pictures (step 0) make no `info` reel; take the next kind instead.
    **Since Dec 31, 2026 this mix is replaced** (see "The look of every video"): alternate `reveal` and `hooks`/`sleep`
    (the opposite of the last standalone reel in `course/log.jsonl`), always over videos from `course_reel.py examples`. A
    `hooks` reel shows 2+ content types (story animations and fact films are the two we have); a `reveal` reel cuts its
    story before the twist (a huss short: at the last "Except me" beat, 10-14 s in).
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
      now."), the step-by-step instructions, the skill files line, and the last beat names the product ("It's
      called Auto-Post Machine."). `course/2026-12-14/01.json` is the approved pattern. Then check,
      physics and stills exactly as B3-B4, and `python tools/course_reel.py check <file>` (skill files and
      honesty).
    - `info`: a `tools/course_reel.py` spec with `"style": "info"` and 6-9 `beats`, each `{"say": "one or
      two spoken sentences", "title": "3-7 words on screen", "image": "what the AI picture shows"}`
      (80-140 words, 30-50 s; `course/2026-12-14/03.json` is the pattern). Teach one useful thing about
      letting AI make and post your videos, in plain words, then the instructions and the skill files. Image
      prompts describe objects and scenes (phones, calendars, dashboards, production lines, documents),
      never text, logos, real people or blocky characters; the cover colours are added for you. Pictures come
      from the free Cloudflare allowance first (`tools/ai_image.py`; course has 2000 neurons reserved a day,
      about 19 pictures), then Gemini. The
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
    **Every reel says the instructions include the entire skill files, ready to copy and paste into Claude**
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
    "look": "<blocky|info|story|fact>", "title": "...", "hook": "...", "voice": "<the sidecar's voice, info and reveal>",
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
4. Work out which clips are allowed, up to `clips_per_day` (currently 2, so one clip per slot;
   every clip goes to every connected platform in its campaign's `platforms`). Never post a clip
   with sidecar `kind: "stream"` (retired GTA clipping).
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
   - **Only the high-quality looks** (the user's call, Dec 31, 2026): post a block story only if its sidecar has
     `"motion": true`, and a fact copy only if its sidecar `fact_look` is `toon3d`. Move any other block story or fact
     copy found in `queue/` to `queue_paused/` with its `.json` and say so in the summary.
   - **TikTok since Dec 17 (evening):** block stories only (campaign `facts` has no platforms; any fact video
     with campaign `facts` left in `queue/` is moved to `queue_paused/`, never posted).
   - **Course reels** (`kind: "course"`, campaign `course-autopost`, only while it is active): on top of
     `clips_per_day`, up to the campaign's `posts_per_day` (2) a day. **Since Dec 17 (the user's call), three
     of every four course posts are fact copies** (sidecar `style` `fact`): if fewer than 3 of the last 3 course
     posts in the ledger (feature `style`) were `fact`, post the oldest fact copy (since Dec 29, 2026 the looks no longer alternate); otherwise
     post a standalone reel (since Dec 31, 2026: the oldest queued `reveal`, `hooks` or `sleep` reel; move any
     `howitruns`/`explainer`, `blocky_explainer` or `info` reel to `queue_paused/`; the factory alternates the kinds). Before Dec 31: among standalone reels every other one is a How it really runs episode: if the
     last standalone course post in the ledger wasn't one (feature `format` not `explainer`), post the oldest
     queued reel whose sidecar `format` is `explainer`; if it was, post the oldest other standalone reel: a
     `reveal` (sidecar `style`), unless the last two non-explainer standalone posts were both reveals, then a
     `blocky` or `info` reel (the other look from the last one of those). If the kind it's due for isn't
     queued, post what is. They go **only** to `instagram_course`, at its slot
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
    "cliffhanger": <true if the story ends on an open question>, "motion": <true if the sidecar says so, else false>}'`.
    For course reels (`--platform instagram_course --campaign course-autopost`) add `--features
    '{"style": "<blocky_explainer|hooks|sleep|info|howitruns|reveal|fact>", "fact_look": "<toon3d|film3d|photo, fact copies only>", "format": "<explainer|promo>" (the sidecar's
    `format`: explainer = How it really runs, promo = every other course reel), "look": "<blocky|info|story|fact>", "hook": "<the reel's hook>",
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
- TikTok caption: under 150 characters before the credit and hashtags. Hashtags go at the end (block
  stories add the course line after them).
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
  **TikTok only, since Dec 19, 2026 (the user's call): the caption's very last line, after the hashtags, is
  the course line** "Want to know how this is made? Full instructions in bio." Small wording changes are
  fine ("How this channel runs itself: instructions in bio."), but always "in bio", never the word
  "course" (Dec 25), a URL, price, code or the product name, and never on YouTube. Leave TikTok's "Your brand" label off (`isBrandOrganic`
  false; the user's call, Dec 19, 2026).
- Course reels (`kind: "course"`, Instagram `factaday.ai`): follow "Auto-Post Machine promo"
  above and the campaign's `caption_rules`. Line 1 = the hook (the sidecar's `hook` or a close variant,
  under 80 characters). Then 1-2 short lines of the pitch from `pitch`/`true_claims`/`product.covers`: AI
  makes your videos and posts them every day, naming a few content types (never just one format). Then
  the hashtags on their own line (`hashtags.how_to_use`: `#aiautomation`, 2 rotated `core` tags and the
  style's `by_topic` tag). Fact copies (`fact`, since Dec 17): line 1 = the fact video's
  hook in new words (a tease or a question, never the answer), line 2 = "Made and posted by AI, start to
  finish." (vary it), then the hashtags (`#aiautomation`, `#didyouknow`, 1 rotated `core` tag, and one of the
  `facts` campaign's tags for the topic), then the call to action. Reveal reels (`reveal`): line 1 = the story's own hook (the sidecar `hook`),
  line 2 = the turn in new words ("Nobody made this by hand. AI wrote, animated, voiced and posted it."),
  then the pitch line. The very last line is the call to action from "Auto-Post Machine promo" (offer
  / link in bio alternating through Jan 24, 2027; the $19 price line after); never a URL. At most 2
  emojis. Example (lines separated by blank lines): "I haven't uploaded a video by hand in weeks 😴 /
  AI makes my videos and posts them every day: story animations, physics sims, AI-narrated stories, on
  TikTok, YouTube and Instagram. / #aiautomation #contentautomation #aitools #aianimation / First 50 get
  25% off. DM MACHINE for the code (ends Jan 24)"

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
7. Cleanup: `python scripts/cleanup.py` deletes videos whose posts all finished more than
   `cleanup_after_days` ago (Buffer has already uploaded them to the platforms).
   **On Sundays only, and only while stories are not paused**, first update the `## Scary stories`
   section of `insights.md` from `python scripts/ledger.py stats --days 14`. Keep that section to 15 lines or fewer:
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
- Never put API keys, emails or tokens in this repo. It's public. Never write the user's name, email,
  computer paths (`C:\Users\<name>`, `/Users/<name>`, OneDrive folders), town or any other personal detail into
  any file, commit message, log, caption or spec. Use placeholders like `%USERPROFILE%` and `~`.
- **Before every commit and push**, run `python scripts/privacy_scan.py`. If it exits 1, remove or replace
  every finding (never copy a finding into the commit, the trace or a log) and run it again; push only
  when it says clean. The twice-daily privacy audit (a separate scheduled task) also checks every branch.
- Never push to a `claude/` branch: old branches keep old files public even after main is cleaned, and
  sessions can't delete branches (only the user can, on GitHub). If the Sunday squash prints a NOTE about
  `claude/*` branches, put that line in the evening email so the user can delete them.
- Never write the private search terms (the user's name, email and so on) into the repo, not even into
  the scanner or a test; they live only in the environment and the audit's private settings.
- Never retry a failed Buffer call more than once. Log it and move on.
- Never present a story as true, as a real Reddit post, or as about a real person.
- Never delete or move files on the user's computer.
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
- Never post anything but `course-autopost` reels to `instagram_course` (factaday.ai), and never
  post a course reel to any other channel. Never list `instagram_course` in another campaign's platforms.
- Course reels: never promise income, earnings or views (and no view disclaimers either), never invent testimonials, students or results,
  never #ad, and never show footage that isn't ours (`course_reel.py examples` is the list).
- Never make, post or submit GTA or other streamer clips (retired Dec 16, 2026).
