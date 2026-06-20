#!/usr/bin/env python3
"""
spotify_announce.py - Speak "<title> by <artist>" with a local Kokoro voice
when the Spotify desktop track changes.

Windows. Fully offline at runtime. No Premium. No Web API. No OAuth.

It reads now-playing from the Windows system media session (GSMTC) via winsdk,
the same source that powers the volume-flyout "now playing" card. This is
READ-ONLY by default: it never controls playback, so it cannot leave Spotify
paused or in a bad state, even on a crash or Ctrl+C.

Speech uses Kokoro (kokoro-onnx) - an 82M-param open model that runs on CPU,
fully local, far more natural than classic robotic TTS. The model loads once at
startup, then each announcement is faster than real time.

The announcement plays over the song by default. Set ANNOUNCE_MODE below to:
  "overlay" - speak over the music (default)
  "pause"   - pause the song, speak, resume (via the media session itself)
  "duck"    - lower just Spotify's volume while speaking, then restore it
The "pause" and "duck" paths are crash-safe: they always restore Spotify's
state, even if interrupted mid-announcement. "duck" needs one extra package
(pip install pycaw); the other two modes need nothing beyond the base install.

Setup (Windows, recommended Python 3.12):
  py -3.12 -m venv .venv
  .\\.venv\\Scripts\\activate
  pip install kokoro-onnx winsdk
  REM Download the two model files ONCE into this folder (~340 MB total):
  REM   kokoro-v1.0.onnx  and  voices-v1.0.bin   from
  REM   https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0
  python spotify_announce.py          # start Spotify and play a song first

Python 3.13+ note: the `winsdk` package does not support 3.13 yet. On 3.13+
install the split packages instead (this script auto-detects them):
  pip install winrt-Windows.Media.Control winrt-Windows.Foundation

Everything is local: once the two model files exist, nothing touches the
network (HF_HUB_OFFLINE is forced on below). English needs no espeak install.
"""

import asyncio
import io
import os
import random
import sys
import time
import wave
import winsound

import numpy as np

# Force fully-offline: never let the model loader reach huggingface.co.
os.environ.setdefault("HF_HUB_OFFLINE", "1")

# winsdk is deprecated and unavailable on Python 3.13+; the split pywinrt
# packages expose the identical classes under the `winrt` namespace. Try the
# classic package first, fall back to the split one - the rest is the same.
try:
    import winsdk.windows.media.control as wmc
except ImportError:
    import winrt.windows.media.control as wmc

# ---- Config -----------------------------------------------------------------
# Kokoro voices: af_heart af_bella af_nicole af_sarah (US female),
# am_michael am_adam am_onyx (US male), bf_emma bm_george (UK). See repo for all.
VOICE = "af_heart"
SPEED = 1.0                                    # 0.5-2.0; 1.0 = natural pace
POLL_SECONDS = 1.0                             # how often to check the track
ANNOUNCE_TEMPLATE = "{title}, by {artist}"     # the core line (both present)

# One of these is picked at random for variety. Each must contain "{text}",
# which is filled with the line above. Set to [""] for no intro (plain line).
INTROS = [
    "This song is: {text}",
    "Now playing: {text}",
    "Up next: {text}",
    "You're listening to {text}",
    "Here's {text}",
    "Coming up: {text}",
]

ANNOUNCE_MODE = "duck"                          # "overlay" | "pause" | "duck"
DUCK_LEVEL = 0.2                                # duck mode: Spotify volume (0.0-1.0) while speaking

HERE = os.path.dirname(os.path.abspath(__file__)) or "."
MODEL_PATH = os.path.join(HERE, "kokoro-v1.0.onnx")   # drop these two files
VOICES_PATH = os.path.join(HERE, "voices-v1.0.bin")   # next to this script
# -----------------------------------------------------------------------------

PLAYING = wmc.GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING

# Print song titles safely even on a legacy (cp1252) Windows console - an
# accented or emoji title would otherwise raise UnicodeEncodeError and kill us.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

_kokoro = None  # loaded once, reused


def load_voice():
    """Load the Kokoro model (once). Fails clearly if files are missing."""
    global _kokoro
    if _kokoro is None:
        for p in (MODEL_PATH, VOICES_PATH):
            if not os.path.isfile(p):
                sys.exit(f"Missing model file: {p}\n"
                         "Download kokoro-v1.0.onnx and voices-v1.0.bin from\n"
                         "https://github.com/thewh1teagle/kokoro-onnx/releases/"
                         "tag/model-files-v1.0 into this folder.")
        from kokoro_onnx import Kokoro  # imported here so the error above is clean
        _kokoro = Kokoro(MODEL_PATH, VOICES_PATH)
    return _kokoro


def build_announcement(title, artist):
    """Compose the spoken line: core text plus a random intro for variety."""
    core = ANNOUNCE_TEMPLATE.format(title=title, artist=artist) if artist else title
    intro = random.choice(INTROS) if INTROS else "{text}"
    return intro.format(text=core)


async def _get_spotify_session():
    """Return the Spotify media session, or None if Spotify has no session."""
    mgr = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
    for session in mgr.get_sessions():
        aumid = (session.source_app_user_model_id or "").lower()
        if "spotify" in aumid:  # ignores browser/video/other players
            return session
    return None


async def read_now_playing():
    """Return (title, artist, is_playing) for Spotify, or None if unavailable."""
    session = await _get_spotify_session()
    if session is None:
        return None
    props = await session.try_get_media_properties_async()
    info = session.get_playback_info()
    return props.title, props.artist, info.playback_status == PLAYING


async def toggle_pause():
    """Toggle Spotify play/pause via the media session itself (no media keys)."""
    session = await _get_spotify_session()
    if session is not None:
        try:
            await session.try_toggle_play_pause_async()
        except Exception:
            pass


def synth(text):
    """Synthesize with Kokoro and return a ready-to-play WAV byte buffer."""
    samples, sample_rate = load_voice().create(text, voice=VOICE, speed=SPEED, lang="en-us")
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()  # float -> int16
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return buf.getvalue()


def speak(text):
    """Synthesize then play through winsound (blocking, no temp file)."""
    winsound.PlaySound(synth(text), winsound.SND_MEMORY)  # blocks until finished


def _spotify_volume():
    """Spotify's per-app volume control (WASAPI via pycaw), or None if the
    audio session isn't found / pycaw isn't installed."""
    try:
        from pycaw.pycaw import AudioUtilities
    except ImportError:
        print("duck mode needs pycaw:  pip install pycaw")
        return None
    for s in AudioUtilities.GetAllSessions():
        if s.Process and s.Process.name().lower() == "spotify.exe":
            return s.SimpleAudioVolume
    return None


def speak_ducked(text):
    """Synthesize FIRST (music at full volume), then duck only around playback
    so there's no dead air before the voice starts. Always restores volume."""
    wav = synth(text)  # do the slow part before touching the volume
    vol = _spotify_volume()
    if vol is None:
        winsound.PlaySound(wav, winsound.SND_MEMORY)  # no session; just play over it
        return
    prev = vol.GetMasterVolume()
    vol.SetMasterVolume(DUCK_LEVEL, None)
    try:
        winsound.PlaySound(wav, winsound.SND_MEMORY)
    finally:
        vol.SetMasterVolume(prev, None)  # restore even on Ctrl+C / crash


def main():
    print("Loading voice...")
    load_voice()  # warm up so the first announcement isn't delayed
    last_key = None
    print("Listening for Spotify track changes... (Ctrl+C to stop)")
    while True:
        try:
            result = asyncio.run(read_now_playing())
        except Exception as e:
            print(f"read error: {e}; retrying...")
            time.sleep(POLL_SECONDS * 2)
            continue

        if not result:
            time.sleep(POLL_SECONDS)
            continue

        title, artist, is_playing = result
        key = (title, artist)

        # Announce only on a real change to a new, currently-playing track.
        if title and key != last_key and is_playing:
            last_key = key
            text = build_announcement(title, artist)
            print(f">> {text}")

            if ANNOUNCE_MODE == "pause":
                asyncio.run(toggle_pause())       # pause
                try:
                    speak(text)
                finally:
                    asyncio.run(toggle_pause())   # always resume, even on Ctrl+C
            elif ANNOUNCE_MODE == "duck":
                speak_ducked(text)
            else:                                 # "overlay"
                speak(text)

        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
