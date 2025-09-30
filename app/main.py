"""Main FastAPI application for GetGSA."""
import uuid
from typing import Dict, Any
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from loguru import logger

from config.settings import get_settings, setup_logging
from app.models import (
    IngestRequest, IngestResponse, AnalyzeResponse, HealthResponse,
    DocumentSummary, DocumentType
)
from app.services.pii_redaction import pii_redactor
from app.services.rag_service import gsa_rag
from app.services.ai_service import ai_service

# Initialize settings and logging
settings = get_settings()
setup_logging(settings)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown."""
    # Startup
    logger.info("Starting GetGSA application...")
    
    # Initialize RAG service
    gsa_rag.build_index()
    
    logger.info("GetGSA application started successfully")
    
    yield
    
    # Shutdown (if needed)
    logger.info("GetGSA application shutting down...")

# Create FastAPI app
app = FastAPI(
    title="GetGSA",
    description="AI + RAG system for GSA document processing and compliance checking",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
templates = Jinja2Templates(directory="templates")

# In-memory storage for demo (in production, use proper database)
document_store: Dict[str, Any] = {}

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """Serve the main UI page."""
    return templates.TemplateResponse(request, "index.html")

@app.get("/healthz", response_model=HealthResponse)
@app.options("/healthz")
async def health_check():
    """Health check endpoint."""
    return HealthResponse()

@app.post("/ingest", response_model=IngestResponse)
async def ingest_documents(request: IngestRequest):
    """
    Ingest and classify documents with PII redaction.
    
    - Classifies each document using AI
    - Extracts and stores PII separately
    - Stores redacted copies
    - Returns document summaries
    """
    try:
        logger.info(f"Ingesting {len(request.documents)} documents")
        
        # Generate request ID
        request_id = str(uuid.uuid4())
        
        # Check input size limits
        total_size = sum(len(doc.text) for doc in request.documents)
        if total_size > settings.max_input_size:
            raise HTTPException(
                status_code=413,
                detail=f"Total input size {total_size} exceeds limit {settings.max_input_size}"
            )
        
        doc_summaries = []
        processed_docs = []
        
        for doc in request.documents:
            # Classify document
            doc_type, confidence = ai_service.classify_document(
                doc.name, doc.text, doc.type_hint
            )
            
            # Redact PII
            redacted_text, extracted_pii = pii_redactor.redact_pii(doc.text)
            
            # Create document summary
            summary = DocumentSummary(
                name=doc.name,
                type=doc_type,
                confidence=confidence,
                extracted_fields=extracted_pii,
                redacted_text=redacted_text
            )
            doc_summaries.append(summary)
            
            # Store processed document
            processed_doc = {
                'name': doc.name,
                'type': doc_type,
                'original_text': doc.text,  # Keep for analysis
                'redacted_text': redacted_text,
                'extracted_pii': extracted_pii,
                'confidence': confidence
            }
            processed_docs.append(processed_doc)
        
        # Store in document store
        document_store[request_id] = {
            'timestamp': datetime.utcnow(),
            'documents': processed_docs,
            'analyzed': False
        }
        
        logger.info(f"Successfully ingested documents with request_id: {request_id}")
        
        return IngestResponse(
            doc_summaries=doc_summaries,
            request_id=request_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze_documents(request_id: str = None):
    """
    Analyze ingested documents and generate compliance checklist.
    
    - Extracts structured fields from documents
    - Generates policy-aware checklist using RAG
    - Creates negotiation brief and client email
    - Returns comprehensive analysis
    """
    try:
        # Get the most recent request if no ID provided
        if not request_id:
            if not document_store:
                raise HTTPException(status_code=400, detail="No documents to analyze")
            request_id = max(document_store.keys(), key=lambda x: document_store[x]['timestamp'])
        
        if request_id not in document_store:
            raise HTTPException(status_code=404, detail="Request ID not found")
        
        stored_data = document_store[request_id]
        documents = stored_data['documents']
        
        logger.info(f"Analyzing documents for request_id: {request_id}")
        
        # Extract structured fields
        extracted_fields = ai_service.extract_fields(documents)
        
        # Generate policy checklist using RAG
        checklist, citations = ai_service.generate_policy_checklist(extracted_fields)
        
        # Generate negotiation brief
        brief = ai_service.generate_negotiation_brief(checklist, extracted_fields, citations)
        
        # Generate client email
        client_email = ai_service.generate_client_email(checklist, extracted_fields)
        
        # Mark as analyzed
        document_store[request_id]['analyzed'] = True
        document_store[request_id]['analysis_timestamp'] = datetime.utcnow()
        
        logger.info(f"Successfully analyzed documents for request_id: {request_id}")
        
        # Determine version information
        rule_pack_version = "1.0"
        pricing_pack_version = "2.0" if settings.enable_pricing_pack_v2 else None
        
        return AnalyzeResponse(
            parsed=extracted_fields,
            checklist=checklist,
            brief=brief,
            client_email=client_email,
            citations=citations,
            request_id=request_id,
            rule_pack_version=rule_pack_version,
            pricing_pack_version=pricing_pack_version
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Document analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.get("/requests")
async def list_requests():
    """List all stored requests for debugging."""
    return {
        "requests": [
            {
                "request_id": req_id,
                "timestamp": data["timestamp"],
                "document_count": len(data["documents"]),
                "analyzed": data["analyzed"]
            }
            for req_id, data in document_store.items()
        ]
    }

@app.get("/rule-packs")
async def get_rule_packs():
    """Get information about loaded rule packs."""
    return gsa_rag.get_rule_pack_info()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
