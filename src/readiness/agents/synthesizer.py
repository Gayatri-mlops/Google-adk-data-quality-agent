import os
import json
from pydantic import BaseModel, Field
from typing import List, Optional
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding

class ReadinessReport(BaseModel):
    overall_severity: str = Field(..., description="'high', 'medium', or 'low'")
    overall_score: int = Field(..., description="score between 0 and 100")
    blocker_count: int = Field(..., description="number of blockers found")
    warning_count: int = Field(..., description="number of warnings found")
    info_count: int = Field(..., description="number of info messages found")
    ranked_findings: List[Finding] = Field(default_factory=list, description="findings ranked by severity and confidence")
    executive_summary: str = Field(..., description="2-3 sentence overview of data quality and readiness")
    go_no_go_recommendation: str = Field(..., description="'go', 'no_go', or 'conditional'")

def run_synthesizer(findings: List[Finding], intent: IntentSpec) -> ReadinessReport:
    if not os.environ.get("GEMINI_API_KEY"):
        # Mock aggregation based on the inputs
        blockers = [f for f in findings if f.severity == "blocker"]
        warnings = [f for f in findings if f.severity == "warning"]
        infos = [f for f in findings if f.severity == "info"]
        
        blocker_c = len(blockers)
        warning_c = len(warnings)
        info_c = len(infos)
        
        # Calculate mock score
        overall_score = max(0, 100 - (blocker_c * 15) - (warning_c * 5) - (info_c * 1))
        
        if blocker_c > 0:
            overall_severity = "high"
            go_no_go = "no_go"
            exec_summary = f"The dataset contains {blocker_c} blocking issues, primarily relating to unmasked PII and critical missing required fields. CRM migration cannot proceed until these are resolved."
        elif warning_c > 3:
            overall_severity = "medium"
            go_no_go = "conditional"
            exec_summary = f"The dataset is in moderate shape with {warning_c} warnings. Critical fields are populated, but malformed formats and duplicates should be cleaned prior to migration."
        else:
            overall_severity = "low"
            go_no_go = "go"
            exec_summary = "The dataset has passed readiness review with high quality score and no major blockers. It is certified ready for migration."
            
        # Rank findings: blocker first, then warning, then info
        ranked = sorted(findings, key=lambda f: 0 if f.severity == "blocker" else 1 if f.severity == "warning" else 2)
        
        return ReadinessReport(
            overall_severity=overall_severity,
            overall_score=overall_score,
            blocker_count=blocker_c,
            warning_count=warning_c,
            info_count=info_c,
            ranked_findings=ranked,
            executive_summary=exec_summary,
            go_no_go_recommendation=go_no_go
        )

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types
    
    system_instruction = """
You are the risk_synthesizer agent for a data migration readiness review.
Your job is to take a list of data quality findings, weight them according to the user's migration IntentSpec, and synthesize a comprehensive ReadinessReport.

Guidelines for grading:
- overall_severity:
  * "high": if there is ANY blocker finding or if unmasked PII is present for a SOC2/HIPAA target.
  * "medium": if there are multiple warnings but no blockers.
  * "low": if there are only info findings or few warnings.
- overall_score: 100 minus penalty. Blockers = -15, Warnings = -5, Infos = -1.
- go_no_go_recommendation:
  * "no_go" for high severity.
  * "conditional" for medium severity (remediation needed).
  * "go" for low severity.
"""

    agent = Agent(
        name="risk_synthesizer",
        model="gemini-2.5-pro",
        instruction=system_instruction,
        output_schema=ReadinessReport
    )
    
    findings_json = [f.model_dump() for f in findings]
    prompt = f"""
IntentSpec:
{intent.model_dump_json(indent=2)}

Findings:
{json.dumps(findings_json, indent=2)}
"""
    
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text=prompt)]
    )
    
    runner = InMemoryRunner(agent=agent)
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id="session_synthesizer"
    )
    events = list(runner.run(user_id="default_user", session_id="session_synthesizer", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            res = event.output
            if isinstance(res, ReadinessReport):
                return res
            elif isinstance(res, dict):
                return ReadinessReport(**res)
                
    # Fallback return in case runner fails
    return ReadinessReport(
        overall_severity="high",
        overall_score=0,
        blocker_count=len([f for f in findings if f.severity == "blocker"]),
        warning_count=len([f for f in findings if f.severity == "warning"]),
        info_count=len([f for f in findings if f.severity == "info"]),
        ranked_findings=findings,
        executive_summary="Synthesizer fallback due to execution failure.",
        go_no_go_recommendation="no_go"
    )
