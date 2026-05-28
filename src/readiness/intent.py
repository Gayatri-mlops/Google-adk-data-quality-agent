import os
from pydantic import BaseModel, Field
from typing import Optional, List
from dotenv import load_dotenv

# Load env variables from .env if present
load_dotenv()

class IntentSpec(BaseModel):
    target_system: Optional[str] = Field(None, description="crm, salesforce, bigquery, snowflake, postgres, hubspot, etc.")
    use_case: Optional[str] = Field(None, description="crm_migration, analytics, ml_training, compliance_audit, etc.")
    priority_fields: List[str] = Field(default_factory=list, description="columns explicitly emphasized by user")
    compliance_context: List[str] = Field(default_factory=list, description="hipaa, gdpr, pci, sox, etc.")
    custom_rules: List[str] = Field(default_factory=list, description="free-text constraints")
    skip_checks: List[str] = Field(default_factory=list, description="subset of ['pii', 'schema', 'completeness', 'format', 'duplicates', 'anomalies']")
    raw_intent: str = Field("", description="original user text")

def parse_intent(raw: str) -> IntentSpec:
    raw_stripped = raw.strip() if raw else ""
    if not raw_stripped:
        return IntentSpec(raw_intent=raw or "")
        
    if not os.environ.get("GEMINI_API_KEY"):
        # Match canned intents or return default spec
        if "salesforce" in raw_stripped.lower():
            return IntentSpec(
                target_system="salesforce",
                use_case="crm_migration",
                priority_fields=["email", "full_name", "phone"],
                compliance_context=["soc2"],
                skip_checks=[],
                raw_intent=raw
            )
        elif "bigquery" in raw_stripped.lower() or "analytics" in raw_stripped.lower():
            return IntentSpec(
                target_system="bigquery",
                use_case="analytics",
                priority_fields=[],
                compliance_context=[],
                skip_checks=["duplicates"],
                raw_intent=raw
            )
        elif "hipaa" in raw_stripped.lower() or "healthcare" in raw_stripped.lower():
            return IntentSpec(
                target_system=None,
                use_case=None,
                priority_fields=[],
                compliance_context=["hipaa"],
                skip_checks=[],
                raw_intent=raw
            )
        else:
            return IntentSpec(raw_intent=raw)
    
    from google.adk import Agent
    from google.adk.runners import InMemoryRunner
    
    system_instruction = """
You parse a user's free-text intent about a data migration into a structured IntentSpec.

Input: a user's natural-language description of what they're trying to do with their data.

Output: JSON matching the IntentSpec schema. Use null for fields not mentioned.

Rules:
- Be conservative: only populate fields the user actually mentioned or strongly implied.
- skip_checks must NEVER include "pii" unless the user explicitly says the data is internal
  and non-sensitive, OR no compliance_context is set AND use_case is "analytics" on internal data.
- If the user types nothing or something unparseable, return defaults with raw_intent populated.
- compliance_context inference: "healthcare/patient/clinical" -> hipaa; "EU/European/GDPR" -> gdpr;
  "payment/card/PCI" -> pci; "SOX/audit/financial controls" -> sox.
"""
    
    intent_agent = Agent(
        name="intent_parser",
        model="gemini-2.5-flash",
        instruction=system_instruction,
        output_schema=IntentSpec
    )
    
    from google.genai import types
    new_msg = types.Content(
        role="user",
        parts=[types.Part(text=raw)]
    )
    runner = InMemoryRunner(agent=intent_agent)
    runner.session_service.create_session_sync(
        app_name=runner.app_name,
        user_id="default_user",
        session_id="session_1"
    )
    events = list(runner.run(user_id="default_user", session_id="session_1", new_message=new_msg))
    
    for event in reversed(events):
        if event.output is not None:
            # Re-ensure raw_intent is populated in the returned spec
            result = event.output
            if isinstance(result, IntentSpec):
                result.raw_intent = raw
                return result
            elif isinstance(result, dict):
                result["raw_intent"] = raw
                return IntentSpec(**result)
                
    # Fallback default
    return IntentSpec(raw_intent=raw)
