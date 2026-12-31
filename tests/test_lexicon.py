from brainrot import lexicon


def test_lexicon_loads_and_groups_senses():
    entries = lexicon.group(lexicon.load_senses())
    assert len(entries) > 250
    assert entries["no cap"].default.replacement == "honestly"
    assert entries["cap"].ambiguous
    assert entries["cap"].get("literal").replacement == "cap"


def test_every_ambiguous_term_has_examples_for_each_sense():
    entries = lexicon.group(lexicon.load_senses())
    examples = lexicon.load_sense_examples()
    labelled = {(t, s) for t, s, _ in examples}
    for term, entry in entries.items():
        if entry.ambiguous:
            for s in entry.senses:
                assert (term, s.sense) in labelled, f"no examples for {term}/{s.sense}"


def test_templates_compile():
    templates = lexicon.load_templates()
    assert templates
    t = next(t for t in templates if "tired af" in t.note)
    assert t.pattern.sub(t.replacement, "im tired af") == "im extremely tired"


def test_emoji_meanings():
    assert lexicon.load_emoji()["💀"] == "That's hilarious."
