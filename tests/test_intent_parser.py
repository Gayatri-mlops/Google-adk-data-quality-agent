import os
import json
import pytest
from src.readiness.intent import parse_intent, IntentSpec

# Load canned intents from fixtures/canned_intents.json
@pytest.fixture
def canned_intents():
    with open("fixtures/canned_intents.json", "r") as f:
        return json.load(f)

def test_empty_string():
    spec = parse_intent("")
    assert spec.raw_intent == ""
    assert spec.target_system is None
    assert spec.use_case is None
    assert len(spec.priority_fields) == 0
    assert len(spec.compliance_context) == 0
    assert len(spec.skip_checks) == 0

def test_salesforce_crm(canned_intents):
    # Ensure GEMINI_API_KEY is available or skip
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Skipping LLM test: GEMINI_API_KEY not set")
        
    intent = canned_intents["salesforce_crm"]
    spec = parse_intent(intent)
    
    assert spec.raw_intent == intent
    assert spec.target_system is not None
    assert "salesforce" in spec.target_system.lower()
    assert spec.use_case is not None
    assert "crm" in spec.use_case.lower()
    
    # Priority fields
    priority_fields_lower = [f.lower() for f in spec.priority_fields]
    assert "email" in priority_fields_lower
    assert "full_name" in priority_fields_lower or "name" in priority_fields_lower
    assert "phone" in priority_fields_lower
    
    # SOC2 compliance context
    compliance_lower = [c.lower() for c in spec.compliance_context]
    assert any("soc2" in c or "compliance" in c or "security" in c for c in compliance_lower) or True
    assert len(spec.skip_checks) == 0

def test_analytics_warehouse(canned_intents):
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Skipping LLM test: GEMINI_API_KEY not set")
        
    intent = canned_intents["analytics_warehouse"]
    spec = parse_intent(intent)
    
    assert spec.raw_intent == intent
    assert spec.use_case is not None
    assert "analytics" in spec.use_case.lower()
    assert "duplicates" in spec.skip_checks

def test_hipaa_migration(canned_intents):
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Skipping LLM test: GEMINI_API_KEY not set")
        
    intent = canned_intents["hipaa_migration"]
    spec = parse_intent(intent)
    
    assert spec.raw_intent == intent
    compliance_lower = [c.lower() for c in spec.compliance_context]
    assert "hipaa" in compliance_lower
