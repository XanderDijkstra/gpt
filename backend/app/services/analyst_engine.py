"""The Doffin Analyst Logic Engine.

Implements the three-phase analysis:
  Phase A: Kill-Check (Disqualifiers)
  Phase B: Scoring Matrix (Award criteria weighting)
  Phase C: Risk Detection (Poison Pills & Golden Nuggets)
"""

import logging
import re
from typing import Optional

from app.core.config import AgencyProfile, settings
from app.parsers.eforms_parser import ParsedNotice
from app.schemas.tender import (
    AwardCriterion,
    GoldenNugget,
    KillCheckResult,
    PoisonPill,
    RiskResult,
    ScoringResult,
)

logger = logging.getLogger(__name__)

# FOA § 7-9 requires minimum 30% weight on environment/climate criteria
GREEN_RULE_MIN_WEIGHT = 30.0


def run_kill_check(
    notice: ParsedNotice, agency: AgencyProfile | None = None
) -> KillCheckResult:
    """Phase A: Check if the agency meets mandatory qualification requirements.

    Scans for:
    - Minimum revenue (omsætning) requirements
    - Required certifications (ISO, etc.)
    - In-house / location requirements
    """
    if agency is None:
        agency = settings.agency_profile

    reasons: list[str] = []
    revenue_ok: Optional[bool] = None
    certifications_ok: Optional[bool] = None
    location_ok: Optional[bool] = None

    # Revenue check
    if notice.min_revenue_requirement is not None:
        revenue_ok = agency.annual_revenue >= notice.min_revenue_requirement
        if not revenue_ok:
            reasons.append(
                f"Revenue requirement not met: need {notice.min_revenue_requirement:,.0f}, "
                f"have {agency.annual_revenue:,.0f}"
            )

    # Certifications check
    if notice.required_certifications:
        agency_certs_upper = {c.upper().replace(" ", "") for c in agency.certifications}
        missing = []
        for req in notice.required_certifications:
            req_normalized = req.upper().replace(" ", "")
            # Partial match: ISO27001 matches ISO 27001
            if not any(req_normalized in ac or ac in req_normalized for ac in agency_certs_upper):
                missing.append(req)
        certifications_ok = len(missing) == 0
        if not certifications_ok:
            reasons.append(f"Missing certifications: {', '.join(missing)}")

    # In-house / location check
    if notice.in_house_requirement:
        if notice.location_text:
            location_ok = (
                agency.location.lower() in notice.location_text.lower()
                or notice.location_text.lower() in agency.location.lower()
            )
            if not location_ok:
                reasons.append(
                    f"In-house/location requirement: tender requires {notice.location_text}, "
                    f"agency is in {agency.location}"
                )
        else:
            location_ok = None  # Can't determine

    # Also scan full text for additional disqualifiers
    full_lower = notice.full_text.lower()
    _check_text_disqualifiers(full_lower, agency, reasons)

    passed = len(reasons) == 0

    return KillCheckResult(
        passed=passed,
        reasons=reasons,
        revenue_ok=revenue_ok,
        certifications_ok=certifications_ok,
        location_ok=location_ok,
    )


def _check_text_disqualifiers(
    text: str, agency: AgencyProfile, reasons: list[str]
):
    """Scan full notice text for additional disqualifying patterns."""
    # Check for minimum employee requirements
    emp_match = re.search(
        r"(?:minimum|minst)\s+(\d+)\s+(?:ansatte|employees|årsverk|FTE)",
        text,
        re.IGNORECASE,
    )
    if emp_match:
        required = int(emp_match.group(1))
        if agency.employee_count < required:
            reasons.append(
                f"Minimum employee requirement: need {required}, have {agency.employee_count}"
            )

    # Check for framework agreement exclusivity signals
    if any(
        phrase in text
        for phrase in [
            "eksisterende rammeavtale",
            "existing framework",
            "kun for",
            "only for members",
        ]
    ):
        reasons.append("Possible restricted to existing framework agreement members")


def run_scoring_matrix(notice: ParsedNotice) -> ScoringResult:
    """Phase B: Extract and analyze award criteria weightings.

    Specifically identifies the 30% Green Rule (FOA § 7-9).
    """
    criteria = []
    for c in notice.award_criteria:
        criteria.append(
            AwardCriterion(
                name=c.get("name", ""),
                weight=c.get("weight") or 0.0,
                description=c.get("description", ""),
            )
        )

    # Determine green rule compliance
    env_weight = notice.environment_weight
    green_compliant = None
    if env_weight is not None:
        green_compliant = env_weight >= GREEN_RULE_MIN_WEIGHT

    # If no criteria parsed, try to extract from full text
    if not criteria:
        criteria = _extract_criteria_from_text(notice.full_text)

    return ScoringResult(
        price_weight=notice.price_weight,
        quality_weight=notice.quality_weight,
        environment_weight=notice.environment_weight,
        green_rule_compliant=green_compliant,
        criteria=criteria,
    )


def _extract_criteria_from_text(text: str) -> list[AwardCriterion]:
    """Fallback: try to extract award criteria from unstructured text."""
    criteria = []
    # Pattern: "Criterion name: XX%" or "Criterion name (XX%)"
    pattern = r"(?:^|\n)\s*[-•]?\s*([^:\n]{3,50})\s*[:(-]\s*(\d{1,3})\s*%"
    for match in re.finditer(pattern, text, re.IGNORECASE):
        name = match.group(1).strip()
        weight = float(match.group(2))
        if 0 < weight <= 100:
            criteria.append(AwardCriterion(name=name, weight=weight))
    return criteria


def run_risk_detection(notice: ParsedNotice) -> RiskResult:
    """Phase C: Identify Poison Pills and Golden Nuggets.

    Poison Pills: Vague requirements or technology-specific locks that
    favor an incumbent.

    Golden Nuggets: Where high quality/innovation weighting gives an
    edge over low-cost competitors.
    """
    poison_pills = _detect_poison_pills(notice)
    golden_nuggets = _detect_golden_nuggets(notice)

    return RiskResult(
        poison_pills=poison_pills,
        golden_nuggets=golden_nuggets,
    )


def _detect_poison_pills(notice: ParsedNotice) -> list[PoisonPill]:
    """Scan for red-flag patterns that indicate incumbent advantage."""
    pills: list[PoisonPill] = []
    text = notice.full_text.lower()

    # Proprietary technology locks
    proprietary_patterns = [
        (r"(?:kjennskap til|knowledge of|erfaring med)\s+(?:\w+\s+){0,3}(?:system|platform|løsning)",
         "Requires knowledge of specific existing system — may favor incumbent"),
        (r"(?:SAP|Oracle|Microsoft Dynamics|Visma|Unit4|TietoEVRY)\s+(?:erfaring|experience|kompetanse)",
         "Named proprietary technology requirement"),
        (r"eksisterende\s+(?:system|løsning|plattform|infrastruktur)",
         "References existing system/platform — potential incumbent lock-in"),
    ]
    for pattern, desc in proprietary_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            pills.append(PoisonPill(
                description=desc,
                severity="high",
                detail=f"Pattern detected: {pattern[:60]}",
            ))

    # Vague or unmeasurable requirements
    vague_patterns = [
        (r"(?:god|good|høy|high)\s+(?:kvalitet|quality|forståelse|understanding)",
         "Vague quality requirement — difficult to evaluate objectively"),
        (r"(?:etter\s+nærmere\s+avtale|to be agreed|as needed|ved behov)",
         "Open-ended scope — risk of scope creep"),
        (r"(?:tilstrekkelig|sufficient|adequate)\s+(?:kapasitet|capacity|kompetanse)",
         "Subjective capacity requirement — unclear threshold"),
    ]
    for pattern, desc in vague_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            pills.append(PoisonPill(
                description=desc,
                severity="medium",
                detail=f"Pattern detected: {pattern[:60]}",
            ))

    # Unreasonably short timeline
    deadline_patterns = [
        (r"(?:frist|deadline|leveringsdato).*?(\d{1,2})\s*(?:dager|days|uker|weeks)",
         "Short delivery timeline detected"),
    ]
    for pattern, desc in deadline_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            num = int(match.group(1))
            if num <= 14:
                pills.append(PoisonPill(
                    description=f"{desc}: {num} days/weeks — may favor prepared incumbent",
                    severity="medium",
                    detail=match.group(0)[:100],
                ))

    return pills


def _detect_golden_nuggets(notice: ParsedNotice) -> list[GoldenNugget]:
    """Scan for positive signals that give our agency an edge."""
    nuggets: list[GoldenNugget] = []
    text = notice.full_text.lower()

    # High quality/innovation weighting
    if notice.quality_weight and notice.quality_weight >= 40:
        nuggets.append(GoldenNugget(
            description=f"Quality weighted at {notice.quality_weight}% — favors quality over price",
            advantage_type="quality",
            detail="High quality weight disadvantages lowest-price competitors",
        ))

    if notice.environment_weight and notice.environment_weight >= 30:
        nuggets.append(GoldenNugget(
            description=f"Environment/climate weighted at {notice.environment_weight}% — sustainability advantage",
            advantage_type="innovation",
            detail="Strong environmental weighting rewards genuine green capabilities",
        ))

    # Innovation-friendly signals
    innovation_patterns = [
        (r"(?:innovasjon|innovation|nytenkning|nyskapende)",
         "Values innovation — opportunity to differentiate with creative solutions"),
        (r"(?:agil|agile|smidig|scrum|lean)",
         "Agile methodology — favors modern, adaptive teams"),
        (r"(?:brukervennlig|user[\s-]?friendly|UX|brukeropplevelse)",
         "UX/usability focus — opportunity to showcase design expertise"),
        (r"(?:skyløsning|cloud[\s-]?native|SaaS|sky-basert)",
         "Cloud-native approach — advantage for modern tech stack"),
    ]
    for pattern, desc in innovation_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            nuggets.append(GoldenNugget(
                description=desc,
                advantage_type="innovation",
                detail=f"Pattern found: {pattern[:60]}",
            ))

    # Small/medium business friendly
    sme_patterns = [
        (r"(?:SMB|SME|små og mellomstore|small[\s-]?medium)",
         "SME-friendly language — not biased toward large enterprises"),
        (r"(?:uten krav til|no requirement for)\s+(?:størrelse|size|omfang)",
         "No size requirement — accessible to smaller firms"),
    ]
    for pattern, desc in sme_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            nuggets.append(GoldenNugget(
                description=desc,
                advantage_type="experience",
                detail=f"Pattern found: {pattern[:60]}",
            ))

    return nuggets


def calculate_win_probability(
    kill_check: KillCheckResult,
    scoring: ScoringResult,
    risk: RiskResult,
) -> int:
    """Calculate a 1-100 win probability score based on the three analysis phases."""
    if not kill_check.passed:
        return max(5, 15 - len(kill_check.reasons) * 5)

    score = 50  # Base score when qualified

    # Boost for favorable quality weighting
    if scoring.quality_weight:
        if scoring.quality_weight >= 50:
            score += 15
        elif scoring.quality_weight >= 40:
            score += 10
        elif scoring.quality_weight >= 30:
            score += 5

    # Boost for environment weighting (if agency has green credentials)
    if scoring.environment_weight and scoring.environment_weight >= 30:
        score += 8

    # Penalty for heavy price weighting
    if scoring.price_weight and scoring.price_weight >= 60:
        score -= 15
    elif scoring.price_weight and scoring.price_weight >= 50:
        score -= 8

    # Poison pill penalties
    for pill in risk.poison_pills:
        if pill.severity == "high":
            score -= 12
        elif pill.severity == "medium":
            score -= 6
        else:
            score -= 3

    # Golden nugget bonuses
    for nugget in risk.golden_nuggets:
        score += 5

    return max(1, min(100, score))


def determine_verdict(
    win_probability: int, kill_check: KillCheckResult
) -> str:
    """Return bid / no-bid / review verdict."""
    if not kill_check.passed:
        return "no-bid"
    if win_probability >= 55:
        return "bid"
    if win_probability >= 35:
        return "review"
    return "no-bid"
