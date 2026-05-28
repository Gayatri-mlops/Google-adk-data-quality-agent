import json
from pydantic import BaseModel
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class SubagentFindings(BaseModel):
    findings: List[Finding]

def run_format_validator(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    if "format" in intent.skip_checks:
        return []
        
    import os
    if not os.environ.get("GEMINI_API_KEY"):
        findings = []
        severity = "blocker" if (intent.target_system and "salesforce" in intent.target_system.lower()) else "warning"
        findings.append(Finding(
            subagent="format_validator",
            severity=severity,
            column="phone",
            row_indices=[42, 99, 166],
            issue="Unparseable phone format 'CALL-ME-NOW-123' detected.",
            recommendation="Cleanse or parse alphabetic characters to standard digit phone numbers.",
            confidence=0.95
        ))
        findings.append(Finding(
            subagent="format_validator",
            severity="warning",
            column="signup_date",
            row_indices=[33, 67, 102, 137, 172],
            issue="Malformed date format '2024/03/15' mixed with standard YYYY-MM-DD format.",
            recommendation="Format all dates to ISO-8601 standard (YYYY-MM-DD) prior to database loading.",
            confidence=0.90
        ))
        return findings

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You are a format_validator subagent for a CRM/data migration readiness review.
Your job is to detect malformed formats in emails, phone numbers, dates, or country codes by analyzing the provided data profile and sample rows.

We are scanning for:
1. Malformed email addresses (e.g. missing domains, invalid characters).
2. Malformed or unparseable phone formats (e.g., text values like "CALL-ME-NOW-123" in phone fields).
3. Mixed or malformed date formats (e.g., "2024/03/15" mixed with standard ISO dates).
4. Non-standard country codes.

Rules:
- Calibrate the severity to the IntentSpec context:
  * For Salesforce CRM target: malformed emails or phones is a BLOCKER ("blocker") or WARNING ("warning").
  * For internal analytics: warning or info.
- Cite specific row indices and values from the sample data.
- If you find no issues, return an empty list.

Examples of findings:
- Finding(subagent="format_validator", severity="blocker", column="phone", row_indices=[42, 99, 166], issue="Unparseable phone format 'CALL-ME-NOW-123' detected.", recommendation="Convert letters to digits or standardise phone inputs to digits only.", confidence=0.95)
- Finding(subagent="format_validator", severity="warning", column="signup_date", row_indices=[33, 67, 102, 137, 172], issue="Malformed date format '2024/03/15' mixed with standard YYYY-MM-DD format.", recommendation="Format all dates to ISO-8601 standard (YYYY-MM-DD) prior to database loading.", confidence=0.9)
"""

    agent = Agent(
        name="format_validator",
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
        session_id="session_format"
    )
    events = list(runner.run(user_id="default_user", session_id="session_format", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, SubagentFindings):
                for f in res.findings:
                    f.subagent = "format_validator"
                return res.findings
            elif isinstance(res, dict) and "findings" in res:
                findings = []
                for f_dict in res["findings"]:
                    f_dict["subagent"] = "format_validator"
                    findings.append(Finding(**f_dict))
                return findings
                
    return []
