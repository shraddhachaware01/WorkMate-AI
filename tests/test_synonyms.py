"""Query synonym expansion: employee wording vs policy wording."""
from app.ai.rag import generator
from app.ai.rag.embeddings import query_concepts, query_terms
from app.database.session import SessionLocal


def test_concepts_expand():
    assert {"wfh", "work", "home", "remote"} in query_concepts("Can I WFH?")
    assert "reimburs" in query_terms("How much can I claim for a hotel?")
    # unknown words stay singletons, nothing invented
    assert query_concepts("zebra") == [{"zebra"}]


def answer(question):
    with SessionLocal() as db:
        return generator.answer(db, question)


def test_wfh_abbreviation_answers():
    result = answer("Can I WFH?")
    # title-level here; citing the Eligibility section (with the 2-days fact)
    # is the wrong-section fix, tested separately
    assert result["citations"][0]["title"] == "Work From Home Policy"


def test_appraisal_synonym_answers():
    result = answer("When is my appraisal?")
    assert result["citations"][0]["title"] == "Performance Review Policy"
    assert "April and October" in result["answer"]


def test_hotel_claim_cross_section_answers():
    result = answer("How much can I claim for a hotel?")
    assert result["citations"][0]["title"] == "Expense Policy"
    assert result["citations"][0]["section"] == "Travel"
    assert "4000 INR" in result["answer"]
