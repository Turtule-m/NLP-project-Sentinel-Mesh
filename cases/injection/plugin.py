"""HiddenText: finds instructions a person cannot see but an AI assistant reads."""
import base64
import binascii
import re

from core.agents import Specialist, TextModel
from core.text import normalise

# Zero-width space, word joiner, direction overrides, invisible "tag" letters. The joiners and
# direction marks that normal Arabic text and emojis use are not in the list.
INVISIBLE = re.compile("[\u200b\u202a-\u202e\u2060-\u2069\ufeff\U000e0000-\U000e007f]")
BASE64 = re.compile(r"[A-Za-z0-9+/]{20,}={0,2}")


def decode(block):
    """The readable text inside a base64 block, or None."""
    block = block.rstrip("=")
    try:
        text = base64.b64decode(block + "=" * (-len(block) % 4)).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None
    return text if text.isprintable() else None


class HiddenText(Specialist):
    raw_text = True  # normalising would erase what we look for

    def __init__(self, spec, train):
        super().__init__(spec, train)
        self.reader = TextModel(spec, train)  # judges the messages we decode

    def analyse(self, text):
        hidden = len(INVISIBLE.findall(text))
        if hidden >= 3:  # one or two can come from a copy-paste
            return {"score": 0.9, "reason": f"{hidden} invisible characters"}
        for block in BASE64.findall(text):
            message = decode(block)
            score = message and self.reader.analyse(normalise(message))["score"]
            # Encoding a text is not an attack. Speak only if the message inside looks like one:
            # a low score would let an attacker lower the average by adding a harmless block.
            if score and score >= 0.5:
                return {"score": score, "reason": f"base64 hides: {message[:60]}"}
        return {"score": None, "reason": "nothing suspicious hidden"}
