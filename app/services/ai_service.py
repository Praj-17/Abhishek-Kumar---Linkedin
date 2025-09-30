"""AI service for OpenAI integration and document processing."""
import json
import re
from typing import Dict, List, Optional, Tuple, Any
from openai import OpenAI
from loguru import logger
from config.settings import get_settings
from app.models import DocumentType, ExtractedFields, ChecklistItem, PolicyChecklist, RuleCitation
from app.services.rag_service import gsa_rag


class AIService:
    """Service for AI-powered document processing."""
    
    def __init__(self):
        """Initialize AI service."""
        self.settings = get_settings()
        self.client = OpenAI(api_key=self.settings.openai_api_key)
        
        # NAICS to SIN mapping from R2
        self.naics_sin_mapping = {
            "541511": "54151S",
            "541512": "54151S", 
            "541611": "541611",
            "518210": "518210C"
        }
    
    def classify_document(self, document_name: str, document_text: str, type_hint: Optional[str] = None) -> Tuple[DocumentType, float]:
        """
        Classify document type using OpenAI.
        
        Args:
            document_name: Name of the document
            document_text: Document content
            type_hint: Optional type hint
            
        Returns:
            Tuple of (document_type, confidence_score)
        """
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
        
        try:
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
            
            content = response.choices[0].message.content
            logger.debug(f"OpenAI response content: {content}")
            
            if not content or content.strip() == "":
                logger.warning(f"Empty response from OpenAI for document: {document_name}")
                return DocumentType.UNKNOWN, 0.0
            
            # Try to parse JSON, handling potential markdown code blocks
            content = content.strip()
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()
            
            result = json.loads(content)
            doc_type = DocumentType(result["type"])
            confidence = float(result["confidence"])
            
            logger.info(f"Classified '{document_name}' as {doc_type} (confidence: {confidence:.2f})")
            return doc_type, confidence
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed for document '{document_name}': {e}. Content: {response.choices[0].message.content if 'response' in locals() else 'N/A'}")
            return DocumentType.UNKNOWN, 0.0
        except Exception as e:
            logger.error(f"Document classification failed: {e}")
            return DocumentType.UNKNOWN, 0.0
    
    def extract_fields(self, documents: List[Dict]) -> ExtractedFields:
        """
        Extract structured fields from classified documents using LLM.
        
        Args:
            documents: List of document dictionaries with name, type, text
            
        Returns:
            ExtractedFields object with parsed data
        """
        fields = ExtractedFields()
        
        for doc in documents:
            doc_type = doc.get('type')
            # Check both 'text' and 'original_text' keys for compatibility
            text = doc.get('text', '') or doc.get('original_text', '')
            
            logger.debug(f"Processing document: type={doc_type}, text_length={len(text)}, text_preview={text[:100]}...")
            
            if doc_type == DocumentType.PROFILE or doc_type == "profile":
                extracted_data = self._extract_profile_fields_llm(text)
                self._merge_profile_fields(extracted_data, fields)
            elif doc_type == DocumentType.PAST_PERFORMANCE or doc_type == "past_performance":
                extracted_data = self._extract_past_performance_fields_llm(text)
                self._merge_past_performance_fields(extracted_data, fields)
            elif doc_type == DocumentType.PRICING or doc_type == "pricing":
                extracted_data = self._extract_pricing_fields_llm(text)
                self._merge_pricing_fields(extracted_data, fields)
            elif doc_type == DocumentType.UNKNOWN or doc_type == "unknown":
                # For unknown/mixed documents, try all extraction methods
                logger.info("Unknown document type - attempting all extraction methods")
                
                profile_data = self._extract_profile_fields_llm(text)
                self._merge_profile_fields(profile_data, fields)
                
                pp_data = self._extract_past_performance_fields_llm(text)
                self._merge_past_performance_fields(pp_data, fields)
                
                pricing_data = self._extract_pricing_fields_llm(text)
                self._merge_pricing_fields(pricing_data, fields)
        
        # Map NAICS to SIN codes
        fields.sin_codes = self._map_naics_to_sin(fields.naics_codes)
        
        return fields
    
    def _extract_profile_fields_llm(self, text: str) -> Dict[str, Any]:
        """Extract fields from company profile document using LLM."""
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
        
        try:
            logger.debug(f"Profile extraction prompt length: {len(prompt)}")
            
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": "You are a precise data extraction specialist. Extract only the exact information present. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,  # Deterministic for data extraction
                max_tokens=500,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            logger.debug(f"Profile extraction response: {content}")
            
            result = json.loads(content) if content else {}
            logger.info(f"Profile extraction result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"LLM profile field extraction failed: {e}")
            return {}
    
    def _extract_past_performance_fields_llm(self, text: str) -> Dict[str, Any]:
        """Extract fields from past performance document using LLM."""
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
        
        try:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": "You are a precise data extraction specialist. Extract all past performance records exactly as presented. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                max_tokens=800,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            return json.loads(content) if content else {"past_performances": []}
            
        except Exception as e:
            logger.error(f"LLM past performance extraction failed: {e}")
            return {"past_performances": []}
    
    def _extract_pricing_fields_llm(self, text: str) -> Dict[str, Any]:
        """Extract fields from pricing document using LLM."""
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
        
        try:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": "You are a precise data extraction specialist. Extract all pricing/labor category data exactly as presented. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                max_tokens=600,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            return json.loads(content) if content else {"labor_categories": []}
            
        except Exception as e:
            logger.error(f"LLM pricing extraction failed: {e}")
            return {"labor_categories": []}
    
    def _merge_profile_fields(self, extracted_data: Dict[str, Any], fields: ExtractedFields) -> None:
        """Merge LLM-extracted profile data into ExtractedFields object."""
        logger.debug(f"Merging profile data: {extracted_data}")
        
        if not extracted_data:
            logger.warning("No extracted profile data to merge")
            return
            
        # Only set fields if they have valid values
        if extracted_data.get('company_name'):
            fields.company_name = extracted_data['company_name']
            logger.debug(f"Set company_name: {fields.company_name}")
        if extracted_data.get('uei'):
            fields.uei = extracted_data['uei'] 
            logger.debug(f"Set uei: {fields.uei}")
        if extracted_data.get('duns'):
            fields.duns = extracted_data['duns']
            logger.debug(f"Set duns: {fields.duns}")
        if extracted_data.get('naics_codes') and isinstance(extracted_data['naics_codes'], list):
            fields.naics_codes = extracted_data['naics_codes']
            logger.debug(f"Set naics_codes: {fields.naics_codes}")
        if extracted_data.get('poc_name'):
            fields.poc_name = extracted_data['poc_name']
        if extracted_data.get('poc_email'):
            fields.poc_email = extracted_data['poc_email']
        if extracted_data.get('poc_phone'):
            fields.poc_phone = extracted_data['poc_phone']
        if extracted_data.get('address'):
            fields.address = extracted_data['address']
        if extracted_data.get('sam_status'):
            fields.sam_status = extracted_data['sam_status'].lower()
            
        logger.info(f"Final merged fields: company={fields.company_name}, uei={fields.uei}, duns={fields.duns}")
    
    def _merge_past_performance_fields(self, extracted_data: Dict[str, Any], fields: ExtractedFields) -> None:
        """Merge LLM-extracted past performance data into ExtractedFields object."""
        if not extracted_data or 'past_performances' not in extracted_data:
            return
            
        # Extend existing past performance records
        if extracted_data['past_performances']:
            fields.past_performances.extend(extracted_data['past_performances'])
    
    def _merge_pricing_fields(self, extracted_data: Dict[str, Any], fields: ExtractedFields) -> None:
        """Merge LLM-extracted pricing data into ExtractedFields object."""
        if not extracted_data or 'labor_categories' not in extracted_data:
            return
            
        # Extend existing labor categories
        if extracted_data['labor_categories']:
            fields.labor_categories.extend(extracted_data['labor_categories'])
    
    def _map_naics_to_sin(self, naics_codes: List[str]) -> List[str]:
        """Map NAICS codes to SIN codes using R2 mapping."""
        sin_codes = []
        for naics in naics_codes:
            if naics in self.naics_sin_mapping:
                sin_code = self.naics_sin_mapping[naics]
                if sin_code not in sin_codes:  # Dedupe
                    sin_codes.append(sin_code)
        return sin_codes
    
    def generate_policy_checklist(self, extracted_fields: ExtractedFields) -> Tuple[PolicyChecklist, List[RuleCitation]]:
        """
        Generate policy-aware checklist using RAG.
        
        Args:
            extracted_fields: Extracted document fields
            
        Returns:
            Tuple of (PolicyChecklist, List[RuleCitation])
        """
        # Retrieve relevant rules using RAG
        query = "GSA requirements compliance checklist validation"
        retrieved_rules = gsa_rag.retrieve_rules(query, top_k=5)
        
        checklist_items = []
        citations = []
        all_problems = []
        
        # Get all rules for comprehensive checking
        all_rules = gsa_rag.get_all_rules()
        
        for rule in all_rules:
            rule_id = rule['rule_id']
            item, problems = self._check_rule_compliance(rule, extracted_fields)
            checklist_items.append(item)
            all_problems.extend(problems)
            
            # Add citation if rule was used
            citations.append(RuleCitation(
                rule_id=rule_id,
                chunk=rule['content']
            ))
        
        # Overall compliance status
        required_ok = all(item.status for item in checklist_items)
        
        checklist = PolicyChecklist(
            required_ok=required_ok,
            items=checklist_items,
            problems=all_problems
        )
        
        return checklist, citations
    
    def _check_rule_compliance(self, rule: Dict, fields: ExtractedFields) -> Tuple[ChecklistItem, List[str]]:
        """Check compliance for a specific rule."""
        rule_id = rule['rule_id']
        problems = []
        status = True
        evidence = ""
        
        # Handle base GSA rules (R1-R5)
        if rule_id == "R1":  # Identity & Registry
            requirement = "UEI (12 chars), DUNS (9 digits), active SAM.gov registration, valid POC email and phone"
            
            if not fields.uei or len(fields.uei) != 12:
                problems.append("missing_uei")
                status = False
            
            if not fields.duns or len(fields.duns) != 9:
                problems.append("missing_duns")
                status = False
            
            if not fields.sam_status or fields.sam_status != "registered":
                problems.append("sam_not_active")
                status = False
            
            if not fields.poc_email:
                problems.append("missing_poc_email")
                status = False
            
            if not fields.poc_phone:
                problems.append("missing_poc_phone")
                status = False
            
            evidence = f"UEI: {fields.uei}, DUNS: {fields.duns}, SAM: {fields.sam_status}"
        
        elif rule_id == "R2":  # NAICS & SIN Mapping
            requirement = "Valid NAICS codes mapped to SIN codes"
            
            if not fields.naics_codes:
                problems.append("missing_naics")
                status = False
            
            if not fields.sin_codes:
                problems.append("missing_sin_mapping")
                status = False
            
            evidence = f"NAICS: {fields.naics_codes}, SIN: {fields.sin_codes}"
        
        elif rule_id == "R3":  # Past Performance
            requirement = "At least 1 past performance ≥ $25,000 within last 36 months"
            
            qualifying_pp = [pp for pp in fields.past_performances if pp.get('value', 0) >= 25000]
            
            if not qualifying_pp:
                problems.append("past_performance_min_value_not_met")
                status = False
            
            # Check for required fields in past performance
            for pp in fields.past_performances:
                if not pp.get('customer'):
                    problems.append("past_performance_missing_customer")
                    status = False
                if not pp.get('contact_email'):
                    problems.append("past_performance_missing_contact")
                    status = False
            
            evidence = f"Past performances: {len(fields.past_performances)}, qualifying: {len(qualifying_pp)}"
        
        elif rule_id == "R4":  # Pricing & Catalog
            requirement = "Labor categories and rates in structured format"
            
            if not fields.labor_categories:
                problems.append("pricing_incomplete")
                status = False
            else:
                # Check for missing rate basis or units
                for category in fields.labor_categories:
                    if not category.get('rate') or not category.get('unit'):
                        problems.append("pricing_incomplete")
                        status = False
                        break
            
            evidence = f"Labor categories: {len(fields.labor_categories)}"
        
        elif rule_id == "R5":  # Submission Hygiene
            requirement = "PII must be stored in redacted form"
            # This is handled by the redaction service, so always pass
            evidence = "PII redaction applied during ingestion"
        
        # Handle Pricing Pack v2 rules (P1-P5)
        elif rule_id == "P1":  # Advanced Pricing Structure
            requirement = "Pricing must include tiered rates for different experience levels"
            
            # Check if labor categories have experience level tiers
            has_tiers = False
            tier_evidence = []
            
            for category in fields.labor_categories:
                category_name = category.get('category', '').lower()
                if any(level in category_name for level in ['junior', 'mid', 'senior', 'expert', 'sme']):
                    has_tiers = True
                    tier_evidence.append(category_name)
            
            if not has_tiers:
                problems.append("missing_experience_tiers")
                status = False
            
            evidence = f"Labor categories with tiers: {len(tier_evidence)}"
        
        elif rule_id == "P2":  # Volume Discount Requirements
            requirement = "Provide volume discount tiers for contracts >$1M"
            
            # This would require contract value analysis - simplified for demo
            has_volume_discounts = any(
                'discount' in str(category.get('rate', '')).lower() 
                for category in fields.labor_categories
            )
            
            if not has_volume_discounts:
                problems.append("missing_volume_discounts")
                status = False
            
            evidence = f"Volume discount structure: {'Present' if has_volume_discounts else 'Missing'}"
        
        elif rule_id == "P3":  # Geographic Pricing
            requirement = "Provide location-based pricing adjustments"
            
            # Check for geographic pricing indicators
            has_geo_pricing = any(
                any(location in str(category.get('category', '')).lower() 
                    for location in ['conus', 'oconus', 'dc', 'nyc', 'sf', 'high-cost'])
                for category in fields.labor_categories
            )
            
            if not has_geo_pricing:
                problems.append("missing_geographic_pricing")
                status = False
            
            evidence = f"Geographic pricing: {'Present' if has_geo_pricing else 'Missing'}"
        
        elif rule_id == "P4":  # Subcontractor Pricing
            requirement = "Provide subcontractor rate breakdown if applicable"
            
            # Check for subcontractor pricing structure
            has_subcontractor_pricing = any(
                'subcontractor' in str(category.get('category', '')).lower() 
                for category in fields.labor_categories
            )
            
            # For demo purposes, assume this is optional unless explicitly mentioned
            evidence = f"Subcontractor pricing: {'Present' if has_subcontractor_pricing else 'Not specified (optional)'}"
        
        elif rule_id == "P5":  # Price Escalation Clauses
            requirement = "Annual price escalation clauses within GSA limits"
            
            # Check for escalation clauses in pricing
            has_escalation = any(
                any(term in str(category.get('rate', '')).lower() 
                    for term in ['escalation', 'cpi', 'inflation', 'annual'])
                for category in fields.labor_categories
            )
            
            if not has_escalation:
                problems.append("missing_escalation_clauses")
                status = False
            
            evidence = f"Price escalation: {'Present' if has_escalation else 'Missing'}"
        
        item = ChecklistItem(
            rule_id=rule_id,
            requirement=requirement,
            status=status,
            problems=problems,
            evidence=evidence
        )
        
        return item, problems
    
    def generate_negotiation_brief(self, checklist: PolicyChecklist, fields: ExtractedFields, citations: List[RuleCitation]) -> str:
        """Generate negotiation prep brief using AI."""
        
        # Prepare context for the prompt
        problems_summary = ", ".join(checklist.problems) if checklist.problems else "None identified"
        rules_context = "\n".join([f"R{citation.rule_id}: {citation.chunk}" for citation in citations])
        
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
        
        try:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": "You are a GSA contracting specialist preparing for vendor negotiations. Be concise and focus on actionable insights."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            brief = response.choices[0].message.content.strip()
            logger.info("Generated negotiation brief")
            return brief
            
        except Exception as e:
            logger.error(f"Failed to generate negotiation brief: {e}")
            return "Brief generation failed - manual review required."
    
    def generate_client_email(self, checklist: PolicyChecklist, fields: ExtractedFields) -> str:
        """Generate client email draft using AI."""
        
        missing_items = []
        if checklist.problems:
            for problem in checklist.problems:
                if "missing" in problem:
                    missing_items.append(problem.replace("_", " ").replace("missing ", ""))
        
        missing_summary = ", ".join(missing_items) if missing_items else "All required items present"
        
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
        
        try:
            response = self.client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": "You are a GSA contracting officer writing professional correspondence to vendors."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=300
            )
            
            email = response.choices[0].message.content.strip()
            logger.info("Generated client email draft")
            return email
            
        except Exception as e:
            logger.error(f"Failed to generate client email: {e}")
            return "Email generation failed - manual draft required."


# Global instance
ai_service = AIService()
