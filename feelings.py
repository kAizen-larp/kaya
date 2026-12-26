"""What was just said, as a feeling for her face.

It listens for a short list of phrases on the laptop, in both voices of the call.
Only the feeling is kept. The words are never stored, logged or sent.
"""
import json

FEELINGS = {
    "blush": ["i love you", "love you", "you are cute", "so cute", "you are beautiful", "so beautiful",
              "you look beautiful", "you are pretty", "you look pretty", "you look good", "i miss you",
              "i missed you", "you are sweet", "so sweet", "proud of you", "you are the best", "marry me", "good kaya",
              "did you just blush", "are you blushing", "stop it boss"],
    "laugh": ["ha ha", "hee hee", "so funny", "that is funny", "you are funny", "that was funny",
              "making me laugh", "you are too much"],
    "sleepy": ["good night", "so sleepy", "i am sleepy", "go to sleep", "going to sleep", "i am tired",
               "so tired", "tired a lot", "long day"],
    "happy": ["well done", "good job", "great job", "nice work", "awesome", "amazing", "that is perfect",
              "thank you", "thanks a lot", "i like it", "i like that", "love it"],
    "excited": ["let us go", "we did it", "it works", "it worked", "let us do it", "i am excited", "guess what"],
    "surprised": ["oh my god", "no way", "what the hell", "are you serious", "are you kidding", "oh wow"],
    "sad": ["i am sorry", "so sorry", "i am sad", "bad news", "i failed", "i feel bad", "i am upset"],
    "pout": ["i hate you", "shut up", "you are stupid", "you are useless", "you are wrong", "mute yourself"],
    "thinking": ["let me think", "let me check", "what if", "i am thinking", "good question"],
}
LASTS = {"laugh": 3.2, "sleepy": 9.0, "blush": 6.5, "sad": 6.0}


def phrases(known):
    """phrase -> feeling, for phrases made only of words the speech model has."""
    return {p: f for f, ps in FEELINGS.items() for p in ps if all(known(w) for w in p.split())}


class Feelings:
    def __init__(self, recognizer, table):
        self.rec, self.table = recognizer, table
        self.now, self.until = "", 0.0
        recognizer.SetWords(True)

    def feed(self, samples, t):
        if self.now and t >= self.until:
            self.now = ""
        if not self.rec.AcceptWaveform(samples.tobytes()):
            return
        result = json.loads(self.rec.Result())
        words = result.get("result", [])
        best = None
        for phrase, feeling in self.table.items():
            n = len(phrase.split())
            for i in range(len(words) - n + 1):
                part = words[i:i + n]
                if [w["word"] for w in part] == phrase.split() and min(w["conf"] for w in part) >= 0.82:
                    if best is None or (n, i) > best[:2]:
                        best = (n, i, feeling)
        if best:
            self.now, self.until = best[2], t + LASTS.get(best[2], 5.0)

    def clear(self):
        self.now = ""
        self.rec.Reset()
