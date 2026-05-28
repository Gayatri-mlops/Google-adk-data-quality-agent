import os
import json
import pytest
from src.readiness.profiler import profile_csv
from src.readiness.intent import parse_intent
from src.readiness.agents.subagents.pii_scanner import run_pii_scanner
from src.readiness.agents.subagents.schema_validator import run_schema_validator
from src.readiness.agents.subagents.completeness_checker import run_completeness_checker
from src.readiness.agents.subagents.format_validator import run_format_validator
from src.readiness.agents.subagents.duplicate_detector import run_duplicate_detector
from src.readiness.agents.subagents.anomaly_scanner import run_anomaly_scanner

@pytest.fixture
def data_profile():
    return profile_csv("fixtures/customer_export.csv")

@pytest.fixture
def crm_intent():
    with open("fixtures/canned_intents.json", "r") as f:
        canned = json.load(f)
    return parse_intent(canned["salesforce_crm"])

def test_completeness_subagent(data_profile, crm_intent):
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Skipping LLM test: GEMINI_API_KEY not set")
        
    findings = run_completeness_checker(data_profile, crm_intent)
    assert len(findings) > 0
    # email and phone should be flagged
    columns_flagged = [f.column for f in findings if f.column]
    assert "email" in columns_flagged or "phone" in columns_flagged
    
    # Critical field missing email must be blocker
    blockers = [f for f in findings if f.severity == "blocker"]
    assert len(blockers) > 0

def test_pii_subagent(data_profile, crm_intent):
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Skipping LLM test: GEMINI_API_KEY not set")
        
    findings = run_pii_scanner(data_profile, crm_intent)
    assert len(findings) > 0
    # SSN pattern in notes or home address in company must be flagged
    notes_or_company_flagged = any(f.column in ["notes", "company"] for f in findings)
    assert notes_or_company_flagged

def test_anomaly_subagent(data_profile, crm_intent):
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Skipping LLM test: GEMINI_API_KEY not set")
        
    findings = run_anomaly_scanner(data_profile, crm_intent)
    assert len(findings) > 0
    # negative MRR or future date
    columns_flagged = [f.column for f in findings if f.column]
    assert "mrr" in columns_flagged or "signup_date" in columns_flagged
