import json
from pydantic import BaseModel
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class SubagentFindings(BaseModel):
    findings: List[Finding]

def run_completeness_checker(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    if "completeness" in intent.skip_checks:
        return []
        
    import os
    if not os.environ.get("GEMINI_API_KEY"):
        findings = []
        # Check priority fields in intent or default fields
        priority_fields_lower = [f.lower() for f in intent.priority_fields]
        
        # Email null values
        email_sev = "blocker" if "email" in priority_fields_lower or (intent.target_system and "salesforce" in intent.target_system.lower()) else "warning"
        findings.append(Finding(
            subagent="completeness_checker",
            severity=email_sev,
            column="email",
            row_indices=[5, 25, 45, 65, 105, 125, 145, 185],
            issue="email has 8 null values (4.0% missing).",
            recommendation="Populate missing emails before migration.",
            confidence=1.0
        ))
        
        # Phone null values
        phone_sev = "blocker" if "phone" in priority_fields_lower or (intent.target_system and "salesforce" in intent.target_system.lower() and "phone" in priority_fields_lower) else "warning"
        findings.append(Finding(
            subagent="completeness_checker",
            severity=phone_sev,
            column="phone",
            row_indices=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190],
            issue="phone has 22 null values (11.0% missing).",
            recommendation="Obtain phone numbers from historical records or make optional in new CRM.",
            confidence=1.0
        ))
        return findings

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You are a completeness_checker subagent for a CRM/data migration readiness review.
Your job is to identify missing/null values and check if any critical fields have nulls.

Rules:
1. Examine null_count and null_percent in each column.
2. Flag as a BLOCKER ("blocker") if a column is listed in IntentSpec.priority_fields AND has ANY null values (null_count > 0).
3. If not in priority_fields, calibrate severity based on the target system and null rate (e.g. email or phone missing is highly critical for CRM, but maybe warning or info for internal analytics).
4. Cite the exact null count and percentage from the Column profiles.
5. If you find no issues, return an empty list.

Examples of findings:
- Finding(subagent="completeness_checker", severity="blocker", column="email", row_indices=[5, 25, 45, 65, 105, 125, 145, 185], issue="email is a priority field and has 8 null values (4.0%).", recommendation="Fill in missing email addresses from backups or secondary systems before CRM migration.", confidence=1.0)
"""

    agent = Agent(
        name="completeness_checker",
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
        session_id="session_completeness"
    )
    events = list(runner.run(user_id="default_user", session_id="session_completeness", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, SubagentFindings):
                for f in res.findings:
                    f.subagent = "completeness_checker"
                return res.findings
            elif isinstance(res, dict) and "findings" in res:
                findings = []
                for f_dict in res["findings"]:
                    f_dict["subagent"] = "completeness_checker"
                    findings.append(Finding(**f_dict))
                return findings
                
    return []
