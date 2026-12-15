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
    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf)).pages)
    assert "Synthetic demonstration" in text
    assert "CareLink Comprehensive Medical Report" in text
    assert "Synthetic Patient" in text
