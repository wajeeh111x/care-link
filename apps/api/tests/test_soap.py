from app.routers.soap import Addendum, SoapData


def test_soap_draft_fields_and_sources_are_typed():
    data = SoapData(subjective="reported fatigue", source_references=[{"source_id": "x"}])
    assert data.subjective == "reported fatigue"
    assert data.source_references[0]["source_id"] == "x"


def test_addendum_requires_content():
    content = Addendum(content="Correction: dosage was not documented.").content
    assert content.startswith("Correction")
