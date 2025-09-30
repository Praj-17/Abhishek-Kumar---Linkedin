# Pricing Pack v2 Migration Guide

## Overview

This guide explains how to implement and migrate to "Pricing Pack v2" - an advanced set of pricing compliance rules that extend the base GSA Rules Pack (R1-R5) without breaking existing functionality.

## What is Pricing Pack v2?

Pricing Pack v2 is a **backward-compatible extension** that adds 5 new advanced pricing rules (P1-P5) to the existing GSA compliance system:

- **P1 - Advanced Pricing Structure**: Tiered rates for different experience levels
- **P2 - Volume Discount Requirements**: Volume discount tiers for large contracts
- **P3 - Geographic Pricing**: Location-based pricing adjustments
- **P4 - Subcontractor Pricing**: Subcontractor rate breakdown requirements
- **P5 - Price Escalation Clauses**: Annual price escalation limits

## Architecture Design

### Backward Compatibility Strategy

The system is designed with **additive changes only**:

1. **New Rule IDs**: Pricing Pack v2 uses P1-P5 instead of modifying existing R1-R5
2. **Optional Loading**: Pricing Pack v2 is disabled by default and can be enabled via configuration
3. **Versioned API Responses**: API responses include version information for both rule packs
4. **Independent Processing**: New rules are processed alongside existing rules without conflicts

### Implementation Structure

```
Base GSA Rules Pack (R1-R5)
├── R1: Identity & Registry
├── R2: NAICS & SIN Mapping  
├── R3: Past Performance
├── R4: Pricing & Catalog
└── R5: Submission Hygiene

Pricing Pack v2 (P1-P5) [Optional]
├── P1: Advanced Pricing Structure
├── P2: Volume Discount Requirements
├── P3: Geographic Pricing
├── P4: Subcontractor Pricing
└── P5: Price Escalation Clauses
```

## Migration Steps

### Step 1: Enable Pricing Pack v2

1. **Update Environment Configuration**:
   ```bash
   # In your .env file
   ENABLE_PRICING_PACK_V2=true
   ```

2. **Restart the Application**:
   ```bash
   make run
   # or
   python -m app.main
   ```

### Step 2: Verify Installation

1. **Check Rule Pack Status**:
   ```bash
   curl http://localhost:8000/rule-packs
   ```

   Expected response:
   ```json
   {
     "base_pack": {
       "version": "1.0",
       "rule_count": 5,
       "rules": ["R1", "R2", "R3", "R4", "R5"]
     },
     "pricing_pack_v2": {
       "version": "2.0",
       "enabled": true,
       "rule_count": 5,
       "rules": ["P1", "P2", "P3", "P4", "P5"]
     }
   }
   ```

2. **Test API Response Versioning**:
   ```bash
   # Process a document and check response
   curl -X POST http://localhost:8000/ingest -H "Content-Type: application/json" \
     -d '{"documents": [{"name": "test", "text": "sample content"}]}'
   ```

   Expected response includes version fields:
   ```json
   {
     "parsed": {...},
     "checklist": {...},
     "rule_pack_version": "1.0",
     "pricing_pack_version": "2.0",
     ...
   }
   ```

### Step 3: Test New Compliance Rules

1. **Upload Pricing Documents**: Test with documents containing advanced pricing structures
2. **Verify Rule Processing**: Check that P1-P5 rules are being evaluated
3. **Review Compliance Results**: Ensure new rules appear in checklist responses

## Configuration Options

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ENABLE_PRICING_PACK_V2` | `false` | Enable Pricing Pack v2 rules |
| `OPENAI_API_KEY` | Required | OpenAI API key for AI processing |
| `OPENAI_MODEL` | `gpt-3.5-turbo` | OpenAI model for processing |

### Runtime Configuration

The system supports dynamic rule pack management:

```python
# Check if Pricing Pack v2 is enabled
if gsa_rag.is_pricing_pack_v2_enabled():
    print("Advanced pricing rules are active")

# Get specific rule pack
base_rules = gsa_rag.get_base_rules()  # R1-R5
pricing_v2_rules = gsa_rag.get_pricing_pack_v2_rules()  # P1-P5
```

## Backward Compatibility Guarantees

### API Compatibility

1. **Existing Endpoints**: All existing API endpoints continue to work unchanged
2. **Response Format**: Existing response fields remain the same, new fields are additive
3. **Rule IDs**: Existing R1-R5 rule IDs are never modified
4. **Default Behavior**: When Pricing Pack v2 is disabled, system behaves exactly as before

### Data Compatibility

1. **Document Storage**: Existing document storage format is unchanged
2. **Vector Index**: Base rules (R1-R5) maintain same embeddings
3. **PII Redaction**: PII redaction behavior is unchanged
4. **Field Extraction**: Existing field extraction logic is unchanged

## Testing Strategy

### Regression Testing

1. **Base Rules Testing**: Verify R1-R5 rules work identically with and without Pricing Pack v2
2. **API Testing**: Test all existing API endpoints with Pricing Pack v2 enabled/disabled
3. **Performance Testing**: Ensure performance is not significantly impacted

### New Feature Testing

1. **P1-P5 Rule Testing**: Test each new pricing rule with appropriate test data
2. **Integration Testing**: Test interactions between base rules and pricing rules
3. **Edge Case Testing**: Test with malformed pricing data and edge cases

### Test Commands

```bash
# Run all tests
make test

# Run specific test categories
make test-compliance  # Test compliance rules (includes P1-P5)
make test-rag        # Test RAG service with new rules
make test-api        # Test API endpoints
```

## Rollback Strategy

### Disable Pricing Pack v2

1. **Update Configuration**:
   ```bash
   # In .env file
   ENABLE_PRICING_PACK_V2=false
   ```

2. **Restart Application**:
   ```bash
   make run
   ```

3. **Verify Rollback**:
   ```bash
   curl http://localhost:8000/rule-packs
   # Should show pricing_pack_v2.enabled: false
   ```

### Database Considerations

If using persistent storage in production:

1. **No Schema Changes**: No database schema changes are required
2. **Data Migration**: No data migration is needed
3. **Index Rebuilding**: Vector index will be rebuilt automatically on restart

## Production Deployment

### Pre-Deployment Checklist

- [ ] Test Pricing Pack v2 with production-like data
- [ ] Verify all existing functionality works
- [ ] Set up monitoring for new rules
- [ ] Prepare rollback plan
- [ ] Update documentation

### Deployment Steps

1. **Staging Deployment**: Deploy to staging with `ENABLE_PRICING_PACK_V2=true`
2. **Integration Testing**: Run full test suite in staging
3. **Performance Testing**: Verify performance impact is acceptable
4. **Production Deployment**: Deploy to production with feature flag
5. **Gradual Rollout**: Enable for subset of users initially
6. **Full Rollout**: Enable for all users after validation

### Monitoring

Monitor these metrics after deployment:

- API response times
- Rule processing accuracy
- Error rates for new P1-P5 rules
- User adoption of new compliance features

## Future Enhancements

### Extensibility Design

The architecture supports adding more rule packs:

1. **Security Pack v3**: Additional security compliance rules
2. **Industry Pack v4**: Industry-specific compliance rules
3. **Custom Rule Packs**: Customer-specific rule sets

### Adding New Rule Packs

To add a new rule pack:

1. **Create Rule Pack Class**: Follow the pattern in `_load_pricing_pack_v2()`
2. **Add Configuration**: Add feature flag in settings
3. **Extend AI Service**: Add compliance checking logic
4. **Update Models**: Add version fields to API responses
5. **Add Tests**: Create comprehensive test coverage

## Troubleshooting

### Common Issues

1. **Rules Not Loading**: Check `ENABLE_PRICING_PACK_V2=true` in environment
2. **API Errors**: Verify OpenAI API key is valid and has sufficient credits
3. **Performance Issues**: Monitor vector index size and embedding generation time
4. **Rule Conflicts**: Ensure new rule IDs don't conflict with existing ones

### Debug Commands

```bash
# Check rule pack status
curl http://localhost:8000/rule-packs

# Check application logs
tail -f logs/app.log

# Test specific rule
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"request_id": "your-request-id"}'
```

## Support

For issues or questions about Pricing Pack v2:

1. Check the application logs in `logs/app.log`
2. Review the API documentation at `http://localhost:8000/docs`
3. Run the test suite to identify issues
4. Open an issue in the repository with detailed error information
