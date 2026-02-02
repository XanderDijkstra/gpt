"""Tests for the eForms XML parser."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.parsers.eforms_parser import parse_eforms_xml, parse_json_notice


SAMPLE_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<ContractNotice xmlns="urn:oasis:names:specification:ubl:schema:xsd:ContractNotice-2"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:ID>NOT-2025-001</cbc:ID>
  <cbc:IssueDate>2025-06-15</cbc:IssueDate>
  <cac:ContractingParty>
    <cac:Party>
      <cac:PartyName>
        <cbc:Name>Oslo Kommune</cbc:Name>
      </cac:PartyName>
      <cac:PartyIdentification>
        <cbc:ID>958935420</cbc:ID>
      </cac:PartyIdentification>
    </cac:Party>
  </cac:ContractingParty>
  <cac:ProcurementProject>
    <cbc:Name>IT-konsulenttjenester 2025</cbc:Name>
    <cbc:Description>Rammeavtale for IT-konsulenttjenester</cbc:Description>
    <cac:MainCommodityClassification>
      <cbc:ItemClassificationCode>72000000-5</cbc:ItemClassificationCode>
    </cac:MainCommodityClassification>
  </cac:ProcurementProject>
  <cac:TenderingProcess>
    <cbc:ProcedureCode>open</cbc:ProcedureCode>
    <cbc:SubmissionDeadlineDate>2025-08-01</cbc:SubmissionDeadlineDate>
    <cbc:SubmissionDeadlineTime>12:00:00</cbc:SubmissionDeadlineTime>
  </cac:TenderingProcess>
  <cac:TenderingTerms>
    <cac:TendererQualificationRequest>
      <cbc:Description>Minimum omsetning 3 000 000 NOK</cbc:Description>
      <cbc:EvaluationCriteriaTypeCode>economic</cbc:EvaluationCriteriaTypeCode>
    </cac:TendererQualificationRequest>
    <cac:TendererQualificationRequest>
      <cbc:Description>ISO 9001 sertifisering kreves</cbc:Description>
      <cbc:EvaluationCriteriaTypeCode>technical</cbc:EvaluationCriteriaTypeCode>
    </cac:TendererQualificationRequest>
    <cac:AwardingCriteria>
      <cac:SubordinateAwardingCriteria>
        <cbc:Name>Pris</cbc:Name>
        <cbc:WeightNumeric>40</cbc:WeightNumeric>
      </cac:SubordinateAwardingCriteria>
      <cac:SubordinateAwardingCriteria>
        <cbc:Name>Kvalitet</cbc:Name>
        <cbc:WeightNumeric>30</cbc:WeightNumeric>
      </cac:SubordinateAwardingCriteria>
      <cac:SubordinateAwardingCriteria>
        <cbc:Name>Miljø og bærekraft</cbc:Name>
        <cbc:WeightNumeric>30</cbc:WeightNumeric>
      </cac:SubordinateAwardingCriteria>
    </cac:AwardingCriteria>
  </cac:TenderingTerms>
</ContractNotice>
"""


class TestEFormsParser:
    def test_parses_notice_id(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert result is not None
        assert result.notice_id == "NOT-2025-001"

    def test_parses_title(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert result.title == "IT-konsulenttjenester 2025"

    def test_parses_buyer(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert result.buyer_name == "Oslo Kommune"
        assert result.buyer_org_id == "958935420"

    def test_parses_cpv(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert "72000000-5" in result.cpv_codes

    def test_parses_deadline(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert result.deadline is not None
        assert result.deadline.year == 2025
        assert result.deadline.month == 8
        assert result.deadline.day == 1

    def test_parses_qualification_requirements(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert result.min_revenue_requirement is not None
        assert result.min_revenue_requirement == 3000000.0

    def test_parses_certifications(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert any("ISO" in c for c in result.required_certifications)

    def test_parses_award_criteria(self):
        result = parse_eforms_xml(SAMPLE_XML)
        assert len(result.award_criteria) == 3
        assert result.price_weight == 40.0
        assert result.quality_weight == 30.0
        assert result.environment_weight == 30.0

    def test_returns_none_for_empty(self):
        assert parse_eforms_xml("") is None
        assert parse_eforms_xml("   ") is None

    def test_returns_none_for_invalid_xml(self):
        assert parse_eforms_xml("<not valid xml") is None


class TestJsonParser:
    def test_parses_json_notice(self):
        data = {
            "id": "123",
            "title": "Test Tender",
            "buyerName": "Test Org",
            "deadline": "2025-09-01",
            "estimatedValue": 1000000,
            "cpvCodes": ["72000000-5"],
        }
        result = parse_json_notice(data)
        assert result.notice_id == "123"
        assert result.title == "Test Tender"
        assert result.buyer_name == "Test Org"
        assert result.estimated_value == 1000000
        assert "72000000-5" in result.cpv_codes
