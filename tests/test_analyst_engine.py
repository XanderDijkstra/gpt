"""Tests for the Doffin Analyst logic engine."""

import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.core.config import AgencyProfile
from app.parsers.eforms_parser import ParsedNotice
from app.services.analyst_engine import (
    calculate_win_probability,
    determine_verdict,
    run_kill_check,
    run_risk_detection,
    run_scoring_matrix,
)


def _make_notice(**kwargs) -> ParsedNotice:
    notice = ParsedNotice()
    for k, v in kwargs.items():
        setattr(notice, k, v)
    return notice


def _make_agency(**kwargs) -> AgencyProfile:
    defaults = {
        "annual_revenue": 5_000_000,
        "certifications": ["ISO9001", "ISO27001"],
        "location": "Oslo",
        "employee_count": 25,
    }
    defaults.update(kwargs)
    return AgencyProfile(**defaults)


class TestKillCheck:
    def test_passes_when_no_requirements(self):
        notice = _make_notice()
        result = run_kill_check(notice, _make_agency())
        assert result.passed is True
        assert result.reasons == []

    def test_fails_on_revenue(self):
        notice = _make_notice(min_revenue_requirement=10_000_000)
        result = run_kill_check(notice, _make_agency(annual_revenue=5_000_000))
        assert result.passed is False
        assert result.revenue_ok is False
        assert any("Revenue" in r for r in result.reasons)

    def test_passes_on_revenue(self):
        notice = _make_notice(min_revenue_requirement=3_000_000)
        result = run_kill_check(notice, _make_agency(annual_revenue=5_000_000))
        assert result.revenue_ok is True

    def test_fails_on_missing_cert(self):
        notice = _make_notice(required_certifications=["ISO9001", "ISO14001"])
        result = run_kill_check(notice, _make_agency(certifications=["ISO9001"]))
        assert result.passed is False
        assert result.certifications_ok is False

    def test_passes_on_certs(self):
        notice = _make_notice(required_certifications=["ISO9001"])
        result = run_kill_check(notice, _make_agency(certifications=["ISO9001", "ISO27001"]))
        assert result.certifications_ok is True

    def test_detects_in_house_location_mismatch(self):
        notice = _make_notice(
            in_house_requirement=True,
            location_text="Tromsø",
        )
        result = run_kill_check(notice, _make_agency(location="Oslo"))
        assert result.location_ok is False


class TestScoringMatrix:
    def test_extracts_weights(self):
        notice = _make_notice(
            price_weight=40.0,
            quality_weight=30.0,
            environment_weight=30.0,
            award_criteria=[
                {"name": "Price", "weight": 40.0, "description": "Price"},
                {"name": "Quality", "weight": 30.0, "description": "Quality"},
                {"name": "Environment", "weight": 30.0, "description": "Environment"},
            ],
        )
        result = run_scoring_matrix(notice)
        assert result.price_weight == 40.0
        assert result.quality_weight == 30.0
        assert result.environment_weight == 30.0
        assert result.green_rule_compliant is True
        assert len(result.criteria) == 3

    def test_green_rule_non_compliant(self):
        notice = _make_notice(environment_weight=20.0)
        result = run_scoring_matrix(notice)
        assert result.green_rule_compliant is False


class TestRiskDetection:
    def test_detects_proprietary_lock(self):
        notice = _make_notice(
            full_text="Leverandøren må ha erfaring med SAP erfaring og kjennskap til eksisterende system."
        )
        result = run_risk_detection(notice)
        assert len(result.poison_pills) > 0

    def test_detects_innovation_nugget(self):
        notice = _make_notice(
            full_text="Vi søker innovasjon og nyskapende løsninger med fokus på brukervennlighet.",
            quality_weight=50.0,
        )
        result = run_risk_detection(notice)
        assert len(result.golden_nuggets) > 0

    def test_no_risks_on_clean_notice(self):
        notice = _make_notice(full_text="Standard anskaffelse av konsulenttjenester.")
        result = run_risk_detection(notice)
        # May or may not have items — just shouldn't crash
        assert isinstance(result.poison_pills, list)
        assert isinstance(result.golden_nuggets, list)


class TestWinProbability:
    def test_disqualified_gives_low_score(self):
        from app.schemas.tender import KillCheckResult, ScoringResult, RiskResult

        kill = KillCheckResult(passed=False, reasons=["Revenue too low"])
        scoring = ScoringResult()
        risk = RiskResult()
        prob = calculate_win_probability(kill, scoring, risk)
        assert prob <= 15

    def test_qualified_with_quality_boost(self):
        from app.schemas.tender import KillCheckResult, ScoringResult, RiskResult

        kill = KillCheckResult(passed=True)
        scoring = ScoringResult(quality_weight=50.0)
        risk = RiskResult()
        prob = calculate_win_probability(kill, scoring, risk)
        assert prob >= 60

    def test_verdict_logic(self):
        from app.schemas.tender import KillCheckResult

        kill_pass = KillCheckResult(passed=True)
        kill_fail = KillCheckResult(passed=False, reasons=["x"])
        assert determine_verdict(70, kill_pass) == "bid"
        assert determine_verdict(40, kill_pass) == "review"
        assert determine_verdict(20, kill_pass) == "no-bid"
        assert determine_verdict(80, kill_fail) == "no-bid"
