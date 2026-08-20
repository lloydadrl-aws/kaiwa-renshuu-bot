# Kaiwa Practice — RIE Voice Loop

Voice-based conversation practice with RIE, built on the same CDP-attach pattern
as [nihongo-interpreter](https://github.com/lloydadrl-aws/nihongo-interpreter),
extended with a reply-scrape + TTS loop so RIE talks back.

**Flow:** mic (VAD) → SpeechRecognition (STT) → your real Chrome (CDP-attached) → ICA chat →
scrape RIE's reply → AivisSpeech (TTS) → speakers

## 1. Install AivisSpeech Engine

Runs as a **local server**, not a Python package.

1. Download from https://aivis-project.com/ (desktop app or standalone Engine/Docker build).
2. Launch it — by default it listens on `http://127.0.0.1:10101`.
3. Leave it running in the background whenever you use `main.py`.

## 2. Set up a virtual environment (one time)

```
cd kaiwa_practice
py -m venv venv
.\venv\Scripts\activate        (Windows)
source venv/bin/activate       (Mac/Linux)
```

## 3. Install Python dependencies

```
pip install -r requirements.txt
playwright install
```

## 4. Find your audio device index (one time)

```
py find_device.py
```
Sample output:
```
================ AVAILABLE AUDIO DEVICES ================
Index [0]: Microsoft Sound Mapper - Input (Channels: 2)
Index [1]: Internal Microphone (Channels: 2)
Index [2]: CABLE Output (VB-Audio Virtual) (Channels: 16)
=========================================================
```
Copy the index of your mic (or VB-Cable, if routing meeting audio) into `config.toml`'s `[audio] input_device_index`.

## 5. Find your AivisSpeech voice ID (one time)

With AivisSpeech running:
```
py find_speakers.py
```
Copy the ID of your chosen voice into `config.toml`'s `[aivisspeech] speaker_id`.

## 6. Configure `config.toml`

- **`[ICA_URL] base_url`** — your ICA chat page URL.
- **`[chrome] chrome_path`** — path to your installed Chrome. Find it, then `Ctrl+Shift+Right-click` → "Copy as path", and double every backslash (`C:\Users\...` → `C:\\Users\\...`).
- **`[audio]`** — from step 4.
- **`[aivisspeech]`** — from step 5.
- **`[message] prefix`** — leave blank for now (sends plain text, which routes to Conversation Practice mode). You mentioned revisiting Rie.md's Conversation Practice section — once that's settled, this is where you'd set `/c `, `/h `, or whatever tag fits the new flow.
- **`[selectors]`** — placeholders. Inspect ICA's page (right-click an element → Inspect) to find real selectors for the input box, send button, and assistant messages. In Chrome/Edge DevTools, right-click an element → Copy → "Copy selector" gives a quick starting point. `assistant_message` is the trickiest — look for something that specifically marks *RIE's* messages, not your own.

## How to run

Click `run.bat`, or manually:
```
python main.py
```

1. A Chrome window launches automatically, pointed at your ICA URL.
2. Complete your SSO login.
3. Open a fresh ICA chat, click **+ → Insert Assistant & Agent → RIE**.
4. Return to the terminal, press **Enter** — the program attaches and starts listening.
5. Speak naturally. A pause (per `silence_duration`) auto-stops each recording, sends it to RIE, and speaks the reply back through AivisSpeech.
6. `Ctrl+C` to stop.

## Notes / things to tune

- **`silence_duration`** (config.toml) — how many seconds of quiet ends a recording. Start around 3, adjust to taste.
- **`stream_settle_seconds`** (config.toml, under `[selectors]`) — how long RIE's reply must stop changing before it's considered "done" streaming. Increase if replies get cut off mid-generation.
- **AivisSpeech must be running** before you start `main.py` — `speak()` raises a clear `ConnectionError` if it can't reach the Engine, rather than failing silently.
- If `send_message_via_browser` or `wait_for_reply` misbehaves, the most likely cause is an incorrect selector in `config.toml` — re-check step 6 above.
- Setting `speaker_id` to a real ID is required for TTS to run — leaving it unset skips the speak-back step (useful if you just want the transcription-in-browser behavior from nihongo-interpreter without the voice reply).
