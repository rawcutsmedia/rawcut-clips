# Paused campaigns (read only if the user turns one back on)

`sim-battles` (physics simulations, paused Dec 6, 2026) and `scary-stories` (narrated stories over gameplay, paused
Nov 17, 2026) are off. Their tools stay in `tools/` (`sim_maker.py`, `race_sim.py`, `story_maker.py`, `STORY_PROMPT.txt`)
and their footage in `assets/gameplay/` (free-to-use with credit, `assets/gameplay/credits.json`; never delete it).
Only the user turns a campaign back on (`active` / `paused` in `campaigns.json`). When they do, these steps and rules come
back into CLAUDE.md's jobs exactly as written here (moved out on Dec 31, 2026 to keep CLAUDE.md short), and the
"high-quality looks only" rule does not apply to them unless the user says so.

## Clip factory steps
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

## Morning job: sims
   - **Game-day sims first.** A sim whose sidecar `post_on` is today goes out about 2 hours before
     its `kickoff` (a custom `dueAt`, not a slot; if that's under 15 minutes from now, 15 minutes
     from now). Leave sims whose `post_on` is later in the queue: they wait for their day. Move sims
     whose `post_on` has passed to `queue_paused/` with their `.json` (an old game is no use). Fill
     the remaining slots with evergreen sims (no `post_on`), oldest first, and keep every TikTok post
     at least 45 minutes from the next. YouTube's 2 a day go to the day's game-day videos first.

Ledger features for sims (morning job step 11):
    For simulation videos also add, from the sidecar, `--features '{"format": "<race|battle|escape>",
    "category": "<category>", "matchup": "<matchup>", "sides": <number of sides>, "seconds":
    <duration>, "post_time": "<HH:MM>", "caption_style": "<question|take>", "game_day": <true if
    the sidecar has post_on, else false>}'` so the evening job can
    learn what wins.

## Captions: sims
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

## Evening job: learning
   **Simulations (only while `sim-battles` is active):** run `python scripts/ledger.py learn --kind sim`. When it says
   `"enough_data": true` (8+ sim posts at least a day old), rewrite the `## Simulations` section of
   `insights.md` (12 lines or fewer, leave other sections alone): what wins and loses by format,
   category, matchup, number of sides, length, posting time, caption style and hashtag, with
   average views, watched %, interaction rate and the post counts behind each (ignore buckets with
   fewer than 3 posts); then 3–5 concrete rules for tomorrow's clip factory (which formats and
   categories to make more of, which matchups to retire, one new kind of matchup to try). Only
   state what the numbers show; before there's enough data, leave the section as is. Add one line
   to the email: the single biggest lesson so far.

   **On Sundays only, and only while stories are not paused**, first update the `## Scary stories`
   section of `insights.md` from `python scripts/ledger.py stats --days 14`. Keep that section to 15 lines or fewer:
   - which story themes, title styles, posting times and hashtags (`hashtag_avg_views`) got the most
     views and which got the fewest;
   - then 3–5 concrete rules for the next week.
   Only state what the numbers show, and once there are at least 20 measured posts.

## Never (sims)
- Never choose, re-roll or edit a simulation to get a particular winner, and never say a result was
  rigged or predicted.
- Real people in simulations (politicians, celebrities, streamers, athletes; the user's call, Dec 1):
  names and colours only, never photos, likenesses or logos; race or escape formats only, never a
  battle where they damage each other; no insults, fake quotes or claims about them. Political
  matchups are balanced (equal numbers per party via `pick_by_group`), carry the on-screen note "Just
  for fun · random physics", and are never framed as a poll, a prediction, or anything about how,
  when or whether to vote. Never wars, attacks, tragedies, religion, ethnic groups or private
  individuals.

## Their last insights (moved from insights.md on Dec 31, 2026; the evening job puts them back in insights.md when a campaign returns)
### Simulations (sim-battles on @mediarawcut, started Nov 27, 2026)
- 48 measured posts (Dec 6): avg 178 views. Game-day 223 avg (22) vs evergreen 140 (26); median for sports is only 40, a few big college games carry it (Michigan-OSU 874 avg, Iron Bowl 461, SDSU-Boise 556).
  Battle 290 avg (15, watched 48%), race 140 (17, watched 28%, engagement 9%), escape 113 (16). Sports 213 (23), movies 222 (2), tech 209 (2), countries 192 (3), politics 143 (3), lifestyle 122 (7), gaming 103 (5).
  26-35 s 304 avg (9) vs 16-25 s 146 (29) vs <=15 s 157 (10, watched 57%). 2 sides 183 (39). 07:00 posts 344 (9), 16:00 205 (3), 18:00 156 (11), 12:00 0 (3, YouTube).
  Question captions 212 (32) vs take 109 (16). #collegefootball 429 (7), #ballbattle 283 (19), #satisfying 240 (24), #physics 160 (16). YouTube shows ~0 views.
- Rules (Dec 6):
  1. Prioritise big-audience college football and NFL game days; keep NBA to the best 1-2 a day (NBA mostly under 160).
  2. Battles for non-person matchups; races for people/politics only; fewer escapes.
  3. Aim for 26-35 s; question captions by default; evergreen at 07:00.
  4. Use #ballbattle, #satisfying and the sport tag.
  5. YouTube max 2/day, ~0 views; and Dec 5 YouTube hit "daily posting limit" error, so give it 1-2 per day only.
  6. Dec 1 (user): only current topics (game days, politicians in news, releases, awards, viral debates).


### Scary stories (paused since Nov 17, 2026)
- Never caught on: about 10,700 TikTok views across 40 stories and 20 Boxabl clips. Bold, specific
  hooks beat descriptive ones; TikTok drove almost all views.
