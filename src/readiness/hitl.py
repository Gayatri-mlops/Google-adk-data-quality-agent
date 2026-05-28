from google.adk.events.event import Event
from typing import Dict, Any

def run_hitl_gate(state: Dict[str, Any]) -> Any:
    if state.get("hitl_approved") is True:
        return
        
    report = state.get("report")
    if not report:
        return
        
    # Build payload scorecard
    scorecard = {
        "overall_severity": report.get("overall_severity") if isinstance(report, dict) else report.overall_severity,
        "overall_score": report.get("overall_score") if isinstance(report, dict) else report.overall_score,
        "blocker_count": report.get("blocker_count") if isinstance(report, dict) else report.blocker_count,
        "warning_count": report.get("warning_count") if isinstance(report, dict) else report.warning_count,
        "info_count": report.get("info_count") if isinstance(report, dict) else report.info_count,
        "go_no_go_recommendation": report.get("go_no_go_recommendation") if isinstance(report, dict) else report.go_no_go_recommendation,
        "executive_summary": report.get("executive_summary") if isinstance(report, dict) else report.executive_summary
    }
    
    # Store scorecard in session state
    state["scorecard"] = scorecard
    
    # Yield event to trigger ADK workflow pause
    yield Event(
        long_running_tool_ids={"awaiting_migration_approval"},
        message="Awaiting HITL migration approval",
    )

