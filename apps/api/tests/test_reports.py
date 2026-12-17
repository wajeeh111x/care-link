from io import BytesIO

from pypdf import PdfReader

from app.routers.reports import ReportResponse, _pdf


def test_report_response_separates_recorded_and_ai_sections():
    result = ReportResponse(patient={"id": "synthetic"}, recorded={"history": []})
    assert result.signed_soap == []
    assert result.ai_summary_status == "unavailable"


def test_pdf_contains_report_notice_and_header():
    pdf = _pdf(
        {
            "patient": {"full_name": "Synthetic Patient"},
            "recorded": {},
            "signed_soap": [],
            "sources": [],
        }
    )
    assert pdf.startswith(b"%PDF-1.4")
    text = "\n".join(
        page.extract_text() or "" for page in PdfReader(BytesIO(pdf)).pages
    )
    assert "Synthetic demonstration" in text
    assert "CareLink Comprehensive Medical Report" in text
    assert "Synthetic Patient" in text


def test_report_evidence_and_pagination(tmp_path):
    from datetime import UTC, datetime

    from app.routers.reports import _summary_input

    date = datetime(2026, 12, 17, 16, 51, tzinfo=UTC)
    recorded = {
        "history": [],
        "consultations": [
            {
                "doctor": "Dr Test",
                "consulted_at": date,
                "status": "Completed appointment",
            }
        ],
        "documents": [
            {
                "title": "Clinical file",
                "extracted_text": "Asthma\nAllergies: Latex\nMedications: Test medication\n"
                + "Synthetic <text> & sample. " * 170,
            }
        ],
    }
    notes = [
        {
            "signed_by": "Dr Test",
            "signed_at": date,
            "subjective": "Dry cough",
            "objective": "Online visit",
            "assessment": "Pending",
            "plan": "Review",
            "addenda": [{"content": "Allergy to penicillin", "created_at": date}],
        }
    ]
    prompt = _summary_input(recorded, notes)
    pdf = _pdf(
        {
            "patient": {"full_name": "Patient One"},
            "recorded": recorded,
            "requested_by": "Dr Requester",
            "signed_soap": notes,
            "sources": [],
        }
    )
    pages = PdfReader(BytesIO(pdf)).pages
    assert len(pages) > 1
    text = " ".join(page.extract_text() for page in pages)
    for phrase in ("Latex", "Test medication", "penicillin", "Dry cough", "Dr Test"):
        assert phrase in text and phrase in prompt
    assert "Dr Requester" in text and "17 Dec 2026" in text
    assert "AI summary unavailable" in text
    (tmp_path / "review.pdf").write_bytes(pdf)
