"""Standalone TTS diagnostic -- isolates AivisSpeech from the rest of the pipeline
so we can tell whether the problem is config, the API call, or audio playback.

Run this directly: py test_tts.py
"""
import io
import sys

import requests
import sounddevice as sd
import soundfile as sf

from core.config_loader import load_config

config = load_config()
tts_cfg = config.get("aivisspeech", {})
base_url = tts_cfg.get("base_url", "http://127.0.0.1:10101")
speaker_id = tts_cfg.get("speaker_id")

print("=" * 60)
print("STEP 1: Config check")
print("=" * 60)
print(f"base_url:   {base_url}")
print(f"speaker_id: {speaker_id!r}")
if speaker_id == 0:
    print("\n⚠️  speaker_id is still 0 -- this is the placeholder value.")
    print("   Run 'py find_speakers.py' and copy a real ID into config.toml.")
    print("   Continuing anyway to see what happens...\n")

print("=" * 60)
print("STEP 2: Engine reachability")
print("=" * 60)
try:
    resp = requests.get(f"{base_url}/version", timeout=3)
    resp.raise_for_status()
    print(f"✅ Engine reachable. Version: {resp.text}")
except requests.exceptions.RequestException as e:
    print(f"❌ Cannot reach engine: {e}")
    print("   Make sure AivisSpeech is open and running.")
    sys.exit(1)

print("\n" + "=" * 60)
print("STEP 3: List available output audio devices")
print("=" * 60)
default_output = sd.default.device[1]
for i, dev in enumerate(sd.query_devices()):
    if dev["max_output_channels"] > 0:
        marker = " <-- DEFAULT" if i == default_output else ""
        print(f"[{i}] {dev['name']}{marker}")

print("\n" + "=" * 60)
print("STEP 4: audio_query call")
print("=" * 60)
test_text = "テストです。聞こえますか？"
try:
    query_resp = requests.post(f"{base_url}/audio_query", params={"text": test_text, "speaker": speaker_id})
    query_resp.raise_for_status()
    query = query_resp.json()
    print(f"✅ audio_query succeeded. Query keys: {list(query.keys())[:5]}...")
except requests.exceptions.HTTPError as e:
    print(f"❌ audio_query failed: {e}")
    print(f"   Response body: {query_resp.text[:300]}")
    print("   This usually means speaker_id is invalid -- run find_speakers.py and check.")
    sys.exit(1)

print("\n" + "=" * 60)
print("STEP 5: synthesis call")
print("=" * 60)
try:
    synth_resp = requests.post(f"{base_url}/synthesis", params={"speaker": 888753760}, json=query)
    synth_resp.raise_for_status()
    wav_bytes = synth_resp.content
    print(f"✅ synthesis succeeded. Got {len(wav_bytes)} bytes of audio.")
except requests.exceptions.HTTPError as e:
    print(f"❌ synthesis failed: {e}")
    sys.exit(1)

print("\n" + "=" * 60)
print("STEP 6: Decode and inspect the audio")
print("=" * 60)
data, sr_rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
duration = len(data) / sr_rate
print(f"Sample rate: {sr_rate} Hz")
print(f"Duration: {duration:.2f}s")
print(f"Max amplitude: {abs(data).max():.4f}  (near 0 = silent audio)")
if abs(data).max() < 0.01:
    print("⚠️  Audio is essentially silent -- the WAV data itself has no signal.")

print("\n" + "=" * 60)
print("STEP 7: Playback")
print("=" * 60)
print(f"Playing on default output device [{default_output}]...")
sd.play(data, sr_rate)
sd.wait()
print("Playback finished. Did you hear anything?")
print("\nIf NOT: the issue is your system's default output device (see STEP 3 list above),")
print("not the AivisSpeech/TTS code itself. Try setting a specific output device with:")
print("  sd.default.device = (None, <output_index_from_step_3>)")