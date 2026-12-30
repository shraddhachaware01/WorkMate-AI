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
    assert result["citations"][0]["title"] == "Work From Home Policy"
    assert result["citations"][0]["section"] == "Eligibility"
    assert "2 days per week" in result["answer"]


def test_appraisal_synonym_answers():
    result = answer("When is my appraisal?")
    assert result["citations"][0]["title"] == "Performance Review Policy"
    assert "April and October" in result["answer"]


def test_hotel_claim_cross_section_answers():
    result = answer("How much can I claim for a hotel?")
    assert result["citations"][0]["title"] == "Expense Policy"
    assert result["citations"][0]["section"] == "Travel"
    assert "4000 INR" in result["answer"]


def test_entitlement_question_cites_allocation_section():
    result = answer("How many casual leave days does every employee receive per calendar year?")
    assert result["citations"][0]["title"] == "Leave Policy"
    assert result["citations"][0]["section"] == "Leave types and allocation"
    assert "8 days of casual leave" in result["answer"]


def test_other_company_question_refused():
    result = answer("How many casual leave days do employees get at Google?")
    assert not result["citations"]


def test_impossible_location_refused():
    result = answer("Can I work from home on the moon?")
    assert not result["citations"]


def test_technova_and_month_names_not_blocked():
    assert answer("How many public holidays does TechNova give?")["citations"]
    assert answer("In which months are performance reviews held, April or October?")["citations"]
