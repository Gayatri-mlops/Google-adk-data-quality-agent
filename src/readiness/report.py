import os
import json
from datetime import datetime
from typing import Dict, Any

def write_reports(state: Dict[str, Any]) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = f"reports/{timestamp}"
    os.makedirs(output_dir, exist_ok=True)
    
    report = state.get("report", {})
    intent = state.get("intent", {})
    findings = state.get("findings", [])
    branch_output = state.get("branch_output", "")
    
    # 1. GENERATE report.md
    score = report.get("overall_score") if isinstance(report, dict) else report.overall_score
    severity = report.get("overall_severity") if isinstance(report, dict) else report.overall_severity
    blockers = report.get("blocker_count") if isinstance(report, dict) else report.blocker_count
    warnings = report.get("warning_count") if isinstance(report, dict) else report.warning_count
    infos = report.get("info_count") if isinstance(report, dict) else report.info_count
    go_no_go = report.get("go_no_go_recommendation") if isinstance(report, dict) else report.go_no_go_recommendation
    exec_summary = report.get("executive_summary") if isinstance(report, dict) else report.executive_summary
    
    # Format severity emoji
    sev_emoji = "🔴 HIGH" if severity == "high" else "🟡 MEDIUM" if severity == "medium" else "🟢 LOW"
    recommend_emoji = "⛔ DO NOT MIGRATE" if go_no_go == "no_go" else "⚠️ CONDITIONAL GO" if go_no_go == "conditional" else "✅ APPROVED GO"
    
    # Progress bar style for score
    progress_bar = f"[{'█' * (score // 10)}{'░' * (10 - score // 10)}] {score}/100"
    
    # Build findings table
    findings_table = "| Subagent | Severity | Column | Row Indices | Issue | Recommendation |\n"
    findings_table += "| --- | --- | --- | --- | --- | --- |\n"
    for f in findings:
        sub = f.subagent if hasattr(f, 'subagent') else f.get('subagent', '')
        sev = f.severity if hasattr(f, 'severity') else f.get('severity', '')
        col = f.column if hasattr(f, 'column') else f.get('column', '') or 'N/A'
        rows = f.row_indices if hasattr(f, 'row_indices') else f.get('row_indices', [])
        iss = f.issue if hasattr(f, 'issue') else f.get('issue', '')
        rec = f.recommendation if hasattr(f, 'recommendation') else f.get('recommendation', '')
        
        # Color badge for severity
        sev_badge = f"`{sev.upper()}`"
        
        findings_table += f"| {sub} | {sev_badge} | {col} | {list(rows)} | {iss} | {rec} |\n"
        
    markdown_content = f"""# CRM DATA MIGRATION READINESS SCORECARD
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Target CRM/Warehouse:** `{intent.target_system if hasattr(intent, 'target_system') else intent.get('target_system', 'Default')}`
**Use Case:** `{intent.use_case if hasattr(intent, 'use_case') else intent.get('use_case', 'Default')}`

---

## 📊 Summary Metrics

| Metric | Value |
| --- | --- |
| **Migration Readiness Score** | {progress_bar} |
| **Overall Severity Classification** | {sev_emoji} |
| **Verdict Recommendation** | **{recommend_emoji}** |
| **Blocker Count** | `{blockers}` |
| **Warning Count** | `{warnings}` |
| **Info Count** | `{infos}` |

### 📝 Executive Summary
> {exec_summary}

---

## ⚠️ Flagged Issues & Findings
{findings_table if findings else "_No issues were flagged in this scan. Complete success!_"}

---

## 🎯 Routing Branch Output
{branch_output}

---
*Powered by Google ADK 2.0 & Gemini Orchestration.*
"""
    
    report_path = f"{output_dir}/report.md"
    with open(report_path, "w") as f:
        f.write(markdown_content)
        
    # 2. GENERATE audit.json
    findings_json = [f.model_dump() if hasattr(f, 'model_dump') else f for f in findings]
    intent_json = intent.model_dump() if hasattr(intent, 'model_dump') else intent
    report_json = report.model_dump() if hasattr(report, 'model_dump') else report
    
    audit_data = {
        "timestamp": datetime.now().isoformat(),
        "intent_spec": intent_json,
        "readiness_score": score,
        "overall_severity": severity,
        "verdict": go_no_go,
        "findings": findings_json,
        "metrics": {
            "blocker_count": blockers,
            "warning_count": warnings,
            "info_count": infos
        },
        "model_metadata": {
            "subagents": "gemini-2.5-flash",
            "synthesizer": "gemini-2.5-pro",
            "branch_nodes": "gemini-2.5-flash"
        }
    }
    
    audit_path = f"{output_dir}/audit.json"
    with open(audit_path, "w") as f:
        json.dump(audit_data, f, indent=2)
        
    print(f"\n[OUTPUT] Report written to: {report_path}")
    print(f"[OUTPUT] Audit log written to: {audit_path}")
    
    return output_dir
