"""Tests for FastAPI endpoints."""
import pytest
import json
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app
from app.models import DocumentType


class TestAPIEndpoints:
    """Test cases for API endpoints."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.client = TestClient(app)
    
    def test_health_check(self):
        """Test /healthz endpoint."""
        response = self.client.get("/healthz")
        assert response.status_code == 200
        
        data = response.json()
        assert data["ok"] is True
        assert "timestamp" in data
        assert data["version"] == "1.0.0"
    
    @patch('app.services.ai_service.ai_service.classify_document')
    @patch('app.services.pii_redaction.pii_redactor.redact_pii')
    def test_ingest_documents(self, mock_redact_pii, mock_classify):
        """Test /ingest endpoint with mocked AI service."""
        # Mock the AI classification
        mock_classify.return_value = (DocumentType.PROFILE, 0.9)
        
        # Mock PII redaction
        mock_redact_pii.return_value = (
            "Acme Robotics LLC\nUEI: ABC123DEF456\nContact: [EMAIL_REDACTED], [PHONE_REDACTED]",
            {"emails": ["jane@acme.co"], "phones": ["(415) 555-0100"]}
        )
        
        # Test data
        payload = {
            "documents": [
                {
                    "name": "Company Profile",
                    "type_hint": "profile",
                    "text": "Acme Robotics LLC\nUEI: ABC123DEF456\nContact: jane@acme.co, (415) 555-0100"
                }
            ]
        }
        
        response = self.client.post("/ingest", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert "doc_summaries" in data
        assert "request_id" in data
        assert len(data["doc_summaries"]) == 1
        
        summary = data["doc_summaries"][0]
        assert summary["name"] == "Company Profile"
        assert summary["type"] == "profile"
        assert summary["confidence"] == 0.9
        assert "jane@acme.co" in summary["extracted_fields"]["emails"]
    
    def test_ingest_empty_documents(self):
        """Test /ingest with empty documents list."""
        payload = {"documents": []}
        
        response = self.client.post("/ingest", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["doc_summaries"]) == 0
    
    def test_ingest_oversized_input(self):
        """Test /ingest with oversized input."""
        # Create a document that exceeds the size limit
        large_text = "x" * 150000  # Larger than MAX_INPUT_SIZE (100000)
        
        payload = {
            "documents": [
                {
                    "name": "Large Document",
                    "text": large_text
                }
            ]
        }
        
        response = self.client.post("/ingest", json=payload)
        assert response.status_code == 413  # Payload too large
        assert "exceeds limit" in response.json()["detail"]
    
    @patch('app.services.ai_service.ai_service.extract_fields')
    @patch('app.services.ai_service.ai_service.generate_policy_checklist')
    @patch('app.services.ai_service.ai_service.generate_negotiation_brief')
    @patch('app.services.ai_service.ai_service.generate_client_email')
    def test_analyze_documents(self, mock_email, mock_brief, mock_checklist, mock_extract):
        """Test /analyze endpoint with mocked services."""
        from app.models import ExtractedFields, PolicyChecklist, ChecklistItem, RuleCitation
        
        # First ingest a document to analyze
        with patch('app.services.ai_service.ai_service.classify_document') as mock_classify, \
             patch('app.services.pii_redaction.pii_redactor.redact_pii') as mock_redact:
            
            mock_classify.return_value = (DocumentType.PROFILE, 0.9)
            mock_redact.return_value = ("redacted text", {"emails": [], "phones": []})
            
            ingest_payload = {
                "documents": [
                    {"name": "Test Doc", "text": "Test content"}
                ]
            }
            ingest_response = self.client.post("/ingest", json=ingest_payload)
            request_id = ingest_response.json()["request_id"]
        
        # Mock analysis services
        mock_extract.return_value = ExtractedFields(
            company_name="Test Company",
            uei="ABC123DEF456"
        )
        
        mock_checklist.return_value = (
            PolicyChecklist(
                required_ok=True,
                items=[
                    ChecklistItem(
                        rule_id="R1",
                        requirement="Test requirement",
                        status=True,
                        problems=[],
                        evidence="Test evidence"
                    )
                ]
            ),
            [RuleCitation(rule_id="R1", chunk="Test rule content")]
        )
        
        mock_brief.return_value = "Test negotiation brief"
        mock_email.return_value = "Test client email"
        
        # Test analysis
        response = self.client.post(f"/analyze?request_id={request_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert "parsed" in data
        assert "checklist" in data
        assert "brief" in data
        assert "client_email" in data
        assert "citations" in data
        assert data["request_id"] == request_id
    
    def test_analyze_without_documents(self):
        """Test /analyze with no documents ingested."""
        # Clear the document store to ensure test isolation
        from app.main import document_store
        document_store.clear()
        
        response = self.client.post("/analyze")
        assert response.status_code == 400
        assert "No documents to analyze" in response.json()["detail"]
    
    def test_analyze_invalid_request_id(self):
        """Test /analyze with invalid request ID."""
        response = self.client.post("/analyze?request_id=invalid-id")
        assert response.status_code == 404
        assert "Request ID not found" in response.json()["detail"]
    
    def test_list_requests(self):
        """Test /requests endpoint."""
        response = self.client.get("/requests")
        assert response.status_code == 200
        
        data = response.json()
        assert "requests" in data
        assert isinstance(data["requests"], list)
    
    def test_root_endpoint(self):
        """Test root endpoint serves HTML."""
        response = self.client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
    
    def test_api_cors(self):
        """Test CORS headers are present."""
        response = self.client.options("/healthz")
        # CORS should be enabled in the middleware
        assert response.status_code == 200
