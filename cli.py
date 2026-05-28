import os
import sys
import json
import time
from datetime import datetime
from dotenv import load_dotenv

# Load environmental variables
load_dotenv()

from src.readiness.intent import parse_intent
from src.readiness.workflow import readiness_workflow
from src.readiness.agents.subagents import Finding
from google.adk.runners import InMemoryRunner
from google.adk.workflow._errors import NodeInterruptedError
from google.genai import types

def print_banner():
    print("=" * 80)
    print("         🤖 CRM DATA MIGRATION READINESS AUDIT AGENT (ADK 2.0) 🤖")
    print("=" * 80)

def load_canned_intent(intent_key: str) -> str:
    try:
        with open("fixtures/canned_intents.json", "r") as f:
            canned = json.load(f)
        return canned.get(intent_key, intent_key)
    except Exception:
        return intent_key

def print_scorecard(scorecard: dict):
    print("\n" + "=" * 50)
    print("📊 MIGRATION READINESS SCORECARD PREVIEW")
    print("=" * 50)
    
    score = scorecard.get("overall_score", 0)
    severity = scorecard.get("overall_severity", "unknown").upper()
    verdict = scorecard.get("go_no_go_recommendation", "unknown").upper()
    
    # Progress bar style
    bar = "█" * (score // 10) + "░" * (10 - score // 10)
    print(f"Readiness Score: [{bar}] {score}/100")
    
    # Severity Badge
    sev_color = "🔴 HIGH" if severity == "HIGH" else "🟡 MEDIUM" if severity == "MEDIUM" else "🟢 LOW"
    print(f"Overall Severity: {sev_color}")
    
    # Verdict Badge
    verdict_color = "⛔ DO NOT MIGRATE" if verdict == "NO_GO" else "⚠️ CONDITIONAL GO" if verdict == "CONDITIONAL" else "✅ APPROVED GO"
    print(f"Verdict Verdict: {verdict_color}")
    
    print("-" * 50)
    print(f"Blockers: {scorecard.get('blocker_count', 0)} | Warnings: {scorecard.get('warning_count', 0)} | Infos: {scorecard.get('info_count', 0)}")
    print("-" * 50)
    print("Executive Summary:")
    print(f"> {scorecard.get('executive_summary', '')}")
    print("=" * 50 + "\n")

def main():
    print_banner()
    
    if len(sys.argv) < 2:
        print("Usage: python cli.py <csv_path> [--intent <canned_intent_name> | \"<custom_intent_text>\"]")
        print("\nCanned Intent Names:")
        print("- salesforce_crm")
        print("- analytics_warehouse")
        print("- hipaa_migration")
        sys.exit(1)
        
    csv_path = sys.argv[1]
    
    # Parse intent argument
    intent_text = ""
    if len(sys.argv) >= 3:
        arg = sys.argv[2]
        if arg == "--intent" and len(sys.argv) >= 4:
            intent_text = load_canned_intent(sys.argv[3])
        else:
            intent_text = load_canned_intent(arg)
    else:
        # Prompt from stdin if not provided
        intent_text = input("Describe your target CRM system, priorities, or constraints:\n> ")
        
    if not os.path.exists(csv_path):
        print(f"Error: CSV file not found at '{csv_path}'")
        sys.exit(1)
        
    print(f"\n[INGEST] Ingesting CSV: {csv_path}")
    print(f"[INTENT] User Migration Intent: \"{intent_text}\"")
    
    session_id = f"session_{int(time.time())}"
    
    runner = InMemoryRunner(agent=readiness_workflow)
    
    # 1. PRE-CREATE SESSION STATE
    initial_state = {
        "csv_path": csv_path,
        "raw_intent": intent_text,
        "hitl_approved": False
    }
    
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id=session_id,
        state=initial_state
    )
    
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text="Start Data Ingestion and Analysis")]
    )
    
    print("[RUN] Running data readiness graph workflow...")
    start_time = time.time()
    
    try:
        # Evaluate workflow graph
        events = list(runner.run(user_id="default_user", session_id=session_id, new_message=new_msg))
        
        session = runner.session_service.get_session_sync(
            app_name=runner.app_name,
            user_id="default_user",
            session_id=session_id
        )
        if session.state.get("scorecard") and not session.state.get("hitl_approved"):
            raise NodeInterruptedError("Awaiting HITL migration approval", session.state.get("scorecard"))
            
        print(f"[DEBUG] Executed successfully without interrupt. Events: {len(events)}")
    except NodeInterruptedError as e:
        # HUMAN-IN-THE-LOOP INTERRUPT TRIGGERED
        scorecard = e.args[1] if len(e.args) > 1 else {}
        print_scorecard(scorecard)
        
        # HITL Console Prompt
        print("Awaiting builder approval before finalizing reports...")
        response = input("Actions: (a)pprove and write reports, (r)eject, (e)dit intent:\n[a/r/e] > ").strip().lower()
        
        if response == 'r':
            print("\n❌ Migration readiness review REJECTED by user. Aborting report generation.")
            sys.exit(0)
            
        elif response == 'e':
            new_intent = input("\nEnter updated migration intent:\n> ").strip()
            print(f"\n[EDIT] Updating migration intent to: \"{new_intent}\"")
            # Update session state with new intent and restart
            session = runner.session_service.get_session_sync(app_name=runner.app_name, user_id="default_user", session_id=session_id)
            session.state["raw_intent"] = new_intent
            session.state["hitl_approved"] = False
            
            # Re-run from the beginning
            try:
                events = list(runner.run(user_id="default_user", session_id=session_id, new_message=new_msg))
                session = runner.session_service.get_session_sync(
                    app_name=runner.app_name,
                    user_id="default_user",
                    session_id=session_id
                )
                if session.state.get("scorecard") and not session.state.get("hitl_approved"):
                    raise NodeInterruptedError("Awaiting HITL migration approval", session.state.get("scorecard"))
            except NodeInterruptedError as e2:
                # Second turn approval, accept and continue
                scorecard2 = e2.args[1] if len(e2.args) > 1 else {}
                print_scorecard(scorecard2)
                input("Updated scorecard. Press Enter to approve and finalize reports...\n")
                
                session = runner.session_service.get_session_sync(app_name=runner.app_name, user_id="default_user", session_id=session_id)
                session.state["hitl_approved"] = True
                list(runner.run(user_id="default_user", session_id=session_id, new_message=new_msg))
                sys.exit(0)
        else:
            print("\n✅ Approved! Writing reports and audits...")
            # Set hitl_approved = True and resume workflow
            session = runner.session_service.get_session_sync(app_name=runner.app_name, user_id="default_user", session_id=session_id)
            session.state["hitl_approved"] = True
            
            # Execute remainder of the workflow graph
            list(runner.run(user_id="default_user", session_id=session_id, new_message=new_msg))
            
    total_time = time.time() - start_time
    print(f"\n[COMPLETE] Graph workflow completed in {total_time:.2f} seconds!")
    print("=" * 80)

if __name__ == "__main__":
    main()
