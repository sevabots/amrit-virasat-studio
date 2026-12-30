# -*- coding: utf-8 -*-
"""
test_virasat.py — Integration and Verification tests for Amrit Virasat
"""

# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
import amrit_paths  # noqa: E402,F401
# ─────────────────────────────────────────────────────────────────────────────────────────
import os
import sys
import unittest
import numpy as np
import wave
import shutil
from pathlib import Path

# Ensure local imports work
sys.path.insert(0, str(Path(__file__).parent))

from virasat_core import DhuniReconstructor, SoundArk
from virasat_engine import VoiceRestoration, LayerLibrary, RemixEngine, LegacyArtists
from pdf_audiobook import PDFAudiobook

class TestAmritVirasat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create temp directories for tests
        cls.temp_dir = Path("temp_test_dir")
        cls.temp_dir.mkdir(exist_ok=True)

        # 1. Create a dummy noisy WAV file (sine wave + noise + random spikes)
        cls.dummy_wav_path = cls.temp_dir / "dummy_noisy.wav"
        cls.restored_wav_path = cls.temp_dir / "dummy_restored.wav"
        cls.sr = 44100
        cls.duration = 1.5  # 1.5 seconds

        t = np.linspace(0, cls.duration, int(cls.sr * cls.duration), endpoint=False)
        # Sine wave
        signal = 0.5 * np.sin(2 * np.pi * 440.0 * t)
        # Noise
        noise = 0.1 * np.random.normal(size=t.shape)
        # Add clicks/spikes
        clicks = np.zeros(t.shape)
        clicks[int(0.2 * cls.sr)] = 0.9
        clicks[int(0.5 * cls.sr)] = -0.9
        clicks[int(0.9 * cls.sr)] = 0.95

        noisy_signal = signal + noise + clicks
        # Normalize
        noisy_signal = noisy_signal / np.max(np.abs(noisy_signal))

        with wave.open(str(cls.dummy_wav_path), 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(cls.sr)
            wf.writeframes((noisy_signal * 32767).astype(np.int16).tobytes())

    @classmethod
    def tearDownClass(cls):
        # Clean up temp test directories
        if cls.temp_dir.exists():
            shutil.rmtree(cls.temp_dir)

    def test_01_voice_restoration(self):
        print("\n=== Testing Voice Restoration ===")
        vr = VoiceRestoration()

        # Test full restoration pipeline
        result = vr.restore_full(
            input_path=str(self.dummy_wav_path),
            output_path=str(self.restored_wav_path),
            noise_strength=0.8,
            clarity=0.5,
            hum_freq=50
        )

        print("Restoration result:", result)
        self.assertTrue(self.restored_wav_path.exists(), "Restored WAV file was not created!")
        self.assertGreater(self.restored_wav_path.stat().st_size, 1000, "Restored WAV is empty or too small!")

    def test_02_dhuni_reconstructor(self):
        print("\n=== Testing Dhuni Reconstructor ===")
        dr = DhuniReconstructor()

        # 1. List dhuni vaars (should be 9)
        dhuni_vaars = dr.list_dhuni_vaars()
        print(f"Found {len(dhuni_vaars)} vaars with defined traditional dhuni.")
        self.assertEqual(len(dhuni_vaars), 9, "Guru Arjan Dev Ji designated exactly 9 traditional dhuni vaars!")

        # 2. Get Asa Ki Vaar (Tunde Asraj ki dhuni, num=5)
        asa_vaar = dr.get_vaar(5)
        self.assertIsNotNone(asa_vaar)
        self.assertIn("ਟੁੰਡੇ ਅਸ ਰਾਜੈ", asa_vaar["dhuni"]["title"])

        # 3. Build studio pattern
        pattern = dr.build_studio_pattern(5)
        self.assertIsNotNone(pattern)
        self.assertEqual(pattern["bpm"], 75)
        self.assertIn("dhol", pattern["patterns"])
        self.assertIn("tabla", pattern["patterns"])

        # 4. Synthesize reference audio
        ref_path = self.temp_dir / "asa_reference.wav"
        synth_res = dr.synthesize_reference(vaar_num=5, duration=2.0, output_path=str(ref_path))
        print("Synthesis result:", synth_res)
        self.assertTrue(ref_path.exists(), "Reference audio was not synthesized!")
        self.assertGreater(ref_path.stat().st_size, 1000, "Reference audio is empty or too small!")

    def test_03_sound_ark(self):
        print("\n=== Testing Sound Ark Integrity ===")
        # Use a temporary subdirectory for the ark database
        ark_dir = self.temp_dir / "amrit_ark"
        mirror_dir = self.temp_dir / "amrit_ark_mirror"

        ark = SoundArk(ark_dir=str(ark_dir))

        # 1. Preserve a recording in the Ark
        res = ark.preserve(
            filepath=str(self.dummy_wav_path),
            title="Old Dhadi Recording",
            category="dhadi",
            artist="Bhai Gurpreet Singh",
            era="Late 20th Century",
            region="Punjab",
            story="Traditional historical ballad"
        )
        print("Ark preserve result:", res)
        self.assertIn("checksum", res)

        # Check files exist in ark and mirror
        copied_file = ark_dir / "audio" / "dhadi" / f"{res['uid']}.wav"
        mirror_file = ark_dir / "mirror" / f"{res['uid']}.wav"
        self.assertTrue(copied_file.exists(), "File not copied to Ark directory!")
        self.assertTrue(mirror_file.exists(), "File not copied to Mirror directory!")

        # 2. Verify integrity
        integrity = ark.verify_integrity()
        print("Ark integrity check:", integrity)
        self.assertEqual(integrity.get("ok"), 1, "At least one file should be verified successfully!")

        # 3. Search and list
        results = ark.search(query="Dhadi")
        self.assertEqual(len(results), 1, "Search by title should return exactly one result!")
        self.assertEqual(results[0]["artist"], "Bhai Gurpreet Singh")

        all_items = ark.list_all()
        self.assertEqual(len(all_items), 1, "List all should return one item!")

        stats = ark.stats()
        print("Ark stats:", stats)
        self.assertEqual(stats["total"], 1)

    def test_04_pdf_audiobook(self):
        print("\n=== Testing PDF Audiobook ===")
        # 1. Split chapters helper
        ab = PDFAudiobook(output_base=str(self.temp_dir / "audiobooks"))

        pages = [
            "ਭਾਗ ੧: ਸਿੱਖ ਇਤਿਹਾਸ। ਗੁਰੂ ਨਾਨਕ ਦੇਵ ਜੀ ਦਾ ਜਨਮ ਕਾਰਤਿਕ ਦੀ ਪੂਰਨਮਾਸ਼ੀ ਨੂੰ ਹੋਇਆ।",
            "ਭਾਗ ੨: ਭਗਤੀ ਲਹਿਰ। ਭਗਤ ਕਬੀਰ ਜੀ ਦੀ ਬਾਣੀ ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਵਿੱਚ ਦਰਜ ਹੈ।"
        ]

        chapters = ab.split_chapters(pages)
        print("Split chapters:", chapters)
        self.assertEqual(len(chapters), 2, "Should split into exactly 2 chapters!")
        self.assertIn("ਭਾਗ ੧", chapters[0]["title"])
        self.assertIn("ਭਾਗ ੨", chapters[1]["title"])

if __name__ == "__main__":
    unittest.main()
