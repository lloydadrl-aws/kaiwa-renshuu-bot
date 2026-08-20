"""Text-to-speech via gTTS (Google Text-to-Speech), played back with pygame.

gTTS handles synthesis; pygame.mixer handles playback -- chosen over playsound,
which has a long-standing, unresolved packaging bug (its setup.py fails to
build on many Windows/Python 3.12 setups with "could not get source code").
pygame ships prebuilt wheels for Windows, so it installs without compiling
anything.
"""
import os
import tempfile
import time

import pygame
from gtts import gTTS

_mixer_initialized = False


def _ensure_mixer():
    global _mixer_initialized
    if not _mixer_initialized:
        pygame.mixer.init()
        _mixer_initialized = True


def speak(text: str, lang: str = "ja", play: bool = True, save_path: str = None):
    """Synthesizes `text` as speech via gTTS and (optionally) plays it back.

    Returns the output file path if save_path was given, otherwise None
    (the temp file is deleted after playback).
    """
    if not text or not text.strip():
        return None

    out_path = save_path or tempfile.mktemp(suffix=".mp3")
    tts = gTTS(text=text, lang=lang)
    tts.save(out_path)

    if play:
        _ensure_mixer()
        pygame.mixer.music.load(out_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        pygame.mixer.music.unload()  # release the file handle so it can be deleted below

    if not save_path:
        os.remove(out_path)
        return None
    return out_path