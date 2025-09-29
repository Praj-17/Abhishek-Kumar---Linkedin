"""Tests for PII redaction service."""
import pytest
from app.services.pii_redaction import PIIRedactor


class TestPIIRedaction:
    """Test cases for PII redaction functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.redactor = PIIRedactor()
    
    def test_email_extraction(self):
        """Test email address extraction."""
        text = "Contact Jane at jane@example.com or john.doe@company.org for more info."
        emails = self.redactor.extract_emails(text)
        assert "jane@example.com" in emails
        assert "john.doe@company.org" in emails
        assert len(emails) == 2
    
    def test_phone_extraction(self):
        """Test phone number extraction."""
        text = "Call us at (415) 555-0100 or 650-555-0200 for support."
        phones = self.redactor.extract_phones(text)
        assert "(415) 555-0100" in phones
        assert "650-555-0200" in phones
        assert len(phones) == 2
    
    def test_email_redaction(self):
        """Test email address redaction."""
        text = "Contact jane@example.com for details."
        redacted = self.redactor.redact_emails(text)
        assert "jane@example.com" not in redacted
        assert "[EMAIL_REDACTED]" in redacted
        assert "Contact [EMAIL_REDACTED] for details." == redacted
    
    def test_phone_redaction(self):
        """Test phone number redaction."""
        text = "Call (415) 555-0100 for support."
        redacted = self.redactor.redact_phones(text)
        assert "(415) 555-0100" not in redacted
        assert "[PHONE_REDACTED]" in redacted
        assert "Call [PHONE_REDACTED] for support." == redacted
    
    def test_full_pii_redaction(self):
        """Test complete PII redaction as required by R5."""
        text = """
        Acme Robotics LLC
        POC: Jane Smith, jane@acme.co, (415) 555-0100
        Contact: John Doe at john@example.com or 650-555-0200
        """
        
        redacted_text, extracted_pii = self.redactor.redact_pii(text)
        
        # Verify emails are redacted
        assert "jane@acme.co" not in redacted_text
        assert "john@example.com" not in redacted_text
        assert "[EMAIL_REDACTED]" in redacted_text
        
        # Verify phones are redacted
        assert "(415) 555-0100" not in redacted_text
        assert "650-555-0200" not in redacted_text
        assert "[PHONE_REDACTED]" in redacted_text
        
        # Verify extracted PII is captured
        assert "jane@acme.co" in extracted_pii['emails']
        assert "john@example.com" in extracted_pii['emails']
        assert "(415) 555-0100" in extracted_pii['phones']
        assert "650-555-0200" in extracted_pii['phones']
    
    def test_no_pii_content(self):
        """Test content with no PII remains unchanged."""
        text = "This is a normal business document with no sensitive information."
        redacted_text, extracted_pii = self.redactor.redact_pii(text)
        
        assert redacted_text == text
        assert len(extracted_pii['emails']) == 0
        assert len(extracted_pii['phones']) == 0
    
    def test_edge_case_emails(self):
        """Test edge cases for email patterns."""
        text = "Contact test.email+tag@subdomain.example.com for info."
        emails = self.redactor.extract_emails(text)
        assert "test.email+tag@subdomain.example.com" in emails
    
    def test_edge_case_phones(self):
        """Test edge cases for phone patterns."""
        test_cases = [
            "Call +1 (415) 555-0100",
            "Phone: 415.555.0100",
            "Contact 415 555 0100"
        ]
        
        for text in test_cases:
            phones = self.redactor.extract_phones(text)
            assert len(phones) > 0, f"Failed to extract phone from: {text}"
