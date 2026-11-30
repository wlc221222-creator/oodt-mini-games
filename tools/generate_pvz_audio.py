"""Compose small original PCM loops and synthesized effects for this project."""
from pathlib import Path
import math
import random
import struct
import wave

ROOT = Path(__file__).resolve().parents[1] / 'plants_vs_zombies/assets/audio'
ROOT.mkdir(parents=True, exist_ok=True)
RATE = 22050


def write(name, values):
    with wave.open(str(ROOT / (name + '.wav')), 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        out.writeframes(b''.join(struct.pack('<h', round(max(-1, min(1, v)) * 26000)) for v in values))


def note(freq, duration, level=.2, instrument='bell'):
    values = []
    for i in range(round(RATE * duration)):
        t = i / RATE
        envelope = min(1., t / .008) * max(0., 1 - t / duration)
        wave_value = math.sin(math.tau * freq * t)
        if instrument == 'bell':
            wave_value += .25 * math.sin(math.tau * freq * 2.01 * t) * math.exp(-t * 12)
        values.append(level * envelope * wave_value)
    return values


def loop(name, melody, root):
    beat = .36
    values = [0.] * round(32 * beat * RATE)
    for step, midi in enumerate(melody * 2):
        for offset, pitch, gain, duration in ((0, midi, .16, .3),
                    (0, root + (0, 5, 7, 5)[step // 4 % 4], .11, .32),
                    (.18, midi - 12, .06, .16)):
            start = round((step * beat + offset) * RATE)
            for i, value in enumerate(note(440 * 2 ** ((pitch - 69) / 12), duration, gain)):
                if start + i < len(values):
                    values[start + i] += value
    write('music_' + name, values)


loop('garden', [72, 76, 79, 76, 74, 77, 81, 77, 76, 79, 83, 79, 74, 77, 79, 71], 48)
loop('day', [72, 79, 76, 79, 74, 81, 77, 81, 76, 83, 79, 83, 77, 81, 74, 71], 48)
loop('night', [69, 72, 76, 72, 67, 71, 74, 71, 65, 69, 72, 69, 64, 68, 71, 68], 45)
for name, pitches in {'sun': [880, 1320], 'click': [660], 'start': [440, 660, 880],
                       'wave': [220, 220, 330], 'win': [523, 659, 784, 1047],
                       'lose': [392, 330, 261, 196]}.items():
    duration = .09 if name in ('sun', 'click') else .16
    write(name, [v for frequency in pitches for v in note(frequency, duration, .26)])
rng = random.Random(1130)
for name, duration, base, noise, gain in (
        ('plant', .17, 120, .55, .4), ('shoot', .09, 430, .1, .24),
        ('hit', .08, 180, .7, .22), ('bite', .17, 75, .85, .23),
        ('boom', .65, 48, .8, .65), ('mower', 1.25, 82, .3, .3)):
    values = []
    for i in range(round(duration * RATE)):
        t = i / RATE
        decay = (1 - t / duration) ** (2 if name != 'mower' else .6)
        value = (1-noise) * math.sin(math.tau * base * t) + noise * rng.uniform(-1, 1)
        if name == 'mower':
            value *= .65 + .35 * math.sin(math.tau * 23 * t)
        values.append(value * decay * gain * min(1, t / .003))
    write(name, values)
print('Generated', len(list(ROOT.glob('*.wav'))), 'original music/effect assets')
