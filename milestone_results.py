"""Reproduce the Stage 2 simulation and replay the archived WAV captures."""

import argparse
from pathlib import Path
import wave

import numpy as np

import baseline_fsk
import silentair


def simulate():
    """Compare single transmissions using the same modeled impairments."""
    print("Band    Modem       Delivered   TX duration")
    for band in ("high", "ultra"):
        fsk_tx, _ = baseline_fsk.build_frame(band=band)
        chirp_tx, _ = silentair.build_tx(silentair.MSG, band, repeat=1)
        fsk_delivered = chirp_delivered = 0
        for seed in range(5):
            channel = dict(seed=seed, snr_db=10, drift_ppm=-400 + 200 * seed)
            fsk_rx = silentair.sim_channel(fsk_tx, **channel)
            text, valid, _ = baseline_fsk.decode_recording(fsk_rx, band)
            fsk_delivered += int(valid and text == silentair.MSG)

            chirp_rx = silentair.sim_channel(chirp_tx, **channel)
            result = silentair.decode_rx(chirp_rx, band, expected_rep=1, verbose=False)
            chirp_delivered += int(result["ok_combined"] and result["text"] == silentair.MSG)
        print(f"{band:7} Binary FSK  {fsk_delivered}/5         {len(fsk_tx) / silentair.FS:.3f} s")
        print(f"{band:7} 4-CSK       {chirp_delivered}/5         {len(chirp_tx) / silentair.FS:.3f} s")


def read_recording(path):
    with wave.open(str(path), "rb") as wav_file:
        if (wav_file.getnchannels(), wav_file.getsampwidth(), wav_file.getframerate()) != (1, 2, silentair.FS):
            raise ValueError(f"{path.name} must be mono 16-bit PCM sampled at {silentair.FS} Hz")
        samples = wav_file.readframes(wav_file.getnframes())
    return np.frombuffer(samples, dtype="<i2").astype(float) / 32768


def replay(recordings):
    print("Recording                       CRC-valid   Mean raw BER   Mean corr. SNR")
    for band in ("high", "ultra"):
        for prefix, suffix, known_message in (
            ("loopback", "v8", silentair.MSG),
            ("rx_2laptop", "v9", None),
        ):
            path = recordings / f"{prefix}_{band}_{suffix}.wav"
            bits = silentair.encode_bits(known_message) if known_message else None
            result = silentair.decode_rx(read_recording(path), band, tx_bits=bits, verbose=False)
            valid = sum(result["ok_each"])
            found = result["n_packets"]
            ber = f'{np.mean(result["raw_ber"]):.2f}%' if result["raw_ber"] else "—"
            snr = f'{np.mean(result["snr_db"]):.1f} dB' if found else "—"
            print(f"{path.name:31} {valid}/{found}         {ber:14} {snr}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recordings", type=Path, help="directory containing the four milestone WAV files")
    args = parser.parse_args()
    simulate()
    if args.recordings is not None:
        print()
        replay(args.recordings)
