from typing import Optional
from app.models.message import Message
from app.models.evidence import EvidenceItem
from app.models.analysis import ChannelAnalysis
from app.schemas.runtime import RuntimeSignal


def message_to_signal(message: Message, analysis: Optional[ChannelAnalysis] = None) -> RuntimeSignal:
    channel_id = str(message.channel_id)
    message_id = str(message.id)

    keywords: list = []
    insights: list = []
    suggested_actions: list = []
    if analysis:
        keywords = analysis.top_keywords or []
        insights = analysis.insights or []
        suggested_actions = analysis.suggested_actions or []

    word_count = len(message.content.split())
    confidence = round(min(1.0, max(0.1, word_count / 50)), 2)

    return RuntimeSignal(
        type="message_signal",
        confidence=confidence,
        payload={
            "channel_id": channel_id,
            "message_id": message_id,
            "evidence_id": None,
            "summary": message.content[:500],
            "keywords": keywords,
            "insights": insights,
            "suggested_actions": suggested_actions,
        },
        source="interaction-core",
        idempotency_key=f"interaction:{channel_id}:{message_id}:v1",
    )


def evidence_to_signal(evidence: EvidenceItem, analysis: Optional[ChannelAnalysis] = None) -> RuntimeSignal:
    channel_id = str(evidence.channel_id)
    evidence_id = str(evidence.id)
    summary = evidence.extracted_text or evidence.file_name

    keywords: list = []
    insights: list = []
    suggested_actions: list = []
    if analysis:
        keywords = analysis.top_keywords or []
        insights = analysis.insights or []
        suggested_actions = analysis.suggested_actions or []

    confidence = 0.75 if evidence.extracted_text else 0.5

    return RuntimeSignal(
        type="evidence_signal",
        confidence=confidence,
        payload={
            "channel_id": channel_id,
            "message_id": None,
            "evidence_id": evidence_id,
            "summary": (summary[:500] if summary else ""),
            "keywords": keywords,
            "insights": insights,
            "suggested_actions": suggested_actions,
        },
        source="interaction-core",
        idempotency_key=f"interaction:{channel_id}:{evidence_id}:v1",
    )


def analysis_to_signal(channel_id: int, analysis: ChannelAnalysis) -> RuntimeSignal:
    channel_id_str = str(channel_id)
    total = analysis.total_messages or 1
    positive_ratio = (analysis.positive_count or 0) / total
    confidence = round(min(0.95, 0.5 + positive_ratio * 0.45), 2)

    return RuntimeSignal(
        type="interaction_analysis",
        confidence=confidence,
        payload={
            "channel_id": channel_id_str,
            "message_id": None,
            "evidence_id": None,
            "summary": analysis.summary_text or "",
            "keywords": analysis.top_keywords or [],
            "insights": analysis.insights or [],
            "suggested_actions": analysis.suggested_actions or [],
        },
        source="interaction-core",
        idempotency_key=f"interaction:{channel_id_str}:analysis:v1",
    )
