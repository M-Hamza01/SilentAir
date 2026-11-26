# SilentAir

SilentAir is an experimental device-to-device acoustic link for short text
messages. It uses a laptop speaker and microphone in either a 13.5–16.2 kHz
near-ultrasonic band or a 16.4–19.2 kHz ultrasonic band.

The repository contains two implementations:

- `baseline_fsk.py`: a conventional uncoded binary frequency-shift keying
  modem with a preamble and CRC-16.
- `silentair.py`: the proposed 4-ary chirp modem with periodic pilots,
  interleaved block coding, adaptive gain tracking, and soft combining.

## Setup

Python 3.10 or newer is recommended. Create a virtual environment, then run:

```powershell
python -m pip install -r requirements.txt
```

`sounddevice` requires a working PortAudio input/output device. The deterministic
self-tests only require NumPy and do not access audio hardware.

## Quick checks

```powershell
python baseline_fsk.py selftest
python silentair.py selftest
python -m unittest discover -s tests -v
```

The first command verifies the baseline frame encoder, detector, and CRC in
12 dB additive noise. The second evaluates the chirp modem in repeatable
multipath, clock-drift, and gain-collapse scenarios.

## Audio experiments

Use headphones only for debugging; the intended experiment uses the built-in
speaker and microphone. Start at a moderate volume.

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

Replace `ultra` with `high` to select the near-ultrasonic band. The modem also
accepts chirp and guard durations as positional arguments, for example
`python silentair.py tx ultra 22 20`.

## Output and metrics

The receiver prints detected-packet count, correlation SNR, estimated clock
drift, uncoded bit error rate when the transmitted bits are known, FEC
corrections, and CRC status. Loopback recordings are saved as WAV files but are
ignored by Git because they are large experimental artifacts.

The Stage 2 report is in `reports/`. Its preliminary loopback table was
calculated from the recordings retained by the project team; those files are
not required to run the source code.

## Reproducing the milestone report

Install `python-docx`, then run:

```powershell
python reports/build_stage2_report.py
```

This writes `reports/EE353_Stage2_Milestone_SilentAir.docx`.
