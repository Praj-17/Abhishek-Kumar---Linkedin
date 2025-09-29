# GetGSA Security Documentation

## Security Overview

GetGSA handles sensitive government contracting documents containing personally identifiable information (PII) and business-sensitive data. This document outlines the security measures, data protection strategies, and abuse prevention mechanisms implemented in the system.

**Current Implementation**: Version 1.0.0 with comprehensive PII redaction, Loguru-based logging, and Docker security hardening.

## PII Redaction Strategy

### Automatic PII Detection and Redaction

The system implements comprehensive PII protection in compliance with GSA Rule R5 (Submission Hygiene):

#### Email Address Protection
```python
# Regex pattern for email detection
self.email_pattern = re.compile(
    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
    re.IGNORECASE
)

def extract_emails(self, text: str) -> List[str]:
    """Extract all email addresses from text."""
    return self.email_pattern.findall(text)

def redact_emails(self, text: str) -> str:
    """Redact email addresses from text."""
    return self.email_pattern.sub('[EMAIL_REDACTED]', text)
```

**Supported Email Formats**:
- Standard emails: `user@domain.com`
- Subdomains: `user@sub.domain.com`
- Plus addressing: `user+tag@domain.com`
- Dots in username: `first.last@domain.com`

#### Phone Number Protection
```python
# Multiple patterns for phone number detection
self.phone_patterns = [
    re.compile(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'),      # (123) 456-7890
    re.compile(r'\+1[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'), # +1 (123) 456-7890
    re.compile(r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b'),       # 123 456 7890
]

def extract_phones(self, text: str) -> List[str]:
    """Extract all phone numbers from text."""
    phones = []
    for pattern in self.phone_patterns:
        phones.extend(pattern.findall(text))
    return list(set(phones))  # Remove duplicates

def redact_phones(self, text: str) -> str:
    """Redact phone numbers from text."""
    redacted_text = text
    for pattern in self.phone_patterns:
        redacted_text = pattern.sub('[PHONE_REDACTED]', redacted_text)
    return redacted_text
```

**Supported Phone Formats**:
- `(415) 555-0100`
- `415-555-0100`
- `415.555.0100`
- `415 555 0100`
- `+1 (415) 555-0100`

### Redaction Process Flow

```
Raw Document Input
       ↓
PII Detection (Regex)
       ↓
Metadata Extraction ──→ Separate Secure Storage
       ↓                (emails[], phones[])
PII Replacement
       ↓
Redacted Document ──→ Primary Storage
([EMAIL_REDACTED], [PHONE_REDACTED])
```

### Complete PII Redaction Implementation
```python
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
```

### Data Segregation

**Redacted Storage** (Primary):
- All document text with PII markers
- Used for AI processing and display
- Safe for logging and caching

**Metadata Storage** (Secure):
- Original PII values in structured format
- Used only for analysis and reporting
- Restricted access and audit logging

## Input Validation and Size Limits

### Maximum Input Size Protection

```python
# In config/settings.py
class Settings(BaseSettings):
    max_input_size: int = 100000  # 100KB default, configurable

# In app/main.py
@app.post("/ingest", response_model=IngestResponse)
async def ingest_documents(request: IngestRequest):
    # Check input size limits
    total_size = sum(len(doc.text) for doc in request.documents)
    if total_size > settings.max_input_size:
        raise HTTPException(
            status_code=413,
            detail=f"Total input size {total_size} exceeds limit {settings.max_input_size}"
        )
```

**Size Limits Rationale**:
- **Memory Protection**: Prevents memory exhaustion attacks
- **Cost Control**: Limits OpenAI API token usage
- **Performance**: Maintains responsive user experience
- **Fair Usage**: Ensures system availability for all users

### Content Validation

**Document Structure Validation**:
```python
class Document(BaseModel):
    name: str = Field(..., description="Document name or identifier")
    type_hint: Optional[DocumentType] = Field(None, description="Optional document type hint")
    text: str = Field(..., description="Raw document text content")

class IngestRequest(BaseModel):
    documents: List[Document] = Field(..., description="List of documents to ingest")
```

**Input Sanitization**:
- HTML tag stripping (if processing web content)
- Unicode normalization
- Null byte removal
- Control character filtering

## Rate Limiting and Abuse Prevention

### API Rate Limiting

```python
RATE_LIMIT_PER_MINUTE = 60  # Configurable per environment

# Implementation using FastAPI middleware
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Rate limiting logic based on IP address
    pass
```

**Rate Limiting Strategy**:
- **Per-IP Limits**: 60 requests per minute per IP address
- **Sliding Window**: More sophisticated than fixed windows
- **Burst Allowance**: Short bursts allowed within limits
- **Graceful Degradation**: HTTP 429 with Retry-After header

### Resource Protection

**Memory Management**:
```python
# Document processing limits
MAX_CONCURRENT_REQUESTS = 10
MAX_DOCUMENTS_PER_REQUEST = 20
MAX_DOCUMENT_SIZE = 50000  # Per document

# AI service timeouts
OPENAI_TIMEOUT = 30  # seconds
RAG_RETRIEVAL_TIMEOUT = 10  # seconds
```

**CPU Protection**:
- Async processing for I/O operations
- Timeout limits on AI service calls
- Circuit breakers for external service failures
- Graceful degradation when resources are constrained

## Data Storage Security

### In-Memory Storage (Development)

**Current Implementation**:
```python
# Temporary storage for demo purposes
document_store: Dict[str, Any] = {}

# Structure:
{
    "request_id": {
        "timestamp": datetime,
        "documents": [
            {
                "redacted_text": str,
                "extracted_pii": {"emails": [], "phones": []},
                "metadata": {...}
            }
        ]
    }
}
```

**Security Considerations**:
- Data lost on service restart (privacy benefit)
- No persistent PII storage
- Memory-only access (no disk writes)
- Process isolation

## Docker Security Implementation

### Container Security
```dockerfile
# Create non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser
RUN chown -R appuser:appuser /app
USER appuser

# Set proper permissions
RUN chmod -R 755 /app

# Health check for container monitoring
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/healthz || exit 1
```

### Docker Security Features
- The application runs as a non-root user (`appuser`) inside the container
- Environment variables are used for sensitive configuration
- Health checks ensure the application is running properly
- All OpenAI API calls use only redacted document content
- Volume mounts are properly secured with appropriate permissions

## FastAPI Security Implementation

### CORS Configuration
```python
# In app/main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Request Validation
```python
# Pydantic models provide automatic validation
class Document(BaseModel):
    name: str = Field(..., description="Document name or identifier")
    type_hint: Optional[DocumentType] = Field(None, description="Optional document type hint")
    text: str = Field(..., description="Raw document text content")

# FastAPI automatically validates and returns 422 for invalid requests
```

### Error Handling
```python
@app.post("/ingest", response_model=IngestResponse)
async def ingest_documents(request: IngestRequest):
    try:
        # Processing logic
        pass
    except HTTPException:
        raise  # Re-raise HTTP exceptions
    except Exception as e:
        logger.error(f"Document ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")
```

### Production Storage Recommendations

**Database Security**:
```sql
-- Separate tables for redacted vs. sensitive data
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    redacted_text TEXT NOT NULL,
    document_type VARCHAR(50),
    confidence DECIMAL(3,2),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE pii_metadata (
    id UUID PRIMARY KEY,
    document_id UUID REFERENCES documents(id),
    pii_type VARCHAR(20) NOT NULL, -- 'email' or 'phone'
    pii_hash VARCHAR(64) NOT NULL, -- SHA-256 hash
    created_at TIMESTAMP DEFAULT NOW()
);
```

**Encryption Strategy**:
- **At Rest**: Database-level encryption (TDE)
- **In Transit**: TLS 1.3 for all connections
- **Application Level**: Additional encryption for PII metadata
- **Key Management**: Hardware Security Modules (HSMs) or cloud KMS

## External API Security

### OpenAI API Integration

**API Key Protection**:
```python
# Environment variable storage
openai_api_key = os.getenv("OPENAI_API_KEY")

# Never log API keys
logger.info("Making OpenAI request", 
           model=model, 
           prompt_length=len(prompt))
# API key not included in logs
```

**Request Security**:
- Official OpenAI Python client library
- TLS encryption for all requests
- No sensitive data in API calls (only redacted text)
- Request/response size limits
- Timeout protection

**Error Handling**:
```python
try:
    response = openai_client.chat.completions.create(...)
except OpenAIError as e:
    # Log error without exposing sensitive details
    logger.error("OpenAI API call failed", error_type=type(e).__name__)
    return fallback_response()
```

### Data Minimization for AI Processing

**Only Redacted Data to AI**:
```python
def classify_document(self, text):
    # Ensure text is already redacted
    if "[EMAIL_REDACTED]" in text or "[PHONE_REDACTED]" in text:
        logger.info("Processing redacted document")
    else:
        logger.warning("Potentially unredacted content in AI processing")
    
    # Send only necessary content (first 2000 chars)
    truncated_text = text[:2000]
    return self._call_openai_api(truncated_text)
```

## Logging and Monitoring Security

### Secure Logging Practices with Loguru

**Loguru Configuration**:
```python
# In config/settings.py
def setup_logging(settings: Settings):
    """Setup logging configuration using Loguru."""
    logger.remove()  # Remove default handler
    
    # Console logging with colors
    logger.add(
        sink=lambda msg: print(msg, end=""),
        level=settings.log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True
    )
    
    # File logging with rotation
    os.makedirs(settings.logs_dir, exist_ok=True)
    logger.add(
        sink=f"{settings.logs_dir}/app.log",
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="1 day",
        retention="30 days",
        compression="zip"
    )
```

**What We Log**:
```python
# Safe logging examples
logger.info(f"Ingesting {len(request.documents)} documents")
logger.info(f"Successfully ingested documents with request_id: {request_id}")
logger.info(f"Redacted {len(extracted_emails)} emails and {len(extracted_phones)} phone numbers")
logger.info(f"Analyzing documents for request_id: {request_id}")
logger.info(f"Successfully analyzed documents for request_id: {request_id}")
```

**What We DON'T Log**:
- Original document text (before redaction)
- Extracted emails or phone numbers
- OpenAI API keys or responses containing PII
- User IP addresses (in production logs)
- Any personally identifiable information

### Audit Trail

**Security Events to Track**:
```python
# Security-relevant events
logger.warning("Rate limit exceeded", 
              client_ip=client_ip,
              endpoint=endpoint)

logger.error("Input size limit exceeded",
            attempted_size=size,
            limit=MAX_INPUT_SIZE)

logger.info("PII detection triggered",
           doc_id=doc_id,
           pii_types_found=["email", "phone"])
```

## Network Security

### CORS Configuration

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],  # Specific origins in production
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
```

**Production CORS Policy**:
- Specific origin allowlist (no wildcards)
- Credentials allowed only for authenticated sessions
- Limited HTTP methods
- Content-Type and Authorization headers only

### Content Security Policy

```html
<!-- Recommended CSP headers for production -->
<meta http-equiv="Content-Security-Policy" 
      content="default-src 'self'; 
               script-src 'self' 'unsafe-inline'; 
               style-src 'self' 'unsafe-inline';
               img-src 'self' data:;
               connect-src 'self' https://api.openai.com;">
```

## Input Sanitization and XSS Prevention

### Frontend Protection

**HTML Escaping**:
```javascript
// Escape user input before display
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Safe display of results
document.getElementById('results').innerHTML = 
    `<pre>${escapeHtml(analysisResult)}</pre>`;
```

**Content Validation**:
```python
# Backend validation
def sanitize_document_name(name: str) -> str:
    # Remove HTML tags, limit length, validate characters
    cleaned = re.sub(r'<[^>]*>', '', name)
    cleaned = cleaned[:200]  # Truncate
    return cleaned.strip()
```

## Environment and Configuration Security

### Environment Variables

**Required Security Settings**:
```bash
# .env file (never commit to git)
OPENAI_API_KEY=sk-your-secret-key-here
LOG_LEVEL=INFO
MAX_INPUT_SIZE=100000
RATE_LIMIT_PER_MINUTE=60

# Production additional settings
DATABASE_URL=postgresql://user:pass@host/db
REDIS_URL=redis://host:6379
ENVIRONMENT=production
DEBUG=false
```

**Configuration Validation**:
```python
class Settings(BaseSettings):
    openai_api_key: str = Field(..., min_length=20)
    debug: bool = False
    
    @validator('openai_api_key')
    def validate_api_key(cls, v):
        if not v.startswith('sk-'):
            raise ValueError('Invalid OpenAI API key format')
        return v
```

## Incident Response Plan

### Security Incident Types

1. **PII Exposure**: Unredacted PII in logs or responses
2. **Data Breach**: Unauthorized access to stored documents
3. **API Abuse**: Automated attacks or rate limit violations
4. **System Compromise**: Malware, unauthorized access, or data corruption

### Response Procedures

**Immediate Response**:
1. **Isolate**: Stop the affected service/component
2. **Assess**: Determine scope and impact
3. **Notify**: Alert stakeholders and users if necessary
4. **Document**: Log all response actions

**PII Exposure Response**:
```python
# Emergency PII cleanup procedure
def emergency_pii_cleanup():
    logger.critical("Emergency PII cleanup initiated")
    
    # Clear in-memory store
    document_store.clear()
    
    # Purge logs containing PII (if any)
    # (This should never happen with proper redaction)
    
    # Notify monitoring systems
    send_alert("PII_EXPOSURE_DETECTED")
```

## Security Testing and Validation

### Automated Security Tests

**PII Redaction Testing**:
```python
def test_comprehensive_pii_redaction():
    test_text = """
    Contact John Doe at john.doe@company.com 
    or call (555) 123-4567 for more information.
    Secondary contact: jane+admin@example.org
    Mobile: +1-555-987-6543
    """
    
    redacted, pii = pii_redactor.redact_pii(test_text)
    
    # Verify no PII remains in redacted text
    assert "@" not in redacted
    assert "555" not in redacted
    assert "[EMAIL_REDACTED]" in redacted
    assert "[PHONE_REDACTED]" in redacted
    
    # Verify PII was captured
    assert len(pii['emails']) == 2
    assert len(pii['phones']) == 2
```

**Input Validation Testing**:
```python
def test_oversized_input_rejection():
    oversized_doc = Document(
        name="Large Document",
        text="x" * 150000  # Exceeds 100KB limit
    )
    
    with pytest.raises(HTTPException) as exc_info:
        response = client.post("/ingest", 
                              json={"documents": [oversized_doc.dict()]})
    
    assert exc_info.value.status_code == 413
```

### Manual Security Reviews

**Quarterly Security Checklist**:
- [ ] Review and test PII redaction patterns
- [ ] Validate input size and rate limits
- [ ] Audit logging for sensitive data exposure
- [ ] Test emergency response procedures
- [ ] Review external API security configurations
- [ ] Update security documentation
- [ ] Penetration testing of public endpoints

## Compliance and Regulatory Considerations

### Government Security Requirements

**FISMA Compliance Considerations**:
- Security categorization (likely Low impact)
- Continuous monitoring
- Incident response procedures
- Access controls and authentication

**Privacy Act Compliance**:
- PII identification and protection
- Data minimization principles
- Individual privacy protections
- System of records notices (if applicable)

### Data Retention Policies

**Development Environment**:
- In-memory storage only
- Data cleared on restart
- No persistent PII storage

**Production Recommendations**:
```python
# Automated data retention
@scheduled_task(cron="0 2 * * *")  # Daily at 2 AM
def cleanup_old_data():
    cutoff_date = datetime.now() - timedelta(days=90)
    
    # Remove old redacted documents
    db.delete().where(Document.created_at < cutoff_date).execute()
    
    # Remove old PII metadata
    db.delete().where(PIIMetadata.created_at < cutoff_date).execute()
    
    logger.info("Automated data cleanup completed")
```

## Security Monitoring and Alerting

### Key Security Metrics

**Real-time Monitoring**:
- Failed authentication attempts
- Rate limiting triggers
- Input size violations
- PII detection events
- API error rates
- Unusual traffic patterns

**Alert Conditions**:
```python
# Example alerting thresholds
ALERTS = {
    "rate_limit_violations": {
        "threshold": 10,  # per minute
        "severity": "warning"
    },
    "input_size_violations": {
        "threshold": 5,   # per hour
        "severity": "warning"
    },
    "api_errors": {
        "threshold": 0.05,  # 5% error rate
        "severity": "critical"
    }
}
```

This security documentation should be reviewed and updated regularly as the system evolves and new threats emerge.
