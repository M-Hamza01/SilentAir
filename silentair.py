"""SilentAir ultrasonic modem and channel simulator.

The modem uses four chirp symbols, periodic pilots, a systematic ``(10, 4)``
block code, a two-byte integrity check, and soft combining across repeated frames. Run
``python silentair.py selftest`` for a deterministic channel test.
"""
import re
import sys
import time
import wave
import zlib
import numpy as np

FS = 48000
MSG = "NUST-EE353"
PAYLOAD_LEN = 10
PKT_BYTES = PAYLOAD_LEN + 2
SYNC_DUR = 0.22
GAP = 0.06

BANDS = {
    "high": dict(
        name="Near-Ultrasonic 13.5-16.2 kHz",
        f_low=13500, f_mid=14850, f_high=16200,
        sync_lo=12200, sync_hi=16400, bp_lo=11800, bp_hi=16700
    ),
    "ultra": dict(
        name="High-frequency acoustic 16.4-19.2 kHz",
        f_low=16400, f_mid=17800, f_high=19200,
        sync_lo=15600, sync_hi=19400, bp_lo=15200, bp_hi=19700
    ),
}

def band_params(band):
    """Named preset, or a custom range written "LOW-HIGH" in Hz (e.g. "9000-12000")."""
    band = str(band)
    if band in BANDS:
        return BANDS[band]
    m = re.fullmatch(r"(\d{4,5})-(\d{4,5})", band)
    lo, hi = (int(m[1]), int(m[2])) if m else (0, 0)
    if not (2000 <= lo and hi <= 22000 and hi - lo >= 1500):
        raise ValueError(f"unknown band '{band}' (use a preset or LOW-HIGH Hz, 2000-22000, at least 1500 wide)")
    return dict(name=f"Custom {lo / 1000:g}-{hi / 1000:g} kHz", f_low=lo, f_mid=(lo + hi) // 2, f_high=hi,
                sync_lo=lo - 1000, sync_hi=hi + 200, bp_lo=lo - 1400, bp_hi=hi + 500)


# Signal-processing helpers
def taper(n, frac=0.18):
    w = np.ones(n)
    e = int(n * frac)
    if e > 0:
        r = 0.5 * (1 - np.cos(np.pi * np.arange(e) / e))
        w[:e] = r
        w[-e:] = r[::-1]
    return w


def chirp(f0, f1, dur, frac=0.18):
    n = int(FS * dur)
    t = np.arange(n) / FS
    k = (f1 - f0) / dur
    sig = np.cos(2 * np.pi * (f0 * t + 0.5 * k * t ** 2)) * taper(n, frac)
    return sig / (np.max(np.abs(sig)) + 1e-12)


def make_preamble(p):
    """Build the lower-band double chirp used to mark a packet start."""
    c1 = chirp(p["sync_lo"], p["f_mid"], SYNC_DUR * 0.5, 0.12)
    c2 = chirp(p["sync_lo"], p["f_mid"], SYNC_DUR * 0.5, 0.12)
    return np.concatenate([c1, c2])


def make_postamble(p):
    """Build the upper-band double chirp used to mark a packet end."""
    c1 = chirp(p["sync_hi"], p["f_mid"], SYNC_DUR * 0.5, 0.12)
    c2 = chirp(p["sync_hi"], p["f_mid"], SYNC_DUR * 0.5, 0.12)
    return np.concatenate([c1, c2])


def bandpass(x, lo, hi):
    x = np.nan_to_num(np.asarray(x, dtype=np.float64).flatten())
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / FS)
    m = np.clip(np.minimum((f - lo) / 300.0, (hi - f) / 300.0), 0, 1)
    return np.fft.irfft(X * m, n=len(x))


def xcorr(x, t):
    n = len(x) + len(t)
    nfft = 1 << (n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(x, nfft) * np.conj(np.fft.rfft(t, nfft)), nfft)
    return np.abs(c[: len(x) - len(t) + 1])


# Coding layer: (10, 4) block code, interleaver, and truncated CRC-32
def crc16(b):
    """Return the low 16 bits of CRC-32 used by the frame format."""
    return zlib.crc32(bytes(b)) & 0xFFFF


def build_packet(msg):
    body = msg.encode("utf-8")[:PAYLOAD_LEN].ljust(PAYLOAD_LEN, b" ")
    c = crc16(body)
    return body + bytes([c >> 8, c & 0xFF])


def bytes_to_nibbles(b):
    out = []
    for x in b:
        out += [x >> 4, x & 15]
    return out


def fec10_enc(n):
    d1, d2, d3, d4 = (n >> 3) & 1, (n >> 2) & 1, (n >> 1) & 1, n & 1
    p1 = d1 ^ d2 ^ d4
    p2 = d1 ^ d3 ^ d4
    p3 = d2 ^ d3 ^ d4
    p4 = d1 ^ d2 ^ d3
    p5 = d1 ^ d4
    p6 = d2 ^ d3
    return [d1, d2, d3, d4, p1, p2, p3, p4, p5, p6]


CODE_LEN = 10
CW_SIGN = np.array([[2 * b - 1 for b in fec10_enc(n)] for n in range(16)], dtype=float)


def encode_bits(msg):
    words = [fec10_enc(n) for n in bytes_to_nibbles(build_packet(msg))]
    return [words[r][col] for col in range(CODE_LEN) for r in range(len(words))]


def soft_decode(llr):
    nw = PKT_BYTES * 2
    M = np.asarray(llr[: nw * CODE_LEN], dtype=float).reshape(CODE_LEN, nw).T
    scores = M @ CW_SIGN.T
    nibs = scores.argmax(axis=1)
    hard = (M > 0).astype(int)
    fixes = int(sum(1 for r in range(nw) if list(hard[r]) != fec10_enc(int(nibs[r]))))
    data = bytes((int(nibs[i]) << 4) | int(nibs[i + 1]) for i in range(0, len(nibs), 2))
    ok = crc16(data[:PAYLOAD_LEN]) == (data[PAYLOAD_LEN] << 8 | data[PAYLOAD_LEN + 1])
    text = data[:PAYLOAD_LEN].decode("utf-8", errors="replace")
    return text, ok, fixes


# Four-symbol chirp-keying schedule
PILOT_SYMS = [0, 1, 2, 3, 0, 1, 2, 3]


def make_4csk_waveforms(p, dur):
    n = int(FS * dur)
    t = np.arange(n) / FS
    w = taper(n, 0.18)

    sb1_lo, sb1_hi = p["f_low"], p["f_mid"] - 75
    sb2_lo, sb2_hi = p["f_mid"] + 75, p["f_high"]

    forms = []
    for f0, f1 in [(sb1_hi, sb1_lo), (sb1_lo, sb1_hi), (sb2_hi, sb2_lo), (sb2_lo, sb2_hi)]:
        k = (f1 - f0) / dur
        tx_wav = np.cos(2 * np.pi * (f0 * t + 0.5 * k * t ** 2)) * w
        tx_wav = tx_wav / (np.max(np.abs(tx_wav)) + 1e-12)
        rx_tpl = np.conj(np.exp(1j * 2 * np.pi * (f0 * t + 0.5 * k * t ** 2)) * w)
        forms.append((tx_wav, rx_tpl))
    return forms


def get_symbol_schedule(msg):
    """Map coded bits to 4-CSK symbols and insert periodic pilot blocks."""
    bits = encode_bits(msg)
    data_syms = [(bits[i] << 1) | bits[i + 1] for i in range(0, len(bits), 2)]
    schedule = list(PILOT_SYMS)
    is_pilot = [True] * len(PILOT_SYMS)
    for idx, s in enumerate(data_syms):
        schedule.append(s)
        is_pilot.append(False)
        if (idx + 1) % 15 == 0 and (idx + 1) < len(data_syms):
            schedule.extend([0, 1, 2, 3])
            is_pilot.extend([True, True, True, True])
    return schedule, is_pilot, bits


def sym_lens(chirp_ms, guard_ms):
    n_c = int(FS * chirp_ms / 1000.0)
    n_g = int(FS * guard_ms / 1000.0)
    return n_c, n_c + n_g


def nominal_span(chirp_ms, guard_ms, n_total_syms):
    _, n_s = sym_lens(chirp_ms, guard_ms)
    return int(FS * SYNC_DUR) + int(FS * GAP) + n_total_syms * n_s + int(FS * GAP)


def build_tx(msg, band, chirp_ms=22.0, guard_ms=20.0, amp=0.65, repeat=2):
    p = band_params(band)
    dur = chirp_ms / 1000.0
    n_c, n_s = sym_lens(chirp_ms, guard_ms)
    schedule, _, raw_bits = get_symbol_schedule(msg)

    pre = make_preamble(p)
    post = make_postamble(p)
    gap = np.zeros(int(FS * GAP))
    forms = make_4csk_waveforms(p, dur)
    pad = np.zeros(n_s - n_c)

    payload = np.concatenate([np.concatenate([forms[s][0], pad]) for s in schedule])
    packet = np.concatenate([pre, gap, payload, gap, post])

    warmup = np.concatenate([forms[k % 4][0] for k in range(12)]) * 0.6
    inter_pkt_gap = np.zeros(int(FS * 0.45))

    parts = [np.zeros(int(FS * 0.2)), warmup, np.zeros(int(FS * 0.15))]
    for _ in range(repeat):
        parts += [packet, inter_pkt_gap]
    return (amp * np.concatenate(parts)).astype(np.float32), raw_bits


# Receiver
def find_packets(x, p, D, max_packets=None):
    c_pre = xcorr(x, make_preamble(p))
    c_post = xcorr(x, make_postamble(p))

    noise_floor = np.median(c_pre) + 1e-12
    thr_pre = max(0.20 * c_pre.max(), 6.5 * noise_floor)
    thr_post = max(0.20 * c_post.max(), 6.5 * np.median(c_post))

    W = int(0.35 * FS)
    pre_peaks, post_peaks = [], []

    cp = c_pre.copy()
    while len(pre_peaks) < 12:
        j = int(np.argmax(cp))
        if cp[j] < thr_pre:
            break
        snr_db = float(20 * np.log10((c_pre[j] + 1e-12) / noise_floor))
        pre_peaks.append((j, float(c_pre[j]), snr_db))
        cp[max(0, j - W) : j + W] = 0
    pre_peaks.sort(key=lambda item: item[0])

    cpo = c_post.copy()
    while len(post_peaks) < 12:
        j = int(np.argmax(cpo))
        if cpo[j] < thr_post:
            break
        post_peaks.append((j, float(c_post[j])))
        cpo[max(0, j - W) : j + W] = 0
    post_peaks.sort(key=lambda item: item[0])

    candidates = []
    for a, sa, snr_db in pre_peaks:
        for b, sb in post_peaks:
            if D * 0.9994 <= (b - a) <= D * 1.0006:
                candidates.append((sa + sb, a, b, snr_db))

    if not candidates:
        for a, sa, snr_db in pre_peaks:
            for b, sb in post_peaks:
                if D * 0.9985 <= (b - a) <= D * 1.0015:
                    candidates.append((sa + sb, a, b, snr_db))

    candidates.sort(reverse=True, key=lambda item: item[0])
    chosen = []
    for score, a, b, snr_db in candidates:
        if all(b <= ca or a >= cb for _, ca, cb, _ in chosen):
            chosen.append((score, a, b, snr_db))
            if max_packets and len(chosen) >= max_packets:
                break

    chosen.sort(key=lambda item: item[1])
    return [(a, b, snr_db) for _, a, b, snr_db in chosen]


def decode_packet_v9(x, p1, p2, band, chirp_ms, guard_ms):
    p = band_params(band)
    dur = chirp_ms / 1000.0
    n_c, n_s = sym_lens(chirp_ms, guard_ms)
    schedule, is_pilot, _ = get_symbol_schedule(MSG)
    n_total = len(schedule)

    scale = (p2 - p1) / nominal_span(chirp_ms, guard_ms, n_total)
    data0 = p1 + (int(FS * SYNC_DUR) + int(FS * GAP)) * scale

    forms = make_4csk_waveforms(p, dur)
    tpls = [f[1] for f in forms]

    # Align the initial pilot block to the nearest two-sample offset.
    best_global_off = 0
    best_pilot_score = -1.0
    for off in range(-24, 25, 2):
        score = 0.0
        for i in range(len(PILOT_SYMS)):
            s = int(round(data0 + i * n_s * scale)) + off
            if 0 <= s and s + n_c <= len(x):
                sg = x[s : s + n_c]
                correct_idx = schedule[i]
                energies = [abs(sg @ tpls[m]) for m in range(4)]
                score += energies[correct_idx] - 0.33 * sum(energies[m] for m in range(4) if m != correct_idx)
        if score > best_pilot_score:
            best_pilot_score = score
            best_global_off = off

    # Re-center symbol timing whenever a complete pilot block is reached.
    E = np.zeros((n_total, 4))
    drift_off = best_global_off
    i = 0
    while i < n_total:
        if i >= len(PILOT_SYMS) and is_pilot[i] and (i + 4 <= n_total) and all(is_pilot[i : i + 4]):
            best_blk_off = 0
            best_blk_score = -1.0
            for off in range(-18, 19, 3):
                sc = 0.0
                for k in range(4):
                    s = int(round(data0 + (i + k) * n_s * scale)) + drift_off + off
                    if 0 <= s and s + n_c <= len(x):
                        sg = x[s : s + n_c]
                        c_idx = schedule[i + k]
                        en = [abs(sg @ tpls[m]) for m in range(4)]
                        sc += en[c_idx] - 0.33 * sum(en[m] for m in range(4) if m != c_idx)
                if sc > best_blk_score:
                    best_blk_score = sc
                    best_blk_off = off
            drift_off = int(np.clip(drift_off + round(0.65 * best_blk_off), best_global_off - 45, best_global_off + 45))

        s_nom = int(round(data0 + i * n_s * scale)) + drift_off
        best_e = -1.0
        best_off = 0
        best_vec = np.zeros(4)
        for off in (-6, -3, 0, 3, 6):
            s = s_nom + off
            if 0 <= s and s + n_c <= len(x):
                sg = x[s : s + n_c]
                vec = np.array([abs(sg @ tpls[m]) for m in range(4)])
                if vec.max() > best_e:
                    best_e = vec.max()
                    best_off = off
                    best_vec = vec
        E[i] = best_vec
        drift_off = int(np.clip(drift_off + round(0.18 * best_off), best_global_off - 45, best_global_off + 45))
        i += 1

    # Track per-symbol gain and produce soft bit metrics.
    gains = np.array([np.mean([E[i, m] for i in range(len(PILOT_SYMS)) if schedule[i] == m]) + 1e-12 for m in range(4)])

    llrs = []
    pilot_margins = []
    alpha = 0.30
    for i in range(n_total):
        if is_pilot[i]:
            m_true = schedule[i]
            gains[m_true] = (1 - alpha) * gains[m_true] + alpha * (E[i, m_true] + 1e-12)
            eq_p = E[i] / gains
            pilot_margins.append(eq_p[m_true] / (np.sum(eq_p) + 1e-12))
        else:
            eq = E[i] / gains
            p_b0_1 = max(eq[2], eq[3])
            p_b0_0 = max(eq[0], eq[1])
            p_b1_1 = max(eq[1], eq[3])
            p_b1_0 = max(eq[0], eq[2])

            sym_snr_weight = np.clip(np.max(E[i]) / np.mean(gains), 0.1, 2.0)
            llr_msb = ((p_b0_1 - p_b0_0) / (p_b0_1 + p_b0_0 + 1e-12)) * sym_snr_weight
            llr_lsb = ((p_b1_1 - p_b1_0) / (p_b1_1 + p_b1_0 + 1e-12)) * sym_snr_weight
            llrs.extend([llr_msb, llr_lsb])

    pkt_quality = float(np.mean(pilot_margins)) if pilot_margins else 0.25
    return np.array(llrs), (scale - 1) * 1e6, pkt_quality


def decode_rx(rec, band, chirp_ms=22.0, guard_ms=20.0, tx_bits=None, expected_rep=2, verbose=True):
    p = band_params(band)
    x = bandpass(rec, p["bp_lo"], p["bp_hi"])
    schedule, _, _ = get_symbol_schedule(MSG)
    pk = find_packets(x, p, nominal_span(chirp_ms, guard_ms, len(schedule)), max_packets=expected_rep)

    res = dict(n_packets=len(pk), ok_each=[], ok_combined=False, text="", raw_ber=[], snr_db=[])
    if not pk:
        if verbose:
            print("   no packet found (check volume / mic / band)\n")
        return res

    ms = []
    weights = []
    any_single_ok = False
    winning_text = ""

    for k, (p1, p2, snr_db) in enumerate(pk):
        m, drift, qual = decode_packet_v9(x, p1, p2, band, chirp_ms, guard_ms)
        text, ok, fixes = soft_decode(m)
        is_valid = bool(ok)
        res["ok_each"].append(is_valid)
        res["snr_db"].append(snr_db)
        if is_valid:
            any_single_ok = True
            winning_text = text

        ms.append(m)
        weights.append(max(0.01, qual - 0.22) ** 2)

        if tx_bits is not None:
            exp = np.array(tx_bits)
            errs = np.where((m > 0).astype(int) != exp)[0]
            ber_pct = 100 * len(errs) / len(exp)
            res["raw_ber"].append(ber_pct)
            if verbose:
                print(f"   packet {k+1}: SNR {snr_db:4.1f} dB | drift {drift:+.0f} ppm | raw bit errors {len(errs)}/{len(exp)} ({ber_pct:.1f}%) | FEC fixed {fixes}/24 nibbles | '{text}' CRC {'OK' if ok else 'FAILED'}")
        elif verbose:
            print(f"   packet {k+1}: SNR {snr_db:4.1f} dB | drift {drift:+.0f} ppm | FEC fixed {fixes}/24 nibbles | '{text}' CRC {'OK' if ok else 'FAILED'}")

    w_arr = np.array(weights)[:, None]
    m_comb = np.sum(np.array(ms) * w_arr, axis=0)
    text_c, ok_c, _ = soft_decode(m_comb)
    comb_valid = bool(ok_c)

    final_ok = any_single_ok or comb_valid
    final_text = winning_text if any_single_ok else text_c
    res.update(ok_combined=final_ok, text=final_text)

    if verbose:
        if len(ms) > 1:
            print(f"   MRC combined {len(ms)} packets -> '{text_c}' CRC {'OK' if ok_c else 'FAILED'}")
        print(f"   result: {'CRC-verified message recovered' if final_ok else 'decode failed'}\n")
    return res


# Reproducible channel model used by the self-test
def sim_channel(tx, seed=0, snr_db=12, drift_ppm=300, hard=False):
    rng = np.random.default_rng(seed)
    sig = tx.astype(np.float64)
    n = len(sig)
    tt = np.arange(int(n * (1 + drift_ppm * 1e-6))) / (1 + drift_ppm * 1e-6)
    sig = np.interp(tt, np.arange(n), sig)
    f = np.fft.rfftfreq(len(sig), 1 / FS)
    sig = np.fft.irfft(np.fft.rfft(sig) / (1 + (f / 9000.0) ** 2), n=len(sig))
    out = sig.copy()
    for d_ms, g in [(2, 0.55), (6, 0.38), (11, 0.25), (17, 0.15)]:
        d = int(FS * d_ms / 1000)
        out[d:] += g * sig[:-d]
    sig = out
    n = len(sig)
    if hard:
        seg = int(FS * 0.35)
        pts = [1.0] * 4 + list(rng.uniform(0.05, 0.55, size=n // seg + 2))
        sig = sig * np.interp(np.arange(n), np.arange(len(pts)) * seg, pts)
    sig = np.concatenate([np.zeros(int(FS * 0.5)), sig, np.zeros(int(FS * 1.0))])
    ps = np.mean(sig[sig != 0] ** 2)
    sig += rng.normal(0, np.sqrt(ps / 10 ** (snr_db / 10)), len(sig))
    return sig


def selftest():
    print("=== SilentAir simulated-channel benchmark ===")
    for band in ["ultra", "high"]:
        for name, snr, hard in [("Mild Multipath (10 dB)", 10, False), ("Harsh AGC Collapse + Echoes", 14, True)]:
            single = comb = tot = 0
            t0 = time.time()
            for seed in range(5):
                tx, bits = build_tx(MSG, band, 22.0, 20.0, repeat=2)
                rx = sim_channel(tx, seed=seed, snr_db=snr, drift_ppm=-400 + 200 * seed, hard=hard)
                r = decode_rx(rx, band, 22.0, 20.0, tx_bits=bits, expected_rep=2, verbose=False)
                single += sum(r["ok_each"])
                tot += 2
                comb += int(r["ok_combined"])
            print(f"[sim] {band:5s} | {name:28s} | Single OK: {single}/{tot} | Frame Delivery OK: {comb}/5 ({time.time()-t0:.1f}s)")


def save_wav(fn, rec):
    with wave.open(fn, "wb") as wf:
        wf.setnframes(0)
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(FS)
        wf.writeframes((np.clip(np.asarray(rec).flatten(), -1, 1) * 32767).astype("<i2").tobytes())


def loopback_once(sd, band, cms, gms, rep, amp, verbose=True, recording_path=None):
    sig, bits = build_tx(MSG, band, cms, gms, amp, rep)
    pad = np.zeros(int(FS * 1.0), dtype=np.float32)
    rec = sd.playrec(np.concatenate([sig, pad]), samplerate=FS, channels=1, dtype="float32")
    sd.wait()
    recording_path = recording_path or f"loopback_{band}_v9.wav"
    save_wav(recording_path, rec)
    if verbose:
        print(f"   (saved {recording_path}, peak RX={np.max(np.abs(rec)):.3f}, TX duration={len(sig)/FS:.1f}s)")
    return decode_rx(rec, band, cms, gms, tx_bits=bits, expected_rep=rep, verbose=verbose)


if __name__ == "__main__":
    args = sys.argv[1:]
    opts = dict(a.split("=", 1) for a in args if "=" in a)
    pos = [a for a in args if "=" not in a and a not in ("excl", "wasapi")]
    mode = pos[0] if pos else "loopback"
    usage = "usage: python silentair.py [selftest|loopback|batch|tx|rx] [high|ultra] [chirp_ms guard_ms] [rep=2 amp=0.65 n=5]"
    if mode in ("-h", "--help"):
        print(usage)
        sys.exit()
    if mode not in ("selftest", "loopback", "batch", "tx", "rx") or (len(pos) > 1 and pos[1] not in BANDS):
        raise SystemExit(usage)
    band_arg = pos[1] if len(pos) > 1 and pos[1] in BANDS else None
    cms = float(pos[2]) if len(pos) > 2 else 22.0
    gms = float(pos[3]) if len(pos) > 3 else 20.0
    rep = int(opts.get("rep", 2))
    amp = float(opts.get("amp", 0.65))
    ntr = int(opts.get("n", 5))
    if cms < 1000 / FS or gms < 0 or rep < 1 or not 0 < amp <= 1 or ntr < 1:
        raise SystemExit(usage)

    if mode == "selftest":
        selftest()
        sys.exit()

    import sounddevice as sd
    band = band_arg or "ultra"
    if mode == "tx":
        sig, _ = build_tx(MSG, band, cms, gms, amp, rep)
        print(f"[TX] Sending '{MSG}' (x{rep}) on {BANDS[band]['name']} | duration={len(sig)/FS:.1f}s | amp={amp}")
        sd.play(sig, FS)
        sd.wait()
        print("[TX] Transmission finished")
    elif mode == "rx":
        _, bits = build_tx(MSG, band, cms, gms, amp, 1)
        schedule, _, _ = get_symbol_schedule(MSG)
        sec = 2.0 + rep * (nominal_span(cms, gms, len(schedule)) / FS + 0.6) + 5.0
        print(f"[RX] Listening for {sec:.1f}s on {BANDS[band]['name']}...")
        print("     Start 'python silentair.py tx " + band + "' on the transmitting laptop.")
        rec = sd.rec(int(FS * sec), samplerate=FS, channels=1, dtype="float32")
        sd.wait()
        save_wav(f"rx_2laptop_{band}_v9.wav", rec)
        print(f"   (saved rx_2laptop_{band}_v9.wav, peak RX={np.max(np.abs(rec)):.3f})")
        decode_rx(rec, band, cms, gms, tx_bits=bits, expected_rep=rep)
    elif mode == "batch":
        single = comb = tot = 0
        bers, snrs = [], []
        for i in range(ntr):
            print(f"--- trial {i+1}/{ntr}: {BANDS[band]['name']} ---")
            r = loopback_once(sd, band, cms, gms, rep, amp, recording_path=f"loopback_{band}_trial_{i+1:02d}.wav")
            single += sum(r["ok_each"])
            tot += max(r["n_packets"], rep)
            comb += int(r["ok_combined"])
            bers.extend(r["raw_ber"])
            snrs.extend(r["snr_db"])
            time.sleep(0.5)
        print("=" * 65)
        print(f"SUMMARY: {BANDS[band]['name']} | chirp {cms:.0f}ms / guard {gms:.0f}ms | amp={amp}")
        if bers:
            print(f"  Mean Correlation SNR        : {np.mean(snrs):.1f} dB")
            print(f"  Mean Raw Bit Error Rate     : {np.mean(bers):.2f}% (min {np.min(bers):.1f}%, max {np.max(bers):.1f}%)")
        print(f"  Single Packets Error-Free   : {single}/{tot} ({100*single/tot:.0f}%)")
        print(f"  Frame Delivery (rep={rep}) OK  : {comb}/{ntr} ({100*comb/ntr:.0f}%)")
        print("=" * 65)
    else:
        print("=== SilentAir single-laptop loopback ===\n")
        for b in ([band_arg] if band_arg else ["high", "ultra"]):
            print(f"--- {BANDS[b]['name']} ---")
            loopback_once(sd, b, cms, gms, rep, amp)
