"""Data models for GetGSA application."""
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field
from enum import Enum


class DocumentType(str, Enum):
    """Document type enumeration."""
    PROFILE = "profile"
    PAST_PERFORMANCE = "past_performance"
    PRICING = "pricing"
    UNKNOWN = "unknown"


class Document(BaseModel):
    """Input document model."""
    name: str = Field(..., description="Document name or identifier")
    type_hint: Optional[DocumentType] = Field(None, description="Optional document type hint")
    text: str = Field(..., description="Raw document text content")


class IngestRequest(BaseModel):
    """Request model for document ingestion."""
    documents: List[Document] = Field(..., description="List of documents to ingest")


class ExtractedFields(BaseModel):
    """Extracted fields from documents."""
    # Company Profile Fields
    company_name: Optional[str] = None
    uei: Optional[str] = None
    duns: Optional[str] = None
    naics_codes: List[str] = Field(default_factory=list)
    sin_codes: List[str] = Field(default_factory=list)
    poc_name: Optional[str] = None
    poc_email: Optional[str] = None
    poc_phone: Optional[str] = None
    address: Optional[str] = None
    sam_status: Optional[str] = None
    
    # Past Performance Fields
    past_performances: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Pricing Fields
    labor_categories: List[Dict[str, Any]] = Field(default_factory=list)


class ChecklistItem(BaseModel):
    """Individual checklist item."""
    rule_id: str = Field(..., description="Rule ID (R1-R5)")
    requirement: str = Field(..., description="Requirement description")
    status: bool = Field(..., description="Whether requirement is met")
    problems: List[str] = Field(default_factory=list, description="List of identified problems")
    evidence: Optional[str] = Field(None, description="Supporting evidence")


class PolicyChecklist(BaseModel):
    """Policy-aware checklist."""
    required_ok: bool = Field(..., description="Overall compliance status")
    items: List[ChecklistItem] = Field(..., description="Individual checklist items")
    problems: List[str] = Field(default_factory=list, description="Overall problems list")


class RuleCitation(BaseModel):
    """RAG rule citation."""
    rule_id: str = Field(..., description="Rule identifier")
    chunk: str = Field(..., description="Relevant rule text chunk")


class DocumentSummary(BaseModel):
    """Summary of processed document."""
    name: str
    type: DocumentType
    confidence: float = Field(..., ge=0.0, le=1.0)
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    redacted_text: str = Field(..., description="PII-redacted version of text")


class IngestResponse(BaseModel):
    """Response model for document ingestion."""
    doc_summaries: List[DocumentSummary]
    request_id: str


class AnalyzeResponse(BaseModel):
    """Response model for document analysis."""
    parsed: ExtractedFields
    checklist: PolicyChecklist
    brief: str = Field(..., description="Negotiation prep brief")
    client_email: str = Field(..., description="Client email draft")
    citations: List[RuleCitation] = Field(..., description="RAG rule citations")
    request_id: str
    rule_pack_version: str = Field(default="1.0", description="Base GSA rules pack version")
    pricing_pack_version: Optional[str] = Field(default=None, description="Pricing pack version if enabled")


class HealthResponse(BaseModel):
    """Health check response."""
    ok: bool = True
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    version: str = "1.0.0"
