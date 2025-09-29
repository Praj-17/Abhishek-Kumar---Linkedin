"""Tests for GSA compliance rule checking."""
import pytest
from app.models import ExtractedFields
from app.services.ai_service import AIService
from app.services.rag_service import GSARulesRAG


class TestComplianceRules:
    """Test cases for GSA compliance rule validation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.ai_service = AIService()
        self.rag_service = GSARulesRAG()
        self.rag_service.build_index()
    
    def test_missing_uei_flagged_r1(self):
        """Test that missing UEI is flagged according to R1."""
        fields = ExtractedFields(
            company_name="Test Company",
            duns="123456789",
            sam_status="registered",
            poc_email="test@example.com",
            poc_phone="415-555-0100"
            # UEI is missing
        )
        
        checklist, citations = self.ai_service.generate_policy_checklist(fields)
        
        # Check that R1 compliance failed
        r1_item = next((item for item in checklist.items if item.rule_id == "R1"), None)
        assert r1_item is not None
        assert not r1_item.status  # Should fail
        assert "missing_uei" in r1_item.problems
        
        # Verify R1 citation exists
        r1_citation = next((citation for citation in citations if citation.rule_id == "R1"), None)
        assert r1_citation is not None
        assert "UEI" in r1_citation.chunk
    
    def test_past_performance_min_value_not_met_r3(self):
        """Test that past performance under $25,000 triggers R3 violation."""
        fields = ExtractedFields(
            company_name="Test Company",
            uei="ABC123DEF456",
            duns="123456789",
            sam_status="registered",
            poc_email="test@example.com",
            poc_phone="415-555-0100",
            past_performances=[
                {
                    "customer": "City of Palo Verde", 
                    "value": 18000,  # Below $25,000 threshold
                    "period": "07/2023 - 03/2024",
                    "contact_email": "cio@pverde.gov"
                }
            ]
        )
        
        checklist, citations = self.ai_service.generate_policy_checklist(fields)
        
        # Check that R3 compliance failed
        r3_item = next((item for item in checklist.items if item.rule_id == "R3"), None)
        assert r3_item is not None
        assert not r3_item.status  # Should fail
        assert "past_performance_min_value_not_met" in r3_item.problems
        
        # Verify R3 citation exists
        r3_citation = next((citation for citation in citations if citation.rule_id == "R3"), None)
        assert r3_citation is not None
        assert "25,000" in r3_citation.chunk
    
    def test_naics_sin_mapping_with_dedupe_r2(self):
        """Test proper NAICS→SIN mapping with deduplication according to R2."""
        fields = ExtractedFields(
            naics_codes=["541511", "541512", "541611"],  # 541511 and 541512 both map to 54151S
            company_name="Test Company"
        )
        
        # Test the mapping function directly
        sin_codes = self.ai_service._map_naics_to_sin(fields.naics_codes)
        
        # Should have deduplicated SIN codes
        assert "54151S" in sin_codes
        assert "541611" in sin_codes
        assert len(sin_codes) == 2  # Deduplicated
        assert sin_codes.count("54151S") == 1  # No duplicates
        
        # Test full compliance check
        fields.sin_codes = sin_codes
        checklist, citations = self.ai_service.generate_policy_checklist(fields)
        
        r2_item = next((item for item in checklist.items if item.rule_id == "R2"), None)
        assert r2_item is not None
        # Should pass if NAICS and SIN codes are present
        if fields.naics_codes and fields.sin_codes:
            assert r2_item.status
    
    def test_pricing_incomplete_r4(self):
        """Test pricing completeness validation according to R4."""
        # Test with incomplete pricing (missing rate or unit)
        incomplete_fields = ExtractedFields(
            labor_categories=[
                {"category": "Senior Developer", "rate": "185", "unit": ""},  # Missing unit
                {"category": "Project Manager", "rate": "", "unit": "Hour"}   # Missing rate
            ]
        )
        
        checklist, citations = self.ai_service.generate_policy_checklist(incomplete_fields)
        
        r4_item = next((item for item in checklist.items if item.rule_id == "R4"), None)
        assert r4_item is not None
        assert not r4_item.status  # Should fail
        assert "pricing_incomplete" in r4_item.problems
        
        # Test with complete pricing
        complete_fields = ExtractedFields(
            labor_categories=[
                {"category": "Senior Developer", "rate": "185", "unit": "Hour"},
                {"category": "Project Manager", "rate": "165", "unit": "Hour"}
            ]
        )
        
        checklist, citations = self.ai_service.generate_policy_checklist(complete_fields)
        
        r4_item = next((item for item in checklist.items if item.rule_id == "R4"), None)
        assert r4_item is not None
        assert r4_item.status  # Should pass
    
    def test_complete_compliant_submission(self):
        """Test a fully compliant submission passes all rules."""
        fields = ExtractedFields(
            company_name="Acme Robotics LLC",
            uei="ABC123DEF456",  # 12 chars
            duns="123456789",    # 9 digits
            naics_codes=["541511", "541512"],
            sin_codes=["54151S"],  # Mapped from NAICS
            poc_name="Jane Smith",
            poc_email="jane@acme.co",
            poc_phone="(415) 555-0100",
            sam_status="registered",
            past_performances=[
                {
                    "customer": "State of Fremont",
                    "value": 82500,  # Above $25,000 threshold
                    "period": "10/2022 - 02/2024",
                    "contact_email": "sarah.lee@fremont.gov"
                }
            ],
            labor_categories=[
                {"category": "Senior Developer", "rate": "185", "unit": "Hour"},
                {"category": "Project Manager", "rate": "165", "unit": "Hour"}
            ]
        )
        
        checklist, citations = self.ai_service.generate_policy_checklist(fields)
        
        # Should pass overall compliance
        assert checklist.required_ok
        
        # All individual rules should pass
        for item in checklist.items:
            assert item.status, f"Rule {item.rule_id} failed: {item.problems}"
        
        # Should have citations for all rules
        rule_ids = [citation.rule_id for citation in citations]
        assert "R1" in rule_ids
        assert "R2" in rule_ids
        assert "R3" in rule_ids
        assert "R4" in rule_ids
        assert "R5" in rule_ids
