---
name: rawcut-video
description: Make, fix or review Rawcut Media videos with the rawcut-clips repo tools - moving blocky TikTok stories, toon3d fact films and Auto-Post Machine promo reels for Instagram, video review - or add a new video niche. Use in the scheduled factory runs and in any chat about these videos.
---

# Rawcut video skill

How to make the videos well. The repo's `CLAUDE.md` is the rulebook for what to make, when, and how it's
posted; if anything here disagrees with it, CLAUDE.md wins.

## Where everything is
- Repo: `rawcutsmedia/rawcut-clips` (public). Not in this session? `git clone https://github.com/rawcutsmedia/rawcut-clips.git`
- **Only the high-quality looks** (the user's call, Dec 31, 2026; no fallback looks):
  - Block stories (TikTok): `tools/toon_motion.py` (moving scenes), rules in `tools/BLOCK_STORY_PROMPT.txt`, the user's
    quality guide in the skill `.claude/skills/blocky-stories/SKILL.md`, specs in `stories3d/<date>/<NN>.json`.
  - Fact films (Instagram): `tools/toon_film.py` (toon3d), rules in `tools/FACT_VIDEO_PROMPT.txt`, specs in
    `facts/<date>/<NN>.json`, the log in `facts/log.jsonl`.
  - Promo reels (Instagram): `tools/course_reel.py` (reveal, hooks, sleep), rules in `campaigns.json` →
    `course-autopost` and CLAUDE.md.
- Review any video: `tools/video_qa.py`. Sounds: `tools/sfx_kit.py` (CC0 kit in `assets/sfx/kit`).
- Voice, music and loudness come from `tools/block_story.py` (a library now; its old renderer is retired).
- Learning: `insights.md`, `log/posts.jsonl` (`python scripts/ledger.py summary|stats|learn`).

## Ground rules (never break these)
1. The repo is public: never write keys, tokens, emails or the user's real name into any file or commit. Run
   `python scripts/privacy_scan.py` before every commit.
2. Every finished video goes to `queue/<name>.mp4` with its `<name>.json` sidecar, exactly as the tool writes it, so
   the morning (post) and evening (learn) jobs keep working. Don't hand-edit sidecars.
3. Scheduled runs push to `main`. In a chat, render and show the video; commit or push only if asked.
4. Don't turn campaigns on or off, or change posting times, unless the user says so.
5. Creative direction stays with the user: a new look, format or sound style is shown to them as a test video before
   it goes into the factory.

## Setup (fresh workspace)
```bash
pip install -q --break-system-packages pygame-ce numpy scipy imageio-ffmpeg soundfile sherpa-onnx kokoro-onnx==0.6.1 onnxruntime "tokenizers<1" huggingface_hub pillow opencv-python-headless
export CLIPKIT_WORK=$HOME/rawcut-work
python tools/toon_film.py setup      # Blender, about a minute; try twice
```
Voice models download on first use (Kokoro from GitHub, about a minute; the Chatterbox narrator for `short` stories
from Hugging Face, about 3 GB).

## Making a blocky story (moving scenes)
Read the skill `.claude/skills/blocky-stories/SKILL.md` first, then BLOCK_STORY_PROMPT.txt, the docstring of
`tools/toon_motion.py` and `## Block stories` in insights.md; copy `stories3d/motion-example.json`.
```bash
python tools/toon_motion.py check   <story.json>              # until no errors or warnings
python tools/toon_motion.py preview <story.json> --out <dir>  # about 3 minutes: LOOK at sheet.png, fix, repeat
nohup python tools/toon_motion.py render <story.json> > render.log 2>&1 &   # about 2 min per second of film; rerun = continue
nohup python tools/toon_motion.py make <story.json> --out <dir> > make.log 2>&1 &   # 10-25 minutes; rerun = continue
python tools/video_qa.py <video> --out <dir>
```
If the tool fails, make no story and report the exact error: there is no fallback look.

## Making a fact film (toon3d)
1. **Read first:** `campaigns.json` → `facts`, `tools/FACT_VIDEO_PROMPT.txt`, the docstring of `tools/toon_film.py`, and
   the tail of `facts/log.jsonl` (no repeated facts or hooks, no back-to-back topics).
2. **Research (parallel):** a topic and 3-4 candidate facts. If you can spawn subagents, give each candidate to a
   Research subagent (prompt below) at the same time; otherwise check them yourself. Keep only facts two independent
   reliable pages confirm, opened in this run. Take the most surprising and useful.
3. **Write the spec** (copy `facts/2026-12-29/03.json`). The hook is the whole game: write 6 options, pick the most
   surprising, shortest and true one; line 2 gives the reason at once.
```bash
python tools/toon_film.py check  facts/<date>/<NN>.json          # until ok, no warnings
python tools/toon_film.py stills facts/<date>/<NN>.json --out <dir>   # LOOK at sheet.png, fix, repeat
nohup python tools/toon_film.py render facts/<date>/<NN>.json > render.log 2>&1 &   # 15-25 min; rerun = continue
python tools/toon_film.py make   facts/<date>/<NN>.json --out <dir>
python tools/video_qa.py <video> --out <dir> --target <seconds>  # look at grid.jpg and hook.jpg
python tools/toon_film.py endcard <video> --out <dir>            # the Instagram copy
```
4. **Review:** if you can spawn subagents, give grid.jpg and hook.jpg to a fresh Verifier subagent (prompt below). Fix
   and remake (max 2) or drop the video and say why.

## Promo reels (Instagram @factaday.ai)
Follow CLAUDE.md's steps C1-C5 and `campaigns.json` → `course-autopost` for the mix, honest claims, the skill-files
line and "instructions, never course". `python tools/course_reel.py examples` lists the only videos a reel may show;
`check`, then `stills` (look), then `make`. Promo numbers come only from the repo's real data (the panels read it);
never type a result, view count or income into a spec.

## Review checklist (you and the Verifier)
Specs: 1080x1920, 30 fps, audio present, loudness -16 to -11 LUFS, true peak under -0.5 dBTP.
Hook: something moves in the first 0.5 s; the hook reads with the sound off; frame 1 works as a thumbnail.
Frames: the person or hero the line is about is in frame with the face visible; nothing important under the headline,
captions or badges; nobody floating, sunk into something or walking through anyone; no two adjacent shots alike;
nothing important outside the red guide lines.
Words: every spoken number is in the spec's `facts` with sources; nothing off-limits; no product mention in fact films;
promo claims only from `true_claims`.
Ending: the payoff lands; no dead air or black frames at the end.

## Subagent prompts
**Research** (one per candidate fact, in parallel):
"Check this fact for a kid-safe Instagram fact video: <claim>. Open and read at least two independent reliable pages
(science agencies, museums, universities, encyclopedias, major news; Wikipedia only to find sources). Return JSON:
{claim, verdict: true|misleading|myth, corrected_claim, exact_numbers_with_units, sources: [{url, publisher,
quote_under_15_words}], why_surprising, picture_ideas: [3 shot ideas with the object as a hero with a face]}."

**Verifier** (fresh, after `make`):
"You are the last check before this video is posted; find problems, don't praise. Open <grid.jpg>, <hook.jpg>,
<report.json> and the spec <spec>. Go through every item of the Review checklist in .claude/skills/rawcut-video/SKILL.md
and answer PASS or FAIL for each, with the timestamp and a concrete fix for each FAIL. Return JSON {verdict: ship|fix,
items: [...], top_fixes: [...]}. An item you didn't check counts as FAIL."

## Adding a new niche or video type
1. Add a campaign to `campaigns.json` (copy `facts`: kind, platforms, niche, rules, caption_rules, hashtags),
   `active: false`.
2. Reuse `toon_film.py` or `toon_motion.py` if you can (a different hero, places, voice and a new
   `tools/<NICHE>_PROMPT.txt`). Build a new tool only when the look truly differs, and make it write `queue/` + sidecar
   (`campaign`, `kind`, `title`, `hook`, `topic`, `format`, `duration`) like toon_film.py.
3. Add the factory steps to CLAUDE.md, a ledger kind if new, and a `## <Niche>` insights section.
4. Make one real video and show it to the user. Only the user turns it on.

## In a chat (not a scheduled run)
"Make me a fact video about X" → do the fact film steps with `--out` a scratch folder, send the user the mp4 and the
review grid, and ask before queueing or pushing. "Why does this video look bad?" → run video_qa.py and walk the
checklist with them.
