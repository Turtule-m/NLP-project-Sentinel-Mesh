"""Text preparation, in two steps.

clean()      hides private details behind tags. Its output is what leaves a node.
normalise()  makes different spellings look the same. Its output is what specialists read.

They are separate because normalising erases hidden characters, and a specialist
such as HiddenText needs to see them.
"""
import csv
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent

# Characters that take no space on screen: zero-width, direction marks, "tag" characters.
INVISIBLE = "\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff\U000e0000-\U000e007f"
TAG = re.compile(r"(<[A-Z]+>)")

# ---------------------------------------------------------------- 1. clean

FIRST_NAMES = "|".join((HERE / "names.txt").read_text(encoding="utf-8").split())

# Applied to every case, in this order. The tags of the case file come after <EMAIL>.
TAGS_BEFORE = {
    "<EMAIL>": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "<LINK>": r"(?:https?://|www\.)\S+"
              r"|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|dz|fr|info|me|ly|xyz|top|site|online|shop|app)\b(?:/\S*)?",
}
TAGS_AFTER = {
    "<PHONE>": r"(?<!\w)(?:(?:\+|00)213[ .-]?|0)[2-7](?:[ .-]?\d){7,8}(?!\d)",
    "<NUMBER>": r"(?<!\w)\d(?:[ .-]?\d){7,}(?!\w)",  # account or card number
}
# A name follows a title, or is in the list of common first names (names.txt).
TITLE = re.compile(r"\b((?:Mr|Mme|Mlle|Monsieur|Madame)\.?\s+)[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)?"
                   r"|\b((?:السيد|السيدة|الأستاذ|الأستاذة)\s+)[\u0621-\u064a]+")
NAME = re.compile(rf"\b(?i:{FIRST_NAMES})\b(?:\s+[A-Z][\w'-]+)?")


def clean(text, case_tags=None):
    """Replace private details with tags such as <AMOUNT>."""
    # Arabic digits -> 0-9, and no hidden characters between two digits,
    # otherwise a phone number could slip through.
    text = "".join(str(unicodedata.digit(c)) if c.isdecimal() else c for c in text)
    text = re.sub(rf"(?<=\d)[{INVISIBLE}]+(?=\d)", "", text)
    for tag, pattern in {**TAGS_BEFORE, **(case_tags or {}), **TAGS_AFTER}.items():
        text = re.sub(pattern, tag, text, flags=re.IGNORECASE)
    text = TITLE.sub(lambda m: (m[1] or m[2]) + "<NAME>", text)
    return NAME.sub("<NAME>", text)


# ---------------------------------------------------------------- 2. normalise

def fold(text):
    """One form per letter: é -> e, أ إ آ -> ا, ة -> ه, ى -> ي. Drops vowel marks."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text.translate(str.maketrans({"ى": "ي", "ة": "ه", "ـ": None, "ڨ": "ق", "گ": "ق"}))


def normalise(text):
    text = re.sub(f"[{INVISIBLE}]", "", text)
    parts = TAG.split(text)  # odd positions are tags: leave them alone
    for i in range(0, len(parts), 2):
        part = fold(parts[i]).lower()
        part = re.sub(r"([^\W\d_])\1{2,}", r"\1", part)  # bzaaaaf -> bzaf
        parts[i] = re.sub(r"[a-z0-9']+", lambda m: arabizi_word(m[0]), part)
    return " ".join("".join(parts).split())


# ---------------------------------------------------------------- Arabizi

with open(HERE / "arabizi.csv", encoding="utf-8", newline="") as f:
    WORDS = {row["arabizi"]: fold(row["arabic"]) for row in csv.DictReader(f)}

# Digit used as a letter: inside a word (ab3at) or at its start (3lik), ...
DIGIT_LETTER = re.compile(r"[a-z']*[a-z][23579]+[a-z][a-z23579']*|[3579][a-z][a-z23579']+")
# ... but not 3eme, 5min, 9th.
UNIT = re.compile(r"\d+(?:st|nd|rd|th|e?me|h|min|mn|sec|mois|jours?|ans?|fois|heures?|da|dzd|"
                  r"km|kg|cm|mm|gb|mb|go|mo|am|pm|days?|years?|hours?|x)")
LETTERS = {
    "ch": "ش", "sh": "ش", "kh": "خ", "gh": "غ", "th": "ث", "dh": "ض", "ou": "و", "oo": "و", "aa": "ا",
    "a": "", "b": "ب", "c": "ك", "d": "د", "e": "", "f": "ف", "g": "ق", "h": "ه", "i": "ي", "j": "ج",
    "k": "ك", "l": "ل", "m": "م", "n": "ن", "o": "و", "p": "ب", "q": "ق", "r": "ر", "s": "س", "t": "ت",
    "u": "و", "v": "ف", "w": "و", "x": "كس", "y": "ي", "z": "ز", "'": "",
    "2": "ا", "3": "ع", "5": "خ", "7": "ح", "9": "ق",
}


def arabizi_word(word):
    """Convert one word if it is clearly Arabizi. French and English words stay as they are."""
    if word in WORDS:
        return WORDS[word]
    if UNIT.fullmatch(word) or not DIGIT_LETTER.fullmatch(word):
        return word
    # Short vowels are not written in Arabic, except "a" at the start or the end.
    start = "ا" if word[0] == "a" else ""
    end = "ا" if word[-1] == "a" else ""
    return start + re.sub("[cskgtd]h|ou|oo|aa|.", lambda m: LETTERS[m[0]], word) + end
