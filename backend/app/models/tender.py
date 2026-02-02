import datetime
from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    DateTime,
    Text,
    Boolean,
    JSON,
    Enum as SAEnum,
)
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class TenderVerdict(str, enum.Enum):
    BID = "bid"
    NO_BID = "no-bid"
    REVIEW = "review"


class Tender(Base):
    __tablename__ = "tenders"

    id = Column(String, primary_key=True)  # Doffin notice ID
    title = Column(String, nullable=False)
    description = Column(Text, default="")
    buyer_name = Column(String, default="")
    buyer_org_id = Column(String, default="")
    publication_date = Column(DateTime, nullable=True)
    deadline = Column(DateTime, nullable=True)
    estimated_value = Column(Float, nullable=True)
    currency = Column(String, default="NOK")
    cpv_codes = Column(JSON, default=list)
    procedure_type = Column(String, default="")
    notice_type = Column(String, default="")

    # Location
    nuts_codes = Column(JSON, default=list)
    location_text = Column(String, default="")

    # Qualification requirements (Phase A)
    qualification_requirements = Column(JSON, default=dict)
    min_revenue_requirement = Column(Float, nullable=True)
    required_certifications = Column(JSON, default=list)
    in_house_requirement = Column(Boolean, default=False)
    kill_check_passed = Column(Boolean, nullable=True)
    kill_check_reasons = Column(JSON, default=list)

    # Award criteria (Phase B)
    award_criteria = Column(JSON, default=list)
    price_weight = Column(Float, nullable=True)
    quality_weight = Column(Float, nullable=True)
    environment_weight = Column(Float, nullable=True)
    green_rule_compliant = Column(Boolean, nullable=True)

    # Risk detection (Phase C)
    poison_pills = Column(JSON, default=list)
    golden_nuggets = Column(JSON, default=list)

    # Analysis results
    win_probability = Column(Integer, nullable=True)  # 1-100
    verdict = Column(SAEnum(TenderVerdict), nullable=True)
    strategy_angle = Column(Text, default="")
    qa_questions = Column(JSON, default=list)
    full_analysis = Column(Text, default="")

    # Metadata
    raw_xml = Column(Text, default="")
    source_url = Column(String, default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow
    )
    analyzed = Column(Boolean, default=False)
    notified = Column(Boolean, default=False)
