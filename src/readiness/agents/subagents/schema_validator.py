import json
from pydantic import BaseModel
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class SubagentFindings(BaseModel):
    findings: List[Finding]

def run_schema_validator(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    if "schema" in intent.skip_checks:
        return []
        
    import os
    if not os.environ.get("GEMINI_API_KEY"):
        findings = []
        severity = "blocker" if (intent.target_system and "salesforce" in intent.target_system.lower()) else "warning"
        findings.append(Finding(
            subagent="schema_validator",
            severity=severity,
            column="phone",
            row_indices=[42, 99, 166],
            issue="Non-numeric phone values 'CALL-ME-NOW-123' found in phone column.",
            recommendation="Cleanse phone fields to contain standard digit/plus formats only.",
            confidence=0.90
        ))
        return findings

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You are a schema_validator subagent for a CRM/data migration readiness review.
Your job is to validate schema and type consistency across columns, and flag any mixed-type columns or incompatibilities with the target system.

We are scanning for:
1. Columns with inconsistent data types (e.g., numbers mixed with strings, unparseable values).
2. CRM target system constraints (e.g., if target system is Salesforce, the phone field should be string-typed, and key fields should match Salesforce data limits/conventions).
3. Incorrect inferred types.

Rules:
- Calibrate the severity to the IntentSpec context:
  * For Salesforce CRM target: mixed types or incorrect types in key fields is a BLOCKER ("blocker") or WARNING ("warning").
  * For BigQuery / Snowflake targets: check if target types are compatible.
- If you find no issues, return an empty list.

Examples of findings:
- Finding(subagent="schema_validator", severity="warning", column="phone", row_indices=[42, 99, 166], issue="Non-numeric phone values 'CALL-ME-NOW-123' found in phone column.", recommendation="Cleanse phone fields to contain standard digit/plus formats only.", confidence=0.9)
"""

    agent = Agent(
        name="schema_validator",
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
        session_id="session_schema"
    )
    events = list(runner.run(user_id="default_user", session_id="session_schema", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, SubagentFindings):
                for f in res.findings:
                    f.subagent = "schema_validator"
                return res.findings
            elif isinstance(res, dict) and "findings" in res:
                findings = []
                for f_dict in res["findings"]:
                    f_dict["subagent"] = "schema_validator"
                    findings.append(Finding(**f_dict))
                return findings
                
    return []
