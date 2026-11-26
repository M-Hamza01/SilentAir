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

    def test_crc_rejects_a_corrupted_baseline_payload(self):
        packet = bytearray(silentair.build_packet("NUST-EE353"))
        packet[0] ^= 1
        stored_crc = (packet[-2] << 8) | packet[-1]

        self.assertNotEqual(silentair.crc16(packet[:-2]), stored_crc)


if __name__ == "__main__":
    unittest.main()
