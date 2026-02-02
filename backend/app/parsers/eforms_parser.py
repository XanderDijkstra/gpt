"""Parser for eForms UBL XML notices (Norway tailoring via eForms-SDK-nor).

Extracts structured procurement data from the XML notices returned by
the Doffin API, including qualification requirements, award criteria,
and descriptive text needed for the analyst engine.
"""

import logging
import re
from datetime import datetime
from typing import Optional
from lxml import etree

logger = logging.getLogger(__name__)

# Common eForms / UBL namespaces
NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
    "efac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "efbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "efext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
    # ContractNotice / PriorInformationNotice root namespaces
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:ContractNotice-2",
    "pin": "urn:oasis:names:specification:ubl:schema:xsd:PriorInformationNotice-2",
    "can": "urn:oasis:names:specification:ubl:schema:xsd:ContractAwardNotice-2",
}


def _text(el: Optional[etree._Element]) -> str:
    """Return stripped text or empty string."""
    if el is not None and el.text:
        return el.text.strip()
    return ""


def _find_text(root: etree._Element, xpath: str) -> str:
    el = root.find(xpath, namespaces=NS)
    return _text(el)


def _find_all_text(root: etree._Element, xpath: str) -> list[str]:
    return [_text(el) for el in root.findall(xpath, namespaces=NS) if _text(el)]


class ParsedNotice:
    """Structured result of parsing an eForms XML notice."""

    def __init__(self):
        self.notice_id: str = ""
        self.title: str = ""
        self.description: str = ""
        self.buyer_name: str = ""
        self.buyer_org_id: str = ""
        self.publication_date: Optional[datetime] = None
        self.deadline: Optional[datetime] = None
        self.estimated_value: Optional[float] = None
        self.currency: str = "NOK"
        self.cpv_codes: list[str] = []
        self.procedure_type: str = ""
        self.notice_type: str = ""
        self.nuts_codes: list[str] = []
        self.location_text: str = ""

        # Qualification requirements
        self.qualification_requirements: dict = {}
        self.min_revenue_requirement: Optional[float] = None
        self.required_certifications: list[str] = []
        self.in_house_requirement: bool = False

        # Award criteria
        self.award_criteria: list[dict] = []
        self.price_weight: Optional[float] = None
        self.quality_weight: Optional[float] = None
        self.environment_weight: Optional[float] = None

        # Raw text for LLM analysis
        self.full_text: str = ""
        self.raw_xml: str = ""


def parse_eforms_xml(xml_content: str) -> Optional[ParsedNotice]:
    """Parse an eForms UBL XML document into a structured ParsedNotice."""
    if not xml_content or not xml_content.strip():
        return None

    try:
        root = etree.fromstring(xml_content.encode("utf-8"))
    except etree.XMLSyntaxError as exc:
        logger.error("Failed to parse XML: %s", exc)
        return None

    notice = ParsedNotice()
    notice.raw_xml = xml_content

    # Detect root element for namespace context
    root_tag = etree.QName(root).localname
    notice.notice_type = root_tag

    _parse_identity(root, notice)
    _parse_buyer(root, notice)
    _parse_dates(root, notice)
    _parse_value(root, notice)
    _parse_cpv(root, notice)
    _parse_procedure(root, notice)
    _parse_location(root, notice)
    _parse_qualification_requirements(root, notice)
    _parse_award_criteria(root, notice)

    # Collect full text for LLM
    notice.full_text = _extract_all_text(root)

    return notice


def _parse_identity(root: etree._Element, notice: ParsedNotice):
    """Extract notice ID and title."""
    notice.notice_id = (
        _find_text(root, ".//cbc:ID")
        or _find_text(root, ".//cbc:ContractFolderID")
        or ""
    )
    # Title can appear in multiple locations
    notice.title = (
        _find_text(root, ".//cac:ProcurementProject/cbc:Name")
        or _find_text(root, ".//cbc:Title")
        or _find_text(root, ".//cbc:Name")
        or ""
    )
    notice.description = (
        _find_text(root, ".//cac:ProcurementProject/cbc:Description")
        or _find_text(root, ".//cbc:Description")
        or ""
    )


def _parse_buyer(root: etree._Element, notice: ParsedNotice):
    """Extract buyer information."""
    buyer = root.find(".//cac:ContractingParty/cac:Party", namespaces=NS)
    if buyer is None:
        buyer = root.find(".//cac:BuyerParty/cac:Party", namespaces=NS)
    if buyer is not None:
        notice.buyer_name = (
            _find_text(buyer, ".//cac:PartyName/cbc:Name")
            or _find_text(buyer, ".//cbc:Name")
            or ""
        )
        notice.buyer_org_id = (
            _find_text(buyer, ".//cac:PartyIdentification/cbc:ID")
            or _find_text(buyer, ".//cbc:CompanyID")
            or ""
        )


def _parse_dates(root: etree._Element, notice: ParsedNotice):
    """Extract publication and submission deadline dates."""
    pub_date_str = _find_text(root, ".//cbc:IssueDate")
    if pub_date_str:
        notice.publication_date = _parse_date(pub_date_str)

    # Deadline from TenderingProcess
    deadline_str = (
        _find_text(
            root,
            ".//cac:TenderingProcess/cac:TenderSubmissionDeadlinePeriod/cbc:EndDate",
        )
        or _find_text(root, ".//cac:TenderingProcess/cbc:SubmissionDeadlineDate")
        or ""
    )
    deadline_time = _find_text(
        root, ".//cac:TenderingProcess/cbc:SubmissionDeadlineTime"
    )
    if deadline_str:
        notice.deadline = _parse_date(deadline_str, deadline_time)


def _parse_date(
    date_str: str, time_str: str = ""
) -> Optional[datetime]:
    """Parse date/time strings in common eForms formats."""
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d+%H:%M"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            if time_str:
                for tfmt in ("%H:%M:%S", "%H:%M", "%H:%M:%S%z"):
                    try:
                        t = datetime.strptime(time_str.strip(), tfmt)
                        dt = dt.replace(
                            hour=t.hour, minute=t.minute, second=t.second
                        )
                        break
                    except ValueError:
                        continue
            return dt
        except ValueError:
            continue
    return None


def _parse_value(root: etree._Element, notice: ParsedNotice):
    """Extract estimated contract value."""
    value_el = root.find(
        ".//cac:ProcurementProject/cac:RequestedTenderTotal/cbc:EstimatedOverallContractAmount",
        namespaces=NS,
    )
    if value_el is None:
        value_el = root.find(
            ".//cbc:EstimatedOverallContractAmount", namespaces=NS
        )
    if value_el is None:
        value_el = root.find(".//cbc:TotalAmount", namespaces=NS)

    if value_el is not None and value_el.text:
        try:
            notice.estimated_value = float(value_el.text.strip())
            notice.currency = value_el.get("currencyID", "NOK")
        except ValueError:
            pass


def _parse_cpv(root: etree._Element, notice: ParsedNotice):
    """Extract CPV codes from the notice."""
    cpv_elements = root.findall(
        ".//cac:ProcurementProject/cac:MainCommodityClassification/cbc:ItemClassificationCode",
        namespaces=NS,
    )
    if not cpv_elements:
        cpv_elements = root.findall(
            ".//cbc:ItemClassificationCode", namespaces=NS
        )
    notice.cpv_codes = [_text(el) for el in cpv_elements if _text(el)]


def _parse_procedure(root: etree._Element, notice: ParsedNotice):
    """Extract procedure type."""
    notice.procedure_type = (
        _find_text(root, ".//cac:TenderingProcess/cbc:ProcedureCode")
        or _find_text(root, ".//cbc:ProcedureCode")
        or ""
    )


def _parse_location(root: etree._Element, notice: ParsedNotice):
    """Extract delivery location / NUTS codes."""
    nuts = root.findall(
        ".//cac:ProcurementProject/cac:RealizedLocation/cac:Address/cbc:CountrySubentityCode",
        namespaces=NS,
    )
    notice.nuts_codes = [_text(el) for el in nuts if _text(el)]

    notice.location_text = _find_text(
        root,
        ".//cac:ProcurementProject/cac:RealizedLocation/cac:Address/cbc:CityName",
    )


def _parse_qualification_requirements(root: etree._Element, notice: ParsedNotice):
    """Extract qualification / selection criteria (Kvalifikasjonskrav).

    Looks in TenderingTerms for economic, technical, and suitability criteria.
    """
    terms = root.find(".//cac:TenderingTerms", namespaces=NS)
    if terms is None:
        return

    reqs: dict = {
        "economic": [],
        "technical": [],
        "suitability": [],
        "other": [],
    }

    for crit in terms.findall(
        ".//cac:TendererQualificationRequest", namespaces=NS
    ):
        desc = _find_text(crit, ".//cbc:Description") or _find_text(
            crit, ".//cbc:Name"
        )
        crit_type = _find_text(crit, ".//cbc:EvaluationCriteriaTypeCode") or "other"

        if desc:
            bucket = "other"
            lower = crit_type.lower() + " " + desc.lower()
            if any(
                kw in lower
                for kw in ["economic", "omsætning", "omsetning", "revenue", "turnover"]
            ):
                bucket = "economic"
                _try_extract_revenue(desc, notice)
            elif any(
                kw in lower
                for kw in ["technical", "iso", "certification", "sertifiser"]
            ):
                bucket = "technical"
                _try_extract_certifications(desc, notice)
            elif any(kw in lower for kw in ["suitability", "egnethet"]):
                bucket = "suitability"

            reqs[bucket].append(desc)

    # Check for in-house / location requirements
    all_text = " ".join(
        " ".join(v) for v in reqs.values()
    ).lower()
    if any(
        kw in all_text
        for kw in ["stedlig", "in-house", "on-site", "lokalt", "på stedet"]
    ):
        notice.in_house_requirement = True

    notice.qualification_requirements = reqs


def _try_extract_revenue(text: str, notice: ParsedNotice):
    """Try to find a minimum revenue number in the requirement text."""
    patterns = [
        r"(?:minimum|minst|min\.?)\s*(?:omsetning|omsætning|revenue|turnover)\s*[:=]?\s*([\d\s.,]+)",
        r"([\d\s.,]+)\s*(?:NOK|kr|kroner)",
        r"(?:omsetning|omsætning|revenue)\s*(?:over|på minst|minimum)\s*([\d\s.,]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            num_str = match.group(1).replace(" ", "").replace(",", ".")
            try:
                notice.min_revenue_requirement = float(num_str)
                return
            except ValueError:
                continue


def _try_extract_certifications(text: str, notice: ParsedNotice):
    """Extract certification names from requirement text."""
    cert_patterns = [
        r"ISO\s*\d{4,5}(?::\d{4})?",
        r"(?:Miljøfyrtårn|Eco-Lighthouse)",
        r"SOC\s*[12]",
    ]
    for pattern in cert_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            cert = match.group(0).strip()
            if cert and cert not in notice.required_certifications:
                notice.required_certifications.append(cert)


def _parse_award_criteria(root: etree._Element, notice: ParsedNotice):
    """Extract award / evaluation criteria (Tildelingskriterier).

    Identifies weightings for Price, Quality, and Environment.
    """
    terms = root.find(".//cac:TenderingTerms", namespaces=NS)
    if terms is None:
        return

    criteria_elements = terms.findall(
        ".//cac:AwardingCriteria/cac:SubordinateAwardingCriteria", namespaces=NS
    )
    if not criteria_elements:
        criteria_elements = terms.findall(
            ".//cac:AwardingCriteria", namespaces=NS
        )

    for crit_el in criteria_elements:
        name = _find_text(crit_el, ".//cbc:Name") or _find_text(
            crit_el, ".//cbc:Description"
        )
        weight_str = (
            _find_text(crit_el, ".//cbc:WeightNumeric")
            or _find_text(crit_el, ".//cbc:WeightingConsiderationDescription")
            or ""
        )
        weight = _extract_weight(weight_str)

        criterion = {
            "name": name,
            "weight": weight,
            "description": _find_text(crit_el, ".//cbc:Description") or name,
        }
        notice.award_criteria.append(criterion)

        # Classify into price / quality / environment
        lower_name = name.lower() if name else ""
        if any(kw in lower_name for kw in ["pris", "price", "kostnad", "cost"]):
            notice.price_weight = weight
        elif any(
            kw in lower_name
            for kw in [
                "miljø", "environment", "klima", "climate", "bærekraft",
                "sustainability", "green", "grønn",
            ]
        ):
            notice.environment_weight = weight
        elif any(
            kw in lower_name
            for kw in ["kvalitet", "quality", "kompetanse", "competence", "innovasjon"]
        ):
            notice.quality_weight = weight

    # If no explicit environment weight found, check full text for FOA § 7-9
    if notice.environment_weight is None:
        all_criteria_text = " ".join(
            c.get("name", "") + " " + c.get("description", "")
            for c in notice.award_criteria
        ).lower()
        if "§ 7-9" in all_criteria_text or "foa" in all_criteria_text:
            notice.environment_weight = 30.0  # Default per regulation


def _extract_weight(text: str) -> Optional[float]:
    """Try to extract a numeric weight percentage from text."""
    if not text:
        return None
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*%?", text)
    if match:
        try:
            return float(match.group(1).replace(",", "."))
        except ValueError:
            pass
    return None


def _extract_all_text(root: etree._Element) -> str:
    """Extract all text content from the XML for LLM processing."""
    texts = []
    for el in root.iter():
        if el.text and el.text.strip():
            texts.append(el.text.strip())
        if el.tail and el.tail.strip():
            texts.append(el.tail.strip())
    return "\n".join(texts)


def parse_json_notice(data: dict) -> ParsedNotice:
    """Parse a notice from the Doffin JSON API response.

    Used when XML is not available and we only have the JSON search results.
    """
    notice = ParsedNotice()
    notice.notice_id = str(data.get("id", data.get("noticeId", "")))
    notice.title = data.get("title", data.get("name", ""))
    notice.description = data.get("description", data.get("shortDescription", ""))
    notice.buyer_name = data.get("buyerName", data.get("organizationName", ""))
    notice.buyer_org_id = data.get("buyerOrgId", data.get("organizationId", ""))

    pub_date = data.get("publishedDate", data.get("publicationDate"))
    if pub_date:
        notice.publication_date = _parse_date(str(pub_date))

    deadline = data.get("deadline", data.get("submissionDeadline"))
    if deadline:
        notice.deadline = _parse_date(str(deadline))

    notice.estimated_value = data.get("estimatedValue", data.get("totalValue"))
    notice.currency = data.get("currency", "NOK")
    notice.cpv_codes = data.get("cpvCodes", data.get("cpvs", []))
    if isinstance(notice.cpv_codes, str):
        notice.cpv_codes = [c.strip() for c in notice.cpv_codes.split(",")]

    notice.procedure_type = data.get("procedureType", "")
    notice.notice_type = data.get("noticeType", data.get("formType", ""))
    notice.location_text = data.get("location", data.get("placeOfPerformance", ""))
    notice.nuts_codes = data.get("nutsCodes", [])

    # Build full text from all string values for LLM
    text_parts = []
    for key, val in data.items():
        if isinstance(val, str) and val.strip():
            text_parts.append(f"{key}: {val}")
    notice.full_text = "\n".join(text_parts)

    return notice
