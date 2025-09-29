"""PII redaction service for GetGSA application."""
import re
from typing import Tuple, List, Dict
from loguru import logger


class PIIRedactor:
    """Service for redacting personally identifiable information."""
    
    def __init__(self):
        """Initialize PII redactor with regex patterns."""
        # Email regex pattern
        self.email_pattern = re.compile(
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            re.IGNORECASE
        )
        
        # Phone number patterns (various formats)
        self.phone_patterns = [
            re.compile(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'),  # (123) 456-7890, 123-456-7890, etc.
            re.compile(r'\+1[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'),  # +1 (123) 456-7890
            re.compile(r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b'),  # 123 456 7890
        ]
    
    def extract_emails(self, text: str) -> List[str]:
        """Extract all email addresses from text."""
        return self.email_pattern.findall(text)
    
    def extract_phones(self, text: str) -> List[str]:
        """Extract all phone numbers from text."""
        phones = []
        for pattern in self.phone_patterns:
            phones.extend(pattern.findall(text))
        return list(set(phones))  # Remove duplicates
    
    def redact_emails(self, text: str) -> str:
        """Redact email addresses from text."""
        return self.email_pattern.sub('[EMAIL_REDACTED]', text)
    
    def redact_phones(self, text: str) -> str:
        """Redact phone numbers from text."""
        redacted_text = text
        for pattern in self.phone_patterns:
            redacted_text = pattern.sub('[PHONE_REDACTED]', redacted_text)
        return redacted_text
    
    def redact_pii(self, text: str) -> Tuple[str, Dict[str, List[str]]]:
        """
        Redact all PII from text and return redacted text with extracted PII.
        
        Args:
            text: Input text to redact
            
        Returns:
            Tuple of (redacted_text, extracted_pii_dict)
        """
        # Extract PII before redaction
        extracted_emails = self.extract_emails(text)
        extracted_phones = self.extract_phones(text)
        
        # Redact PII
        redacted_text = self.redact_emails(text)
        redacted_text = self.redact_phones(redacted_text)
        
        # Log redaction activity
        if extracted_emails or extracted_phones:
            logger.info(f"Redacted {len(extracted_emails)} emails and {len(extracted_phones)} phone numbers")
        
        extracted_pii = {
            'emails': extracted_emails,
            'phones': extracted_phones
        }
        
        return redacted_text, extracted_pii


# Global instance
pii_redactor = PIIRedactor()
