# GetGSA Prompts and AI Strategy Documentation

## Overview

This document details the prompts, reasoning strategies, and abstention policies used in GetGSA's AI-powered document processing system. The system uses OpenAI's GPT models for classification, field extraction, and report generation with built-in safeguards against hallucination.

## AI Integration Points

### 1. Document Classification
### 2. Negotiation Brief Generation  
### 3. Client Email Generation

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
You are a document classifier for GSA contracting documents. Be precise and conservative with confidence scores.
```

### Abstention Strategy
- **Conservative Confidence**: Confidence scores reflect actual certainty
- **Unknown Category**: Used when document type is unclear or mixed
- **Low Confidence Threshold**: < 0.7 confidence suggests manual review needed
- **Content Limits**: Only first 2000 characters analyzed to prevent token overuse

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

### System Message
```
You are a GSA contracting specialist preparing for vendor negotiations. Be concise and focus on actionable insights.
```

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

### System Message
```
You are a GSA contracting officer writing professional correspondence to vendors.
```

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
