import os
import time
import pytest
from src.readiness.workflow import readiness_workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

def test_end_to_end_salesforce_crm():
    session_id = "session_e2e_salesforce"
    runner = InMemoryRunner(agent=readiness_workflow)
    
    # Pre-approve HITL to let it run fully end-to-end without stopping
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id=session_id,
        state={
            "csv_path": "fixtures/customer_export.csv",
            "raw_intent": "Migrating our customer data to Salesforce CRM. email, full_name, and phone are required fields downstream. We're SOC2-audited so PII handling is critical.",
            "hitl_approved": True
        }
    )
    
    start_time = time.time()
    
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text="Start Data Ingestion and Analysis")]
    )
    
    events = list(runner.run(user_id="default_user", session_id=session_id, new_message=new_msg))
    
    elapsed = time.time() - start_time
    assert elapsed < 30.0  # Satisfy latency target (<30s)
    
    # Retrieve final session state
    session = runner.session_service.get_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id=session_id
    )
    
    assert session.state.get("output_dir") is not None
    output_dir = session.state.get("output_dir")
    
    # Verify file outputs exist
    assert os.path.exists(f"{output_dir}/report.md")
    assert os.path.exists(f"{output_dir}/audit.json")
    
    # Check that report is high severity due to salesforce intent PII / missing fields
    report = session.state.get("report")
    if hasattr(report, "model_dump"):
        report = report.model_dump()
    assert report.get("overall_severity") == "high"
    assert report.get("go_no_go_recommendation") == "no_go"

def test_end_to_end_analytics_warehouse():
    session_id = "session_e2e_analytics"
    runner = InMemoryRunner(agent=readiness_workflow)
    
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id=session_id,
        state={
            "csv_path": "fixtures/customer_export.csv",
            "raw_intent": "Loading to BigQuery for our quarterly analytics review. This is internal data only. Don't worry about deduplication — our dbt pipeline handles that downstream.",
            "hitl_approved": True
        }
    )
    
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text="Start Ingestion")]
    )
    
    list(runner.run(user_id="default_user", session_id=session_id, new_message=new_msg))
    
    session = runner.session_service.get_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id=session_id
    )
    
    output_dir = session.state.get("output_dir")
    assert os.path.exists(f"{output_dir}/report.md")
    
    # Should skip duplicate_detector and route to MED severity
    report = session.state.get("report")
    if hasattr(report, "model_dump"):
        report = report.model_dump()
    assert report.get("overall_severity") == "medium"
    assert report.get("go_no_go_recommendation") == "conditional"
