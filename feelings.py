"""What was just said, as a feeling for her face.

It listens for a short list of phrases on the laptop, in both voices of the call.
Only the feeling is kept. The words are never stored, logged or sent; the log only names the feeling.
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
LASTS = {"laugh": 3.6, "excited": 5.5, "sleepy": 11.0, "blush": 7.5, "sad": 6.5}
# When one sentence holds two, the stronger wins: "oh my god, so cute" is a blush.
STRONG = ["blush", "laugh", "sleepy", "sad", "pout", "excited", "happy", "surprised", "thinking"]
SURE = {"sleepy": 0.55, "blush": 0.65, "laugh": 0.65, "excited": 0.7, "sad": 0.7}


# Asking for a face by name: "show me a sad face", "be sad", "show sadness".
NAMES = {"blush": ["blush", "blushing", "shy"], "laugh": ["laugh", "laughing", "funny"], "sleepy": ["sleepy", "tired"],
         "happy": ["happy", "smile", "smiling", "happiness"], "excited": ["excited", "excitement", "exciting"],
         "surprised": ["surprised", "shocked", "surprise"], "sad": ["sad", "sadness", "crying"],
         "pout": ["angry", "anger", "upset", "mad"], "thinking": ["thinking", "confused"]}
ASK = ["%s face", "show %s", "show me %s", "be %s", "look %s", "get %s", "act %s", "make a %s face"]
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


class Feelings:
    def __init__(self, recognizer, table):
        self.rec, self.table = recognizer, table
        self.now, self.until, self.since = "", 0.0, 0.0
        self.log = lambda text: None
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
                if [w["word"] for w in part] == phrase.split() and min(w["conf"] for w in part) >= SURE.get(feeling, 0.8):
                    rank = STRONG.index(feeling)
                    if best is None or rank < best[0]:
                        best = (rank, feeling)
        if best and self.now and self.now != best[1] and t - self.since < 3.5 and STRONG.index(self.now) < best[0]:
            return  # let a stronger feeling play out first
        if best:
            self.now, self.since, self.until = best[1], t, t + LASTS.get(best[1], 5.0)
            self.log("feeling: " + self.now)

    def clear(self):
        self.now = ""
        self.rec.Reset()
