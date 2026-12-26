"""The ears of Kaya: finds a clap, then listens for "wake up Kaya".

Nothing here touches Windows or the screen, so it can be tested anywhere.
Audio is 16 kHz mono int16. It is never saved or sent anywhere.
"""
import json
import re
from collections import deque

import numpy as np

RATE = 16000
FRAME = 160  # 10 ms

# Her name, and what the speech model may write when it hears it. Words the model
# does not know are dropped at start, so a spelling it lacks does no harm.
NAMES = ["kaya", "kaia", "kaiya", "kayah", "maya", "kai a", "guy a", "kayak"]
DECOYS = ["wake up", "hey", "hello", "what", "the", "[unk]"]
PHRASE = re.compile(r"\bwake up (%s)\b" % "|".join(NAMES))


def grammar(known):
    """known(word) says whether the speech model has that word."""
    return ["wake up " + n for n in NAMES if all(known(w) for w in n.split())] + DECOYS


class ClapDetector:
    """A clap is a sudden, bright, very short burst. Speech is none of the three."""

    def __init__(self, sensitivity=1.0):
        self.min_rms = 0.045 / sensitivity
        self.floor = 0.004
        self.recent = deque([0.0] * 6, maxlen=6)
        self.prev_sample = 0.0
        self.pending = None
        self.quiet_for = 0

    def feed(self, frame):
        """Takes one 10 ms frame; returns True when a clap has just finished."""
        x = frame.astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(x * x)))
        diff = np.diff(np.concatenate(([self.prev_sample], x)))
        self.prev_sample = float(x[-1])
        bright = float(np.sqrt(np.mean(diff * diff))) / (rms + 1e-6)
        clap = False

        if self.pending is not None:
            p = self.pending
            p["age"] += 1
            if p["age"] <= 2:
                p["peak"] = max(p["peak"], rms)
                p["bright"] = max(p["bright"], bright)
            if p["age"] == 14:  # 140 ms on: a clap has died away, a voice has not
                tail = float(np.mean(list(self.recent)[-3:]))
                clap = p["bright"] > 0.55 and tail < 0.22 * p["peak"]
                self.pending = None
        else:
            before = max(list(self.recent)[-5:-1])
            if (rms > self.min_rms and rms > 7 * self.floor
                    and before < 0.3 * rms):
                self.pending = {"age": 0, "peak": rms, "bright": bright}
            else:
                self.floor += (0.02 if rms < self.floor else 0.004) * (rms - self.floor)
                self.floor = max(self.floor, 0.0008)
        self.recent.append(rms)
        return clap


class WakeEngine:
    """standby -> (clap) -> armed -> (phrase) -> waking -> (cooldown) -> standby"""

    def __init__(self, recognizer, on_wake, window=6.0, cooldown=15.0, sensitivity=1.0):
        self.rec = recognizer
        self.on_wake = on_wake
        self.window, self.cooldown = window, cooldown
        self.claps = ClapDetector(sensitivity)
        self.state = "standby"
        self.level = 0.0
        self.clap_count = 0
        self.until = 0.0
        self.left = np.zeros(0, dtype=np.int16)

    def feed(self, samples, now):
        data = np.concatenate((self.left, samples))
        n = len(data) // FRAME * FRAME
        self.left = data[n:]
        data = data[:n]
        if n:
            self.level = float(np.sqrt(np.mean((data / 32768.0) ** 2)))
        if self.state == "waking":
            if now >= self.until:
                self.state = "standby"
            return
        clapped = False
        for i in range(0, n, FRAME):
            if self.claps.feed(data[i:i + FRAME]):
                clapped = True
        if clapped:
            self.clap_count += 1
            if self.state == "standby":
                self.rec.Reset()
                self.state = "armed"
            self.until = now + self.window
        if self.state == "armed":
            if self._heard(data):
                self.wake(now)
            elif now >= self.until:
                self.state = "standby"

    def _heard(self, data):
        if self.rec.AcceptWaveform(data.tobytes()):
            text = json.loads(self.rec.Result()).get("text", "")
        else:
            text = json.loads(self.rec.PartialResult()).get("partial", "")
        return bool(PHRASE.search(text))

    def wake(self, now):
        self.state = "waking"
        self.until = now + self.cooldown
        self.on_wake()
