from pydantic import BaseModel, Field
from typing import Optional, List

class Finding(BaseModel):
    subagent: str = Field(..., description="name of the subagent, e.g. pii_scanner")
    severity: str = Field(..., description="'blocker', 'warning', or 'info'")
    column: Optional[str] = Field(None, description="name of the column associated with this finding, or null if dataset-wide")
    row_indices: List[int] = Field(default_factory=list, description="list of affected row indices, capped at 20")
    issue: str = Field(..., description="short, 1-2 sentence human-readable summary of the issue")
    recommendation: str = Field(..., description="concrete next step to resolve the issue")
    confidence: float = Field(..., description="confidence score between 0.0 and 1.0")
