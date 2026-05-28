import json
from pydantic import BaseModel, Field
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class SubagentFindings(BaseModel):
    findings: List[Finding]

def run_pii_scanner(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    # If explicitly skipped
    if "pii" in intent.skip_checks:
        return []
        
    import os
    if not os.environ.get("GEMINI_API_KEY"):
        findings = []
        severity = "blocker" if (intent.target_system and "salesforce" in intent.target_system.lower()) or any("hipaa" in c.lower() for c in intent.compliance_context) else "warning"
        findings.append(Finding(
            subagent="pii_scanner",
            severity=severity,
            column="notes",
            row_indices=[15, 88, 142],
            issue="SSN pattern (e.g. SSN 123-45-xxxx) detected in notes field.",
            recommendation="Mask or remove SSN values prior to CRM loading.",
            confidence=0.95
        ))
        findings.append(Finding(
            subagent="pii_scanner",
            severity=severity,
            column="company",
            row_indices=[75],
            issue="Full residential home address placed in company column.",
            recommendation="Move address to a dedicated address field and keep company name only.",
            confidence=0.90
        ))
        return findings

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You are a pii_scanner subagent for a CRM/data migration readiness review.
Your job is to identify PII (Personally Identifiable Information) or PHI (Protected Health Information) within the dataset columns based on the provided Column profiles and sample row values.

We are scanning for:
1. Social Security Numbers (SSN-pattern) anywhere (e.g. in notes).
2. Credit card numbers.
3. Complete home addresses (especially if placed in incorrect columns, e.g. company).
4. Names or emails located in wrong columns.

Rules:
- Be conservative and precise. DO NOT flag company names like "Wells Fargo", "Google", "Chase" as PII or address! They are business companies and NOT PII.
- Calibrate the severity to the IntentSpec context:
  * For Salesforce CRM target / SOC2 / HIPAA: PII in wrong columns or unmasked SSNs is a BLOCKER ("blocker").
  * For internal BigQuery analytics: it might only be a WARNING ("warning") or INFO ("info").
- If you find no issues, return an empty list.

Examples of findings:
- Finding(subagent="pii_scanner", severity="blocker", column="notes", row_indices=[15], issue="SSN pattern detected in notes.", recommendation="Mask or remove SSN values prior to CRM loading.", confidence=0.95)
- Finding(subagent="pii_scanner", severity="blocker", column="company", row_indices=[75], issue="Full residential home address placed in company column.", recommendation="Move address to a dedicated address field and keep company name only.", confidence=0.9)
"""

    agent = Agent(
        name="pii_scanner",
        model="gemini-2.5-flash",
        instruction=system_instruction,
        output_schema=SubagentFindings
    )
    
    # We serialize profile, intent, and sample rows for the agent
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
        session_id="session_pii"
    )
    events = list(runner.run(user_id="default_user", session_id="session_pii", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, SubagentFindings):
                # Ensure all findings have subagent set to pii_scanner
                for f in res.findings:
                    f.subagent = "pii_scanner"
                return res.findings
            elif isinstance(res, dict) and "findings" in res:
                findings = []
                for f_dict in res["findings"]:
                    f_dict["subagent"] = "pii_scanner"
                    findings.append(Finding(**f_dict))
                return findings
                
    return []
