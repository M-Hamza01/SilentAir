# SilentAir

SilentAir is an experimental device-to-device acoustic link for short text
messages. It uses a laptop speaker and microphone in either the 13.5–16.2 kHz
(`high`) or 16.4–19.2 kHz (`ultra`) data band.

The repository contains two implementations:

- `baseline_fsk.py`: a conventional uncoded binary frequency-shift keying
  modem with a preamble and a two-byte integrity check.
- `silentair.py`: the proposed 4-ary chirp modem with periodic pilots,
  interleaved block coding, adaptive gain tracking, and soft combining.

Both modems use the low 16 bits of CRC-32 as the integrity check. The demo
payload is `NUST-EE353`.

## Setup

Run these commands from the source directory with Python 3.10 or newer.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The commands below assume your virtual environment is active. On Windows you
can also replace `python` with `.venv\Scripts\python.exe`. Live tests use
`sounddevice` and the default 48 kHz input and output devices. The self-tests
and WAV replay require only NumPy.

## Web app integration

Keep microphone capture and speaker playback in the browser so they use the
visitor's devices. If you use Next.js, have the UI call a Python backend that
imports `silentair.py`. The modem functions take sample arrays and can run
without a microphone or speaker on the server.

- **Transmit.** Call `build_tx(message, band)` and use `save_wav(path, samples)`
  to write the returned first value as a playable WAV. Send it back to the
  browser as `audio/wav`.
- **Receive.** Convert the browser recording to mono audio at `FS` (48,000 Hz)
  with floating-point samples normalized to `[-1, 1]`. Pass the array to
  `decode_rx(samples, band, verbose=False)`. Display `result["text"]` when
  `result["ok_combined"]` is true. Use `result["n_packets"]` to distinguish
  a recording with no detected packet from one that failed the integrity check.
- **Inputs.** Accept `high` or `ultra` and use the same settings on transmit
  and receive. Validate messages at a maximum of 10 UTF-8 bytes before
  encoding. The modem truncates longer inputs at the byte limit and pads
  shorter inputs with spaces.

This round trip exercises the same Python functions a backend would call:

```python
from silentair import build_tx, decode_rx

samples, _ = build_tx("Hello", "ultra")
result = decode_rx(samples, "ultra", verbose=False)
assert result["ok_combined"] and result["text"].rstrip() == "Hello"
```

## Quick checks

```powershell
python baseline_fsk.py selftest
python silentair.py selftest
python -m unittest discover -s tests -v
```

The first command verifies the aligned baseline frame encoder, demodulator, and CRC in
12 dB additive noise. The second evaluates the chirp modem in repeatable
multipath, clock-drift, and gain-collapse scenarios.

## Audio experiments

Select the built-in speaker and microphone as the default audio devices and
start at a moderate volume.

Single-laptop loopback:

```powershell
python baseline_fsk.py loopback ultra
python silentair.py batch ultra n=5
python silentair.py batch high n=5
```

Two-laptop test (run the receiver first):

```powershell
# Receiving laptop
python silentair.py rx ultra rep=2

# Transmitting laptop
python silentair.py tx ultra rep=2 amp=0.65
```

Replace `ultra` with `high` to select the lower data band. Keep the band, chirp
duration, guard, and repeat count the same on both laptops. The modem also
accepts chirp and guard durations as positional arguments, for example
`python silentair.py tx ultra 22 20`.

## Output and metrics

For each detected packet, the receiver prints correlation SNR, estimated clock
drift, pre-FEC bit error rate when the transmitted bits are known, the number of
changed codewords, and CRC status. Live tests write WAVs in the working directory.
Batch mode writes a separate file for each trial. Use a separate working directory
to keep the output of each session.

## Reproduce the Stage 2 results

The Stage 2 source archive includes the four original WAV captures under
`recordings/`. Run the simulation and replay those files without audio hardware.

```powershell
python milestone_results.py --recordings recordings
```

The simulation prints CRC-valid delivery out of five trials per band and the
generated transmit duration. WAV replay prints CRC-valid copies out of detected
copies and mean correlation SNR. The loopback reference payload is
`NUST-EE353`, which lets the replay calculate BER. The two-laptop BER cells
show a dash because the associated reference payloads are unavailable.

Run `python milestone_results.py` for the simulation alone.

## Reproducing the milestone report

Install `python-docx`, then run:

```powershell
python reports/build_stage2_report.py
```

This writes `reports/EE353_Stage2_Milestone_SilentAir.docx`.
