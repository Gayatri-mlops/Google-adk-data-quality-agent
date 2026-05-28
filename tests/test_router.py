import pytest
from src.readiness.agents.synthesizer import ReadinessReport
from src.readiness.router import route_severity

def test_route_severity():
    high_report = ReadinessReport(
        overall_severity="high",
        overall_score=45,
        blocker_count=3,
        warning_count=5,
        info_count=1,
        ranked_findings=[],
        executive_summary="High severity data risk detected.",
        go_no_go_recommendation="no_go"
    )
    
    med_report = ReadinessReport(
        overall_severity="medium",
        overall_score=78,
        blocker_count=0,
        warning_count=6,
        info_count=3,
        ranked_findings=[],
        executive_summary="Medium severity data quality warnings.",
        go_no_go_recommendation="conditional"
    )
    
    low_report = ReadinessReport(
        overall_severity="low",
        overall_score=95,
        blocker_count=0,
        warning_count=1,
        info_count=2,
        ranked_findings=[],
        executive_summary="Data quality certified.",
        go_no_go_recommendation="go"
    )
    
    assert route_severity(high_report) == "HIGH"
    assert route_severity(med_report) == "MED"
    assert route_severity(low_report) == "LOW"
