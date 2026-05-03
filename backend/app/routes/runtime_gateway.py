"""
Runtime Gateway — Interaction Core ↔ Decision Runtime Core bridge.

Converts Messages, Evidence, and Analysis into structured Signals
and forwards them to Decision Runtime Core via POST /api/runtime/evaluate.

Interaction Core does NOT create, store, or own any Decision here.
Decision ownership remains in Runtime Core.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import get_current_user
from app.models.analysis import ChannelAnalysis
from app.models.evidence import EvidenceItem
from app.models.message import Message
from app.models.user import User
from app.schemas.runtime import RuntimeEvaluateResponse
from app.services import runtime_client, signal_mapper

router = APIRouter(prefix="/runtime", tags=["runtime"])


class EvaluateMessageRequest(BaseModel):
    message_id: int
    flow_id: Optional[str] = None


class EvaluateEvidenceRequest(BaseModel):
    evidence_id: int
    flow_id: Optional[str] = None


class EvaluateAnalysisRequest(BaseModel):
    channel_id: int
    flow_id: Optional[str] = None


async def _latest_analysis(channel_id: int, session: AsyncSession) -> Optional[ChannelAnalysis]:
    result = await session.execute(
        select(ChannelAnalysis)
        .where(ChannelAnalysis.channel_id == channel_id)
        .order_by(ChannelAnalysis.analyzed_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


@router.post("/evaluate-message", response_model=RuntimeEvaluateResponse)
async def evaluate_message(
    body: EvaluateMessageRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    message = await session.get(Message, body.message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="message not found")

    analysis = await _latest_analysis(message.channel_id, session)
    signal = signal_mapper.message_to_signal(message, analysis)
    flow_id = body.flow_id or str(uuid.uuid4())

    try:
        return await runtime_client.evaluate_signal(flow_id, signal)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/evaluate-evidence", response_model=RuntimeEvaluateResponse)
async def evaluate_evidence(
    body: EvaluateEvidenceRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    evidence = await session.get(EvidenceItem, body.evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="evidence not found")

    analysis = await _latest_analysis(evidence.channel_id, session)
    signal = signal_mapper.evidence_to_signal(evidence, analysis)
    flow_id = body.flow_id or str(uuid.uuid4())

    try:
        return await runtime_client.evaluate_signal(flow_id, signal)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/evaluate-analysis", response_model=RuntimeEvaluateResponse)
async def evaluate_analysis(
    body: EvaluateAnalysisRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    analysis = await _latest_analysis(body.channel_id, session)
    if analysis is None:
        raise HTTPException(status_code=404, detail="no analysis found for channel")

    signal = signal_mapper.analysis_to_signal(body.channel_id, analysis)
    flow_id = body.flow_id or str(uuid.uuid4())

    try:
        return await runtime_client.evaluate_signal(flow_id, signal)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
