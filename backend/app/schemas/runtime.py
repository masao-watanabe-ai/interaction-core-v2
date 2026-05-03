from typing import Any, Dict, Optional
from pydantic import BaseModel


class RuntimeSignal(BaseModel):
    type: str
    confidence: float
    payload: Dict[str, Any]
    source: str = "interaction-core"
    idempotency_key: str


class RuntimeEvaluateRequest(BaseModel):
    flow_id: str
    signal: RuntimeSignal


class RuntimeDecisionResult(BaseModel):
    decision_id: Optional[str] = None
    status: str
    boundary_applied: Optional[bool] = None
    human_gate_required: Optional[bool] = None
    trace_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class RuntimeEvaluateResponse(BaseModel):
    flow_id: str
    signal_received: bool
    # top-level fields returned directly by Runtime Core
    trace_id: Optional[str] = None
    decision_id: Optional[str] = None
    status: Optional[str] = None
    action: Optional[Dict[str, Any]] = None
    # nested result (legacy / alternate Runtime shape)
    decision_result: Optional[RuntimeDecisionResult] = None
    error: Optional[str] = None
