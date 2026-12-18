from app.services.specialties import SPECIALTIES, aliases_for, specialty_for


def test_catalog_is_stable_and_complete():
    assert len(SPECIALTIES) == 16
    assert [item.order for item in SPECIALTIES] == list(range(1, 17))
    assert len({item.slug for item in SPECIALTIES}) == len(SPECIALTIES)


def test_alias_mapping_is_case_insensitive_and_preserves_other():
    assert specialty_for("Heart Specialist").slug == "cardiology"
    assert specialty_for("Gynae").specialization == "Gynecology"
    assert specialty_for("unmapped synthetic specialty").slug == "other"
    assert "dermatology" in aliases_for("skin care")
