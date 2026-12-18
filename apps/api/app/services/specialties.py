"""Canonical doctor specialty catalog and compatibility mapping."""

import re
from dataclasses import dataclass

from sqlalchemy import func, or_


@dataclass(frozen=True)
class Specialty:
    slug: str
    name: str
    specialization: str
    description: str
    icon: str
    order: int
    aliases: tuple[str, ...] = ()


SPECIALTIES: tuple[Specialty, ...] = (
    Specialty(
        "cardiology",
        "Heart Care",
        "Cardiology",
        "Heart and cardiovascular care.",
        "heart",
        1,
        ("cardiologist", "heart specialist"),
    ),
    Specialty(
        "dermatology",
        "Skin Care",
        "Dermatology",
        "Skin, hair and nail care.",
        "skin",
        2,
        ("dermatologist", "skin specialist", "skin care"),
    ),
    Specialty(
        "neurology",
        "Brain & Nerves",
        "Neurology",
        "Brain, spine and nervous system care.",
        "brain",
        3,
        ("neurologist",),
    ),
    Specialty(
        "orthopedics",
        "Bones & Joints",
        "Orthopedics",
        "Bone, joint and musculoskeletal care.",
        "bone",
        4,
        ("orthopaedics", "orthopedic surgeon", "orthopedic specialist"),
    ),
    Specialty(
        "ophthalmology",
        "Eye Care",
        "Ophthalmology",
        "Eye and vision care.",
        "eye",
        5,
        ("ophthalmologist",),
    ),
    Specialty(
        "dentistry",
        "Dental Care",
        "Dentistry",
        "Oral and dental health care.",
        "tooth",
        6,
        ("dentist",),
    ),
    Specialty(
        "pediatrics",
        "Child Care",
        "Pediatrics",
        "Healthcare for children and adolescents.",
        "child",
        7,
        ("pediatrician",),
    ),
    Specialty(
        "gynecology",
        "Women's Health",
        "Gynecology",
        "Women's reproductive and hormonal health.",
        "women",
        8,
        ("gynaecology", "gynecologist", "gynae"),
    ),
    Specialty(
        "pulmonology",
        "Lung Care",
        "Pulmonology",
        "Lung and respiratory care.",
        "lungs",
        9,
        ("pulmonologist",),
    ),
    Specialty(
        "general-medicine",
        "General Medicine",
        "General Physician",
        "Everyday primary and preventive care.",
        "stethoscope",
        10,
        ("general practitioner", "gp", "general physician"),
    ),
    Specialty(
        "ent",
        "Ear, Nose & Throat",
        "ENT",
        "Ear, nose and throat care.",
        "ent",
        11,
        ("ent specialist", "otolaryngology"),
    ),
    Specialty(
        "endocrinology",
        "Diabetes & Hormones",
        "Endocrinology",
        "Diabetes, metabolism and hormone care.",
        "activity",
        12,
        ("endocrinologist",),
    ),
    Specialty(
        "psychiatry",
        "Mental Health",
        "Psychiatry",
        "Mental and behavioral health care.",
        "mind",
        13,
        ("psychiatrist",),
    ),
    Specialty(
        "radiology",
        "Radiology & Imaging",
        "Radiology",
        "Diagnostic imaging and interpretation.",
        "scan",
        14,
        ("radiologist",),
    ),
    Specialty(
        "nephrology",
        "Kidney Care",
        "Nephrology",
        "Kidney and renal health care.",
        "kidney",
        15,
        ("nephrologist",),
    ),
    Specialty(
        "other", "Other Specialists", "Other", "Other verified specialist care.", "medical", 16, ()
    ),
)

_BY_SLUG = {item.slug: item for item in SPECIALTIES}
_ALIASES = {
    re.sub(r"\s+", " ", value.strip().lower()): item
    for item in SPECIALTIES
    for value in (item.slug, item.name, item.specialization, *item.aliases)
}


def specialty_for(value: str | None) -> Specialty:
    normalized = re.sub(r"\s+", " ", (value or "").strip().lower())
    return _ALIASES.get(normalized, _BY_SLUG["other"])


def specialty_or_none(value: str | None) -> Specialty | None:
    if value is None or not value.strip():
        return None
    return specialty_for(value)


def aliases_for(value: str) -> tuple[str, ...]:
    normalized = re.sub(r"\s+", " ", value.strip().lower())
    item = _BY_SLUG.get(normalized) or _ALIASES.get(normalized)
    if item is None:
        return ()
    return tuple({item.slug.lower(), item.name.lower(), item.specialization.lower(), *item.aliases})


def all_aliases() -> tuple[str, ...]:
    return tuple(_ALIASES)


def other_specialty_filter(column):
    """SQL predicate matching the same Other mapping used by ``specialty_for``."""
    normalized = func.lower(func.trim(column))
    return or_(column.is_(None), func.trim(column) == "", ~normalized.in_(all_aliases()))


def is_known(value: str | None) -> bool:
    if value is None:
        return True
    normalized = re.sub(r"\s+", " ", value.strip().lower())
    return normalized in _ALIASES
