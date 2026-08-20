"""One-time utility: lists available audio input devices and their index numbers.
Run this once to find which index to put in config.toml's [audio] input_device_index.
"""
import sounddevice as sd

print("================ AVAILABLE AUDIO DEVICES ================")
for i, dev in enumerate(sd.query_devices()):
    if dev["max_input_channels"] > 0:
        print(f"Index [{i}]: {dev['name']} (Channels: {dev['max_input_channels']})")
print("=========================================================")
print("\nCopy the Index number of your microphone (or VB-Cable) into config.toml")
