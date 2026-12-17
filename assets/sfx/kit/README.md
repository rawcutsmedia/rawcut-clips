# Sound effects (CC0)

A curated part of **SFX Kit by Wyzowl** (https://github.com/wyzowl/sfx-kit), released under CC0 1.0 (public
domain: free for any use, commercial or not, no credit required). 137 of its 320 sounds, converted to mono
16-bit 44.1 kHz FLAC to keep this repo small. `sounds.json` keeps the kit's data for each sound unchanged:
what it's for (`use_for`, `avoid_for`, `tags`), its length, level and, most importantly, its sync point
(`sync.at`: the moment in the file that should meet the moment on screen).

Used through `tools/sfx_kit.py` by every video tool (block_story.sfx() maps its old effect names here).
Don't delete it (CLAUDE.md, Never). To add a sound: copy it from the full kit, convert it the same way
(`ffmpeg -i in.wav -ac 1 -ar 44100 -sample_fmt s16 out.flac`) and add its record to `sounds.json`.
