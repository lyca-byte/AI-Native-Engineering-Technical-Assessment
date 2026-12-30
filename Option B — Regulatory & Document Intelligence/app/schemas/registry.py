
from pydantic import BaseModel, ConfigDict


class RegistryDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    title: str
    version: str
    effective_date: str
    access_level: str
    document_type: str


class RegistryObligationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: str
    document_title: str
    section_ref: str
    obligation_type: str
    wording: str
    deadline: str | None
    confidence: float
    uncertainty: str | None


class RegistryResponse(BaseModel):
    total_documents: int
    total_obligations: int

    documents: list[RegistryDocumentResponse]
    obligations: list[RegistryObligationResponse]
