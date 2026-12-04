"""Letters/words -> clean sentences, with auto-complete and light grammar smoothing."""
import difflib
from pathlib import Path
from config import CONTROL_LABELS, DATA_DIR

_VOCAB = [w.strip() for w in (DATA_DIR / "words.txt").read_text(encoding="utf-8").splitlines() if w.strip()]
_VOCAB_SET = set(_VOCAB)
QUESTION = {"what", "where", "who", "why", "when", "how", "are", "is", "do", "can", "will", "which"}
EXCLAIM = {"hello", "hi", "thanks", "thank you", "help", "welcome", "sorry", "bye", "goodbye",
           "stop", "emergency", "good morning", "good night", "danger"}
BIGRAM = {"i": ["am", "need", "want", "love"], "how": ["are", "much", "many"],
          "thank": ["you"], "good": ["morning", "night", "afternoon"], "what": ["is", "are"],
          "i am": ["fine", "hungry", "happy"], "need": ["help", "water", "food"],
          "my": ["name", "friend", "family"], "nice": ["to"], "please": ["help"],
          "call": ["doctor", "ambulance", "police"], "where": ["is"]}


def smooth_sentence(words):
    """Returns (text, punctuation). Capitalises, fixes 'i', adds . ? !"""
    if not words:
        return "", ""
    w = ["I" if x == "i" else x for x in words]
    w = [x.replace(" i ", " I ") for x in w]
    text = " ".join(w)
    text = text[0].upper() + text[1:]
    first = words[0].split()[0]
    is_q = (first in QUESTION and len(words) > 1) or words[-1] in {"how are you", "what is your name"}
    is_ex = (len(words) == 1 and words[0] in EXCLAIM) or words[-1] in {"help", "stop", "danger", "emergency"}
    punct = "?" if is_q else ("!" if is_ex else ".")
    return text, punct


class SentenceBuilder:
    def __init__(self, autocorrect=True):
        self.tokens = []
        self.current = ""
        self.autocorrect = autocorrect
        self.speak_id = 0
        self.word_id = 0
        self.last_word = ""
        self.sos_id = 0
        self.sos_active = False

    # --------------------------------------------------------------- input
    def finish_word(self):
        if not self.current:
            return
        w = self.current
        if self.autocorrect and w not in _VOCAB_SET and len(w) >= 3:
            m = difflib.get_close_matches(w, _VOCAB, n=1, cutoff=0.8)
            if m:
                w = m[0]
        self._push(w)
        self.current = ""

    def _push(self, w):
        self.tokens.append(w)
        self.word_id += 1
        self.last_word = w

    def add_label(self, label):
        """Feed a recognised label. Returns a short description or None."""
        up = label.upper()
        if up == "IDLE":
            return None
        if up == "SPACE":
            self.finish_word()
        elif up == "DELETE":
            if self.current:
                self.current = self.current[:-1]
            elif self.tokens:
                self.tokens.pop()
        elif up == "CLEAR":
            self.tokens, self.current = [], ""
        elif up == "SPEAK":
            self.finish_word()
            self.speak_id += 1
        elif up == "SOS":
            self.sos_id += 1
            self.sos_active = True
        elif len(label) == 1 and label.isalpha():
            self.current += label.lower()
        else:
            self.finish_word()
            self._push(label.replace("_", " ").lower())
        return label

    def accept(self, word):
        self.current = ""
        self._push(word)

    def action(self, name, word=None):
        if name == "accept" and word:
            self.accept(word)
        elif name in ("space", "delete", "clear", "speak"):
            self.add_label(name.upper())

    # -------------------------------------------------------------- output
    def suggestions(self, n=5):
        if self.current:
            pre = [w for w in _VOCAB if w.startswith(self.current) and w != self.current]
            return pre[:n]
        if self.tokens:
            last = self.tokens[-1]
            two = " ".join(self.tokens[-2:])
            return (BIGRAM.get(two) or BIGRAM.get(last) or [])[:n]
        return []

    def snapshot(self):
        words = list(self.tokens)
        text, punct = smooth_sentence(words)
        return {"words": words, "in_progress": self.current, "sentence": text,
                "punct": punct, "suggestions": self.suggestions(),
                "speak_id": self.speak_id, "word_id": self.word_id,
                "last_word": self.last_word}
