# GetGSA: AI + RAG Document Processing System

A FastAPI-based application that intelligently processes GSA (General Services Administration) contracting documents using AI classification, RAG (Retrieval-Augmented Generation) for policy compliance checking, and automated report generation.

## Features

- **AI Document Classification** - Automatically classify GSA documents (profiles, past performance, pricing)
- **PII Redaction** - Secure redaction of emails and phone numbers per R5 requirements
- **RAG-Based Compliance** - Policy-aware checklist generation using GSA Rules Pack (R1-R5)
- **Automated Reports** - Generate negotiation briefs and client emails
- **Single-Page UI** - Clean, responsive interface for document upload and analysis
- **Comprehensive Testing** - Full test harness with unit tests and RAG validation

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend UI   │    │   FastAPI API   │    │  AI Services    │
│                 │───▶│                 │───▶│                 │
│ - Document Input│    │ - /ingest       │    │ - OpenAI GPT    │
│ - Results View  │    │ - /analyze      │    │ - Classification│
│ - Sample Data   │    │ - /healthz      │    │ - Field Extract │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │  Core Services  │    │   Data Layer    │
                       │                 │───▶│                 │
                       │ - PII Redaction │    │ - Vector Store  │
                       │ - RAG Service   │    │ - Document Store│
                       │ - AI Processing │    │ - Logs          │
                       └─────────────────┘    └─────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.8+
- OpenAI API key
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd getgsa
   ```

2. **Install dependencies**
   ```bash
   make install
   # or manually: pip install -r requirements.txt
   ```

3. **Set up environment**
   ```bash
   make setup-env
   # Edit .env file and add your OpenAI API key
   ```

4. **Run tests**
   ```bash
   make test
   ```

5. **Start the application**
   ```bash
   make run
   ```

6. **Access the application**
   - UI: http://localhost:8000
   - API Docs: http://localhost:8000/docs
   - Health Check: http://localhost:8000/healthz

## API Endpoints

### POST /ingest
Ingest and classify documents with PII redaction.

**Request:**
```json
{
  "documents": [
    {
      "name": "Company Profile",
      "type_hint": "profile",
      "text": "Acme Robotics LLC\\nUEI: ABC123DEF456\\n..."
    }
  ]
}
```

**Response:**
```json
{
  "doc_summaries": [
    {
      "name": "Company Profile",
      "type": "profile",
      "confidence": 0.95,
      "extracted_fields": {"emails": ["jane@acme.co"], "phones": ["415-555-0100"]},
      "redacted_text": "Acme Robotics LLC\\n..."
    }
  ],
  "request_id": "uuid-string"
}
```

### POST /analyze
Analyze documents and generate compliance checklist.

**Query Parameters:**
- `request_id` (optional): Specific request to analyze

**Response:**
```json
{
  "parsed": {
    "company_name": "Acme Robotics LLC",
    "uei": "ABC123DEF456",
    "duns": "123456789",
    ...
  },
  "checklist": {
    "required_ok": true,
    "items": [
      {
        "rule_id": "R1",
        "requirement": "UEI, DUNS, SAM registration...",
        "status": true,
        "problems": [],
        "evidence": "UEI: ABC123DEF456, DUNS: 123456789"
      }
    ]
  },
  "brief": "Negotiation prep brief...",
  "client_email": "Email draft...",
  "citations": [
    {"rule_id": "R1", "chunk": "Required: UEI (12 chars)..."}
  ],
  "request_id": "uuid-string"
}
```

### GET /healthz
Health check endpoint.

## GSA Rules Pack (R1-R5)

The system validates against these GSA compliance rules:

- **R1 - Identity & Registry**: UEI (12 chars), DUNS (9 digits), active SAM.gov registration, valid POC contact
- **R2 - NAICS & SIN Mapping**: Valid NAICS codes mapped to SIN codes (541511→54151S, etc.)
- **R3 - Past Performance**: At least 1 performance ≥ $25,000 within 36 months
- **R4 - Pricing & Catalog**: Structured labor categories with rates and units
- **R5 - Submission Hygiene**: PII redaction requirements

## Testing

Run the complete test suite:
```bash
make test
```

Run specific test categories:
```bash
make test-pii          # PII redaction tests
make test-compliance   # Compliance rule tests  
make test-rag         # RAG service tests
make test-api         # API endpoint tests
```

## Sample Data

The application includes sample GSA documents for testing:

- **Company Profile**: Acme Robotics LLC with UEI, DUNS, NAICS codes
- **Past Performance**: Two records, one below and one above $25K threshold
- **Pricing Sheet**: Labor categories with hourly rates

Load sample data using the "Load Sample GSA Submission" button in the UI.

## Development

### Project Structure
```
├── app/
│   ├── main.py              # FastAPI application
│   ├── models.py            # Pydantic data models
│   └── services/
│       ├── ai_service.py    # OpenAI integration
│       ├── pii_redaction.py # PII redaction service
│       └── rag_service.py   # RAG and vector store
├── config/
│   └── settings.py          # Configuration management
├── templates/
│   └── index.html          # Frontend UI
├── tests/
│   ├── test_pii_redaction.py
│   ├── test_compliance_rules.py
│   ├── test_rag_service.py
│   └── test_api_endpoints.py
├── requirements.txt         # Python dependencies
├── Makefile                # Development commands
└── README.md               # This file
```

### Adding New Rules

1. Update `GSARulesRAG._load_gsa_rules()` in `app/services/rag_service.py`
2. Add compliance checking logic in `AIService._check_rule_compliance()`
3. Add test cases in `tests/test_compliance_rules.py`
4. Rebuild the vector index

### Configuration

Environment variables (set in `.env`):
- `OPENAI_API_KEY`: Your OpenAI API key (required)
- `OPENAI_MODEL`: Model to use (default: gpt-3.5-turbo)
- `LOG_LEVEL`: Logging level (default: INFO)
- `MAX_INPUT_SIZE`: Maximum input size in characters (default: 100000)

## Security Considerations

- PII is automatically redacted from stored documents
- Input size limits prevent abuse
- API rate limiting (configurable)
- No sensitive data in logs
- OpenAI API calls use official client library

## Production Deployment

1. Set environment variables in production
2. Use a proper database instead of in-memory storage
3. Configure reverse proxy (nginx/Apache)
4. Set up monitoring and logging
5. Consider GPU acceleration for local embeddings

```bash
# Production run
make run-prod
```

## License

[Specify your license here]

## Support

For questions or issues:
1. Check the documentation in the `docs/` folder
2. Review test cases for usage examples
3. Open an issue in the repository
