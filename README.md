# Identificador de Música NVDA / Music Identifier NVDA

Francisco Figueiredo and Francisco José Piedade.

An independent, accessible NVDA add-on for identifying music in system audio and microphone recordings through AudD or ACRCloud, identifying full music files through AcoustID, and retrieving media metadata locally from Windows media sessions, Winamp, Windows Media Player Legacy, and VLC when they expose usable data. External API credentials are supplied by the user. AudD and ACRCloud may charge for recognition; AcoustID free access is limited to non-commercial use.

This public edition does not include unofficial recognition integrations or prebuilt third-party binaries. Chromaprint (fpcalc.exe) is downloaded and installed separately by each user.

- [Download / Transferir o extra](https://raw.githubusercontent.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/main/download/identificadorMusicaNVDA.nvda-addon)
- [Ajuda em português](addon/doc/pt/readme.md)
- [English help](addon/doc/en/readme.md)
- [License and external services](addon/doc/licenses/THIRD-PARTY-NOTICES.txt)

## Build

Use Python 3.10 or later. No third-party Python packages or internet connection are required for packaging.

Run `python build.py` from the repository root. The resulting `identificadorMusicaNVDA.nvda-addon` is a ZIP archive. The version and NVDA compatibility declarations are taken from `addon/manifest.ini`. Run `python -m unittest discover -s tests -v` for offline tests.

The add-on has its own ID, settings, recording/diagnostic folder, Chromaprint folder, menu and keyboard shortcuts, independently of the original project.

## License

This independent edition is distributed under GNU GPL version 3 (GPL-3.0-only), as selected in the new repository. The original source was licensed under GPL version 2 or later; its previous license grant remains unchanged. See [LICENSE](LICENSE). See the external service notices above. The original source project was developed by the same authors; this edition was adapted on 30 December 2026.

Do not commit API keys, recordings, diagnostic files or user configuration.
