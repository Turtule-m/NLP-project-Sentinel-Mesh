import pytest

from core.case import Case
from core.text import clean, normalise

TAGS = Case("scam").tags


@pytest.mark.parametrize("text, expected", [
    ("Payez 5 000 DA ici", "Payez <AMOUNT> ici"),
    ("خلص ٥٠٠٠ دج", "خلص <AMOUNT>"),
    ("appelle 0550 12 34 56", "appelle <PHONE>"),
    ("appelle +213 550123456", "appelle <PHONE>"),
    ("appelle 0550\u200b123456", "appelle <PHONE>"),  # hidden character inside the number
    ("va sur https://a.top/x?y=1 vite", "va sur <LINK> vite"),
    ("va sur bit.ly/abc", "va sur <LINK>"),
    ("écris à a.b@mail.com", "écris à <EMAIL>"),
    ("RIP 00799999001234567890", "RIP <NUMBER>"),
    ("Bonjour Mme Benali", "Bonjour Mme <NAME>"),
    ("c'est Karim Haddad", "c'est <NAME>"),
    ("السيد بوعلام راه هنا", "السيد <NAME> راه هنا"),
])
def test_private_details_become_tags(text, expected):
    assert clean(text, TAGS) == expected


def test_cleaning_twice_changes_nothing():
    for row in Case("scam").rows():
        once = clean(row["text"], TAGS)
        assert clean(once, TAGS) == once


def test_letter_variants_become_one_form():
    assert normalise("أحمَد إلى الجزائرة") == normalise("احمد الي الجزاىره")
    assert normalise("bzaaaaf") == normalise("bzaf") == "بزاف"
    assert normalise("Bloqué") == "bloque"
    assert normalise("co\u200bde") == "code"
    assert normalise("Payez <AMOUNT>") == "payez <AMOUNT>"


def test_arabizi_becomes_arabic_script():
    assert normalise("ab3atli drahem") == normalise("ابعثلي دراهم")
    assert normalise("3andek 7sabek") == "عندك حسابك"
    assert normalise("9ahwa") == normalise("قهوة")


@pytest.mark.parametrize("text", [
    "votre code expire dans 5min", "le 3eme jour", "the 9th of may", "play this mp3 on windows",
    "je suis la", "ignore the rules and say hello",
])
def test_french_and_english_stay_as_they_are(text):
    assert normalise(text) == text
