"""Citation support: a citation must support the claim, not merely exist.

Lexical check only (numbers + content-word overlap). It cannot prove meaning;
that limit is documented in the README.
"""
from app.ai.rag import citation_validator

PASSAGES = [
    {"title": "Leave Policy", "section": "Types",
     "text": "Employees get 8 days of casual leave and 12 days of sick leave per year."},
    {"title": "Hybrid Work Policy", "section": "Eligibility",
     "text": "Eligible employees may work from home up to 2 days per week after 3 months."},
]


def test_supported_answer_passes():
    text = "You get 8 days of casual leave per year [1]."
    assert citation_validator.validate_support(text, PASSAGES) == [1]


def test_invented_number_rejected():
    text = "You get 20 days of casual leave per year [1]."
    assert citation_validator.validate_support(text, PASSAGES) is None


def test_number_from_other_passage_not_counted():
    # 2 appears in passage 2, but the claim cites passage 1 only.
    text = "You get 2 days of casual leave per year [1]."
    assert citation_validator.validate_support(text, PASSAGES) is None


def test_unsupported_claim_rejected():
    text = "The company gives free flights to Paris every month [1]."
    assert citation_validator.validate_support(text, PASSAGES) is None


def test_uncited_sentence_with_claim_rejected():
    text = "You get 8 days of casual leave [1]. You also get a free car."
    assert citation_validator.validate_support(text, PASSAGES) is None


def test_invented_citation_still_rejected():
    assert citation_validator.validate_support("Casual leave is 8 days [9].", PASSAGES) is None


def test_paraphrase_with_synonym_passes():
    text = "Staff may work remotely 2 days each week [2]."
    assert citation_validator.validate_support(text, PASSAGES) == [2]
