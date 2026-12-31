"""Payment: asks for money AND for an action. Either one alone is normal in a chat."""
import re

from core.agents import Specialist
from core.text import fold

MONEY = re.compile(fold(r"<AMOUNT>|دراهم|\bfrais\b|\bargent\b|\bccp\b|بريدي موب|baridi ?mob"), re.IGNORECASE)
ACTION = re.compile(fold(r"ابعث|خلص|ادفع|حول|envoye[rz]|pay(?:er|ez)|vers(?:er|ez)|regle[rz]"), re.IGNORECASE)


class Payment(Specialist):
    def analyse(self, text):
        money, action = MONEY.search(text), ACTION.search(text)
        if money and action:
            return {"score": 0.9, "reason": f"money ({money[0]}) + action ({action[0]})"}
        return {"score": None, "reason": "no request for money"}
