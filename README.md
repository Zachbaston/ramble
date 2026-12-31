# /ramble

A Claude Code skill that turns you rambling at a camera into finished reels.

Record yourself talking. No script. Claude reads everything you said, finds the parts worth posting, shows you a short list, then cuts the ones you pick: ums and dead air gone, captions on, vertical and ready to post.

Made by [Zach Baston](https://zachbaston.com) ([@zachbaston](https://instagram.com/zachbaston)). Free.

## Install

You need [Claude Code](https://code.claude.com/docs/en/overview) on your computer. Open it and paste this:

```
Install this skill for me, then help me set it up: https://github.com/Zachbaston/ramble
Clone it to ~/.claude/skills/ramble and follow its SKILL.md.
```

Or do it yourself:

```
git clone https://github.com/Zachbaston/ramble ~/.claude/skills/ramble
```

If `/ramble` doesn't show up, type `/reload-skills` or restart Claude Code.

The first run sets up ffmpeg, whisper.cpp and a speech model (a 1.6 GB download, once).

## Use it

1. Film yourself talking. Mess up, start over, say "um". It's fine.
2. Get the videos onto your computer. AirDrop is easiest from an iPhone.
3. In Claude Code: `/ramble the videos I just put in Downloads`
4. Pick the clips you like from the list. Wait a few minutes. Watch them.

Don't like the look? Say so ("smaller captions", "use my brand color #1E90FF"). It remembers.

## Good to know

- Built and tested on a Mac. The code has Windows and Linux paths, but nobody has tested them yet.
- Tuned for English.
- Your videos stay on your computer. Claude gets the transcript, to pick the clips, and a sheet of still frames from each finished reel, to check it.
- It doesn't add music and it doesn't post for you.
- This runs on your computer, so it needs Claude Code. It won't work as an upload in the regular Claude chat.

## License

MIT. The Montserrat font in `fonts/` is under the SIL Open Font License.
