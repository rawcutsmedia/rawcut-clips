# Rawcut Media: automated videos

Original animated videos, made and posted every day with no one at the keyboard:
- **TikTok:** blocky 3D "In this town..." stories, where the characters really move.
- **Instagram:** short 3D fact films, plus promo reels.

| When (New York time) | Job | What it does |
|---|---|---|
| ~11:07 PM daily | Clip factory | Writes new stories and fact films, renders them, checks every frame and queues them |
| ~6:07 AM daily | Morning job | Takes the next videos from `queue/`, writes the captions and schedules them |
| ~10:47 PM daily | Evening job | Checks what went live, emails the views and problems, learns what works, cleans up |

`CLAUDE.md` holds the exact steps every job follows.

## How a video is made
- Stories: a story JSON in `stories3d/<date>/` → `tools/toon_motion.py` (check, preview, render, make) → `queue/`.
- Fact films: a fact JSON in `facts/<date>/` with two sources per claim → `tools/toon_film.py` → `queue/`.
- Promo reels: `tools/course_reel.py` over our own finished videos → `queue/`.
- Every video is reviewed with `tools/video_qa.py` before it's queued.

## Settings
- `config.json`: `test_mode`, posts per day, posting `slots`, voices, queue size.
- `campaigns.json`: what each account posts, caption rules and hashtag banks.
- `insights.md`: what's getting views, rewritten by the evening job and read by every job.

## Housekeeping
- This repo is **public** so the scheduler can download the videos. Nothing private goes in it
  (`scripts/privacy_scan.py` runs before every commit).
- Videos are deleted 2 days after they post, and the history is compressed every Sunday.
- Models and sounds in `assets/` are free to use (CC0 or MIT; credits next to each).
