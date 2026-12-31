# HQP Remote · Maestro Console for HQPlayer

**English** · [中文](https://github.com/masa17188/hqplayer-remote/blob/main/README.zh-CN.md)

An unofficial **HQPlayer remote control** for your phone. Switch systems and convolutions, choose filters by how they sound, shape the tone, compare in a blind test, browse **Roon** and switch the PC off. It runs in the phone's browser and controls **HQPlayer Desktop** on Windows; nothing has to be installed on the phone. An Android app is optional.

**[Download](https://github.com/masa17188/hqplayer-remote/releases/latest)** · **[Manual with screenshots (PDF)](https://github.com/masa17188/hqplayer-remote/blob/main/docs/HQP-Remote-Manual-v1.3.0-EN-ZH.pdf)**

## Version 1.3.0 in six posters
Tap a poster to enlarge it.

<a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-1-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-1-en.jpg" width="32%" alt="What are you really hearing? How the Tone Lab was made"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-2-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-2-en.jpg" width="32%" alt="Pure Tube, Vinyl and Reel tape, with formulas"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-3-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-3-en.jpg" width="32%" alt="Stage and texture, night listening"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-4-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-4-en.jpg" width="32%" alt="Album Doctor and Master repair, clipping repair"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-5-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-5-en.jpg" width="32%" alt="Five ways to play: Roon, DLNA, AirPlay and Android, with formats and delays"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-6-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-6-en.jpg" width="32%" alt="Cast from your phone: DLNA, AirPlay and all Android sound"></a>

Version 1.3.1 · by [Marcus17](https://github.com/masa17188), Toronto · [MIT licence](https://github.com/masa17188/hqplayer-remote/blob/main/LICENSE); some data files have their own licences, see [Credits](#credits-and-licences)

> Not affiliated with Signalyst, Roon Labs or any other company named here. All names and trademarks belong to their owners.

## What it does
- **Now playing**: cover, transport, position, volume, and the signal chain in plain words: source, tone, filter, modulator, DAC. Processing speed, apodizing counter and clips are always visible.
- **HQ presets**: your saved profiles as buttons, grouped by system (speakers, headphones …), with live convolution switching and cross-feed strength where your profile has them.
- **HQ settings**: PCM / SDM, output rate, listening plans, and every filter and modulator with a readable name, the manual's rating and the speed measured on *your* PC.
- **Static tone EQ**: 15 kinds of music and recordings in three strengths, a Master Curve with six knobs, space effects, fixes for old recordings, night loudness. No restart.
- **Tone Lab** (rebuilt in 1.3): live VST effects in front of HQPlayer, for Roon and for songs cast from a phone: a tube amplifier, a reel-to-reel recorder and a record player, stage and texture, repair of clipped and harsh masters, night listening. See [below](#tone-lab-live-vst-effects).
- **Phone casting**: songs from QQ Music, Bilibili and other DLNA apps, and **AirPlay** from iPhone, iPad and Mac (new in 1.3). Roon is not needed. See [below](#phone-casting-dlna-and-airplay).
- **Headphone calibration**: more than 6000 headphones from the open OPRA library, or your own EQ text.
- **Legendary Ears**: hear music with the ears of well-known dummy heads, or from the chair of a broadcaster's control room.
- **Compare**: A/B, blind test and ABX for convolutions, EQ, filters, modulators, PCM against DSD. Equal gaps, a repeated passage and an honest statistical result. Loudness is matched for EQ and for PCM against DSD, not for convolutions.
- **Roon** (optional): queue, library, search, playlists, test tracks and a listening history.
- **Timers, scenes and PC power**: sleep timer, weekly timers, one-tap scenes, sleep / restart / shut down, energy saver.
- Three looks (Ag 47 silver, Scientific HiFi, Au 79 gold), English and Chinese.

## New in 1.3.1
Two corrections, no new functions.
- **"HQP Remote" did not appear in Roon's extensions** on a few computers, and the Tone Lab and phone casting did not work there. The log said `No such file or directory: 'nul'`: Windows' own device NUL cannot be opened on such a computer. HQP Remote now works without it.
- **Pure tube**: a note with almost no overtones of its own could get too little of the added 2nd harmonic, and at some pitches a little noise. With normal music the difference is hardly audible.

## New in 1.3.0
- **Tone Lab** replaces the Analog Workshop. Its effects are our own (only the recorder is a plugin, CHOW Tape Model), every step has a button, and the page shows live what is really being added. The effects of 1.2 (single-ended and push-pull tubes, clean tape, gramophone, early digital) and the plugins to download are gone; sets that you saved with them still load, without those effects.
- **Album Doctor and Master repair**: finds clipping, harshness and too much bass while a song plays, and repairs clipped peaks. The library scan does it beforehand for whole folders.
- **All sound of an Android phone** (YouTube, browser, games) through HQPlayer, with the new Android app 1.1.0.
- **AirPlay** for iPhone, iPad and Mac. Phone casting is now on from the start; if you had it off before, it stays off.
- **Quicker**: skipping to the next song at the same sample rate goes on without a gap, and an effect is heard after 2 to 4 seconds. The end of the last song no longer slips in before the next one.
- The progress bar shows how loud and quiet the song is. **ffmpeg** now comes with the download.

## Without Roon
Roon is optional. Without it, music comes from your phone (casting) or from HQPlayer's own playlist. For HQPlayer's own playlist the page shows title and progress and all sound settings work, but it has no play or pause buttons: start and stop the music in HQPlayer on the PC. Queue, library, search, playlists, test tracks, the listening history and repeating a passage need Roon.

<a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/without-roon-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/without-roon-en.jpg" width="49%" alt="HQP Remote without Roon: phone casting or the playlist of HQPlayer, and every function that works without Roon"></a>

## Screenshots
![HQP Remote: now playing, convolution switching and the Roon library](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/1-play.jpg)

![HQPlayer filter and modulator settings: DSD rate, listening plans, filter fine-tuning with measured speed](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/2-filters.jpg)

![Static tone EQ presets, Master Curve and the headphone EQ library](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/3-tone.jpg)

![Legendary Ears, space effects, recording fixes and listening style](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/4-ears.jpg)

![A/B, blind and ABX tests, and PC power](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/5-compare.jpg)

![Tone Lab: tubes, reel recorder and vinyl as live VST effects for HQPlayer and Roon](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/6-tone-lab.jpg)

![Album Doctor, Master repair and casting from the phone with DLNA or AirPlay](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/7-repair.jpg)

## Requirements
| | |
|---|---|
| PC | Windows 10 or 11 (64-bit) with **HQPlayer Desktop 5 or 6** (developed and tested with 6.3.1 on Windows 11) |
| Phone | any current browser, on the same network as the PC |
| Roon functions (optional) | a Roon server in the same network |
| Phone casting (optional) | HQPlayer Desktop 6 |
| Tone Lab (optional) | Roon with "Squeezebox Support" switched on, or phone casting; HQPlayer and HQP Remote on the same PC; 8 GB of memory or more |
| Power-on from the phone (optional) | the Android app from Releases, Wake-on-LAN and a wired PC |

Python, Node.js and ffmpeg come with the download; nothing else has to be installed.

## Install
1. Download **HQP-Remote-v1.3.1.zip** from [Releases](https://github.com/masa17188/hqplayer-remote/releases/latest) and unpack it to a permanent place, e.g. `D:\HQP-Remote`.
2. Double-click **install.bat** and choose **Yes** when Windows asks. That lets your phone connect, in your home network only. The service starts, and from now on it starts with Windows.
3. **Scan the QR code** that opens in the browser with your phone, then add the page to the home screen.

![Installation in three steps](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/en/0-install.jpg)

Once after that:
- HQPlayer needs at least one saved profile: **File → Export settings…**, into the `cfgs` folder it opens.
- Roon: **Settings → Extensions** → enable "HQP Remote".
- Open **Static tone EQ** on the phone and tap **Add EQ**. You don't have to set up HQPlayer's Matrix first. It backs up your profiles, adds the EQ and restarts HQPlayer.

If Windows warns about an unknown publisher (the program is not signed): **Run**, or **More info → Run anyway**. The QR code page stays at `http://127.0.0.1:8765/start` on the PC.

**Updating**: double-click uninstall.bat (it stops the program, your settings stay), unpack the new version over the old folder and double-click install.bat. Presets that you defined under `"eq"` in `config.json` for 1.0.x are no longer used; the built-in ones replace them.

The whole installation on one page (A4, also for printing):

<a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/install-guide-en.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/install-guide-en.jpg" width="70%" alt="Installation guide for HQP Remote on one page: three steps, what to do once in HQPlayer and Roon, Tone Lab, updating"></a>

**From a git clone**: you need Python 3.8 or newer from [python.org](https://www.python.org/downloads/). For the Roon functions also [Node.js](https://nodejs.org), and `npm install` in `roon-ext`.

## Tone Lab: live VST effects
The EQ and convolution in HQPlayer are fixed curves. The Tone Lab works on the music while it plays, in front of HQPlayer, because HQPlayer itself cannot load VST effects:

`Roon → zone "VST" → Tone Lab → HQPlayer (your EQ, convolution, upsampling) → DAC`

`Phone → HQPlayer Phone → Tone Lab → HQPlayer → DAC`

Everything it needs is in the download. Open **Tone Lab** on the phone, start it, then once in Roon:
1. **Settings → Setup**: switch **Enable Squeezebox Support** to Yes.
2. **Settings → Audio**: find **HQP Remote**, enable it and name it **VST**.
3. Choose the zone **VST** and play something. Your usual HQPlayer zone still plays without the Tone Lab.

Only casting from a phone? Then skip these three steps: with an effect switched on, the songs you [cast](#phone-casting-dlna-and-airplay) pass through the Tone Lab by themselves.

| | What it does |
|---|---|
| Tubes, reel recorder, vinyl | warm overtones for voices or single instruments; tape and head of a real recorder; stylus and groove |
| Stage & texture | attacks, quiet details, voice in focus, air, bass overtones; **binaural stage for headphones (trial)**: voices can still sound a little hollow |
| Night listening | quiet parts up, loud parts down, for low volume |
| Album Doctor, Master repair | shows clipping, harshness, bass, dynamics; repairs clipped peaks, tames harsh moments and heavy bass |

- Everything is off at first. Switch one thing on, listen, then the next. Save your own sets.
- The live display shows how much is added, in percent and as a spectrum: what you see is measured, not a decoration.
- **Level match** keeps effects from winning just because they are louder. The **blind test** tells you whether you really hear the difference.
- With everything off the music data is untouched, only 3 dB lower to leave headroom.
- Roon sends this zone PCM up to 192 kHz; higher rates and DSD are converted by Roon first. For bit-perfect DSD use your usual HQPlayer zone.
- Changes are heard after about 2 to 4 seconds. HQPlayer buffers these streams in memory: about 1.3 GB per hour at 44.1 kHz and 5.5 GB at 192 kHz, up to about 4.3 GB; with little free memory less is used. The Tone Lab opens no port to the network and runs only when you start it.

## Phone casting: DLNA and AirPlay
**Android and other DLNA apps** (QQ Music, Bilibili …): tap the cast button in the app and choose **HQPlayer Phone**.

**iPhone, iPad, Mac** (AirPlay): play a song, open the Control Centre, tap the AirPlay symbol on the music card and choose **HQPlayer Phone**. The sound comes from your system 3 to 5 seconds later. To stop, choose "iPhone" again.

**All sound of an Android phone** (YouTube, browser, games): install the Android app 1.1.0 from Releases, open the card **Cast from phone** in it and switch on **All phone sound**. Android asks for permission to record; only the sound of other apps is recorded, never the microphone. The phone is muted meanwhile.
- Switch it on about 20 seconds before you play. Then the delay is shortest: 1 to 3 seconds, so lips and voice still do not match in videos.
- It is 16 bit / 48 kHz. For music apps the cast button above sounds better, because the original file is played.
- Needs Android 10 or later. The author has tried YouTube, Soda Music and NetEase Cloud Music. Apple Music, YouTube Music, Amazon Music and Deezer work with [BubbleUPnP](https://bubblesoftapps.com/bubbleupnp/), which records in the same way; we have not tried them. Some apps do not allow recording and stay silent, Spotify among them. If the sound stops when you lock the phone, leave the screen on. Tested with one Xiaomi phone so far.

In every case the sound plays through HQPlayer with your EQ, convolution and upsampling.

HQPlayer has a DLNA renderer of its own. Some phone apps describe their songs incompletely, though, and HQPlayer then refuses them. With QQ Music we traced two causes on HQPlayer 6.3.1, both ending in UPnP error 716: the song description lacks `parentID` and is discarded, so MP3 files fail; and the servers label FLAC files as `audio/x-ogg`, so FLAC fails too. HQP Remote reads the real format from the file, completes the description, corrects the label and hands the song on.

DLNA and AirPlay are both on after the installation. To switch one off: first page, card **Cast from phone**. Phone and PC must be in the same Wi-Fi (no guest network, no VPN).

- **Now playing** shows title, cover and progress of the cast song, with pause, seek, "from the beginning" and "next".
- **Source file**: tap the row under the song. It shows the real format, whether the FLAC checksum is right, dynamics (DR), loudness, true peak and headroom, and whether the treble looks like a lossy or upsampled file. That last point is a hint, not proof: a good AAC file or a high variable bit rate cannot be recognised.
- **The app decides about the quality.** In our tests QQ Music sent mostly FLAC, up to 24-bit/48 kHz. NetEase Cloud Music always sent 320k MP3, whatever quality was chosen in the app.
- FLAC, MP3 and WAV are passed on unchanged while no effect of the Tone Lab is on. AAC songs and videos are converted to WAV first.
- **AirPlay** sends 16 bit / 44.1 kHz, not compressed again on the way; choose "lossless" in the music app. Start, pause and skipping take a few seconds, and video is out of sync with the sound. The receiver is the open-source program Shairport Sync, not a product of Apple; an iOS update may stop it from working.
- **Volume**: a phone can turn it down, and up again only to the level you set on the page. While Roon is playing, stop and volume from the phone are ignored.
- "Next" is quick with QQ Music. Other apps may first wait for the end of the song.
- **With the Tone Lab**: while it runs and an effect is on, cast songs go through it, then through HQPlayer as usual. You can switch an effect on in the middle of a song; after a few seconds and a short gap it goes on with the effect. Everything is 3 dB lower to leave headroom. Live programmes play as they are, without effects.
- The phone and Roon share one set of effects; whichever started last is heard.
- Tested with HQPlayer Desktop 6.3.1, the Android apps of QQ Music, Bilibili and NetEase Cloud Music, and AirPlay from an iPhone. Not tested with HQPlayer 5.
- DLNA uses TCP port 18019 and UDP port 1900, AirPlay UDP port 5353 and the ports of its receiver, in the home network only; the installer asks once for all of them. The PIN does not cover casting: while it is on, anyone in your Wi-Fi can cast.

## Good to know
- **Changing the profile restarts HQPlayer** (10–20 s). HQPlayer accepts the "load configuration" command only from Signalyst's own client, so HQP Remote does the same as *File → Import settings*. Filters, rates, EQ and convolutions inside a profile change without a restart; the sound only drops out for a moment.
- Convolution files in HQPlayer's simple **Convolution** window cannot be combined with the EQ. Put them under **Matrix** (left to left, right to right) instead.
- Speeds are measured while you listen, so a filter shows "not measured" until it has played for about 20 seconds.
- The page changes HQPlayer's settings for real. It asks first before a large volume step, before stopping the music and before switching the PC off.

## config.json
Created from `config.example.json` by the installer. Run install.bat again after editing. Everything has a sensible default; `groups` is worth a look if you have several systems.

| Key | Meaning |
|---|---|
| `port` | port of the web page (8765) |
| `pin` | optional PIN; the phone asks for it once |
| `lan_only` | `true`: only devices in private networks may connect |
| `hqplayer_exe`, `settings_dir` | empty = found automatically |
| `control_port` | HQPlayer's control port (4321) |
| `cast_port` | port of phone casting (18019) |
| `allow_power` | `false` hides sleep, restart and shut down |
| `full_speed` | `false`: never move HQPlayer to the fast cores |
| `eq_skip` | names of matrix profiles that must stay without EQ, e.g. one for measurements |
| `eq_headphone` | matrix profiles with a convolution that are for headphones all the same |
| `roon` | `false` switches the Roon part off |
| `roon_core` | empty = search; or an address such as `"192.168.1.10:9330"` |
| `vst3_folder` | empty = Windows' usual VST3 folders |
| `groups` | empty = grouped by the first part of the name. Or your own, see below |

```json
"groups": [
  { "prefix": "Speakers-", "title": "Living room · Network DAC", "kind": "speakers",
    "naa": "192.168.1.50",
    "variants": ["Standard", "Night"],
    "variant_title": "Convolution (room correction)",
    "variant_labels": { "Standard": "Standard", "Night": "Low volume" },
    "variant_notes":  { "Night": "About 2 dB more bass" },
    "variant_matrix": { "Standard": "Room Standard", "Night": "Room Night" } },
  { "prefix": "Headphones-", "title": "Headphones · Desk DAC", "kind": "headphones",
    "matrix_steps": { "label": "Cross-feed", "steps": [
      { "label": "Off",    "matrix": "HP" },
      { "label": "Medium", "matrix": "HP Crossfeed" } ] } }
]
```

- `prefix`: profiles whose names begin like this belong to the system. ★ at the end of a name is shown as a rating.
- `naa`: address of the network bridge; the page shows whether it is online.
- `variants`: endings of the profile names (`Speakers-DSD512-Night`). They share one set of buttons.
- `variant_matrix`: the HQPlayer matrix profile of each variant. If the loaded profile has it, the convolution changes live.
- `matrix_steps`: a row of buttons for steps of one effect, each with its matrix profile. The first is "off".

## Safety and privacy
- Only devices in your home network can connect. Do not forward the port to the internet; set a `pin` if others use your Wi-Fi.
- Nothing is sent anywhere. The service goes online only for two things you ask for: the headphone library (about 13 MB, from the OPRA project on GitHub) and "Update filter descriptions" (one small file from this repository). While phone casting is on, it also loads the songs from the addresses that your phone app sends.
- Before the EQ is added, HQPlayer's settings and profiles are copied to `backup-eq-<date>` in HQPlayer's settings folder.

## Android app (optional)
`HQPRemote-v1.1.0.apk` under Releases shows the same page and adds what a web page cannot do: cast all sound of the phone, power the PC on (Wake-on-LAN), a quick-settings tile and notifications for clipping, a lost DAC or too little speed. The source is in `android/`.

## Uninstall
Double-click **uninstall.bat**, then delete the folder. To take the EQ out of your profiles, copy the files from `backup-eq-<date>` back while HQPlayer is closed.

## Thank you, Jussi Laako
HQP Remote only exists because of [HQPlayer](https://www.signalyst.com) by Jussi Laako (Signalyst), a truly great piece of software. This project is independent and not affiliated with Signalyst.

## Credits and licences
- Program: MIT, © Marcus17.
- `spatial/`: measurements of dummy heads and control rooms by the University of York (Apache 2.0), Meta Reality Labs and TU Berlin (CC BY 4.0), TH Köln (CC BY-SA 3.0; the changed files stay under CC BY-SA 3.0) and MIT. Details in [spatial/CREDITS.txt](spatial/CREDITS.txt).
- Headphone EQ: [OPRA](https://github.com/opra-project/OPRA), CC BY-SA 4.0, downloaded when you first open the headphone list.
- `vst/`, `airplay/`: our own code is MIT too. The release zip brings programs and libraries by others: CHOW Tape Model and pedalboard (GPL-3.0), numpy (BSD), FFmpeg (LGPL), Shairport Sync (MIT and others), Cygwin (LGPL), OpenSSL (Apache 2.0). The binaural stage uses measurements of six dummy heads and a control room (CC BY-SA 3.0 and others). Versions, source code and credits: [vst/THIRD-PARTY.txt](vst/THIRD-PARTY.txt), [vst/photos/CREDITS.txt](vst/photos/CREDITS.txt). VST is a trademark of Steinberg Media Technologies GmbH; AirPlay and iPhone are trademarks of Apple Inc.
- `fonts/`: see the licence files in that folder (SIL Open Font License).
- `roon-ext/`: uses the Roon API packages by Roon Labs (Apache 2.0) and their dependencies `ws` and `node-uuid` (MIT).
- The release zip contains unchanged copies of [Python](https://www.python.org) 3.13.17 (PSF licence) and [Node.js](https://nodejs.org) 26.13.1 (MIT and others); their licences are in `runtime/`.
- The filter names and ratings follow the HQPlayer 6 manual by Signalyst, in the author's own words.
