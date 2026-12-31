---
name: rawcut-video
description: Make, fix or review Rawcut Media videos with the rawcut-clips repo tools - fact videos for TikTok, Auto-Post Machine promo reels for Instagram, free AI pictures, video review - or add a new video niche. Use in the scheduled factory runs and in any chat about these videos.
---

# Rawcut video skill

How to make the videos well. The repo's `CLAUDE.md` is the rulebook for what to make, when, and how it's
posted; if anything here disagrees with it, CLAUDE.md wins.

## Where everything is
- Repo: `rawcutsmedia/rawcut-clips` (public). Not in this session? `git clone https://github.com/rawcutsmedia/rawcut-clips.git`
- Since Dec 17, 2026: TikTok posts block stories only (`tools/block_story.py`, "THE FIRST SECOND" rules); fact
  videos go to Instagram only and alternate two looks: `film3d` (`tools/fact_film.py`, smooth toy-3D animated
  film; FACT_VIDEO_PROMPT.txt section 8) and `photo` (`tools/fact_video.py`). See CLAUDE.md "The plan since Dec 17".
- **Since Dec 29, 2026 every new fact video is `toon3d`**: `tools/toon_film.py` (Blender scenes, a hero with a face, the
  claim on screen first, 15-25 s). The two looks above are no longer made (no fallback since Dec 31, 2026: every new video is the high-quality look). Writing rules:
  FACT_VIDEO_PROMPT.txt section 9; format: the tool's docstring; steps: "Making a fact video (toon3d)" below.
- Since Dec 19, 2026: short/part block stories need a mystery hook ("THE MYSTERY HOOK", a `mystery` key), use the
  vivid colour grade (config `block_story.vivid`) and the am_fenrir storyteller narrator. See CLAUDE.md.
- Fact videos: `tools/fact_video.py` (renderer), `tools/FACT_VIDEO_PROMPT.txt` (writing rules + JSON schema),
  `facts/<date>/<NN>.json` (specs), `facts/log.jsonl` (what's been made).
- Promo reels: `tools/course_reel.py` (info/hooks/sleep/reveal reels), `tools/explainer.py` (How it really runs),
  `tools/block_story.py` (blocky explainers); rules in `campaigns.json` → `course-autopost` and CLAUDE.md.
- Free AI pictures for every tool: `tools/ai_image.py` (Cloudflare FLUX; `budget`, `doctor`).
- Review any video: `tools/video_qa.py`.
- Settings: `config.json` → `fact_video`, `ai_images`, `course_reel`. Learning: `insights.md`, `log/posts.jsonl`.

## Ground rules (never break these)
1. The repo is public: never write keys, tokens, emails or the user's real name into any file or commit.
   Secrets (Cloudflare, Gemini) come from the environment only.
2. Every finished video goes to `queue/<name>.mp4` with its `<name>.json` sidecar, exactly as the tool writes
   it, so the morning (post) and evening (learn) jobs keep working. Don't hand-edit sidecars.
3. Scheduled runs push to `main`. In a chat, render and show the video; commit or push only if asked.
4. Never queue a video rendered with `AI_IMAGE_MOCK=1` (placeholder pictures).
5. Don't turn campaigns on or off, or change posting times, unless the user says so.

## Setup (fresh workspace)
```bash
pip install -q --break-system-packages pygame-ce numpy scipy imageio-ffmpeg soundfile sherpa-onnx kokoro-onnx==0.6.1 pillow
export CLIPKIT_WORK=$HOME/rawcut-work
python tools/ai_image.py budget      # free pictures left today; `doctor` if anything fails
```
Pictures need `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in the environment and `api.cloudflare.com`
allowed in its network settings. Without them, say so plainly (run `doctor`, quote its output) and stop;
don't invent a workaround. Voice models download from GitHub on first use (about 1 minute).

## Making a fact video (toon3d, the default since Dec 29, 2026)
Read, research and write as in steps 1-3 of the next section, but write the film per FACT_VIDEO_PROMPT.txt section 9.
```bash
pip install -q --break-system-packages opencv-python-headless
python tools/toon_film.py setup                                  # Blender, about a minute
python tools/toon_film.py check  facts/<date>/<NN>.json          # until ok
python tools/toon_film.py stills facts/<date>/<NN>.json --out <dir>   # LOOK at sheet.png, fix, repeat
nohup python tools/toon_film.py render facts/<date>/<NN>.json > render.log 2>&1 &   # 15-25 min; rerun = continue
python tools/toon_film.py make   facts/<date>/<NN>.json --out <dir>
python tools/video_qa.py <video> --out <dir>                     # look at grid.jpg and hook.jpg
python tools/toon_film.py endcard <video> --out <dir>            # the Instagram copy
```

## Making a blocky story (moving scenes, the default since the evening of Dec 29, 2026)
The full quality guide is the skill `.claude/skills/blocky-stories/SKILL.md` (the user's, Dec 30, 2026): read it first.
Real movement: people walk through doors, shove, climb, and the camera travels along. Read BLOCK_STORY_PROMPT.txt ("SCENES
THAT MOVE" at the end), the docstring of `tools/toon_motion.py` and `## Block stories` in insights.md; copy
`stories3d/motion-example.json`. Write it as `stories3d/<date>/<NN>.json`. CLAUDE.md B0 has the nightly steps.
```bash
python tools/toon_film.py setup                               # Blender, about a minute
python tools/toon_motion.py check   <story.json>              # until no errors or warnings
python tools/toon_motion.py preview <story.json> --out <dir>  # about 3 minutes: LOOK at sheet.png, fix, repeat
nohup python tools/toon_motion.py render <story.json> > render.log 2>&1 &   # 30-40 min for 18 s; rerun = continue
nohup python tools/toon_motion.py make <story.json> --out <dir> > make.log 2>&1 &   # about 10 minutes; rerun = continue
python tools/video_qa.py <video> --out <dir>
```
No fallback looks (the user's call, Dec 31, 2026): if the moving tool fails, make no story and report the exact error.
The older looks are only for when the user asks for one by name.

## Making a fact video with the older looks
1. **Read first:** `campaigns.json` → `facts`, `## Fact videos` in insights.md, `tools/FACT_VIDEO_PROMPT.txt`,
   and the tail of `facts/log.jsonl` (no repeated facts, hooks or back-to-back topics/accents).
2. **Research (parallel):** pick a topic and 3-4 candidate facts. If you can spawn subagents, give each
   candidate to a Research subagent (prompt below) at the same time; otherwise check them yourself. Keep only
   facts two independent reliable pages confirm, opened in this run. Take the most surprising.
3. **Write the spec** per FACT_VIDEO_PROMPT.txt. The hook is the whole game: write 6 hook options, pick the
   one that is most surprising, shortest and true; beat 2 pays it off at once.
4. `python tools/fact_video.py check <spec>` until ok.
5. `python tools/fact_video.py stills <spec> --out <dir>` and look at `shots.jpg` and every `beatNN.jpg`.
   Redo bad shots with `regen <spec> b2s1 ...` (`--prompt "..."` to rewrite one). Reject: wrong subject, any
   text/letters, extra limbs, melted faces, subject hidden under captions or callouts, two shots that look
   alike back to back.
6. `python tools/fact_video.py make <spec> --out queue` (2-4 min).
7. **Review:** `python tools/video_qa.py <video> --out <dir> --target <s>`; look at grid.jpg and hook.jpg. If
   you can spawn subagents, give them to a fresh Verifier subagent (prompt below) too. Fix and remake
   (max 2) or delete the video and say why.
8. Log it in `facts/log.jsonl` (format in CLAUDE.md F9).

Exit codes from fact_video.py: 1 spec errors, 2 no picture could be made (the message names each model's
error), 3 today's free pictures are used up (stop making more today; the queue covers it).

## Writing pictures that look good (FLUX prompts)
- One clear subject, then action, setting, light, camera: "A humpback whale breaching at sunset, water
  exploding off its back, golden backlight, low angle from the water surface, wide shot."
- Name things precisely (species, landmark, era). Photographic for the real world; "cinematic 3D scientific
  illustration of ..." for inside the body, cells, atoms; "NASA-style space art of ..." for space.
- Never ask for text, numbers, labels, diagrams with words, logos, brands or real people.
- The default style (config `fact_video.image_style`) is added for you. Use the spec's top-level "style" only
  when a video needs a different look.
- Subject in the middle third; vary close and wide; one jaw-dropping scale shot per video.

## Sound and motion (what makes it feel made by a person, not AI)
- **Sound:** never synthesize effects. `tools/sfx_kit.py` has 137 real CC0 sounds (`assets/sfx/kit`) for
  moments (cut, callout, label, chip, headline, reveal_build, payoff, land, wrong, count, scale, end;
  `python tools/sfx_kit.py list`). `place()` puts a sound's sync point exactly on its moment: a whoosh peaks
  at the cut, a pop snaps as the element lands, a riser ENDS on the reveal. Fewer, well-timed sounds beat many.
  Under narration the kit's `under_voiceover_db` applies.
- **Motion:** no linear moves. Entrances ease out with a small overshoot and arrive 2-3 frames before their
  word; related elements stagger (60-100 ms); things exit (ease-in, ~150 ms) instead of vanishing; camera
  moves ease in and out; cuts are plain or a directional motion-blur whip, with a flash only on the one
  reveal. All values in config `fact_video.motion`; check them in a 10 fps frame strip
  (`ffmpeg -i <video> -vf "fps=10,scale=180:-2,tile=10x6" -frames:v 1 strip.jpg`).
- **Creative direction stays with the user:** a new look, format or sound style is shown to them as a test
  video before it goes into the factory.

## Promo reels (Instagram @factaday.ai)
Follow CLAUDE.md's Course factory (C1-C7) and `campaigns.json` → `course-autopost` for the mix, honest
claims and the skill-files line. The video-making craft:
- **info** reels (`course_reel.py`, style info): pictures now come from the free Cloudflare allowance first
  (course has ~19 a day reserved), then Gemini. Prompts show objects and scenes (phones, calendars, queues,
  a night-time desk with a glowing laptop), never text, faces or brands; the navy/lime cover look is added.
  Run `course_reel.py stills <spec> --out <dir>` and look before `make`.
- **How it really runs** (`explainer.py`) and **reveal**/**blocky** reels: as CLAUDE.md says; review every
  render with `video_qa.py` like the fact videos (captions clear of the 3D objects, labels readable on a
  phone, something changes on every beat).
- Promo numbers come only from the repo's real data; never type a result, view count or income into a spec.

## Review checklist (you and the Verifier)
Specs: 1080x1920, 30 fps, audio present, loudness -16 to -11 LUFS, true peak under -0.5 dBTP.
Hook: something moves in the first 0.5 s; the hook reads with the sound off; frame 1 works as a thumbnail.
Frames: no text or letters inside pictures; no extra limbs or melted faces; the picture matches the words
(right species/place/era); captions and callouts never cover the subject's face or each other; nothing
important outside the red guide lines; no two adjacent frames look the same.
Words: every spoken number is in the spec's `facts` with sources; nothing off-limits; no course mention on
fact videos; promo claims only from `true_claims`.
Ending: the payoff lands; no dead air or black frames at the end.

## Subagent prompts
**Research** (one per candidate fact, in parallel):
"Check this fact for a kid-safe TikTok fact video: <claim>. Open and read at least two independent reliable
pages (science agencies, museums, universities, encyclopedias, major news; Wikipedia only to find sources).
Return JSON: {claim, verdict: true|misleading|myth, corrected_claim, exact_numbers_with_units, sources:
[{url, publisher, quote_under_15_words}], why_surprising, accurate_picture_ideas: [3 shot descriptions]}."

**Verifier** (fresh, after `make`):
"You are the last check before this video is posted; find problems, don't praise. Open <grid.jpg>,
<hook.jpg>, <report.json> and the spec <spec>. Go through every item of the Review checklist in
.claude/skills/rawcut-video/SKILL.md and answer PASS or FAIL for each, with the timestamp and a concrete
fix for each FAIL. Return JSON {verdict: ship|fix, items: [...], top_fixes: [...]}. An item you didn't check
counts as FAIL."

## Adding a new niche or video type
1. Add a campaign to `campaigns.json` (copy `facts`: kind, platforms, niche, rules, caption_rules, hashtags),
   `active: false`.
2. Reuse a renderer if you can: many niches are fact_video specs with a different `style`, accents, voice
   (config `fact_video` → a profile) and writing rules (a new `tools/<NICHE>_PROMPT.txt`). Build a new tool
   only when the look truly differs, and make it write `queue/` + sidecar (`campaign`, `kind`, `title`,
   `hook`, `topic`, `format`, `duration`) like fact_video.py.
3. Add the factory steps to CLAUDE.md (copy F1-F9), a ledger kind if new, and a `## <Niche>` insights section.
4. Test with `AI_IMAGE_MOCK=1` for layout, then one real video; show it to the user. Only the user turns it on.

## In a chat (not a scheduled run)
"Make me a fact video about X" → do steps 1-7 with `--out` a scratch folder, send the user the mp4 and the
review grid, and ask before queueing or pushing. "Why does this video look bad?" → run video_qa.py and walk
the checklist with them.
