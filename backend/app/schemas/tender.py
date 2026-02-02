from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional


class AwardCriterion(BaseModel):
    name: str
    weight: float
    description: str = ""


class PoisonPill(BaseModel):
    description: str
    severity: str = "medium"  # low, medium, high
    detail: str = ""


class GoldenNugget(BaseModel):
    description: str
    advantage_type: str = ""  # innovation, quality, experience
    detail: str = ""


class KillCheckResult(BaseModel):
    passed: bool
    reasons: list[str] = []
    revenue_ok: Optional[bool] = None
    certifications_ok: Optional[bool] = None
    location_ok: Optional[bool] = None


class ScoringResult(BaseModel):
    price_weight: Optional[float] = None
    quality_weight: Optional[float] = None
    environment_weight: Optional[float] = None
    green_rule_compliant: Optional[bool] = None
    criteria: list[AwardCriterion] = []


class RiskResult(BaseModel):
    poison_pills: list[PoisonPill] = []
    golden_nuggets: list[GoldenNugget] = []


class AnalysisResult(BaseModel):
    win_probability: int  # 1-100
    verdict: str  # "bid", "no-bid", "review"
    strategy_angle: str
    qa_questions: list[str]
    full_analysis: str
    kill_check: KillCheckResult
    scoring: ScoringResult
    risk: RiskResult


class TenderSummary(BaseModel):
    id: str
    title: str
    buyer_name: str
    deadline: Optional[datetime] = None
    estimated_value: Optional[float] = None
    currency: str = "NOK"
    win_probability: Optional[int] = None
    verdict: Optional[str] = None
    cpv_codes: list[str] = []
    analyzed: bool = False
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class TenderDetail(TenderSummary):
    description: str = ""
    buyer_org_id: str = ""
    publication_date: Optional[datetime] = None
    procedure_type: str = ""
    notice_type: str = ""
    location_text: str = ""
    nuts_codes: list[str] = []

    # Kill-Check
    kill_check_passed: Optional[bool] = None
    kill_check_reasons: list[str] = []
    min_revenue_requirement: Optional[float] = None
    required_certifications: list[str] = []
    in_house_requirement: bool = False

    # Award criteria
    award_criteria: list[dict] = []
    price_weight: Optional[float] = None
    quality_weight: Optional[float] = None
    environment_weight: Optional[float] = None
    green_rule_compliant: Optional[bool] = None

    # Risk
    poison_pills: list[dict] = []
    golden_nuggets: list[dict] = []

    # Analysis
    strategy_angle: str = ""
    qa_questions: list[str] = []
    full_analysis: str = ""

    source_url: str = ""
    updated_at: Optional[datetime] = None


class TenderListResponse(BaseModel):
    tenders: list[TenderSummary]
    total: int
    page: int
    per_page: int


class PollStatusResponse(BaseModel):
    last_poll: Optional[datetime] = None
    next_poll: Optional[datetime] = None
    total_tenders: int = 0
    new_since_last_poll: int = 0
    status: str = "idle"
