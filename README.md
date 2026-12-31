# GreasyCratez Voxbotz 0.1.0

A talking tin robot for the MPC: a 24-band vocoder synth **that needs no microphone**, and **Voxbotz Send**, an insert
that feeds any other track into it.

![Voxbotz](docs/screenshots/voxbotz.png)

Standalone instrument and a companion insert • own skin • standard MIDI • 80 programs • 22 December 2026

## Play it alone
Pick up to eight words on SPEAK (97 to choose from) and play. Every key says the next word; hold the key and the last
vowel keeps singing. `Speak On` can also say the whole sentence, loop it or run by itself. The Choir robot sings with no
words at all.

## Play it with other tracks
1. Put **Voxbotz Send** on the track that should talk: vocals, drums, a loop, or an audio track with the microphone and
   monitoring on.
2. Leave Voxbotz on Source `Auto` and hold a chord. The track speaks, your keys sing.
3. `Send To: Synth` turns it round: that track becomes the sound the robot's words open (Voxbotz: EARS, Carrier `Track`
   or `Both`).
4. Two Sends at once: one track talks through another. No keys needed.

`Follow` (EARS) lets the synth sing the tune of the voice. `Record` keeps up to 8 seconds of the live voice in each of
four takes, saved with the project.

![Voxbotz Send](docs/screenshots/voxbotz-send.png)

## Pages (six function keys, Q-Links in columns)
VOX, SPEAK / EARS, ROBOTS / FILTER / BANDS, SYNTH / PLAY, SPACE, BENT. Four robots work side by side: **Vocoder**,
**Choir**, **Talk Box**, **Computer** (a speaking chip with few bits and a slow clock).

BENT: Cross, Leak, Howl, Starve, Xtal, Bit Rot, ROM and Bend. Bend at Stock is bit for bit the unbent plugin.

## Good to know
- Clear speech wants a bright synth (Saw, Buzz) and notes below about C4. High notes have too few partials to spell with.
- One Send per lane (Voice, Synth). With more, the last one processed wins. Every Voxbotz in the project hears the same lanes.
- 80 programs. English words only.
- On Windows the two plugins cannot share audio, so Voxbotz Send works on the MPC itself only.

## Install

Copy the folders `GreasyCratez - VST - Voxbotz` and `GreasyCratez - VST - Voxbotz Send` into a `VST2 Plugins` folder on a
drive of your MPC. The MPC needs MPC OS 3.10.1 or later, and External plugins switched on: Preferences > Enhancements
(Beta) > Enable Enhancements and External Plugin Support. Voxbotz is an instrument, so it does not run on the MPC Sample.
Voxbotz Send loads there but has nobody to talk to.

## Status (honest)

- **Voxbotz 0.1.0 and Voxbotz Send 0.1.0: first public release, tested on an MPC Key 61 (MPC OS 3.11).**
- Also tested on the PC and Linux: engine probe (also under memory and undefined-behaviour checks), SDK validator 0 errors /
  0 warnings, host simulator PASS, preset report PASS, and both real libraries joined end to end.
- No CPU figure measured on the MPC is claimed.

## Building

`python tools/build_all.py` from this folder (inside the MPC Plugin SDK at `plugins/Voxbotz`) builds and tests both
plugins. `tools/check_linux.sh` adds the Linux checks. The panel plates in `tools/chassis/` are baked art; the normal
build never runs Blender. The scripts in `art3d/` that drew the robot, microphone and head need a helper library that is
not part of this repo; their rendered pictures are included.

## Changes

- **0.1.0** (2026-12-22): first public release, with Voxbotz Send 0.1.0.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, Copyright (c) 2026 GreasyCratez ([LICENSE](LICENSE)). The robot's words were measured from Flite (Carnegie Mellon
University), see [THIRD-PARTY.md](THIRD-PARTY.md). Fonts: Barlow Semi Condensed and Titillium Web (SIL Open Font
License, see `tools/fonts/`).
