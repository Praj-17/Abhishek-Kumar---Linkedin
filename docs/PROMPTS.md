# GetGSA Prompts and AI Strategy Documentation

## Overview

This document details the prompts, reasoning strategies, and abstention policies used in GetGSA's AI-powered document processing system. The system uses OpenAI's GPT-3.5-turbo for classification, field extraction, and report generation with built-in safeguards against hallucination.

**Current Implementation**: Structured JSON responses with temperature controls and comprehensive error handling.

## AI Integration Points

### 1. Document Classification
### 2. Field Extraction (LLM-based)
### 3. Policy Compliance Checking
### 4. Negotiation Brief Generation  
### 5. Client Email Generation

## Document Classification

### Purpose
Automatically classify uploaded documents into GSA document types (profile, past_performance, pricing, unknown).

### Prompt Template
```python
prompt = f"""
Classify the following document into one of these categories:
- profile: Company profile with UEI, DUNS, NAICS codes, contact info
- past_performance: Past performance record with customer, contract details, value
- pricing: Pricing sheet with labor categories and rates
- unknown: Cannot determine or mixed content

Document name: {document_name}
Type hint: {type_hint or 'None'}

Document content:
{document_text[:2000]}  # Limit to first 2000 chars

Respond with JSON format:
{{
    "type": "profile|past_performance|pricing|unknown",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}

If you're uncertain, use "unknown" and low confidence.
"""
```

### System Message
```
You are a document classifier for GSA contracting documents. Be precise and conservative with confidence scores. Always respond with valid JSON.
```

### API Configuration
```python
response = self.client.chat.completions.create(
    model=self.settings.openai_model,
    messages=[
        {"role": "system", "content": "You are a document classifier for GSA contracting documents. Be precise and conservative with confidence scores. Always respond with valid JSON."},
        {"role": "user", "content": prompt}
    ],
    temperature=0.1,
    max_tokens=200,
    response_format={"type": "json_object"}
)
```

## Field Extraction (LLM-based)

### Purpose
Extract structured data from classified documents using specialized prompts for each document type.

### Profile Field Extraction
```python
prompt = f"""
Extract structured data from this company profile document. Return JSON format.

Document text:
{text}

Extract these fields (return null if not found):
- company_name: Company name
- uei: UEI code (should be 12 characters)
- duns: DUNS number (should be 9 digits)
- naics_codes: Array of NAICS codes (6-digit numbers)
- poc_name: Point of contact name
- poc_email: Point of contact email
- poc_phone: Point of contact phone number
- address: Company address
- sam_status: SAM.gov registration status (registered/not registered)

Return JSON format:
{{
    "company_name": "string or null",
    "uei": "string or null",
    "duns": "string or null", 
    "naics_codes": ["array", "of", "codes"] or [],
    "poc_name": "string or null",
    "poc_email": "string or null",
    "poc_phone": "string or null",
    "address": "string or null",
    "sam_status": "string or null"
}}

Be precise with data formats. If UEI is not exactly 12 characters or DUNS not 9 digits, return null.
"""
```

**API Configuration**:
```python
temperature=0.0,  # Deterministic for data extraction
max_tokens=500,
response_format={"type": "json_object"}
```

### Past Performance Field Extraction
```python
prompt = f"""
Extract structured past performance data from this document. Return JSON format.

Document text:
{text}

Find all past performance records and extract these fields for each:
- customer: Customer/client name
- contract: Contract title/description  
- value: Contract value as integer (remove $ and commas)
- period: Contract period/dates
- contact_name: Customer contact person name
- contact_email: Customer contact email

Return JSON format:
{{
    "past_performances": [
        {{
            "customer": "string or null",
            "contract": "string or null", 
            "value": number or null,
            "period": "string or null",
            "contact_name": "string or null",
            "contact_email": "string or null"
        }}
    ]
}}

Extract ALL past performance records found. Convert values like "$82,500" to 82500.
If no past performance records found, return empty array.
"""
```

### Pricing Field Extraction
```python
prompt = f"""
Extract structured pricing data from this document. Return JSON format.

Document text:
{text}

Find all labor categories/pricing rows and extract these fields for each:
- category: Labor category name/title
- rate: Rate/price (extract numeric value)
- unit: Unit of measurement (Hour, Day, etc.)

Return JSON format:
{{
    "labor_categories": [
        {{
            "category": "string or null",
            "rate": "string or null",
            "unit": "string or null"
        }}
    ]
}}

Extract ALL pricing rows found. Look for patterns like:
- "Senior Developer, 185, Hour"
- "Project Manager: $165/Hour" 
- Any tabular or structured pricing data

If no pricing data found, return empty array.
"""
```

## Policy Compliance Checking

### Purpose
Systematically check extracted fields against GSA rules (R1-R5) to generate compliance checklists.

### Rule-Based Compliance Logic
```python
def _check_rule_compliance(self, rule: Dict, fields: ExtractedFields) -> Tuple[ChecklistItem, List[str]]:
    """Check compliance for a specific rule."""
    rule_id = rule['rule_id']
    problems = []
    status = True
    evidence = ""
    
    if rule_id == "R1":  # Identity & Registry
        requirement = "UEI (12 chars), DUNS (9 digits), active SAM.gov registration, valid POC email and phone"
        
        if not fields.uei or len(fields.uei) != 12:
            problems.append("missing_uei")
            status = False
        
        if not fields.duns or len(fields.duns) != 9:
            problems.append("missing_duns")
            status = False
        
        # ... additional R1 checks
    
    elif rule_id == "R3":  # Past Performance
        requirement = "At least 1 past performance ≥ $25,000 within last 36 months"
        
        qualifying_pp = [pp for pp in fields.past_performances if pp.get('value', 0) >= 25000]
        
        if not qualifying_pp:
            problems.append("past_performance_min_value_not_met")
            status = False
```

### Abstention Strategy
- **Conservative Confidence**: Confidence scores reflect actual certainty
- **Unknown Category**: Used when document type is unclear or mixed
- **Low Confidence Threshold**: < 0.7 confidence suggests manual review needed
- **Content Limits**: Only first 2000 characters analyzed to prevent token overuse
- **Rule Compliance**: Binary pass/fail with specific problem identification

### Example Classifications

**High Confidence Profile (0.95)**:
```
Document: "Acme Corp\nUEI: ABC123DEF456\nDUNS: 123456789\nPOC: John@acme.com"
Reasoning: "Clear company profile with required identifiers UEI and DUNS"
```

**Low Confidence Mixed (0.3)**:
```
Document: "Meeting notes about pricing discussion and past contracts"
Reasoning: "Contains elements of both pricing and past performance but lacks structure"
```

## Negotiation Brief Generation

### Purpose
Generate strategic briefing documents for GSA contracting officers preparing for vendor negotiations.

### Prompt Template
```python
prompt = f"""
Generate a concise negotiation prep brief (2-3 paragraphs) for a GSA contracting review.

COMPANY PROFILE:
- Company: {fields.company_name or 'Unknown'}
- UEI: {fields.uei or 'Missing'}
- DUNS: {fields.duns or 'Missing'}
- NAICS: {', '.join(fields.naics_codes) if fields.naics_codes else 'Missing'}
- Past Performances: {len(fields.past_performances)}
- Labor Categories: {len(fields.labor_categories)}

COMPLIANCE STATUS: {"✓ Compliant" if checklist.required_ok else "✗ Non-compliant"}
PROBLEMS IDENTIFIED: {problems_summary}

GSA RULES CONTEXT:
{rules_context}

Focus on:
1. What's strong/weak in their submission
2. Where to push on pricing/completeness
3. Specific compliance gaps to address
4. Cite relevant rule IDs (R1-R5)

Be direct and actionable for contract negotiations.
"""
```

### API Configuration
```python
response = self.client.chat.completions.create(
    model=self.settings.openai_model,
    messages=[
        {"role": "system", "content": "You are a GSA contracting specialist preparing for vendor negotiations. Be concise and focus on actionable insights."},
        {"role": "user", "content": prompt}
    ],
    temperature=0.3,
    max_tokens=500
)
```

### Current Implementation Features
- **RAG Context Integration**: Uses retrieved GSA rules for context
- **Problem Summary**: Automatically summarizes compliance issues
- **Evidence-Based**: Cites specific rule violations with evidence
- **Actionable Focus**: Emphasizes negotiation strategy and next steps

### Output Strategy
- **Professional Tone**: Formal but readable business language
- **Action-Oriented**: Specific recommendations for negotiation
- **Rule Citations**: Reference specific GSA rules (R1-R5) with evidence
- **Risk Assessment**: Highlight compliance gaps and their implications
- **Length Control**: 2-3 paragraphs maximum for usability

### Example Brief Output
```
**NEGOTIATION BRIEF - Acme Robotics LLC**

STRENGTHS: Company demonstrates solid technical capabilities with two past performance records totaling $100,500 in government contracts. Their registration status is current with valid UEI (ABC123DEF456) and DUNS (123456789) per R1 requirements. NAICS codes properly map to SIN 54151S for software development services per R2.

CONCERNS: Primary weakness is past performance threshold compliance - PP-1 at $18,000 falls below the $25,000 minimum required by R3, leaving only one qualifying performance record. This creates elevated risk for contract award. Additionally, pricing structure lacks detail on overtime rates and geographic adjustments that may be needed for this engagement.

NEGOTIATION STRATEGY: Push for additional past performance documentation or consider requiring teaming arrangement with established prime contractor. Focus pricing discussions on rate substantiation and ensure all labor categories include fully-burdened rates with clear escalation terms. Request clarification on subcontracting approach given limited qualifying experience per R3.
```

## Client Email Generation

### Purpose
Create professional correspondence to vendors about their GSA submission status and next steps.

### Prompt Template
```python
prompt = f"""
Generate a polite, professional email to a GSA vendor about their submission review.

COMPANY: {fields.company_name or 'Vendor'}
COMPLIANCE STATUS: {"Complete" if checklist.required_ok else "Incomplete"}
MISSING ITEMS: {missing_summary}

The email should:
1. Thank them for their submission
2. List any missing items clearly
3. Provide next steps
4. Be professional but friendly
5. Keep it concise (under 200 words)

Use a standard business email format with subject line.
"""
```

### API Configuration
```python
response = self.client.chat.completions.create(
    model=self.settings.openai_model,
    messages=[
        {"role": "system", "content": "You are a GSA contracting officer writing professional correspondence to vendors."},
        {"role": "user", "content": prompt}
    ],
    temperature=0.2,
    max_tokens=300
)
```

### Current Implementation Features
- **Automated Problem Detection**: Extracts missing items from compliance checklist
- **Professional Tone**: Consistent with government contracting standards
- **Clear Action Items**: Specific requirements and timelines
- **Error Handling**: Graceful fallback for generation failures

## Error Handling and Fallbacks

### JSON Parsing Failures
```python
try:
    result = json.loads(content)
    doc_type = DocumentType(result["type"])
    confidence = float(result["confidence"])
except json.JSONDecodeError as e:
    logger.error(f"JSON parsing failed for document '{document_name}': {e}")
    return DocumentType.UNKNOWN, 0.0
```

### OpenAI API Failures
```python
try:
    response = self.client.chat.completions.create(...)
    return process_result(response)
except Exception as e:
    logger.error(f"AI service failed: {e}")
    return fallback_response()
```

### Fallback Strategies
- **Classification**: Return "unknown" type with 0.0 confidence
- **Field Extraction**: Return empty/null values for missing fields
- **Brief Generation**: Return "Brief generation failed - manual review required"
- **Email Generation**: Return "Email generation failed - manual draft required"

### Output Guidelines
- **Professional Courtesy**: Warm but businesslike tone
- **Clear Action Items**: Specific missing items with references
- **Reasonable Timelines**: Standard government response expectations
- **Contact Information**: Clear path for questions
- **Compliance Focus**: Emphasize regulatory requirements

### Example Email Output
```
Subject: GSA Submission Review - Acme Robotics LLC

Dear Ms. Smith,

Thank you for submitting your GSA contracting documentation. Our initial review has identified the following items that require attention:

MISSING ITEMS:
- Past performance record meeting the $25,000 minimum threshold (R3 requirement)
- Complete labor category descriptions including overtime rate basis
- Updated SAM.gov registration verification

NEXT STEPS:
Please provide the missing documentation within 10 business days. Once received, we will complete our review and notify you of the evaluation results. 

If you have questions about these requirements, please contact our procurement office at [contact information].

We appreciate your interest in GSA contracting opportunities.

Best regards,
GSA Contracting Office
```

## Abstention and Guardrails

### Core Abstention Policy

**When to Abstain**:
1. **Low Confidence**: Any operation with < 0.5 confidence
2. **Insufficient Data**: Missing critical document content
3. **Mixed Signals**: Contradictory information in documents
4. **Unknown Patterns**: Content outside training domain

**How to Abstain**:
```python
# Classification abstention
return DocumentType.UNKNOWN, 0.0

# Brief generation abstention
return "Brief generation failed - manual review required."

# Email generation abstention  
return "Email generation failed - manual draft required."
```

### Hallucination Prevention

**Field Extraction Safeguards**:
- Regex validation for structured data (UEI, DUNS, NAICS)
- Cross-verification between AI extraction and pattern matching
- Conservative confidence scoring
- Explicit marking of missing vs. uncertain data

**Report Generation Safeguards**:
- Only reference data actually present in submission
- Cite specific rule numbers and evidence
- Avoid speculation about vendor capabilities
- Include uncertainty markers when appropriate

### Error Handling Strategy

**Graceful Degradation**:
```python
try:
    ai_result = openai_call(prompt)
    return process_result(ai_result)
except Exception as e:
    logger.error(f"AI service failed: {e}")
    return fallback_classical_method()
```

**Fallback Methods**:
- **Classification**: Keyword-based heuristics
- **Field Extraction**: Pure regex extraction
- **Report Generation**: Template-based responses

## Temperature and Model Settings

### Classification (High Precision)
```python
temperature=0.1          # Minimize randomness
max_tokens=200          # Limit response length
model="gpt-3.5-turbo"   # Cost-effective for structured tasks
response_format={"type": "json_object"}  # Ensure structured output
```

### Field Extraction (Deterministic)
```python
temperature=0.0          # Completely deterministic for data extraction
max_tokens=500-800      # Sufficient for structured field extraction
model="gpt-3.5-turbo"   # Reliable for structured data
response_format={"type": "json_object"}  # Structured output required
```

### Brief Generation (Balanced)
```python
temperature=0.3          # Allow some creativity while staying factual
max_tokens=500          # Sufficient for 2-3 paragraphs
model="gpt-3.5-turbo"   # Good balance of cost and quality
```

### Email Generation (Professional)
```python
temperature=0.2          # Consistent professional tone
max_tokens=300          # Concise business correspondence
model="gpt-3.5-turbo"   # Reliable for business writing
```

### Embedding Model (RAG)
```python
model="text-embedding-3-small"  # 1536 dimensions, cost-effective
dimensions=1536                 # Standard embedding size
```

## Prompt Engineering Best Practices

### 1. Clear Structure
- **Role Definition**: Specify the AI's role and expertise
- **Task Description**: Clear, unambiguous instructions
- **Output Format**: Explicit formatting requirements
- **Examples**: When helpful, provide input/output examples

### 2. Context Management
- **Relevant Data Only**: Include only necessary context
- **Token Limits**: Respect model context windows
- **Structured Input**: Use consistent formatting for data

### 3. Quality Controls
- **Validation Rules**: Specify what constitutes valid output
- **Confidence Indicators**: Request uncertainty estimates
- **Fallback Instructions**: Clear guidance for edge cases

### 4. Iterative Improvement
- **A/B Testing**: Compare prompt variations
- **Performance Monitoring**: Track accuracy and usefulness
- **User Feedback**: Incorporate real-world usage patterns

## Model Performance Monitoring

### Key Metrics

**Classification Accuracy**:
- True positive rate by document type
- Confidence calibration (are 90% confidence predictions right 90% of the time?)
- User correction frequency

**Brief Quality**:
- User satisfaction scores
- Actionability ratings
- Factual accuracy verification

**Email Appropriateness**:
- Professional tone consistency
- Completeness of required information
- Vendor feedback

### Continuous Improvement

**Prompt Refinement**:
- Regular review of edge cases
- A/B testing of prompt variations
- Integration of user feedback

**Model Updates**:
- Evaluation of newer model versions
- Fine-tuning considerations for specialized use cases
- Cost vs. performance optimization

## Local Model Considerations

### When to Use Local Models
- **Privacy Requirements**: Sensitive document processing
- **Cost Optimization**: High-volume processing
- **Latency Requirements**: Real-time responses needed
- **Offline Operation**: Air-gapped environments

### Recommended Local Models
- **Classification**: DistilBERT, RoBERTa fine-tuned on document types
- **Embeddings**: all-MiniLM-L6-v2 (already implemented)
- **Generation**: Llama-2-7B, Code Llama for structured output

### Implementation Strategy
```python
class HybridAIService:
    def __init__(self):
        self.use_local = os.getenv('USE_LOCAL_MODELS', 'false').lower() == 'true'
        self.local_classifier = self._load_local_classifier() if self.use_local else None
        self.openai_client = OpenAI() if not self.use_local else None
    
    def classify_document(self, text):
        if self.use_local and self.local_classifier:
            return self._classify_local(text)
        else:
            return self._classify_openai(text)
```

## Ethical Considerations

### Bias Mitigation
- **Training Data Awareness**: Understand model biases
- **Output Monitoring**: Regular bias testing
- **Human Oversight**: Critical decisions require human review

### Transparency
- **AI Disclosure**: Clear marking of AI-generated content
- **Confidence Display**: Show uncertainty to users
- **Audit Trail**: Track AI decision inputs and outputs

### Privacy Protection
- **Data Minimization**: Only process necessary information
- **PII Handling**: Robust redaction before AI processing
- **Retention Limits**: Clear data lifecycle policies
