# Music Identifier NVDA

## Information

The add-on manifest contains version and NVDA compatibility information, available through the Add-on Store or add-on manager.

[Download the latest add-on version](https://raw.githubusercontent.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/main/download/identificadorMusicaNVDA.nvda-addon)

## Introduction

This add-on identifies music playing on your computer, music captured through a microphone, and music files. It can also retrieve Windows media metadata. This independent edition does not include unofficial recognition integrations or bundled third-party binaries. The prior edition is a separate add-on.

## Keyboard commands

- NVDA+Ctrl+Shift+M: identify music using the configured audio source.
- NVDA+Ctrl+Shift+Alt+M: identify the file selected in Windows Explorer.

Commands can be changed in NVDA's Input Gestures dialog under the Music Identifier NVDA category.

## Add-on menu

Press NVDA+N and open Tools, Music Identifier NVDA.

- Configuration: change preferences and API credentials.
- Identify file: choose a music file and recognition service.
- Windows metadata: retrieve information about the currently playing track.
- Retry search: search the last recording using a selected service.
- Open Chromaprint folder: open the folder where fpcalc.exe must be placed.
- Open diagnostics: open the diagnostic folder.
- Help: open this document.

## Configuration

### Audio source

Choose system audio to identify music playing on the computer, or microphone to identify ambient music. For microphone capture, select an input device or use the Windows default microphone.

### Duration and service

Choose AudD or ACRCloud. Both require your own credentials and may involve charges. Capture duration ranges from 10 to 120 seconds, with an initial value of 15 seconds. AudD and ACRCloud receive the first 10 seconds.

Automatic fallback is off by default. If enabled, a second configured service is used only if you have explicitly allowed automatic paid searches for it. Explicitly choosing a paid service may also incur charges.

## Recognition services

### AcoustID

Designed for complete music files, not short recordings from the microphone or system audio. AcoustID provides free non-commercial access subject to its [usage guidelines](https://acoustid.org/webservice). Chromaprint (fpcalc.exe) generates a fingerprint of the first 120 seconds, and the full file duration is also submitted.

Register an application to obtain an application API key.

[Register an AcoustID application](https://acoustid.org/new-application)

From 1 January 2027 a user key is required. You can obtain a user key and enter it in the corresponding field.

[Get an AcoustID user key](https://acoustid.org/api-key)

Enter the keys in the add-on configuration.

#### Installing Chromaprint

fpcalc.exe is not bundled. Download the official Windows 64-bit ZIP (windows-x86_64), for example version 1.6.2.

[Download Chromaprint](https://github.com/acoustid/chromaprint/releases)

Extract the ZIP. In the add-on menu, select Open Chromaprint folder and copy only fpcalc.exe into that folder.

For a standard NVDA installation, the folder is:

`%APPDATA%\nvda\identificadorMusicaNVDA`

For portable NVDA, the folder is inside the active NVDA configuration directory. The menu always opens the correct folder.

No NVDA restart is required. The executable remains in the configuration folder across add-on updates. If you use the original Music Identifier add-on, copy fpcalc.exe into this edition’s separate folder. Without it, only AcoustID recognition is unavailable.

### AudD

Identifies system or microphone audio. Create an account and obtain an API token from the dashboard.

[AudD dashboard](https://dashboard.audd.io/)

Enter the token in the AudD token field. Check the service terms and costs in your account before use.

### ACRCloud

Identifies system or microphone audio. Open the console and create a music recognition project using the ACRCloud Music database and Recorded Audio mode.

[ACRCloud console](https://console.acrcloud.com/)

Enter the project's Host, Access Key and Access Secret in the corresponding configuration fields. Check the service terms and costs in your account before use.

## Identify music during playback

Configure the audio source and service. While music is playing, press NVDA+Ctrl+Shift+M and wait for the result. Avoid other sounds during capture.

## Identify a music file

Select a file in Windows Explorer and press NVDA+Ctrl+Shift+Alt+M. If the selection cannot be retrieved, a file picker opens.

Alternatively, use Identify file in the add-on menu.

The file is identified using AcoustID. Wait for the result. The original file is not modified.

## Windows metadata

While music is playing, select Windows metadata in the add-on menu. The query runs locally, records no audio, requires no API key and contacts no external services.

The add-on tries the following methods in order:

- Windows media sessions (SMTC): retrieves the title and artist provided by compatible players, preferring a playing session.
- Winamp: while it is playing, reads the player window caption. With the Artist - Track format, separates the two fields. Custom formats may produce only the displayed description. Hidden or scrolling captions may not work.
- Windows Media Player Legacy: attempts a temporary read-only connection to the existing player through Microsoft's documented COM interface. Results are returned only if the player confirms playback. The query is isolated in PowerShell and uses original C# source compiled locally by Windows; no DLLs are distributed. This integration can depend on player installation and Windows policies.
- VLC (classic desktop player, Qt interface): reads the existing VLC window caption and attempts to confirm playback through Windows accessibility information, without pressing any buttons. With the Artist - Track format, separates the two fields. No plugins, web interface, password or changes to VLC preferences are required. The player must display the track information in its title; other languages, versions, skins and inaccessible playback controls may prevent playback confirmation.

If multiple players are playing, the methods are tried in the stated order. To test a particular player, leave only that player playing. Playback not confirmed means that a track description was available, but playback could not be confirmed.

If no player provides a title by these methods, this option cannot identify a song by its sound. If there is an error, use Open diagnostics to view diagnostico-metadados.json.

## Results

The results dialog displays the title, artist and match score when available. Use Copy information to copy the results or Close to exit.

## Diagnostics and privacy

Open diagnostics provides access to audio.wav, diagnostico.json, diagnostico-ficheiro.json and diagnostico-metadados.json when present. Review diagnostic contents before sharing them. The metadata diagnostic lists attempted methods and does not intentionally save successful track titles or artists.

Settings are stored in identificadorMusicaNVDA.json in the NVDA configuration directory. For a standard installation, the path is `%APPDATA%\nvda\identificadorMusicaNVDA.json`.

API keys are stored locally in plain text. Do not share this file. Audio is sent to the selected acoustic recognition services; AcoustID receives the fingerprint and file duration. The recording remains available locally for retrying searches.

## Licenses

The original source was licensed under GNU GPL version 2 or later. This independent edition is distributed under GNU GPL version 3. Software installed separately retains its own licenses.

[GPL license](../../COPYING.txt)

[Third-party notices](../licenses/THIRD-PARTY-NOTICES.txt)

This package contains original Python and PowerShell source, documentation and gettext translations. It does not redistribute external recognition executables, runtimes or libraries. Recognition services have separate terms of use.

## Changes

See the [changelog](https://github.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/blob/main/CHANGELOG.md) (in Portuguese) on GitHub.
