"""Audio capture with voice-activity detection (VAD), and speech-to-text via
Google's free Web Speech API (through the SpeechRecognition library).
"""
import numpy as np
import sounddevice as sd
import speech_recognition as sr


def record_with_vad(device_idx: int, sample_rate: int = 16000, silence_duration: float = 3,
                     silence_threshold: float = 0.01, max_seconds: float = 30):
    """Records from `device_idx` until `silence_duration` seconds of near-silence is detected.

    Returns a 1D float32 numpy array of the recorded audio, or None if nothing
    was captured (e.g. the whole window was silence).
    """
    block_duration = 0.25  # seconds per chunk we check for silence
    block_size = int(sample_rate * block_duration)
    silence_blocks_needed = max(1, int(silence_duration / block_duration))
    max_blocks = int(max_seconds / block_duration)

    print("Listening... (speak now, a pause will auto-stop the recording)")

    chunks = []
    silent_streak = 0
    started_speaking = False

    with sd.InputStream(device=device_idx, samplerate=sample_rate, channels=1, dtype="float32") as stream:
        for _ in range(max_blocks):
            block, _ = stream.read(block_size)
            block = block.flatten()
            chunks.append(block)

            volume = np.abs(block).mean()
            if volume > silence_threshold:
                started_speaking = True
                silent_streak = 0
            elif started_speaking:
                silent_streak += 1

            if started_speaking and silent_streak >= silence_blocks_needed:
                break

    if not started_speaking:
        return None

    return np.concatenate(chunks)


def transcribe_audio_array(audio: np.ndarray, recognizer: sr.Recognizer, language_code: str = "ja-JP",
                            sample_rate: int = 16000) -> str:
    """Transcribes a float32 numpy audio array to text using Google's free Web Speech API."""
    audio_int16 = (audio * 32767).astype(np.int16)
    audio_data = sr.AudioData(audio_int16.tobytes(), sample_rate, 2)

    try:
        return recognizer.recognize_google(audio_data, language=language_code)
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as e:
        print(f"Speech recognition service error: {e}")
        return ""
