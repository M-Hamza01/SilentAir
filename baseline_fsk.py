"""Reference binary FSK modem used as the SilentAir baseline."""

import sys
import wave

import numpy as np

from silentair import FS, MSG, PAYLOAD_LEN, bandpass, build_packet, crc16, taper, xcorr


SYMBOL_MS = 24.0
PREAMBLE = [1, 0] * 8
FREQUENCIES = {
    "high": (13800, 15800),
    "ultra": (16800, 18800),
}


def bytes_to_bits(data):
    return [(byte >> shift) & 1 for byte in data for shift in range(7, -1, -1)]


def bits_to_bytes(bits):
    return bytes(
        sum(int(bits[offset + bit]) << (7 - bit) for bit in range(8))
        for offset in range(0, len(bits), 8)
    )


def tone(bit, band, symbol_ms=SYMBOL_MS):
    """Generate one tapered FSK symbol."""
    n = int(FS * symbol_ms / 1000)
    t = np.arange(n) / FS
    frequency = FREQUENCIES[band][bit]
    return np.cos(2 * np.pi * frequency * t) * taper(n, 0.08)


def build_frame(message=MSG, band="ultra", symbol_ms=SYMBOL_MS):
    """Build a preamble followed by an uncoded CRC-protected payload."""
    payload_bits = bytes_to_bits(build_packet(message))
    symbols = PREAMBLE + payload_bits
    return np.concatenate([tone(bit, band, symbol_ms) for bit in symbols]), payload_bits


def _symbol_energy(samples, frequency):
    t = np.arange(len(samples)) / FS
    i = samples @ np.cos(2 * np.pi * frequency * t)
    q = samples @ np.sin(2 * np.pi * frequency * t)
    return i * i + q * q


def decode_frame(samples, band="ultra", symbol_ms=SYMBOL_MS):
    """Decode one aligned baseline frame and verify its CRC."""
    n_symbol = int(FS * symbol_ms / 1000)
    n_payload_bits = (PAYLOAD_LEN + 2) * 8
    required = (len(PREAMBLE) + n_payload_bits) * n_symbol
    if len(samples) < required:
        raise ValueError("recording is shorter than one complete FSK frame")

    filtered = bandpass(samples[:required], FREQUENCIES[band][0] - 500, FREQUENCIES[band][1] + 500)
    decoded = []
    for index in range(len(PREAMBLE) + n_payload_bits):
        block = filtered[index * n_symbol : (index + 1) * n_symbol]
        energies = [_symbol_energy(block, frequency) for frequency in FREQUENCIES[band]]
        decoded.append(int(energies[1] > energies[0]))

    if decoded[: len(PREAMBLE)] != PREAMBLE:
        return "", False, decoded[len(PREAMBLE) :]

    payload_bits = decoded[len(PREAMBLE) :]
    data = bits_to_bytes(payload_bits)
    expected_crc = (data[PAYLOAD_LEN] << 8) | data[PAYLOAD_LEN + 1]
    valid = crc16(data[:PAYLOAD_LEN]) == expected_crc
    text = data[:PAYLOAD_LEN].decode("utf-8", errors="replace").rstrip()
    return text, valid, payload_bits


def decode_recording(samples, band="ultra", symbol_ms=SYMBOL_MS):
    """Locate and decode an FSK frame within a longer recording."""
    preamble = np.concatenate([tone(bit, band, symbol_ms) for bit in PREAMBLE])
    filtered = bandpass(samples, FREQUENCIES[band][0] - 500, FREQUENCIES[band][1] + 500)
    n_symbol = len(preamble) // len(PREAMBLE)
    frame_length = len(preamble) + (PAYLOAD_LEN + 2) * 8 * n_symbol
    if len(filtered) < frame_length:
        raise ValueError("recording is shorter than one complete FSK frame")
    valid_starts = len(filtered) - frame_length + 1
    start = int(np.argmax(xcorr(filtered, preamble)[:valid_starts]))
    return decode_frame(np.asarray(samples).ravel()[start:], band, symbol_ms)


def save_wav(path, samples):
    """Save mono floating-point samples as 16-bit PCM."""
    with wave.open(path, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(FS)
        pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
        wav_file.writeframes(pcm.tobytes())


def selftest():
    """Exercise the baseline encoder and decoder with deterministic noise."""
    rng = np.random.default_rng(353)
    frame, expected_bits = build_frame()
    signal_power = np.mean(frame**2)
    noise = rng.normal(0, np.sqrt(signal_power / 10 ** (12 / 10)), len(frame))
    text, valid, decoded_bits = decode_frame(frame + noise)
    errors = int(np.count_nonzero(np.asarray(decoded_bits) != expected_bits))
    print(f"baseline FSK: {errors}/{len(expected_bits)} bit errors; CRC {'passed' if valid else 'failed'}")
    if not valid or text != MSG:
        raise SystemExit(1)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    band = sys.argv[2] if len(sys.argv) > 2 else "ultra"
    if mode == "selftest":
        selftest()
        return

    import sounddevice as sd

    if mode == "tx":
        frame, _ = build_frame(band=band)
        sd.play(0.65 * frame.astype(np.float32), FS)
        sd.wait()
    elif mode == "loopback":
        frame, expected_bits = build_frame(band=band)
        recording = sd.playrec(
            np.concatenate([0.65 * frame, np.zeros(FS)]).astype(np.float32),
            samplerate=FS,
            channels=1,
            dtype="float32",
        )
        sd.wait()
        save_wav(f"baseline_{band}.wav", recording)
        text, valid, decoded_bits = decode_recording(np.asarray(recording).ravel(), band=band)
        errors = int(np.count_nonzero(np.asarray(decoded_bits) != expected_bits))
        print(f"message={text!r}, bit_errors={errors}, crc={'passed' if valid else 'failed'}")
    else:
        raise SystemExit("usage: python baseline_fsk.py [selftest|tx|loopback] [high|ultra]")


if __name__ == "__main__":
    main()
