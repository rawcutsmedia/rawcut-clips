---
name: blocky-stories
description: Quality guide for the blocky "In this town..." / "Everybody ___. Except me." TikTok stories (huss shorts made with tools/toon_motion.py). Use whenever writing, previewing, rendering or reviewing a block story, in the scheduled clip factory and in any chat about these videos.
---

# Blocky story videos: quality guide

Standing instructions for the quality of every blocky TikTok story (added Dec 30, 2026, from the user). The repo's
`CLAUDE.md` is the rulebook for what gets made, queued and posted; if this guide disagrees with it, `CLAUDE.md` wins.

- **Scheduled factory runs:** follow CLAUDE.md B1-B7 (they queue, commit and push each finished story) and use this
  guide for how to make each story good.
- **In a chat:** show the user the finished video. Don't queue, post or push unless they ask.

## 1. Pick the right tool

Use `tools/toon_motion.py` for every blocky story. The characters really move: they walk, open doors, go into the next
room and shove each other, while the camera travels with them. Make `huss` shorts ("Everybody ___. Except me."), 15-20
seconds, and (since Dec 31, 2026, the user: "typically we mix it up") about one story in three a longer `short`, 40-50
seconds, with a mystery hook, when there's time for it: a minute of this renders for about 2 hours (CLAUDE.md B1 says
when). Two-part stories stay paused.

If the motion tool fails, don't fall back to an older look (the user's call, Dec 31, 2026: every new video is the
high-quality moving one). Make no video, say what failed with the exact error, and fix it or try again.

Places it has: kitchen, living, bedroom, bathroom, street, nature, classroom, hallway and more (the full list is in
`tools/toon_film.py`). Anything else a story needs (a bank counter, a sign, a slide) is built from simple `parts`.

Time for an 18-second story: 3 minutes for a rough preview, 30-40 for the render, 10 for the edit.

## 2. Setup and steps

```bash
git clone https://github.com/rawcutsmedia/rawcut-clips.git && cd rawcut-clips
pip install -q --break-system-packages pygame-ce numpy scipy imageio-ffmpeg soundfile sherpa-onnx \
    kokoro-onnx==0.6.1 onnxruntime pillow opencv-python-headless
export CLIPKIT_WORK=$HOME/rawcut-work
python tools/toon_film.py setup                                # gets Blender (free), about a minute

python tools/toon_motion.py check   story.json                 # fix every error and warning
python tools/toon_motion.py preview story.json --out preview   # rough video, 3 minutes: LOOK at sheet.png
nohup python tools/toon_motion.py render story.json > r.log 2>&1 &   # full quality; run again to continue
nohup python tools/toon_motion.py make story.json --out out > m.log 2>&1 &   # smoothing, voice, captions; 10 minutes
python tools/video_qa.py out/<video>.mp4 --out qa              # look at grid.jpg and hook.jpg
```

Get the preview right before the slow render. Changing one scene later only re-renders that scene.

The smoothing model (`assets/models/rife-4.25.onnx`) is already in the repo and was audited. Don't download another
smoothing or effects tool from GitHub without auditing it and asking the user first.

## 3. The file format

Read the docstring at the top of `tools/toon_motion.py` for every option. Copy the approved example,
`stories3d/motion-example.json`, or the second one, `stories3d/motion-example-2.json`. The shape:

```json
{"kind": "blockstory", "format": "huss", "mood": "hype", "topic_tag": "#huss",
 "title": "Everybody cuts in line. Except me", "theme": "cut-in-line", "premise": "one line",
 "caption": "Would you wait a whole year?",
 "hook_text": ["Everybody cuts in line.", "EXCEPT ME"],
 "people": {"gran": {"shirt": "#8a4fd0", "pants": "#4a4f8a", "skin": "brown", "hair": "bun", "glasses": true}},
 "beats": [{"say": "Grandma cut in line in her *own* kitchen."}],
 "scenes": [{"from": 1, "rooms": ["living", "kitchen"],
   "doors": [{"color": "#e2503f", "open": "1+.2"}],
   "cast": [{"who": "gran", "at": [-1, 0], "mood": "angry",
             "acts": [{"at": "1", "do": "walk", "to": [7, 0], "by": "1:own"}, {"at": "1:own", "do": "push"}]}],
   "cam": [{"at": 0, "look": "gran", "shot": "hero"}]}]}
```

- `beats` is what gets said. `scenes` is what happens; each scene is one unbroken shot over 1-4 lines.
- Times: `"1"` = when line 1 starts, `"1:own"` = on that word, `"+.4"` or `"-.2"` after or before it, `"end"`.
- Rooms sit side by side, 8.4 apart, with a door between them. People go through it along y 0.
- Acts: walk, run, sneak, shoved, jump, or a pose (cheer, point, shrug, scared, hips, wave, carry, think, sad, push,
  flail, flex, sit, squat, slide, reach, stomp).
- Moods: shock, worry, sad, angry, calm, sleepy, happy. Hair: short, curly, long, bun, cap, tophat.

## 4. What makes the picture look good

1. **Think in takes, not pictures.** 5-6 unbroken shots. Before a cut, ask whether a door, a walk or the camera can get
   there instead.
2. **Somebody does something to somebody in every take,** and the others react.
3. **Never rushed.** A walk covers 3-6 steps in a line, and going through a door takes about 1.5 seconds. Rushed
   movement is what looked choppy.
4. **A calm camera.** 1-3 camera moves a take, at least half a second apart. Let it follow a person.
5. **Nobody walks through anything.** People who pass each other are at least 0.8 apart in depth. Doors open first.
6. **Big faces.** Go close for "Except me", the twist and any reaction.
7. **Colour separates people.** One bright shirt colour each for the whole video, never the background's colour.
8. **The headline covers nobody's head,** and words on signs fit on the sign.
9. **Bright daylight for the first shot.** It is also the thumbnail.

## 5. What makes people keep watching

From this account's own numbers (`insights.md`, Dec 28, 2026; 22 measured posts, so treat them as strong hints):

| | Average views | Watched |
|---|---|---|
| `huss` shorts | 407 | 41% |
| Two-part stories | 218 | 15% |
| Longer single stories | 168 | 21% |
| 16-25 seconds | 424 | 34% |
| 36-60 seconds | 211 | 19% |

- **Make most of them `huss`, 15-20 seconds, under 65 words.** The one-in-three `short` (Dec 31, 2026) is 40-50 seconds,
  110-140 words: the numbers above say longer ones lose viewers in the middle, so keep every beat moving and skip the
  "Part 2?" cliffhanger ending.
- **A `short` is a whole little story, funny first** (the user, Dec 31, 2026, on a test story: "didn't really make great
  sense and wasn't too entertaining"). One rule, one hero, one problem, three tries, one flip: the rule with its price;
  a roll call of three townspeople living it, one gag each, with names and numbers; "Except me" and what the kid wants;
  a trigger with a clock; three tries, each failing bigger; the whole town watching; a flip that uses the rule, set up
  in the roll call, clear from the picture alone; a deadpan last line. It must pass the one-sentence test
  (BLOCK_STORY_PROMPT.txt "short"). Research on the 25 biggest "In this town" videos: most are comedy.
- **Never a puzzle:** no hidden worlds with their own rules, no loophole in the rule's wording, no clue that needs
  you to remember the exact first line, no narrator trapped at the end. If the picture can't show a sentence, cut it.
- **First frame:** the first line is the hook, spoken straight away, with a character already doing the thing. No
  intro, name or empty street.
- **Second line within about 2.5 seconds,** in a new place, and sillier than the first.
- **Three examples, each more absurd,** the silliest last. Then "Everybody. Except me." on a close-up.
- **The ending must be a surprise that was fair:** a deadpan last line that turns the hero's effort against him.
  Write five endings and keep the one you didn't see coming.
- **Captions as a question** did better than teasers (351 against 230 views). Cliffhanger endings did worse (184
  against 330).
- Something new happens on every line, even when the shot doesn't cut.
- **The music stays quietly steady** under the whole video (the user's call, Dec 31, 2026). Never write "music" marks:
  the tool ignores them, and the only gap is under the real "Huss. Huss. Huss." sound.

## 6. Rules that never bend

- Original characters only. Never write "Roblox" or #roblox in a video, title, caption or hashtag, and never copy
  its characters, logo, clothes or games. Call the style "blocky".
- No real people, brands, songs or known characters. Kid-safe: spooky is fine, gore is not.
- Never present a story as true.
- Don't change the `huss` narrator or its "Huss. Huss. Huss." sound; the tool adds both.
- The repo is public: no names, emails, keys or computer paths in any file. Run `python scripts/privacy_scan.py`
  before any commit.
- If the setup fails, say so with the exact error; never switch to an older look. Don't deliver a rough preview as a finished video.

## 7. Check before showing the video

- [ ] Muted, the first second tells a stranger what the joke is
- [ ] The whole story fits in one sentence a kid would repeat, and it's funny (or clearly spooky or warm)
- [ ] Every face is visible, big enough on a phone, and in the right mood
- [ ] It moves like one film: no slide-show cuts, no jerky camera, nobody passing through anyone
- [ ] Nobody floats, sinks into something or is cut off by accident
- [ ] Signs and captions can be read, and nothing overlaps the headline
- [ ] The music is steady and quiet all the way through ("Huss" beats: the real sound, music silent under it)
- [ ] 15-20 seconds (a `short`: 40-50), and the last line lands without dead air after it
- [ ] `video_qa.py` gives no warnings
