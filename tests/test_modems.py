import unittest

import numpy as np

import baseline_fsk
import silentair


class CodingTests(unittest.TestCase):
    def test_soft_decoder_accepts_a_valid_codeword(self):
        bits = np.asarray(silentair.encode_bits("NUST-EE353"))
        metrics = np.where(bits == 1, 1.0, -1.0)
        text, valid, corrections = silentair.soft_decode(metrics)

        self.assertEqual(text, "NUST-EE353")
        self.assertTrue(valid)
        self.assertEqual(corrections, 0)

    def test_baseline_round_trip(self):
        frame, expected_bits = baseline_fsk.build_frame("NUST-EE353")
        text, valid, decoded_bits = baseline_fsk.decode_frame(frame)

        self.assertEqual(text, "NUST-EE353")
        self.assertTrue(valid)
        np.testing.assert_array_equal(decoded_bits, expected_bits)

    def test_baseline_finds_a_frame_after_leading_silence(self):
        frame, _ = baseline_fsk.build_frame("NUST-EE353")
        recording = np.concatenate([np.zeros(2048), frame, np.zeros(1024)])
        text, valid, _ = baseline_fsk.decode_recording(recording)

        self.assertEqual(text, "NUST-EE353")
        self.assertTrue(valid)

    def test_baseline_ignores_trailing_preamble_without_a_frame(self):
        frame, _ = baseline_fsk.build_frame()
        symbol_length = len(baseline_fsk.tone(0, "ultra"))
        preamble_length = len(baseline_fsk.PREAMBLE) * symbol_length
        recording = np.concatenate([frame * 0.5, np.zeros(2048), frame[:preamble_length]])
        text, valid, _ = baseline_fsk.decode_recording(recording)

        self.assertTrue(valid)
        self.assertEqual(text, silentair.MSG)

    def test_baseline_rejects_a_corrupted_payload(self):
        frame, _ = baseline_fsk.build_frame()
        symbol_length = len(baseline_fsk.tone(0, "ultra"))
        offset = len(baseline_fsk.PREAMBLE) * symbol_length
        frame[offset : offset + symbol_length] = baseline_fsk.tone(1, "ultra")

        _, valid, _ = baseline_fsk.decode_frame(frame)
        self.assertFalse(valid)


if __name__ == "__main__":
    unittest.main()
