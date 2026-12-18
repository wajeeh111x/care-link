from pydantic import BaseModel, ConfigDict


class SpecialtyCategory(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    specialization: str
    slug: str
    description: str
    icon: str
    verified_doctor_count: int
    active: bool
    display_order: int

