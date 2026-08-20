"""Configuration for the Kaiwa Practice voice loop.

Fill in the ICA_* values below by inspecting ICA's chat page in your browser
(right-click an element -> Inspect) before running main.py. See README.md
for step-by-step instructions on finding these selectors.
"""

# ---- ICA (RIE) web automation settings ----
ICA_URL = "https://japan.ica.ibm.com/ica/curatorai/apps/ui/new-chat/"  # TODO: replace with your actual ICA chat URL
ICA_STORAGE_STATE = "ica_session.json"  # saved login session (created by save_ica_session.py)

# CSS selectors — these are placeholders. Inspect ICA's page and update them.
SELECTOR_INPUT_BOX = "textarea"                        # TODO: the message input field
SELECTOR_SEND_BUTTON = "button[type='submit']"         # TODO: the send button
SELECTOR_ASSISTANT_MESSAGE = "[data-role='assistant']" # TODO: assistant-authored chat messages

# How long (seconds) to wait for RIE to finish generating a reply before giving up
REPLY_TIMEOUT = 60
# How long the last assistant message must stay unchanged to be considered "done streaming"
STREAM_SETTLE_SECONDS = 1.5

# ---- Whisper (speech-to-text) settings ----
WHISPER_MODEL_SIZE = "small"   # tiny / base / small / medium / large — bigger = more accurate, slower
WHISPER_LANGUAGE = "ja"        # force Japanese transcription
 
# ---- AivisSpeech Engine (text-to-speech) settings ----
# AivisSpeech Engine runs as a local server — download/run it from https://aivis-project.com/
# (either the full AivisSpeech desktop app, or the standalone Engine/Docker build) before running main.py.
AIVISSPEECH_URL = "http://127.0.0.1:10101"  # default port; change if you configured a different one
AIVISSPEECH_SPEAKER_ID = 888753760          # TODO: pick your speaker — see README for how to list available ones
AIVISSPEECH_SAMPLE_RATE = 24000             # informational only; actual rate comes from the returned WAV
 
# ---- Audio recording settings ----
RECORD_SECONDS = 6             # max recording length per turn
SAMPLE_RATE = 16000            # Whisper prefers 16kHz mono