from app.routers.previsit import _parse_summary


def test_previsit_accepts_fenced_json_and_simple_sections():
    summary = _parse_summary('```json\n{"allergies":["latex"],"conditions":[],"sources":[]}\n```')
    assert summary.allergies == ["latex"]


def test_previsit_defaults_missing_sections_to_empty_values():
    summary = _parse_summary('{"patient_overview":"not recorded"}')
    assert summary.patient_overview == "not recorded"
    assert summary.medications == []
