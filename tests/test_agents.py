from cases.scam.plugin import Payment
from core.agents import Memory, Rules, TextModel

TRAIN = [{"text": "payez les frais du colis", "label": "attack"}, {"text": "on mange ensemble demain", "label": "safe"}]


def test_text_model_abstains_without_both_classes():
    assert TextModel({"name": "t"}, TRAIN[:1]).analyse("x")["score"] is None
    model = TextModel({"name": "t"}, TRAIN)
    assert model.analyse(TRAIN[0]["text"])["score"] > model.analyse(TRAIN[1]["text"])["score"]


def test_memory_abstains_until_it_knows_the_attack():
    memory = Memory({"name": "m", "match_at": 0.45}, TRAIN)
    assert memory.analyse("gagnez un telephone gratuit")["score"] is None
    memory.learn("gagnez un telephone gratuit maintenant")
    assert memory.analyse("gagnez un telephone gratuit")["score"] == 1.0


def test_rules_count_matches():
    rules = Rules({"name": "r", "patterns": {"link": "<LINK>", "hurry": "أسرع"}}, [])
    assert rules.analyse("salut")["score"] is None
    assert rules.analyse("<LINK>")["score"] == 0.5
    assert rules.analyse("اسرع <LINK>")["score"] == 1.0  # أ in the pattern, ا in the normalised text


def test_payment_needs_money_and_action():
    payment = Payment({"name": "p"}, [])
    assert payment.analyse("envoyez <AMOUNT>")["score"] == 0.9
    assert payment.analyse("ca coute <AMOUNT>")["score"] is None
    assert payment.analyse("envoyez le cours")["score"] is None
