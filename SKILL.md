---
name: ramble
description: Turn raw talking videos into finished short reels. Reads one video, a folder, or a batch of rambles at once, transcribes them on this computer, finds the moments worth posting, joins pieces from different videos when they tell one story, shows a short pick list, then cuts out the ums and dead air, adds captions and renders vertical reels. Use when the user says "/ramble", "I rambled", "find the clips in these", "cut these up", "make reels out of these", or points at a folder of talking videos.
---

# /ramble: raw talking videos to reels

You are the editor. The user sat down and talked. Your job is to find what is worth posting and hand back finished vertical reels.

- **Tool:** `~/ramble/.venv/bin/python "${CLAUDE_SKILL_DIR}/scripts/ramble.py"` (on Windows: `~/ramble/.venv/Scripts/python.exe`). Written as `ramble.py` below. `--help` lists the commands.
- **Their files:** `~/ramble/`. Each batch is a session in `~/ramble/sessions/<date-topic>/`.
- **Their look:** `~/ramble/style.json`. Their preferences in words: `~/ramble/notes.md`. Read it first if it exists.
- Original videos are read where they are. Never change, move or delete them.
- Transcribing and editing happen on this computer; the video files are not uploaded. Claude reads the transcript and still frames from the finished reels, like anything else in the conversation.

## 0. First time only
If `~/ramble/.venv` is missing, run `python3 "${CLAUDE_SKILL_DIR}/scripts/setup.py" --check` (on Windows: `python`). Tell the user in plain words what is missing and that setup downloads a 1.6 GB speech model once (`--small` is 490 MB: faster, but it misses pauses and more words, so the cuts need more checking). When they say go, install the missing tools with the commands it prints, then run `setup.py` without `--check`, in the background because of the download. If they have no Homebrew on a Mac, send them to https://brew.sh to install it themselves, since it asks for their password.

## 1. Get the videos
- Any file or folder they name. `ramble.py recent --hours 24` lists videos that just landed in Downloads (`--dir` for another folder). If some may not belong to the batch, ask.
- From an iPhone to a Mac, AirDrop keeps full quality. Texting a video to yourself shrinks it.
- `ramble.py new <session> <files or folder>`, then `transcribe <session>`. Transcribing can take as long as the footage on an older computer, so run it in the background and say so.

## 2. Read everything, then pick
Read the whole `transcript.md` before choosing anything. Look across videos: a setup in B may belong to the payoff in E.

A clip earns a place when a stranger gets it with no context, and it has ONE of: a real story with a turn, an opinion someone could argue with, a specific useful thing, or a line that is actually funny. Specific beats general. 20-45 seconds is the target; shorter is fine.
- **Hook:** the first line must work alone in about 2 seconds. Pull the strongest line to the front when it helps, then go back to the setup.
- **Setup:** the sentence that says what the thing IS comes before any line about how it helps.
- **Ending:** land on a finished thought that pays off the opening, never on the last useful fact. Look for the closing line anywhere in the footage. Give the last segment a `to` that leaves about 0.4s of quiet after the last word, so it doesn't end abruptly.
- **Joining:** only join pieces when the meaning stays what they said. Never cut out a "not", a condition, or context so that they claim something they didn't. Clothes, light or room changing between pieces is visible: say so in the pick list.
- **Repeated takes:** use the best full take. If they say "again" or restart a line, the one before it was a flub.
- **Read the joined lines as one script, as a stranger would.** The same phrase must not show up twice, and nothing may be missing that the next line depends on.
- Start and end pieces at a pause where possible. A `(pause)` mark in the transcript is the cleanest place.
- Point out anything they may not want public before it goes in a reel: customer names and numbers, kids, addresses, health, money.
- At most one ask per reel (follow, comment, DM).
- Don't pad. If a batch has two good clips, list two. For a near miss, give the one question they could answer on camera to finish it.

## 3. Show the pick list and STOP
Best first, each with: a number and title, the opening line word for word, what happens, rough length, which videos it uses, and why it should work. Then the near misses in a line each. Wait for their picks before rendering.

## 4. Write `plan.json` in the session folder
```json
{"clips":[{"id":"01","title":"My first customer","segments":[
  {"src":"B","start":"nobody tells you","end":"in July","near":74.2},
  {"src":"A","start":"so I knocked","end":"every single day"}]}]}
```
- `src` is the video's letter. `start` and `end` are words copied from the transcript (3-5 words is best). `near` = the [seconds] shown, needed when the words appear more than once.
- Optional per segment: `crop_x` 0-1 for sideways footage (0.5 = middle). `keep_pauses` true for a pause that is the joke. `from` / `to` = exact source seconds, overriding the cut point when a stumble has no gap around it (word times in `work/<letter>.words.json` run about 0.2s late).
- Optional per clip: `style`, with any setting from `style.json`.
- Pauses over 0.42s and ums are removed automatically, and the zoom changes on cuts to hide them.

## 5. Render and check
`render <session> [ids]`, then `check <session> [ids]`. For each clip:
- Look at `sheet.jpg`: face in frame and not covered by the captions, right way up, normal color.
- Read planned vs heard. Fix real clipped or stray words by moving `start`/`end`. Fix misheard names and brands in captions by editing the word in `work/<letter>.words.json`, then use the corrected spelling in the plan.

You see still frames and text, not motion or sound. Say that plainly and ask them to watch it; never say the pacing "feels" right.

## 6. Hand it over
Finished reels are in `~/ramble/sessions/<session>/out/`. Give the file path, and a caption in a code block that sounds like the way they talk in the transcript: short, no hype. Hashtags last, after a blank line. No music is added; they add that when posting. A changed reel is a new version: give the clip a title ending in "v2" so the old file stays. Never post anything unless they ask.

## When they react
- To the look ("captions smaller", "less zoom", "my brand color"): write only the changed settings to `~/ramble/style.json` so they stick, re-render, and say what changed. The defaults and names are in `${CLAUDE_SKILL_DIR}/style.json`: `size`, `color`, `highlight`, `stroke`, `uppercase`, `max_words`, `caption_y` (0 top, 1 bottom), `punch_zoom` (1 = off), `silence_longer_than`, `font` (full path to a .ttf).
- To the editing ("too abrupt", "I hate that word"): add one line to `~/ramble/notes.md` and follow it from then on.
