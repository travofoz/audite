#!/usr/bin/env python3
"""
Simple test script for Audite
"""

import sys
import time
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from audite.core.audio_processor import AudioProcessor
from audite.core.whisperx_transcriber import WhisperXTranscriber
from audite.config.config_manager import ConfigManager


def test_audio_devices():
    """Test audio device detection"""
    print("🎙️  Audite - Audio Device Test")
    print("=" * 40)

    # Initialize audio processor
    audio_processor = AudioProcessor()

    # List devices
    devices = audio_processor.list_audio_devices()
    print(f"Found {len(devices)} audio input devices:")

    for device in devices:
        marker = "🔹" if device.get("is_default") else "  "
        print(f"{marker} [{device['id']}] {device['name']}")
        print(
            f"     Channels: {device['channels']}, Sample Rate: {device['sample_rate']}"
        )

    # Test default device
    if devices:
        default_device = devices[0]
        print(f"\n🧪 Testing device: {default_device['name']}")

        if audio_processor.test_device(default_device["id"], test_duration=2.0):
            print("✅ Device test successful!")
        else:
            print("❌ Device test failed!")

    return len(devices) > 0


def test_transcriber():
    """Test WhisperX transcriber initialization"""
    print("\n🤖 Testing WhisperX Transcriber")
    print("=" * 40)

    # Load config
    config_manager = ConfigManager()
    config = config_manager.get_config()

    # Initialize transcriber
    transcriber = WhisperXTranscriber(
        model_name=config["whisper"]["model_name"],
        enable_diarization=False,  # Disable for simple test
        hf_token=config["huggingface"]["token"],
    )

    # Get model info
    model_info = transcriber.get_model_info()
    print(f"Model: {model_info['model_name']}")
    print(f"Device: {model_info['device']}")
    print(f"WhisperX Available: {model_info['whisperx_available']}")

    return model_info["whisperx_available"]


def main():
    """Run all tests"""
    print("🚀 Audite Integration Test")
    print("=" * 50)

    # Test audio devices
    audio_ok = test_audio_devices()

    # Test transcriber
    transcriber_ok = test_transcriber()

    # Summary
    print("\n📊 Test Summary")
    print("=" * 40)
    print(f"Audio Devices: {'✅' if audio_ok else '❌'}")
    print(f"WhisperX: {'✅' if transcriber_ok else '❌'}")

    if audio_ok and transcriber_ok:
        print("\n🎉 All tests passed! Audite is ready to use.")
        print("\nTo run live transcription:")
        print("  python3 main.py")
        return 0
    else:
        print("\n⚠️  Some tests failed. Check the logs above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
