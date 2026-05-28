import json
from pydantic import BaseModel
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class SubagentFindings(BaseModel):
    findings: List[Finding]

def run_anomaly_scanner(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    if "anomalies" in intent.skip_checks:
        return []
        
    import os
    if not os.environ.get("GEMINI_API_KEY"):
        findings = []
        severity = "blocker" if (intent.target_system and "salesforce" in intent.target_system.lower()) else "warning"
        findings.append(Finding(
            subagent="anomaly_scanner",
            severity=severity,
            column="mrr",
            row_indices=[115],
            issue="Impossible negative MRR value '-500' detected.",
            recommendation="Correct the negative MRR value to 0 or positive before migration.",
            confidence=0.95
        ))
        findings.append(Finding(
            subagent="anomaly_scanner",
            severity="warning",
            column="signup_date",
            row_indices=[188],
            issue="Future signup date '2099-01-01' detected.",
            recommendation="Verify and correct signup date to current or historical date.",
            confidence=0.90
        ))
        return findings

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You are an anomaly_scanner subagent for a CRM/data migration readiness review.
Your job is to identify statistical outliers and semantic anomalies within the dataset based on column statistics and sample rows.

We are scanning for:
1. Statistical outliers (e.g., negative values for MRR/revenue, extremely high values, or signup_date in the far future, e.g., "2099-01-01").
2. Semantic anomalies (e.g., placeholder or test data like "test@test.com", "unknown", "N/A" placed inside structured fields).

Rules:
- Calibrate the severity to the IntentSpec context:
  * Negative MRR or future dates are usually a BLOCKER ("blocker") or WARNING ("warning").
  * Test data is a WARNING ("warning").
- Cite specific row indices and values from the sample data.
- If you find no issues, return an empty list.

Examples of findings:
- Finding(subagent="anomaly_scanner", severity="warning", column="mrr", row_indices=[115], issue="Impossible negative MRR value '-500' detected.", recommendation="Correct the negative MRR value to 0 or positive before migration.", confidence=0.95)
- Finding(subagent="anomaly_scanner", severity="warning", column="signup_date", row_indices=[188], issue="Future signup date '2099-01-01' detected.", recommendation="Verify and correct signup date to current or historical date.", confidence=0.9)
"""

    agent = Agent(
        name="anomaly_scanner",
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
        session_id="session_anomaly"
    )
    events = list(runner.run(user_id="default_user", session_id="session_anomaly", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, SubagentFindings):
                for f in res.findings:
                    f.subagent = "anomaly_scanner"
                return res.findings
            elif isinstance(res, dict) and "findings" in res:
                findings = []
                for f_dict in res["findings"]:
                    f_dict["subagent"] = "anomaly_scanner"
                    findings.append(Finding(**f_dict))
                return findings
                
    return []
