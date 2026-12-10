"""Data shapes shared by every stage. The EvidenceStore mirrors contracts/evidence-store.schema.json."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class Incident(BaseModel):
    date: str
    type: str
    description: str


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    incident: Incident
    estimated_amount_eur: float
    attachments: list[str] = []
    reported_by: str | None = None


class Policy(BaseModel):
    policy_id: str
    product: str
    effective_from: str
    effective_to: str
    coverage: list[str]
    deductible_eur: float


class Evidence(BaseModel):
    evidence_id: str
    source_type: Literal["form", "image", "pdf", "audio", "contract"]
    source_ref: str | None = None
    claim: str
    confidence: float = Field(ge=0, le=1)
    attributes: dict[str, Any] = {}


class Fraud(BaseModel):
    score: float = Field(ge=0, le=1)
    signals: list[str] = []


class Consistency(BaseModel):
    status: Literal["consistent", "ambiguous", "inconsistent"]
    issues: list[str] = []


class EvidenceStore(BaseModel):
    claim_id: str
    domain: Literal["auto"] = "auto"
    evidences: list[Evidence]
    fraud: Fraud
    consistency: Consistency

    def get(self, evidence_id: str) -> Evidence | None:
        return next((e for e in self.evidences if e.evidence_id == evidence_id), None)


ErrorState = Literal[
    "invalid_input",
    "low_quality",
    "extraction_failed",
    "citation_invalid",
    "needs_human_review",
]


class Decision(BaseModel):
    claim_id: str
    decision: Literal["covered", "not_covered", "undetermined"]
    route: Literal["automatic", "human_review", "fraud_review"]
    fraud_score: float | None
    fraud_risk: Literal["low", "medium", "high", "unknown"]
    fraud_signals: list[str] = []
    eligible_amount_eur: float | None = None
    citations: list[str] = []
    confidence: float = Field(ge=0, le=1)
    needs_human_review: bool
    explanation: str
    error_state: ErrorState | None = None
