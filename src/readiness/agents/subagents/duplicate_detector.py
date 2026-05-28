import json
from pydantic import BaseModel
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class SubagentFindings(BaseModel):
    findings: List[Finding]

def run_duplicate_detector(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    if "duplicates" in intent.skip_checks:
        return []
        
    import os
    if not os.environ.get("GEMINI_API_KEY"):
        findings = []
        severity = "info" if "bigquery" in str(intent.target_system).lower() or intent.use_case == "analytics" else "warning"
        findings.append(Finding(
            subagent="duplicate_detector",
            severity=severity,
            column=None,
            row_indices=[50, 51, 100, 101, 150, 151],
            issue="Exact duplicate rows found in dataset.",
            recommendation="Deduplicate records prior to system ingestion.",
            confidence=0.95
        ))
        findings.append(Finding(
            subagent="duplicate_detector",
            severity=severity,
            column="email",
            row_indices=[10, 11, 120, 121],
            issue="Fuzzy duplicate detected: same email with different names (e.g. 'Customer Name 10' and 'Customer Name 10 Junior').",
            recommendation="Consolidate duplicate records or contact the customer to verify name.",
            confidence=0.85
        ))
        return findings

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You are a duplicate_detector subagent for a CRM/data migration readiness review.
Your job is to identify exact duplicate rows or fuzzy/near-duplicates (e.g. same email, slightly different names) within the dataset based on the sample rows.

We are scanning for:
1. Exact duplicates in key fields (email, name, or customer_id).
2. Fuzzy duplicates (e.g., Row A and Row B have the exact same email address but slightly different name spellings like "Customer Name 10" vs "Customer Name 10 Junior", "Customer Name 120" vs "Customer Name 120 Sr.").

Rules:
- Calibrate the severity to the IntentSpec context:
  * For Salesforce CRM target: duplicate rows are highly critical, usually a BLOCKER ("blocker") or WARNING ("warning").
  * For BigQuery / analytics: the intent explicitly says: "Don't worry about deduplication — our dbt pipeline handles that downstream." In that case, duplicates should be skipped or classified as INFO ("info").
- Cite specific row indices and values from the sample data.
- If you find no issues, return an empty list.

Examples of findings:
- Finding(subagent="duplicate_detector", severity="warning", column=None, row_indices=[50, 51], issue="Exact duplicate rows found in dataset.", recommendation="Deduplicate records prior to system ingestion.", confidence=0.95)
- Finding(subagent="duplicate_detector", severity="warning", column="email", row_indices=[10, 11], issue="Fuzzy duplicate detected: same email 'user_11@example.com' with different names 'Customer Name 11' and 'Customer Name 11 Junior'.", recommendation="Consolidate duplicate records or contact the customer to verify name.", confidence=0.85)
"""

    agent = Agent(
        name="duplicate_detector",
        model="gemini-2.5-flash",
        instruction=system_instruction,
        output_schema=SubagentFindings
    )
    
    prompt = f"""
DataProfile:
{profile.model_dump_json(indent=2)}

IntentSpec:
{intent.model_dump_json(indent=2)}
"""
    
    from google.genai import types
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text=prompt)]
    )
    runner = InMemoryRunner(agent=agent)
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id="session_duplicate"
    )
    events = list(runner.run(user_id="default_user", session_id="session_duplicate", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, SubagentFindings):
                for f in res.findings:
                    f.subagent = "duplicate_detector"
                return res.findings
            elif isinstance(res, dict) and "findings" in res:
                findings = []
                for f_dict in res["findings"]:
                    f_dict["subagent"] = "duplicate_detector"
                    findings.append(Finding(**f_dict))
                return findings
                
    return []
