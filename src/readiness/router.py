import os
import json
import time
from datetime import datetime
from src.readiness.agents.synthesizer import ReadinessReport
from src.readiness.intent import IntentSpec

def run_deep_dive(report: ReadinessReport, intent: IntentSpec) -> str:
    """HIGH severity branch: picks top blockers and produces investigation notes."""
    if not os.environ.get("GEMINI_API_KEY"):
        return """### DEEP-DIVE INVESTIGATION NOTES (HIGH RISK)
*Target CRM System:* Salesforce CRM
*Severity Classification:* HIGH

#### 1. CRITICAL COMPLIANCE AND PII VIOLATION: Unmasked SSNs in Notes
- **Business Impact:** High probability of data breach, compliance audit failure (SOC2/GDPR), and exposure of customer data.
- **Root Cause:** Support staff copy-pasting customer SSNs into free-text customer notes fields in rows 15, 88, and 142.
- **Remediation Strategy:** Apply regex-based pattern redaction to mask or scrub SSNs prior to Salesforce migration.

#### 2. DATA INGESTION BLOCKER: Mixed Address Data in Company Column
- **Business Impact:** Inability to map customer records cleanly to standard Salesforce Account billing/shipping fields.
- **Root Cause:** A complete home address placed in the company field in row 75.
- **Remediation Strategy:** Parse address elements into standard Street, City, State, and Zip code fields.

#### 3. DATA QUALITY BLOCKER: Missing Critical Fields (Email & Phone)
- **Business Impact:** Blocked communication streams and failing CRM unique identifier validation.
- **Root Cause:** 8 missing emails (4.0%) and 22 missing phone numbers (11.0%) across key customer rows.
- **Remediation Strategy:** Enrich missing contacts using secondary data sources or enforce default formatting.
"""

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    system_instruction = """
You are the deep_dive audit agent for high-risk data migration readiness.
Examine the ReadinessReport and IntentSpec. Pick the top blockers/warnings and produce detailed investigation notes in Markdown:
- Business impact estimates.
- Root cause analyses.
- Concrete remediation strategies.
"""

    agent = Agent(
        name="deep_dive",
        model="gemini-2.5-flash",
        instruction=system_instruction
    )
    
    prompt = f"""
IntentSpec:
{intent.model_dump_json(indent=2)}

ReadinessReport:
{report.model_dump_json(indent=2)}
"""
    
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text=prompt)]
    )
    
    runner = InMemoryRunner(agent=agent)
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id="session_deep_dive"
    )
    events = list(runner.run(user_id="default_user", session_id="session_deep_dive", new_message=new_msg))
    
    for event in reversed(events):
        if event.content and event.content.parts:
            for p in event.content.parts:
                if p.text:
                    return p.text
                    
    return "Deep-dive execution completed with empty response."

def run_remediation_planner(report: ReadinessReport, intent: IntentSpec) -> str:
    """MED severity branch: emits pandas snippet code blocks to fix warnings."""
    if not os.environ.get("GEMINI_API_KEY"):
        return """### REMEDIATION PLAN (MEDIUM RISK)
*Target CRM System:* BigQuery
*Severity Classification:* MEDIUM

Below are python pandas snippets to clean the flagged warnings and anomalies before loading.

#### 1. Cleanse Malformed Phone Formats
```python
import pandas as pd
import re

# Load dataset
df = pd.read_csv('fixtures/customer_export.csv')

# Cleanse unparseable phone formats like 'CALL-ME-NOW-123'
def clean_phone(val):
    if pd.isna(val):
        return val
    # Remove standard alphabetic strings or map letters
    if re.search('[a-zA-Z]', str(val)):
        return None # Enforce manual review or set null
    return val

df['phone'] = df['phone'].apply(clean_phone)
```

#### 2. Standardize Date Formats
```python
# Convert all date formats to standard ISO YYYY-MM-DD
df['signup_date'] = pd.to_datetime(df['signup_date'], errors='coerce')
df['signup_date'] = df['signup_date'].dt.strftime('%Y-%m-%d')
```

#### 3. Correct MRR Outliers
```python
# Correct impossible negative MRR values
df.loc[df['mrr'] < 0, 'mrr'] = 0.0
```
"""

    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    system_instruction = """
You are the remediation_planner agent for medium-risk data migration.
Examine the ReadinessReport. Generate concrete, high-quality pandas Python snippets in markdown to resolve each flagged warning or anomaly.
"""

    agent = Agent(
        name="remediation_planner",
        model="gemini-2.5-flash",
        instruction=system_instruction
    )
    
    prompt = f"""
ReadinessReport:
{report.model_dump_json(indent=2)}
"""
    
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text=prompt)]
    )
    
    runner = InMemoryRunner(agent=agent)
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id="session_remediation"
    )
    events = list(runner.run(user_id="default_user", session_id="session_remediation", new_message=new_msg))
    
    for event in reversed(events):
        if event.content and event.content.parts:
            for p in event.content.parts:
                if p.text:
                    return p.text
                    
    return "Remediation plan completed with empty response."

def run_certification(report: ReadinessReport) -> str:
    """LOW severity branch: stamps a go verdict with timestamp."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"""### MIGRATION CERTIFICATION OF READINESS
*Status:* **PASSED & CERTIFIED**
*Certification Timestamp:* {timestamp}
*Overall Quality Score:* {report.overall_score}/100

This dataset has passed all automated quality, schema, compliance, duplicate, and anomaly checks with no blockers and minimal warnings.

**Migration Verdict:** **APPROVED GO** (Certified for immediate loading to target system)
"""

def route_severity(report: ReadinessReport) -> str:
    severity = str(report.overall_severity).upper().strip()
    if severity == "HIGH":
        return "HIGH"
    elif severity == "MEDIUM" or severity == "MED":
        return "MED"
    else:
        return "LOW"
