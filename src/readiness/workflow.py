from typing import Dict, Any, List
from google.adk import Workflow, Context
from google.adk.workflow import FunctionNode
from google.adk.workflow._graph import Edge

# Import data structures
from src.readiness.intent import parse_intent, IntentSpec
from src.readiness.profiler import profile_csv, DataProfile
from src.readiness.agents.coordinator import coordinate_scans
from src.readiness.agents.synthesizer import run_synthesizer, ReadinessReport
from src.readiness.agents.subagents import Finding
from src.readiness.router import run_deep_dive, run_remediation_planner, run_certification, route_severity
from src.readiness.hitl import run_hitl_gate
from src.readiness.report import write_reports

# Define workflow nodes utilizing explicit Context state management

def ingest_node(ctx: Context) -> None:
    ctx.state["findings"] = []
    ctx.state["branch_output"] = ""

def parse_intent_node(ctx: Context) -> None:
    raw_intent = ctx.state.get("raw_intent", "")
    intent_spec = parse_intent(raw_intent)
    ctx.state["intent"] = intent_spec

def profile_node(ctx: Context) -> None:
    csv_path = ctx.state.get("csv_path", "")
    profile = profile_csv(csv_path)
    ctx.state["profile"] = profile

def coordinator_node(ctx: Context) -> None:
    profile = ctx.state.get("profile")
    intent = ctx.state.get("intent")
    findings = coordinate_scans(profile, intent)
    ctx.state["findings"] = findings

def synthesizer_node(ctx: Context) -> None:
    findings = ctx.state.get("findings", [])
    intent = ctx.state.get("intent")
    report = run_synthesizer(findings, intent)
    ctx.state["report"] = report

def branch_processor_node(ctx: Context) -> None:
    report = ctx.state.get("report")
    intent = ctx.state.get("intent")
    severity = route_severity(report)
    
    if severity == "HIGH":
        output = run_deep_dive(report, intent)
    elif severity == "MED":
        output = run_remediation_planner(report, intent)
    else:
        output = run_certification(report)
        
    ctx.state["branch_output"] = output

def hitl_gate_node(ctx: Context) -> Any:
    yield from run_hitl_gate(ctx.state)


def report_node(ctx: Context) -> None:
    output_dir = write_reports(ctx.state)
    ctx.state["output_dir"] = output_dir

# Wrap in FunctionNodes
ingest = FunctionNode(func=ingest_node, name="ingest")
parse_intent_fn = FunctionNode(func=parse_intent_node, name="parse_intent")
profile_fn = FunctionNode(func=profile_node, name="profile")
coordinator_fn = FunctionNode(func=coordinator_node, name="coordinator")
synthesizer_fn = FunctionNode(func=synthesizer_node, name="synthesizer")
branch_processor_fn = FunctionNode(func=branch_processor_node, name="branch_processor")
hitl_fn = FunctionNode(func=hitl_gate_node, name="hitl_gate")
report_fn = FunctionNode(func=report_node, name="report")

# BUILD DYNAMIC WORKFLOW TOPOLOGY
readiness_workflow = Workflow(
    name="crm_migration_readiness_pipeline",
    edges=[
        ("START", ingest),
        (ingest, parse_intent_fn),
        (parse_intent_fn, profile_fn),
        (profile_fn, coordinator_fn),
        (coordinator_fn, synthesizer_fn),
        (synthesizer_fn, branch_processor_fn),
        (branch_processor_fn, hitl_fn),
        (hitl_fn, report_fn),
    ]
)

