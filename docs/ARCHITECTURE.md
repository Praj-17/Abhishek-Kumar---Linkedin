# GetGSA Architecture Documentation

## System Overview

GetGSA is a FastAPI-based microservice that processes GSA contracting documents using AI classification, RAG-based compliance checking, and automated report generation. The system is designed for scalability, security, and extensibility.

## Architecture Diagrams

### High-Level Data Flow
```
┌─────────────────┐
│   User Input    │
│ (Documents)     │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│    Frontend     │    │   API Gateway   │    │  PII Redaction  │
│                 │───▶│   (FastAPI)     │───▶│   Service       │
│ - Document Form │    │ - Request Val.  │    │ - Email Regex   │
│ - Results View  │    │ - Rate Limiting │    │ - Phone Regex   │
│ - Sample Data   │    │ - CORS          │    │ - Safe Storage  │
└─────────────────┘    └─────────┬───────┘    └─────────┬───────┘
                                 │                      │
                                 ▼                      │
                       ┌─────────────────┐              │
                       │  Document Store │              │
                       │                 │◀─────────────┘
                       │ - Redacted Text │
                       │ - Metadata      │
                       │ - Request IDs   │
                       └─────────┬───────┘
                                 │
                                 ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  AI Services    │    │ Document Proc.  │    │  RAG Service    │
│                 │◀───│                 │───▶│                 │
│ - OpenAI GPT    │    │ - Classification│    │ - Vector Store  │
│ - Classification│    │ - Field Extract │    │ - GSA Rules     │
│ - Brief Gen.    │    │ - Compliance    │    │ - Similarity    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                 │
                                 ▼
                       ┌─────────────────┐
                       │    Outputs      │
                       │                 │
                       │ - Checklist     │
                       │ - Brief         │
                       │ - Client Email  │
                       │ - Citations     │
                       └─────────────────┘
```

### Component Architecture
```
┌──────────────────────────────────────────────────────────────────┐
│                           GetGSA Application                     │
│                                                                  │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │   Presentation  │  │    Business     │  │      Data       │  │
│  │      Layer      │  │     Logic       │  │     Layer       │  │
│  │                 │  │                 │  │                 │  │
│  │ ┌─────────────┐ │  │ ┌─────────────┐ │  │ ┌─────────────┐ │  │
│  │ │ HTML/JS UI  │ │  │ │ FastAPI     │ │  │ │ Vector DB   │ │  │
│  │ │ Templates   │ │  │ │ Endpoints   │ │  │ │ (ChromaDB)  │ │  │
│  │ └─────────────┘ │  │ └─────────────┘ │  │ └─────────────┘ │  │
│  │                 │  │                 │  │                 │  │
│  └─────────────────┘  │ ┌─────────────┐ │  │ ┌─────────────┐ │  │
│                       │ │ AI Services │ │  │ │ Document    │ │  │
│  ┌─────────────────┐  │ │ (OpenAI)    │ │  │ │ Store       │ │  │
│  │   External      │  │ └─────────────┘ │  │ │ (In-Memory) │ │  │
│  │   Services      │  │                 │  │ └─────────────┘ │  │
│  │                 │  │ ┌─────────────┐ │  │                 │  │
│  │ ┌─────────────┐ │  │ │ PII         │ │  │ ┌─────────────┐ │  │
│  │ │ OpenAI API  │ │  │ │ Redaction   │ │  │ │ Logs        │ │  │
│  │ └─────────────┘ │  │ └─────────────┘ │  │ │ (Loguru)    │ │  │
│  │                 │  │                 │  │ └─────────────┘ │  │
│  └─────────────────┘  │ ┌─────────────┐ │  │                 │  │
│                       │ │ RAG Engine  │ │  └─────────────────┘  │
│                       │ └─────────────┘ │                      │
│                       │                 │                      │
│                       └─────────────────┘                      │
└──────────────────────────────────────────────────────────────────┘
```

## Core Components

### 1. API Layer (FastAPI)
- **Purpose**: HTTP API interface and request handling
- **Key Files**: `app/main.py`, `app/models.py`
- **Responsibilities**:
  - Request validation using Pydantic models
  - CORS middleware for browser compatibility
  - Rate limiting and input size validation
  - Error handling and logging
  - Static file serving for UI

### 2. AI Services (`app/services/ai_service.py`)
- **Purpose**: OpenAI integration and intelligent processing
- **Key Features**:
  - Document classification using GPT
  - Field extraction with regex and AI
  - NAICS to SIN code mapping
  - Negotiation brief generation
  - Client email draft creation
- **Abstention Policy**: Returns "unknown" type and low confidence when uncertain

### 3. RAG Service (`app/services/rag_service.py`)
- **Purpose**: Retrieval-Augmented Generation for policy compliance
- **Components**:
  - Vector store using Sentence Transformers
  - GSA Rules Pack (R1-R5) embedding
  - Similarity search for rule retrieval
  - Index persistence and loading
- **Scaling**: Can easily add new rule packs without code changes

### 4. PII Redaction Service (`app/services/pii_redaction.py`)
- **Purpose**: Secure handling of personally identifiable information
- **Features**:
  - Email pattern detection and redaction
  - Phone number pattern detection (multiple formats)
  - Extracted PII storage for analysis
  - Compliance with R5 requirements

### 5. Document Processing Pipeline
```
Input Docs → Classification → PII Redaction → Storage
                    ↓
                Field Extraction
                    ↓
             RAG Compliance Check
                    ↓
        Brief/Email Generation → Output
```

## Scaling Strategy (10 → 1,000 customers)

### Current Architecture (Demo)
- In-memory document storage
- Single-process FastAPI server
- Synchronous processing
- Local vector store

### Scaling Phase 1 (10-100 customers)
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Load Balancer │    │   FastAPI       │    │   PostgreSQL    │
│   (nginx)       │───▶│   (multiple     │───▶│   Database      │
└─────────────────┘    │   workers)      │    └─────────────────┘
                       └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │   Redis Cache   │    │   File Storage  │
                       │   (sessions)    │    │   (S3/MinIO)    │
                       └─────────────────┘    └─────────────────┘
```

**Changes Required**:
1. Replace in-memory storage with PostgreSQL
2. Add Redis for session management and caching
3. Move vector store to persistent storage
4. Add horizontal scaling with multiple workers
5. Implement async processing for large documents

### Scaling Phase 2 (100-1,000 customers)
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   API Gateway   │    │  Message Queue  │    │   Microservices │
│   (Kong/AWS)    │───▶│   (RabbitMQ)    │───▶│   Architecture  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                        │
                       ┌─────────────────┐              │
                       │   Vector DB     │◀─────────────┤
                       │   (Pinecone/    │              │
                       │   Weaviate)     │              │
                       └─────────────────┘              │
                                                        │
                       ┌─────────────────┐              │
                       │   Distributed   │◀─────────────┤
                       │   Database      │              │
                       │   (PostgreSQL   │              │
                       │   Cluster)      │              │
                       └─────────────────┘              │
                                                        │
                       ┌─────────────────┐              │
                       │   Container     │◀─────────────┘
                       │   Orchestration │
                       │   (Kubernetes)  │
                       └─────────────────┘
```

**Changes Required**:
1. Break into microservices:
   - Document ingestion service
   - AI processing service
   - RAG service
   - Report generation service
2. Add message queues for async processing
3. Use managed vector database (Pinecone, Weaviate)
4. Implement container orchestration
5. Add monitoring and observability
6. Implement distributed caching strategy

### Key Scaling Principles

1. **Stateless Services**: All services are stateless for horizontal scaling
2. **Queue-Based Processing**: Heavy AI operations run asynchronously
3. **Caching Strategy**: Cache frequently accessed rules and embeddings
4. **Database Sharding**: Partition data by customer/region
5. **CDN Integration**: Static assets and cached responses
6. **Auto-Scaling**: Container orchestration with CPU/memory triggers

## Adding "Pricing Pack v2" Without Breaking Changes

### Current Design Flexibility

The RAG service is designed for extensibility:

```python
# In rag_service.py
def _load_gsa_rules(self) -> List[Dict]:
    """Load rules from multiple sources"""
    rules = []
    
    # Load base GSA rules (R1-R5)
    rules.extend(self._load_base_rules())
    
    # Load pricing pack v2 (new)
    if self.settings.enable_pricing_pack_v2:
        rules.extend(self._load_pricing_pack_v2())
    
    return rules
```

### Migration Strategy

1. **Additive Changes Only**:
   ```python
   # New rules get new IDs (P1-P5) instead of modifying existing
   new_rules = [
       {"rule_id": "P1", "title": "Advanced Pricing", "content": "..."},
       {"rule_id": "P2", "title": "Volume Discounts", "content": "..."},
   ]
   ```

2. **Versioned API Responses**:
   ```python
   # API response includes rule pack version
   {
       "checklist": {...},
       "rule_pack_version": "1.0",
       "pricing_pack_version": "2.0",  # New field
       "citations": [...]
   }
   ```

3. **Backward Compatibility**:
   ```python
   # Compliance checking supports multiple rule sets
   def generate_policy_checklist(self, fields, rule_pack_version="1.0"):
       if rule_pack_version == "2.0":
           return self._check_v2_compliance(fields)
       return self._check_v1_compliance(fields)
   ```

4. **Database Migration**:
   ```sql
   -- Add new columns without dropping existing ones
   ALTER TABLE compliance_checks 
   ADD COLUMN pricing_pack_version VARCHAR(10) DEFAULT '1.0';
   
   ALTER TABLE rule_citations 
   ADD COLUMN rule_pack_source VARCHAR(50) DEFAULT 'base';
   ```

### Testing Strategy for New Versions

1. **Parallel Testing**: Run both v1 and v2 compliance checks
2. **A/B Testing**: Gradual rollout to subset of customers
3. **Regression Testing**: Ensure v1 functionality unchanged
4. **Integration Testing**: Test cross-version compatibility

## Security Architecture

### PII Protection Pipeline
```
Raw Document → PII Detection → Extraction → Redaction → Secure Storage
                     │             │           │
                     ▼             ▼           ▼
                 Regex Patterns  Metadata   [REDACTED]
                 Email/Phone     Separate    Markers
                                Storage
```

### Security Layers

1. **Input Validation**:
   - Pydantic model validation
   - Size limits and type checking
   - XSS prevention

2. **Data Protection**:
   - PII redaction before storage
   - Separate metadata storage
   - No sensitive data in logs

3. **API Security**:
   - Rate limiting
   - CORS configuration
   - Request size limits

4. **External API Security**:
   - OpenAI API key management
   - Request/response logging (without sensitive data)
   - Error handling without data leakage

## Performance Characteristics

### Current Performance Profile
- **Document Ingestion**: ~500ms per document (including AI classification)
- **Compliance Analysis**: ~1-2s (including RAG retrieval and brief generation)
- **Memory Usage**: ~100MB base + 50MB per vector index
- **Concurrent Users**: 10-20 (single process)

### Optimization Opportunities

1. **Caching**:
   - Rule embeddings (persistent across requests)
   - Classification results (for duplicate documents)
   - Field extraction patterns

2. **Async Processing**:
   - Parallel document processing
   - Background brief generation
   - Async OpenAI calls

3. **Model Optimization**:
   - Smaller embedding models for speed
   - Local models for classification
   - Batch processing for multiple documents

## Monitoring and Observability

### Key Metrics to Track

1. **Business Metrics**:
   - Documents processed per hour
   - Compliance pass/fail rates
   - Average processing time
   - Rule citation frequency

2. **Technical Metrics**:
   - API response times
   - Error rates by endpoint
   - Memory and CPU usage
   - OpenAI API costs

3. **Security Metrics**:
   - PII detection rates
   - Failed requests (potential attacks)
   - Rate limiting triggers

### Logging Strategy

Using Loguru with structured logging:
```python
logger.info("Document processed", 
           doc_id=doc_id, 
           type=doc_type, 
           confidence=confidence,
           processing_time=elapsed_time)
```

## Future Enhancements

1. **Multi-Agency Support**: Extend beyond GSA to other agencies
2. **Document Templates**: Generate compliant document templates
3. **Audit Trail**: Complete document processing history
4. **Bulk Processing**: Handle large document batches
5. **Real-time Collaboration**: Multi-user document review
6. **Mobile App**: Native mobile application
7. **Integration APIs**: Connect with existing procurement systems
