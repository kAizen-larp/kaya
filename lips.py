"""Reads the shape of the voice coming out of the speakers, for lip sync.

It listens to the laptop's own sound output, works out how the mouth should look
(open, wide, round, teeth) and prints that about 60 times a second, with how lively it sounds. The sound
stays in memory for a few hundredths of a second. It is never saved or sent.
"""
import json
import sys

import numpy as np

RATE = 16000
HOP = 256                  # 16 ms
WIN = 512                  # 32 ms
FREQ = np.fft.rfftfreq(WIN, 1 / RATE)
WINDOW = np.hanning(WIN)


def ramp(x, lo, hi):
    return min(1.0, max(0.0, (x - lo) / (hi - lo)))


def resonances(x, order=13):
    """The voice's first two resonances in Hz, by linear prediction. They say how far the
    jaw is open and where the tongue is, which is what tells one vowel from another."""
    x = np.append(x[0], x[1:] - 0.94 * x[:-1]) * WINDOW
    r = np.correlate(x, x, "full")[WIN - 1:WIN + order]
    if r[0] <= 0:
        return None
    r[0] *= 1.0005
    a, err = np.array([1.0]), r[0]
    for i in range(1, order + 1):
        k = -np.dot(a, r[i:0:-1]) / err
        a = np.append(a, 0.0)
        a = a + k * a[::-1]
        err *= 1 - k * k
    roots = np.roots(a)
    roots = roots[roots.imag > 0.01]
    f = np.angle(roots) * RATE / (2 * np.pi)
    width = -np.log(np.abs(roots)) * RATE / np.pi
    f = np.sort(f[(f > 220) & (f < 3600) & (width < 480)])
    if len(f) and f[0] > 1200:  # a tight "oo": the low resonance hides under the pitch
        return 360.0, (1000.0 if f[0] < 2000 or len(f) < 2 else f[0])
    return (f[0], f[1]) if len(f) > 1 else None


class Mouth:
    def __init__(self):
        self.buf = np.zeros(WIN)
        self.loud = 0.05
        self.f = np.array([500.0, 1500.0])
        self.out = np.zeros(4)
        self.usual = None       # her usual pitch
        self.tone = 0.0         # -1 soft and low, 1 high and lively

    def pitch(self):
        x = self.buf - self.buf.mean()
        r = np.correlate(x, x, "full")[WIN - 1:]
        lo, hi = RATE // 420, RATE // 130
        i = lo + int(np.argmax(r[lo:hi]))
        return RATE / i if r[0] > 0 and r[i] > 0.45 * r[0] else None

    def feed(self, block):
        """Returns open, wide, round, teeth: each 0 to 1."""
        self.buf = np.concatenate((self.buf[len(block):], block))
        rms = float(np.sqrt(np.mean(self.buf[-HOP * 3 // 2:] ** 2)))
        self.loud = max(rms, self.loud * 0.9985, 0.012)
        level = rms / self.loud
        if rms < 0.0015 or level < 0.04:
            target = np.zeros(4)
            self.tone *= 0.992
        else:
            p = np.abs(np.fft.rfft(self.buf * WINDOW)) ** 2
            total = p.sum() + 1e-12
            hiss = ramp(float(p[FREQ > 2600].sum() / total), 0.45, 0.8)  # s, sh, f
            if hiss < 0.5:
                found = resonances(self.buf)
                if found:
                    self.f += (np.array(found) - self.f) * 0.5
            f1, f2 = self.f
            f0 = self.pitch() if hiss < 0.3 else None
            if f0:
                self.usual = f0 if self.usual is None else self.usual + (f0 - self.usual) * 0.004
                lively = 3.2 * np.log2(f0 / self.usual) + 0.9 * (level - 0.45)
                self.tone += (max(-1.0, min(1.0, lively)) - self.tone) * 0.035
            hum = ramp(float(p[(FREQ > 90) & (FREQ < 420)].sum() / total), 0.9, 0.98)  # m, n
            jaw = ramp(f1, 380, 880)
            wide = ramp(f2, 1650, 2500) * (1 - 0.5 * jaw)
            rnd = ramp(f2, 1500, 1050) * ramp(f1, 780, 520)
            power = level ** 0.5
            opened = power * (0.26 + 0.74 * jaw) * (1 - 0.8 * hiss) * (1 - 0.85 * hum)
            target = np.array([opened, max(wide * (1 - hum), 0.4 * hiss) * power, rnd * power * (1 - hiss), hiss * power])
        self.out += (target - self.out) * np.where(target > self.out, 0.62, 0.45)
        return self.out


def main():
    import warnings
    import soundcard as sc
    warnings.filterwarnings("ignore")
    while True:
        speaker = sc.default_speaker()
        mic = sc.get_microphone(speaker.id, include_loopback=True)
        mouth, last = Mouth(), None
        with mic.recorder(samplerate=RATE, channels=1, blocksize=HOP) as rec:
            for n in range(60 * 30):  # look again now and then, in case the speakers change
                block = rec.record(numframes=HOP)[:, 0]
                now = [round(float(v), 2) for v in mouth.feed(block)] + [round(float(mouth.tone), 1)]
                if now != last:
                    sys.stdout.write(json.dumps(now) + "\n")
                    sys.stdout.flush()
                    last = now


if __name__ == "__main__":
    import os
    import time
    sys.stderr = open(os.devnull, "w")
    for attempt in range(1000):
        try:
            main()
        except BrokenPipeError:
            break
        except OSError as e:
            if e.errno in (22, 32):  # Kaya has gone
                break
        except Exception as e:
            if attempt == 0:
                from open_claude import log
                log("lip sync:", repr(e))
        time.sleep(2)
