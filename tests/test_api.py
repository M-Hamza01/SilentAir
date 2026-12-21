import unittest

import numpy as np
from fastapi.testclient import TestClient

from server.app import app

client = TestClient(app)


class ApiTests(unittest.TestCase):
    def test_health_reports_bands_and_limits(self):
        d = client.get("/api/health").json()
        self.assertEqual(d["payload_len"], 10)
        self.assertEqual(set(d["bands"]), {"high", "ultra"})
        self.assertLess(d["bands"]["ultra"]["f_low"], d["bands"]["ultra"]["f_high"])

    def test_encode_decode_round_trip(self):
        r = client.post("/api/encode", json={"text": "Dab0hello", "band": "ultra", "rep": 1})
        self.assertEqual(r.status_code, 200)
        tail = np.zeros(48000, dtype="<f4").tobytes()
        d = client.post("/api/decode?band=ultra&rep=1", content=r.content + tail).json()
        self.assertTrue(d["ok"])
        self.assertEqual(d["text"].rstrip(), "Dab0hello")

    def test_custom_frequency_range_round_trip(self):
        r = client.post("/api/encode", json={"text": "Dab0hello", "band": "9000-12000", "rep": 1})
        self.assertEqual(r.status_code, 200)
        tail = np.zeros(48000, dtype="<f4").tobytes()
        d = client.post("/api/decode?band=9000-12000&rep=1", content=r.content + tail).json()
        self.assertTrue(d["ok"])

    def test_encode_rejects_bad_input(self):
        for body in ({"text": "héllo wörld"}, {"text": "hi", "band": "x"}, {"text": "hi", "band": "9000-9500"}, {"text": "hi", "band": [1]}, {"text": "hi", "amp": "loud"}):
            self.assertEqual(client.post("/api/encode", json=body).status_code, 400, body)

    def test_decode_rejects_short_recording(self):
        self.assertEqual(client.post("/api/decode", content=b"\0" * 400).status_code, 400)


if __name__ == "__main__":
    unittest.main()
