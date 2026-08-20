"""Kaiwa Practice -- RIE Voice Loop
Built on nihongo-interpreter's proven CDP-attach + broad-selector browser
engine, extended with reply-text extraction + gTTS so RIE talks back.

Flow: mic (VAD) -> SpeechRecognition (STT) -> ICA chat via CDP-attached Chrome
      -> read RIE's reply -> gTTS (TTS) -> speakers
"""
import speech_recognition as sr
from playwright.sync_api import sync_playwright

from core.config_loader import load_config
from core.audio_engine import record_with_vad, transcribe_audio_array
from core.browser_engine import (
    launch_monitored_chrome,
    send_message_via_browser,
    count_response_bubbles,
    wait_for_ica_response,
    get_latest_reply_text,
    split_speakable_reply,
)
from core.tts_engine import speak


def main():
    config = load_config()

    audio_cfg = config.get("audio", {})
    device_idx = audio_cfg.get("input_device_index", 2)
    sample_rate = audio_cfg.get("sample_rate", 16000)
    silence_duration = audio_cfg.get("silence_duration", 3)

    chrome_cfg = config.get("chrome", {})
    chrome_path = chrome_cfg.get("chrome_path", "")
    debug_port = chrome_cfg.get("debug_port", 9222)

    ica_cfg = config.get("ICA_URL", {})
    ica_url = ica_cfg.get("base_url", "")

    msg_cfg = config.get("message", {})
    prefix = msg_cfg.get("prefix", "")

    tts_cfg = config.get("tts", {})
    tts_lang = tts_cfg.get("lang", "ja")
    tts_enabled = tts_cfg.get("enabled", True)

    reply_cfg = config.get("reply", {})
    reply_timeout = reply_cfg.get("reply_timeout", 60)
    stream_settle_seconds = reply_cfg.get("stream_settle_seconds", 1.5)
    poll_interval = reply_cfg.get("poll_interval", 0.1)
    max_attempts = int(reply_timeout / poll_interval)

    recognizer = sr.Recognizer()

    print("=== Kaiwa Practice -- RIE Voice Loop ===")

    proc = launch_monitored_chrome(chrome_path, ica_url, debug_port)

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(f"http://localhost:{debug_port}")
            context = browser.contexts[0]
            page = context.pages[0]
            if page.url != ica_url:
                page.goto(ica_url)
        except Exception as e:
            print(f"Could not attach to browser session: {e}")
            proc.terminate()
            return

        print("\n==========================================================")
        print("1. Complete your SSO login.")
        print("2. Open a fresh ICA chat.")
        print("3. Click + then Insert Assistant & Agent.")
        print("4. Select RIE Assistant.")
        print("==========================================================")
        input("\nPress ENTER once ICA is ready...")

        print("\nAttached successfully. Listening has started -- speak anytime.\n")

        try:
            while True:
                audio = record_with_vad(device_idx, sample_rate, silence_duration)
                if audio is None:
                    continue

                print("[PROCESSING] Transcribing...")
                text = transcribe_audio_array(audio, recognizer, "ja-JP", sample_rate)
                if not text:
                    print("(Didn't catch anything -- try again.)")
                    continue

                print(f"You said: {text}")
                payload = f"{prefix}{text}" if prefix else text

                before_count = count_response_bubbles(page)
                sent = send_message_via_browser(page, payload)
                if not sent:
                    print("(Message failed to send -- try again.)")
                    continue

                print("Waiting for RIE's reply...")
                got_reply = wait_for_ica_response(page, before_count, max_attempts, poll_interval)
                if not got_reply:
                    print("(No reply detected in time -- try again.)")
                    continue

                reply_text = get_latest_reply_text(page, stream_settle_seconds, reply_timeout)
                speakable_text, _ = split_speakable_reply(reply_text)
                print(f"RIE: {speakable_text}")

                if tts_enabled and speakable_text:
                    print("Speaking reply...")
                    speak(speakable_text, tts_lang)

        except KeyboardInterrupt:
            print("\nStopping. またね！")
        finally:
            browser.close()
            proc.terminate()


if __name__ == "__main__":
    main()