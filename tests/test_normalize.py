from brainrot import normalize


def test_squash_variants():
    assert normalize.squash_variants("brooooo") == ["brooooo", "broo", "bro"]
    assert normalize.squash_variants("good") == ["good"]


def test_pull_emoji_keeps_known_in_order():
    known = {"💀": "That's hilarious.", "🔥": "That's amazing."}
    c = normalize.clean("bro fell 🔥😀 💀", known)
    assert c.text == "bro fell"
    assert c.emoji == ["🔥", "💀"]


def test_straighten_quotes():
    assert normalize.straighten("it\u2019s giving") == "it's giving"
