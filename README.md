# spotify-announcement

Speak the **title and artist of each Spotify song out loud** with a natural,
**fully local** text-to-speech voice on Windows.

No Spotify Premium. No Web API, OAuth, API keys, or developer app. Nothing
touches the network at runtime. The now-playing data is read straight from the
Windows system media session — the same source that powers the volume-flyout
"now playing" card.

```
>> This song is: Sleepwalker, by Parkway Drive
>> Now playing: Sweet Child O Mine, by Guns N Roses
```

## How it works

- **Read** the current track from the Windows **GlobalSystemMediaTransportControls**
  (GSMTC) via [`winsdk`](https://pypi.org/project/winsdk/), filtered to the
  session whose app id contains `spotify` (so a browser/video can't trigger it).
- **Speak** with [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) — an 82M
  parameter open model (Apache-2.0) that runs on CPU, no GPU, faster than real
  time. The model loads once at startup.
- **Play** the audio through the standard-library `winsound` module (no ffmpeg).

**Safe by default:** the default path is *read-only* — it never sends a playback
command, so it can never leave Spotify paused or in a bad state, even on a crash
or Ctrl+C. The optional `pause` / `duck` modes are crash-safe too: they always
restore Spotify's state.

## Requirements

- **Windows**
- **Python 3.12** recommended (`winsdk` has wheels and supports it). On Python
  3.13+ use the `winrt-*` split packages instead — see below; the script
  auto-detects them.
- ~340 MB disk for the voice model, ~2 GB RAM during synthesis. CPU only.

## Install

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt        # or: pip install kokoro-onnx winsdk pycaw
```

On **Python 3.13+**, replace `winsdk` with the split packages:

```powershell
pip install kokoro-onnx winrt-Windows.Media.Control winrt-Windows.Foundation pycaw
```

`pycaw` is only needed for the optional `duck` mode.

## Download the voice model (once)

Put these two files **next to `spotify_announce.py`** (they are gitignored, not
in the repo):

- `kokoro-v1.0.onnx` (~310 MB)
- `voices-v1.0.bin` (~28 MB)

from the kokoro-onnx release:
<https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0>

After this, the app is fully offline.

## Run

```powershell
python spotify_announce.py
```

Start Spotify and play a song first. It announces the currently-playing track
once at startup, then every time the track changes. `Ctrl+C` to stop.

## Configuration

All settings are constants at the top of `spotify_announce.py`:

| Setting | Default | What it does |
|---|---|---|
| `VOICE` | `af_heart` | Kokoro voice. Others: `af_bella`, `af_nicole`, `am_michael`, `am_onyx` (US), `bf_emma`, `bm_george` (UK). |
| `SPEED` | `1.0` | Speaking rate, 0.5–2.0. |
| `POLL_SECONDS` | `1.0` | How often to check the track. |
| `ANNOUNCE_TEMPLATE` | `{title}, by {artist}` | The core spoken line. |
| `INTROS` | several | Random intro for variety (`This song is: …`, `Now playing: …`). Set to `["{text}"]` for no intro. |
| `ANNOUNCE_MODE` | `duck` | `overlay` (speak over music), `pause` (pause→speak→resume), `duck` (dip Spotify's volume). |
| `DUCK_LEVEL` | `0.2` | Duck mode: Spotify volume (0.0–1.0) while speaking. Lower = quieter music. |

## Run on login (optional)

Two helper launchers are included:

- **`run.bat`** — runs with a visible console (good for testing; shows errors).
- **`start-hidden.vbs`** — runs silently via `pythonw` (no window).

To auto-start at login: press `Win+R`, type `shell:startup`, and drop a
**shortcut** to `start-hidden.vbs` in that folder. Both launchers locate their
own folder, so they work from anywhere and use the local `.venv`.

Stop a hidden instance via Task Manager → `pythonw.exe`.

## Switch to a French voice

Kokoro ships a French voice. One line:

```python
VOICE = "ff_siwis"
```

and change the synth call's language in `synth()` to `lang="fr-fr"`.

## Troubleshooting

- **`winsdk` won't install** → you're on Python 3.13+; use the `winrt-*`
  packages above.
- **`Missing model file`** → the two model files aren't next to the script.
- **No announcements** → make sure Spotify is actually playing (the desktop app,
  not the web player) and is the active media session.
- **`duck mode needs pycaw`** → `pip install pycaw`, or set `ANNOUNCE_MODE` to
  `overlay` / `pause`.

## Privacy

100% local at runtime. The only network use is the one-time `pip install` and
the one-time model download. `HF_HUB_OFFLINE` is forced on so the model loader
never reaches out.

## Credits

Built on open-source work — all credit to the original authors:

- **Kokoro** TTS model — [hexgrad/kokoro](https://github.com/hexgrad/kokoro) (Apache-2.0)
- **kokoro-onnx** runtime — [thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) (MIT)
- **winsdk / pywinrt** — [pywinrt](https://github.com/pywinrt/pywinrt)
- **pycaw** — [AndreMiras/pycaw](https://github.com/AndreMiras/pycaw)

## License

**MIT** — as open as it gets. You can use, copy, modify, merge, publish,
distribute, sublicense, and sell this, for any purpose, commercial or not. The
**only** condition is keeping the attribution: the copyright line and license
notice (credit to the original work and its author). See [LICENSE](LICENSE).
