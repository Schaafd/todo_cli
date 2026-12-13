"""Rebuild the original Task Zen score. Optional authoring tools: numpy, scipy, ffmpeg."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

RATE = 44100
MEDIA = Path(__file__).resolve().parents[1] / "TaskZen" / "Media"
TAU = np.pi * 2


def time(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12.0)


def place(track, start, note, pan=0):
    """Equal power stereo. Wrap tails across the loop point."""
    position = round(RATE * start) % len(track)
    n = min(len(note), len(track) - position)
    stereo = note[:, None] * np.sqrt([0.5 - pan / 2, 0.5 + pan / 2])
    track[position : position + n] += stereo[:n]
    if n < len(note):
        track[: len(note) - n] += stereo[n:]


def glass(midi, seconds, bright=False):
    t = time(seconds)
    pitch = hz(midi)
    tap = 0.92 + 0.08 * np.exp(-60 * t)
    sustain = seconds * (0.168 if bright else 0.214)
    wave = sum(
        g * np.sin(TAU * pitch * f * t + 0.17 * tap) * np.exp(-t * d / sustain)
        for f, g, d in [(1, 1, 1), (2.001, 0.19, 2), (3.008, 0.07, 3.2), (4.14, 0.035, 6), (1.004, 0.23, 0.96)]
    )
    return wave * (1 - np.exp(-t * (410 if bright else 90))) * np.minimum(1, (seconds - t) * 5)


def pad(midi, duration, rng):
    t = time(duration)
    drift = rng.uniform(0.04, 0.17)
    vibrato = np.sin(TAU * drift * t)
    phi = TAU * hz(midi) * t + vibrato * 0.31
    return (0.82 * np.sin(phi) + 0.18 * np.sin(2 * phi + vibrato) + 0.055 * np.sin(3 * phi)) * np.sin(
        np.pi * t / duration
    ) ** 2.3


def air(track, rng, low, high, cycles, gain):
    t = time(len(track) / RATE)
    swell = 0.72 + 0.18 * np.cos(TAU * cycles * t / t[-1]) + 0.1 * np.cos(TAU * 3 * t / t[-1])
    filt = signal.butter(2, [low, high], fs=RATE, btype="bandpass", output="sos")
    for ch in range(2):
        noise = signal.sosfilt(filt, rng.normal(size=len(track)))
        noise[:2000] *= np.linspace(0, 1, 2000)
        noise[-2000:] *= np.linspace(1, 0, 2000)
        track[:, ch] += noise * gain * swell / np.std(noise)


def space(track, seconds, wet, rng, loop=True):
    t = time(seconds)
    for ch in range(2):
        chamber = rng.normal(size=len(t)) * (1 - np.exp(-t * 27)) * np.exp(-7 * t / seconds)
        chamber = signal.sosfilt(signal.butter(1, 3800, fs=RATE, output="sos"), chamber)
        chamber *= wet / np.linalg.norm(chamber)
        echo = signal.oaconvolve(track[:, ch], chamber)
        track[:, ch] += echo[: len(track)]
        if loop:
            track[: len(echo) - len(track), ch] += echo[len(track) :]


def encode(name, track, level, peak, loop=True):
    track *= min(peak / np.max(np.abs(track)), level / np.sqrt(np.mean(track**2)))
    pcm = np.int16(track * 32767)
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "score.wav" if loop else MEDIA / f"{name}.wav"
        wavfile.write(source, RATE, pcm)
        if loop:
            output = Path(folder) / f"{name}.m4a"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(source),
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    "-movflags",
                    "+faststart",
                    str(output),
                ],
                check=True,
            )
            shutil.copyfile(output, MEDIA / output.name)
    print(f"{name} {len(track) / RATE:g}s  peak {np.max(np.abs(track)):.2f}  RMS {np.sqrt(np.mean(track**2)):.3f}")


def chime():
    # An upward fifth, a quiet octave and a wood strike at the finger.
    rng = np.random.default_rng(91)
    track = np.zeros((round(RATE * 2.2), 2))
    for note, at, velocity, pan in [
        (74, 0.002, 0.95, -0.12),
        (81, 0.095, 0.53, 0.2),
        (86, 0.134, 0.13, 0.27),
        (62, 0.001, 0.36, 0),
    ]:
        place(track, at, velocity * glass(note, 1.87, True), pan)
    t = time(0.1)
    place(track, 0, 0.34 * np.sin(TAU * (480 * t - 1200 * t * t)) * np.exp(-80 * t))
    space(track, 1.18, 0.46, rng, False)
    track[-3500:] *= np.linspace(1, 0, 3500)[:, None]
    encode("Bloom", track, 0.078, 0.6, False)


def score(name, root, bars, chords, motif, seed, air_band):
    rng = np.random.default_rng(seed)
    track = np.zeros((round(bars * 8 * RATE), 2))
    for bar, chord in enumerate(chords):
        for voice, interval in enumerate(chord):
            pitch = root + interval
            spread = (voice / len(chord) - 0.4) * 1.24
            for offset, pan in [(-0.022, -0.32), (0.018, 0.32)]:
                start = bar * bars + 0.42 * voice + rng.uniform(-0.32, 0.32)
                place(
                    track, start, (0.16 if voice == 0 else 0.09) * pad(pitch + offset, 1.91 * bars, rng), pan + spread
                )
        if bar in (2, 6):
            continue
        for i, interval in enumerate(motif[bar % len(motif)]):
            at = bar * bars + bars * (0.23 + 0.18 * i) + rng.uniform(-0.28, 0.28)
            tone = glass(root + interval, bars * 0.88) * rng.uniform(0.105, 0.21)
            pan = rng.uniform(-0.54, 0.54)
            place(track, at, tone, pan)
            place(track, at + bars / 8, tone * 0.24, -pan)
            place(track, at + bars / 4, tone * 0.08, pan)
    air(track, rng, *air_band)
    space(track, 4.6, 0.56, rng)
    encode(name, track, 0.087, 0.64)


if __name__ == "__main__":
    chime()
    # Bass, two middle voices, colour tone. Each chord rises through the previous one.
    score(
        "Tarn",
        38,
        12,
        [
            (0, 12, 19, 26),
            (-5, 14, 21, 26),
            (4, 12, 19, 24),
            (-3, 12, 16, 23),
            (0, 7, 14, 21),
            (2, 9, 16, 23),
            (-5, 11, 19, 26),
            (0, 14, 19, 24),
        ],
        [(31, 38, 40), (35, 33), (36,), (28, 31, 26)],
        208,
        (590, 4100, 8, 0.005),
    )
    score(
        "Grove",
        41,
        10,
        [
            (0, 12, 19, 28),
            (5, 12, 21, 28),
            (9, 16, 23),
            (2, 9, 17, 24),
            (0, 16, 19, 26),
            (-3, 12, 19, 24),
            (5, 12, 21, 28),
            (-5, 12, 19, 26),
        ],
        [(36, 31, 28), (33, 36, 40), (31,), (29, 26)],
        273,
        (1100, 4500, 11, 0.011),
    )
    score(
        "Tide",
        36,
        14,
        [
            (0, 12, 19, 26),
            (3, 10, 17, 22),
            (5, 12, 19, 27),
            (-4, 12, 19, 27),
            (0, 15, 19, 26),
            (-2, 10, 17, 24),
            (-4, 12, 19, 27),
            (-5, 12, 19, 26),
        ],
        [(31, 39), (34, 29, 26), (36,), (27, 31)],
        129,
        (200, 2800, 14, 0.017),
    )
    score(
        "Dune",
        40,
        13,
        [
            (0, 7, 19, 26),
            (-5, 11, 19, 26),
            (-3, 12, 19, 28),
            (0, 16, 23, 28),
            (-3, 9, 16, 24),
            (-5, 14, 19, 23),
            (-1, 14, 23, 26),
            (0, 7, 19, 26),
        ],
        [(28, 35), (35, 38, 31), (24,), (28, 26, 23)],
        453,
        (220, 840, 5, 0.011),
    )
