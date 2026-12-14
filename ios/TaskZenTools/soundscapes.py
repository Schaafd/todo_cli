"""Author the offline mixes from the recordings in TaskZenGuide/Sound.md.

No network access. Pass a directory with the named originals as the argument.
Requires ffmpeg, numpy, scipy and pyloudnorm only when reauthoring the audio.
"""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pyloudnorm
from compose import MEDIA, RATE, TAU, place, space, time
from scipy import signal
from scipy.io import wavfile

# Trim leader and excess trailing silence only. Retain attacks and room tails.
PIECES = {
    "Satie.ogg": (2.07, 182.6),
    "Prelude.ogg": (1.16, None),
    "Goldberg.flac": (1.60, None),
    "Nocturne.ogg": (0.37, 234.5),
    "Cello.ogg": (0.28, 154.1),
    "Waltz.ogg": (0.21, None),
}


def decode(path):
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "2",
            "-ar",
            str(RATE),
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2)


def filter_audio(x, low, high=None):
    bands = [low, high] if high is not None else low
    sos = signal.butter(2, bands, fs=RATE, btype="bandpass" if high else "highpass", output="sos")
    return signal.sosfilt(sos, x, axis=0).astype("f")


def normalize(x):
    return x / np.sqrt(np.mean(x * x))


def loop(x, seconds):
    """Equal-power overlap at a continuous edit point away from the splice."""
    n = round(seconds * RATE)
    angle = np.linspace(0, np.pi / 2, n, dtype="f")[:, None]
    return np.concatenate([x[n:-n], x[-n:] * np.cos(angle) + x[:n] * np.sin(angle)])


def release(name, track, target=-22, chime=False):
    meter = pyloudnorm.Meter(RATE)
    track *= 10 ** ((target - meter.integrated_loudness(track)) / 20)
    # Preserve music dynamics. Only round off isolated peaks above the knee.
    knee = 0.40 if name in {"Rain", "Hearth"} else 0.55
    peaks = np.abs(track) > knee
    v = track[peaks]
    track[peaks] = np.sign(v) * (knee + 0.22 * np.tanh((np.abs(v) - knee) / 0.22))
    if chime:
        wavfile.write(MEDIA / f"{name}.wav", RATE, np.int16(track * 32767))
    else:
        # faststart seeks back into the file. Some cloud-backed checkouts
        # cannot do that reliably while another process is reading the file.
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / f"{name}.m4a"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-f",
                    "f32le",
                    "-ar",
                    str(RATE),
                    "-ac",
                    "2",
                    "-i",
                    "-",
                    "-map_metadata",
                    "-1",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    "-movflags",
                    "+faststart",
                    str(output),
                ],
                input=track.astype("<f4").tobytes(),
                check=True,
            )
            shutil.copyfile(output, MEDIA / output.name)
    print(f"{name:<10} {len(track) / RATE:5.1f}s   {meter.integrated_loudness(track):5.1f} LUFS", flush=True)


def classics(source):
    for name, (start, end) in PIECES.items():
        stop = round(end * RATE) if end else None
        x = filter_audio(decode(source / name)[round(start * RATE) : stop], 26)
        x[:882] *= np.linspace(0, 1, 882)[:, None]
        n = round(0.24 * RATE)
        x[-n:] *= np.linspace(1, 0, n)[:, None]
        release(Path(name).stem, np.pad(x, ((0, RATE), (0, 0))), -19.5)


def waves(source, rng):
    """Three stereo surf bands break at different times along a short shore."""
    t = time(98)
    mix = np.zeros((len(t), 2))
    for band, (low, high, gain) in enumerate([(55, 370, 0.62), (210, 1700, 0.43), (1200, 8200, 0.27)]):
        noise = normalize(filter_audio(rng.normal(size=mix.shape), low, high))
        for channel in range(2):
            phase = t + channel * 0.43 - 0.63 * band
            crest = 0.5 + 0.5 * np.sin(TAU * phase / 8.8 + 0.69 * np.sin(phase / 4.1))
            tide = 0.52 + 0.20 * np.sin(TAU * phase / 33) + 0.28 * np.sin(TAU * phase / 23)
            mix[:, channel] += noise[:, channel] * gain * (0.44 + (0.41 + tide) * crest ** (1 + band * 0.6))
    gulls = normalize(filter_audio(decode(source / "OceanOlympicNP.mp3")[:, 0], 200, 7800))
    gulls *= np.sin(np.linspace(0, np.pi, len(gulls))) ** 1.45
    place(mix, 17, gulls * 0.62, -0.22)
    place(mix, 74, gulls * 0.49, 0.26)
    release("Coast", loop(mix, 2))


def fields(source, rng):
    for path, low, fade in [("Rain.wav", 42, 2.2), ("Dawn.ogg", 120, 3.5), ("Brook.ogg", 74, 1.4)]:
        track = filter_audio(decode(source / path), low)
        release(Path(path).stem, loop(track[round(RATE * 0.5) : -RATE], fade))
    # Layer asynchronous field recordings with a quieter, shifting stereo bed.
    for path, start, end, low, high, level in [
        ("Cricket.mp3", 5.4, 23.5, 120, 940, 0.42),
        ("Hearth.ogg", 0.5, 25, 65, 470, 0.61),
    ]:
        x = decode(source / path)[round(start * RATE) : round(end * RATE)]
        x = normalize(loop(filter_audio(x, 70, 10900), 1.6))
        side = signal.resample_poly(x, 101, 100, axis=0)
        t = time(81)
        mix = normalize(filter_audio(rng.normal(size=(len(t), 2)), low, high))
        mix *= (level * (1 + 0.27 * np.sin(TAU * t / 14.5)))[:, None]
        mix += np.resize(x, mix.shape) * [0.9, 0.53]
        mix += np.resize(np.roll(side, RATE * 7, axis=0), mix.shape) * [0.38, 0.73]
        release(Path(path).stem, loop(mix, 3))
    waves(source, rng)


def check_chime():
    """Two strokes of pencil on paper, ending on a quiet wooden note."""
    rng = np.random.default_rng(1462)
    track = np.zeros((round(0.72 * RATE), 2))
    for start, length, pitch, pan, gain in [(0, 0.065, 587.33, -0.1, 0.72), (0.063, 0.148, 880, 0.1, 1)]:
        t = time(length)
        grain = normalize(filter_audio(rng.normal(size=len(t)), 780, 5800))
        contact = np.sin(np.pi * t / length) ** 1.6
        place(track, start, 0.2 * gain * grain * contact, pan)
        t = time(0.52)
        phase = TAU * pitch * (t - 0.0016 * np.exp(-84 * t))
        tap = np.sin(phase) + 0.24 * np.sin(2.05 * phase) * np.exp(-58 * t)
        place(track, start, gain * (1 - np.exp(-950 * t)) * np.exp(-19 * t) * tap, pan)
    release("Check", track, -19, chime=True)


def chimes(rng):
    check_chime()
    t = time(2.75)
    bowl = np.zeros((len(t), 2))
    for frequency, weight, decay, pan in [
        (392, 1, 1.58, 0),
        (394.1, 0.25, 1.35, -0.2),
        (810, 0.23, 2.1, 0.16),
        (1177, 0.09, 3.9, 0.28),
        (1937, 0.1, 8.1, -0.1),
    ]:
        note = np.sin(TAU * frequency * t) * (1 - np.exp(-270 * t)) * np.exp(-decay * t)
        place(bowl, 0, note * weight, pan)
    drop = np.zeros((round(1.2 * RATE), 2))
    t = time(0.51)
    for pitch, at, gain, pan in [(462, 0, 1, -0.09), (692, 0.074, 0.62, 0.18)]:
        phase = TAU * pitch * (t + 0.014 * np.exp(-42 * t))
        place(drop, at, np.sin(phase) * np.exp(-15 * t) * (1 - np.exp(-610 * t)) * gain, pan)
    for name, track in [("Bowl", bowl), ("Drop", drop)]:
        space(track, 0.86, 0.33, rng, False)
        track[-8000:] *= np.linspace(1, 0, 8000)[:, None]
        release(name, track, -18.5, chime=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path)
    args = parser.parse_args()
    chimes(np.random.default_rng(481))
    fields(args.recordings, np.random.default_rng(872))
    classics(args.recordings)
