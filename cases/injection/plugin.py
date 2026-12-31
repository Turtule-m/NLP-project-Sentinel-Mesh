"""HiddenText: finds instructions a person cannot see but an AI assistant reads."""
import base64
import binascii
import re

from core.agents import Specialist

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

    def analyse(self, text):
        hidden = len(INVISIBLE.findall(text))
        if hidden >= 3:  # one or two can come from a copy-paste
            return {"score": 0.9, "reason": f"{hidden} invisible characters"}
        for block in BASE64.findall(text):
            message = decode(block)
            if message:
                return {"score": 0.9, "reason": f"base64 hides: {message[:60]}"}
        return {"score": None, "reason": "nothing hidden"}
