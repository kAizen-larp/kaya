"""What was just said, as a feeling for her face.

It listens for a short list of phrases on the laptop, in both voices of the call.
The tone has to agree with the words, and without both her face stays calm.
Only the feeling is kept. The words are never stored, logged or sent; the log only names the feeling.
"""
import json

import numpy as np

FEELINGS = {
    "blush": ["i love you", "love you", "you are cute", "so cute", "you are beautiful", "so beautiful",
              "you look beautiful", "you are pretty", "you look pretty", "you look good", "i miss you",
              "i missed you", "you are sweet", "so sweet", "proud of you", "you are the best", "marry me", "good kaya",
              "did you just blush", "are you blushing", "stop it boss"],
    "laugh": ["ha ha", "hee hee", "so funny", "that is funny", "you are funny", "that was funny",
              "making me laugh", "you are too much"],
    "sleepy": ["good night", "so sleepy", "i am sleepy", "go to sleep", "going to sleep", "i am tired",
               "so tired", "tired a lot", "long day", "goodnight", "sleep well", "sweet dreams", "night night",
               "time to sleep", "feeling sleepy"],
    "happy": ["well done", "good job", "great job", "nice work", "awesome", "amazing", "that is perfect",
              "thank you", "thanks a lot", "i like it", "i like that", "love it"],
    "excited": ["let us go", "we did it", "it works", "it worked", "let us do it", "i am excited", "guess what",
                "excitement", "show excitement", "so excited", "so exciting", "very exciting", "get excited", "be excited",
                "are you excited", "i got in", "i got selected", "we won", "i won"],
    "surprised": ["oh my god", "no way", "what the hell", "are you serious", "are you kidding", "oh wow"],
    "sad": ["i am sorry", "so sorry", "i am sad", "i am so sad", "so sad", "bad news", "i failed", "i feel bad", "i am upset"],
    "pout": ["i hate you", "shut up", "you are stupid", "you are useless", "you are wrong", "mute yourself"],
    "thinking": ["let me think", "let me check", "what if", "i am thinking", "good question"],
}
# Compliments, however calmly they are said: "you look cute", "you're so pretty", "looking good".
NICE = ["cute", "pretty", "beautiful", "gorgeous", "lovely", "adorable", "stunning", "hot"]
FEELINGS["blush"] += [who + how + word for word in NICE for how in ("", "so ", "really ", "very ")
                      for who in ("you are ", "you look ", "you are looking ")]
FEELINGS["blush"] += ["looking " + word for word in NICE + ["good"]] + [
    "you look so good", "you look amazing", "you look great", "you look nice", "you are looking good"]
LASTS = {"laugh": 3.6, "excited": 5.5, "sleepy": 11.0, "blush": 7.5, "sad": 6.5}
# When one sentence holds two, the stronger wins: "oh my god, so cute" is a blush.
STRONG = ["blush", "laugh", "sleepy", "sad", "pout", "excited", "happy", "surprised", "thinking"]
SURE = {"sleepy": 0.8, "blush": 0.6, "laugh": 0.85, "excited": 0.7, "sad": 0.7}


# Asking for a face by name: "show me a sad face", "be sad", "show sadness".
NAMES = {"blush": ["blush", "blushing", "shy"], "laugh": ["laughing"], "sleepy": ["sleepy"],
         "happy": ["happy", "smiling"], "excited": ["excited", "excitement", "exciting"],
         "surprised": ["surprised", "shocked"], "sad": ["sad", "crying"],
         "pout": ["angry"], "thinking": ["thinking", "confused"]}
ASK = ["%s face", "show me %s"]
NOISE = 3        # a phrase inside a longer stretch of other talk is most likely misheard
AGAIN = 25.0     # and nobody laughs at every sentence
SHORT = [("i am ", "i'm "), ("you are ", "you're "), ("that is ", "that's "), ("let us ", "let's ")]


def phrases(known):
    """phrase -> feeling, for phrases made only of words the speech model has."""
    table = {ask % name: f for f, names in NAMES.items() for name in names for ask in ASK}
    table.update({p: f for f, ps in FEELINGS.items() for p in ps})
    for p, f in list(table.items()):
        for long, short in SHORT:
            if (p + " ").startswith(long):
                table[short + p[len(long):]] = f
    return {p: f for p, f in table.items() if all(known(w) for w in p.split())}


# How the voice must sound for the words to count: -1 is low, flat and quiet, 1 is high, lively and loud,
# 0 is how that person usually talks.
TONE = {"laugh": (-0.1, 9), "excited": (0.0, 9), "surprised": (0.0, 9), "happy": (-0.25, 9),
        "sad": (-9, 0.3), "sleepy": (-9, 0.25)}
NOT = ["not", "don't", "didn't", "isn't", "never", "stop", "why"]    # "that's not funny"


class Tone:
    """The tone of one sentence against the speaker's own usual. A low voice and a high
    voice are kept apart, so his is never measured against hers."""

    def __init__(self, rate=16000):
        self.rate, self.buf, self.now, self.usual = rate, np.zeros(0), [], {}

    def feed(self, samples):
        x = np.asarray(samples, dtype=float)
        self.buf = np.concatenate((self.buf, x))
        n = 640
        while len(self.buf) >= n:
            part, self.buf = self.buf[:n], self.buf[n:]
            part = part - part.mean()
            size = 2 * n
            r = np.fft.irfft(np.abs(np.fft.rfft(part, size)) ** 2)[:n]
            lo, hi = self.rate // 400, self.rate // 80
            i = lo + int(np.argmax(r[lo:hi]))
            if r[0] > 0 and r[i] > 0.4 * r[0]:
                self.now.append((np.log2(self.rate / i), np.log2(np.sqrt(r[0] / n) + 1e-9)))
        del self.now[:-400]

    def finish(self):
        """The tone of the sentence that just ended, or None while there is nothing to compare with."""
        heard, self.now = np.array(self.now), []
        if len(heard) < 6:
            return None
        pitch, loud = np.median(heard, axis=0)
        move = np.subtract(*np.percentile(heard[:, 0], [80, 20]))
        who = "low" if pitch < np.log2(165) else "high"
        me = np.array([pitch, move, loud])
        n, usual = self.usual.get(who, (0, me))
        self.usual[who] = (n + 1, usual + (me - usual) / min(n + 1, 25))
        if n < 2:
            return None
        d = me - usual
        return float(np.clip(2.2 * d[0] + 1.2 * d[1] + 0.35 * d[2], -1, 1))


class Feelings:
    def __init__(self, recognizer, table):
        self.rec, self.table = recognizer, table
        self.now, self.until, self.since = "", 0.0, 0.0
        self.last = {}
        self.tone = Tone()
        self.log = lambda text: None
        recognizer.SetWords(True)

    def feed(self, samples, t):
        if self.now and t >= self.until:
            self.now = ""
        self.tone.feed(samples)
        if not self.rec.AcceptWaveform(samples.tobytes()):
            return
        result = json.loads(self.rec.Result())
        words = result.get("result", [])
        tone = self.tone.finish()
        best = None
        noise = sum(w["word"] == "[unk]" for w in words)
        for phrase, feeling in self.table.items():
            n = len(phrase.split())
            for i in range(len(words) - n + 1):
                part = words[i:i + n]
                if [w["word"] for w in part] == phrase.split() and min(w["conf"] for w in part) >= (
                        0.6 if phrase in ("good night", "goodnight") else SURE.get(feeling, 0.8)):
                    asked = "face" in phrase or phrase.startswith("show")
                    if any(w["word"] in NOT for w in words[max(0, i - 3):i]):
                        continue
                    low, high = TONE.get(feeling, (-9, 9))
                    if not asked and tone is not None and not low <= tone <= high:
                        continue
                    nice = feeling == "blush" and phrase.startswith(("you", "looking", "i "))
                    if not asked and (noise > (8 if nice else NOISE) or t - self.last.get(feeling, -99) < (12 if nice else AGAIN)):
                        continue
                    rank = STRONG.index(feeling)
                    if best is None or rank < best[0]:
                        best = (rank, feeling)
        if best and self.now and self.now != best[1] and t - self.since < 3.5 and STRONG.index(self.now) < best[0]:
            return  # let a stronger feeling play out first
        if best:
            self.last[best[1]] = t
            self.now, self.since, self.until = best[1], t, t + LASTS.get(best[1], 5.0)
            self.log("feeling: %s, tone %s" % (self.now, "unknown" if tone is None else "%.1f" % tone))

    def clear(self):
        self.now = ""
        self.rec.Reset()
