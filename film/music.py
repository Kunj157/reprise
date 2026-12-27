"""Compute the sound of the film.

Run: uv run --with scipy python film/music.py OUTPUT.wav
"""

import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

RATE, LENGTH = 48000, 84.0
CUTS = (8.0, 17.0, 24.0, 37.0, 49.0, 58.5, 70.0, 77.0)
CHORDS = ((57, 60, 64, 71), (53, 60, 64, 69), (48, 55, 64, 67), (55, 59, 62, 69))  # A minor, F, C, G
BEAT = 0.5
random = np.random.default_rng(1)
time = np.arange(int(RATE * LENGTH)) / RATE
sound = np.zeros((len(time), 2))


def pitch(note: float) -> float:
    return float(440 * 2 ** ((note - 69) / 12))


def low(wave: np.ndarray, limit: float) -> np.ndarray:
    return np.asarray(sosfilt(butter(2, limit, fs=RATE, output="sos"), wave, axis=0))


def add(start: float, wave: np.ndarray, side: float = 0.0) -> None:
    first = int(start * RATE)
    wave = wave[: len(time) - first]
    sound[first : first + len(wave), 0] += wave * (1 - max(side, 0))
    sound[first : first + len(wave), 1] += wave * (1 + min(side, 0))


def pad(start: float, notes: tuple[int, ...], long: float, loud: float) -> None:
    t = np.arange(int(RATE * (long + 1.5))) / RATE
    shape = np.minimum(t / 1.2, 1) * np.clip((long + 1.5 - t) / 1.5, 0, 1)
    for number, note in enumerate(notes):
        for shift, side in ((-0.06, -0.5), (0.06, 0.5)):
            tone = pitch(note + shift)
            wave = sum(np.sin(2 * np.pi * tone * k * t + number) / k**1.6 for k in range(1, 7))
            add(start, low(np.asarray(wave) * shape, 1400) * loud / len(notes), side)


def pluck(start: float, note: float, loud: float, side: float) -> None:
    t = np.arange(int(RATE * 1.1)) / RATE
    tone = pitch(note)
    wave = (
        (np.sin(2 * np.pi * tone * t) + 0.3 * np.sin(4 * np.pi * tone * t))
        * np.exp(-t * 5)
        * np.minimum(t / 0.004, 1)
    )
    for echo in range(3):
        add(start + echo * 0.375, wave * loud * 0.42**echo, side * (-1) ** echo)


def kick(start: float, loud: float) -> None:
    t = np.arange(int(RATE * 0.35)) / RATE
    add(start, np.sin(2 * np.pi * (46 * t + 5 * (1 - np.exp(-t * 28)) / 3)) * np.exp(-t * 11) * loud)


def hit(start: float) -> None:
    t = np.arange(int(RATE * 2.6)) / RATE
    add(
        start,
        (np.sin(2 * np.pi * 41 * t) * 0.5 + low(random.normal(size=len(t)), 260) * 0.7)
        * np.exp(-t * 2.4)
        * np.minimum(t / 0.004, 1),
    )


for bar in range(int(LENGTH // 4)):
    start, notes = bar * 4.0, CHORDS[bar % 4]
    if start >= 76:
        break
    pad(start, notes, 4, 0.20)
    if start >= 8:
        bass = np.arange(int(RATE * 4)) / RATE
        pulse = 0.55 + 0.45 * np.exp(-(bass % BEAT) * 7)
        shape = np.minimum(bass / 0.02, 1) * np.minimum((4 - bass) / 0.05, 1)
        add(start, np.sin(2 * np.pi * pitch(notes[0] - 24) * bass) * pulse * shape * 0.17)
    for step in range(16):
        now = start + step * BEAT / 2
        if now >= 4 and step % 16 in (0, 3, 6, 10, 12) and now < 75:
            pluck(now, notes[(step * 3 + bar) % 4] + 12, 0.075, 0.5 if step % 4 else -0.5)
        if 24 <= now < 69 and step % 2 == 0:
            kick(now, 0.26 if step % 4 == 0 else 0.0)
for cut in CUTS:
    hit(cut)
pad(77.0, (45, 57, 60, 64, 71), 5, 0.26)

sound = low(sound, 9000)
sound *= np.minimum(np.minimum(time / 1.5, 1), np.clip((LENGTH - time) / 2.2, 0, 1))[:, None]
sound = np.tanh(sound / np.abs(sound).max() * 1.3) * 0.72
wavfile.write(sys.argv[1], RATE, (sound * 32767).astype(np.int16))
print("loudest", round(float(np.abs(sound).max()), 2), "mean", round(float(np.sqrt((sound**2).mean())), 3))
