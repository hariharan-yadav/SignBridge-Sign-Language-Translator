"""Offline English -> Hindi / Marathi phrase & word translation (and the reverse)."""
import json
import re
from config import DATA_DIR

CUSTOM = DATA_DIR / "custom_translations.json"


class Translator:
    def __init__(self):
        self.reload()

    def reload(self):
        d = json.loads((DATA_DIR / "translations.json").read_text(encoding="utf-8"))
        if CUSTOM.exists():
            d.update(json.loads(CUSTOM.read_text(encoding="utf-8")))
        self.table = d
        self.rev = {lang: {} for lang in ("hi", "mr")}
        for en, tr in d.items():
            for lang in ("hi", "mr"):
                if tr.get(lang):
                    self.rev[lang].setdefault(self._clean(tr[lang]), en)

    @staticmethod
    def _clean(s):
        return re.sub(r"[?!.,।]", "", s).strip().lower()

    def add_custom(self, label, hi="", mr=""):
        d = json.loads(CUSTOM.read_text(encoding="utf-8")) if CUSTOM.exists() else {}
        label = label.lower()
        d[label] = {"en": label, "hi": hi or label, "mr": mr or label}
        CUSTOM.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        self.reload()

    def _greedy(self, words, lookup, maxn=5):
        out, i = [], 0
        while i < len(words):
            for n in range(min(maxn, len(words) - i), 0, -1):
                key = " ".join(words[i:i + n])
                hit = lookup(key)
                if hit is not None:
                    out.append(hit)
                    i += n
                    break
            else:
                out.append(words[i])
                i += 1
        return out

    def translate(self, words, lang):
        """words: list of English tokens (may be multi-word phrases)."""
        if lang == "en" or not words:
            return " ".join(words)
        flat = " ".join(words).split()
        look = lambda k: (self.table[k][lang] if k in self.table else None)
        return " ".join(self._greedy(flat, look))

    def to_english(self, text, lang):
        """Spoken Hindi/Marathi (or English) text -> list of English words/phrases."""
        words = self._clean(text).split()
        if lang == "en":
            return self._greedy(words, lambda k: k if k in self.table else None)
        look = lambda k: self.rev[lang].get(k)
        return self._greedy(words, look)
