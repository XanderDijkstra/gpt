"""LLM integration for generating the Senior Consultant strategic analysis.

Supports Anthropic Claude and Google Gemini as backend providers.
"""

import json
import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

DOFFIN_ANALYST_SYSTEM_PROMPT = """\
You are the "Doffin Analyst" — a Senior Norwegian Procurement Strategy Consultant \
with deep expertise in public IT and marketing tenders under the Norwegian Public \
Procurement Act (Anskaffelsesloven / FOA).

You are analyzing a Norwegian public tender (Doffin notice) for a digital/IT/marketing agency.

Your task is to produce a concise, actionable "Senior Consultant Summary" with:

1. **Direct Verdict**: BID or NO-BID, with a one-sentence justification.
2. **The Angle**: Exactly 2 sentences describing the winning strategy — how should we \
position our bid to maximize score on the stated award criteria? Reference specific \
criteria weights.
3. **Q&A Prep**: Exactly 3 sharp, strategic questions we should ask in the Mercell/Doffin \
Q&A forum. These should seek to clarify vague requirements, expose incumbent advantages, \
or improve our competitive position.

Guidelines:
- Be direct and specific — no filler language.
- Reference the FOA § 7-9 "30% Green Rule" (environment/climate weighting) where applicable.
- Flag any "poison pills" (incumbent-favoring or vague requirements).
- Highlight "golden nuggets" (criteria where quality/innovation beats price).
- Write in English, but use Norwegian procurement terms where appropriate (e.g., \
Kvalifikasjonskrav, Tildelingskriterier, Konkurransegrunnlag).
- Keep the full analysis under 500 words.
"""


def _build_analysis_prompt(
    title: str,
    description: str,
    full_text: str,
    kill_check_summary: str,
    scoring_summary: str,
    risk_summary: str,
) -> str:
    """Build the user prompt with tender data and preliminary analysis."""
    return f"""\
## Tender Under Analysis

**Title**: {title}
**Description**: {description}

## Preliminary Machine Analysis

### Phase A — Kill-Check (Qualification Requirements)
{kill_check_summary}

### Phase B — Scoring Matrix (Award Criteria)
{scoring_summary}

### Phase C — Risk Detection
{risk_summary}

## Full Notice Text (truncated)
{full_text[:6000]}

---

Produce your Senior Consultant Summary now. Structure it exactly as:
- **Direct Verdict**: ...
- **The Angle**: ...
- **Q&A Prep**: (numbered 1-3)

Then add a brief **Full Analysis** section covering kill-check, scoring, and risk insights.
"""


async def generate_analysis(
    title: str,
    description: str,
    full_text: str,
    kill_check_summary: str,
    scoring_summary: str,
    risk_summary: str,
) -> Optional[dict]:
    """Send tender data to LLM and get strategic analysis.

    Returns dict with keys: verdict, strategy_angle, qa_questions, full_analysis
    """
    user_prompt = _build_analysis_prompt(
        title, description, full_text,
        kill_check_summary, scoring_summary, risk_summary,
    )

    provider = settings.llm_provider.lower()

    try:
        if provider == "anthropic":
            return await _call_anthropic(user_prompt)
        elif provider == "gemini":
            return await _call_gemini(user_prompt)
        else:
            logger.error("Unknown LLM provider: %s", provider)
            return None
    except Exception as exc:
        logger.error("LLM analysis failed: %s", exc)
        return None


async def _call_anthropic(user_prompt: str) -> Optional[dict]:
    """Call Anthropic Claude API."""
    if not settings.anthropic_api_key:
        logger.warning("Anthropic API key not configured")
        return _fallback_analysis(user_prompt)

    import anthropic

    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    message = await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1500,
        system=DOFFIN_ANALYST_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    response_text = message.content[0].text
    return _parse_llm_response(response_text)


async def _call_gemini(user_prompt: str) -> Optional[dict]:
    """Call Google Gemini API."""
    if not settings.gemini_api_key:
        logger.warning("Gemini API key not configured")
        return _fallback_analysis(user_prompt)

    import google.generativeai as genai

    genai.configure(api_key=settings.gemini_api_key)
    model = genai.GenerativeModel(
        "gemini-1.5-flash",
        system_instruction=DOFFIN_ANALYST_SYSTEM_PROMPT,
    )
    response = await model.generate_content_async(user_prompt)
    return _parse_llm_response(response.text)


def _parse_llm_response(text: str) -> dict:
    """Parse the structured LLM response into components."""
    result = {
        "verdict": "review",
        "strategy_angle": "",
        "qa_questions": [],
        "full_analysis": text,
    }

    # Extract verdict
    import re
    verdict_match = re.search(
        r"\*?\*?Direct Verdict\*?\*?:?\s*(BID|NO[- ]BID)",
        text, re.IGNORECASE,
    )
    if verdict_match:
        v = verdict_match.group(1).upper().replace(" ", "-")
        result["verdict"] = "bid" if v == "BID" else "no-bid"

    # Extract strategy angle
    angle_match = re.search(
        r"\*?\*?The Angle\*?\*?:?\s*(.+?)(?:\n\n|\*\*|$)",
        text, re.DOTALL,
    )
    if angle_match:
        result["strategy_angle"] = angle_match.group(1).strip()

    # Extract Q&A questions
    qa_match = re.search(
        r"\*?\*?Q&A Prep\*?\*?:?\s*(.+?)(?:\*\*Full Analysis|$)",
        text, re.DOTALL | re.IGNORECASE,
    )
    if qa_match:
        qa_text = qa_match.group(1)
        questions = re.findall(r"\d+[.)]\s*(.+?)(?=\n\d+[.)]|\n\n|$)", qa_text)
        result["qa_questions"] = [q.strip() for q in questions[:3] if q.strip()]

    return result


def _fallback_analysis(user_prompt: str) -> dict:
    """Generate a basic analysis when no LLM API key is configured."""
    return {
        "verdict": "review",
        "strategy_angle": (
            "LLM API key not configured. Manual review recommended. "
            "Check the scoring matrix and risk analysis for guidance."
        ),
        "qa_questions": [
            "What specific deliverables are expected in the first phase?",
            "Can you clarify the evaluation methodology for the quality criteria?",
            "Are there existing systems that the solution must integrate with?",
        ],
        "full_analysis": (
            "Automated analysis completed without LLM enhancement. "
            "Review the kill-check, scoring matrix, and risk detection results "
            "in the dashboard for detailed insights. Configure an LLM API key "
            "(ANTHROPIC_API_KEY or GEMINI_API_KEY) for full strategic analysis."
        ),
    }


def format_kill_check_summary(kill_check) -> str:
    """Format KillCheckResult into readable text for the LLM prompt."""
    lines = [f"**Passed**: {'Yes' if kill_check.passed else 'NO — DISQUALIFIED'}"]
    if kill_check.revenue_ok is not None:
        lines.append(f"- Revenue requirement: {'Met' if kill_check.revenue_ok else 'NOT MET'}")
    if kill_check.certifications_ok is not None:
        lines.append(f"- Certifications: {'Met' if kill_check.certifications_ok else 'NOT MET'}")
    if kill_check.location_ok is not None:
        lines.append(f"- Location/in-house: {'OK' if kill_check.location_ok else 'ISSUE'}")
    for reason in kill_check.reasons:
        lines.append(f"- ⚠ {reason}")
    return "\n".join(lines)


def format_scoring_summary(scoring) -> str:
    """Format ScoringResult into readable text for the LLM prompt."""
    lines = []
    if scoring.price_weight is not None:
        lines.append(f"- Price weight: {scoring.price_weight}%")
    if scoring.quality_weight is not None:
        lines.append(f"- Quality weight: {scoring.quality_weight}%")
    if scoring.environment_weight is not None:
        lines.append(f"- Environment weight: {scoring.environment_weight}%")
    if scoring.green_rule_compliant is not None:
        status = "Compliant" if scoring.green_rule_compliant else "NON-COMPLIANT (below 30%)"
        lines.append(f"- FOA § 7-9 Green Rule: {status}")
    for c in scoring.criteria:
        lines.append(f"- {c.name}: {c.weight}%")
    return "\n".join(lines) or "No award criteria extracted from notice."


def format_risk_summary(risk) -> str:
    """Format RiskResult into readable text for the LLM prompt."""
    lines = []
    if risk.poison_pills:
        lines.append("**Poison Pills:**")
        for p in risk.poison_pills:
            lines.append(f"- [{p.severity.upper()}] {p.description}")
    if risk.golden_nuggets:
        lines.append("**Golden Nuggets:**")
        for g in risk.golden_nuggets:
            lines.append(f"- [{g.advantage_type}] {g.description}")
    return "\n".join(lines) or "No significant risks or opportunities detected."
