"""
Runtime Gateway tests.

Unit tests (signal_mapper + runtime_client) run without Docker.
Integration tests (evaluate-* routes) require the full Docker stack.

Coverage:
- message_to_signal returns valid RuntimeSignal
- evidence_to_signal returns valid RuntimeSignal
- analysis_to_signal returns valid RuntimeSignal
- runtime_client sends correct payload to Runtime Core
- runtime unavailable returns controlled error
- evaluate-message does not create local Decision
- evaluate-evidence does not create local Decision
- idempotency_key is stable across calls
"""
import asyncio
import sys
import types as _types
from unittest.mock import AsyncMock, MagicMock, patch

# Stub asyncpg + model modules so pure functions can be imported without Docker.
# setdefault is used — in Docker the real modules are already loaded and won't be overridden.
for _mod in (
    "asyncpg",
    "app.database",
    "app.models.message",
    "app.models.evidence",
    "app.models.analysis",
    "app.models.user",
    "app.models.channel",
):
    sys.modules.setdefault(_mod, MagicMock())

from app.schemas.runtime import RuntimeEvaluateResponse, RuntimeSignal  # noqa: E402
from app.services.signal_mapper import (  # noqa: E402
    analysis_to_signal,
    evidence_to_signal,
    message_to_signal,
)

# Integration tests require the full app; skip gracefully when Docker is unavailable.
_app_available = False
try:
    from app.main import app  # noqa: E402
    from fastapi.testclient import TestClient  # noqa: E402
    _client = TestClient(app)
    _app_available = True
except Exception:
    pass

import pytest  # noqa: E402

_needs_docker = pytest.mark.skipif(
    not _app_available,
    reason="requires Docker environment (asyncpg + DB)",
)


# ── test object factories ─────────────────────────────────────────────

def _make_message(id=1, channel_id=1, content="Hello test message about decisions", user_id=1):
    return _types.SimpleNamespace(id=id, channel_id=channel_id, user_id=user_id, content=content)


def _make_evidence(id=1, channel_id=1, extracted_text=None, file_name="report.pdf"):
    return _types.SimpleNamespace(
        id=id, channel_id=channel_id, uploaded_by=1,
        file_name=file_name, file_path="/uploads/report.pdf",
        mime_type="application/pdf", extracted_text=extracted_text,
    )


def _make_analysis(channel_id=1, total_messages=10, positive_count=5):
    return _types.SimpleNamespace(
        id=1, channel_id=channel_id,
        total_messages=total_messages, positive_count=positive_count,
        negative_count=2, question_count=1, active_users=3,
        top_keywords=["ai", "decision", "signal"],
        summary_text="Test summary text for signal",
        insights=["Key insight A"],
        suggested_actions=["Take action B"],
    )


def _mock_runtime_ok(flow_id="test-flow") -> RuntimeEvaluateResponse:
    return RuntimeEvaluateResponse(flow_id=flow_id, signal_received=True, decision_result=None)


# ── signal_mapper unit tests ──────────────────────────────────────────

def test_message_to_signal_returns_valid_runtime_signal():
    msg = _make_message(id=42, channel_id=5, content="Test message about decisions and strategy planning")
    signal = message_to_signal(msg)

    assert isinstance(signal, RuntimeSignal)
    assert signal.type == "message_signal"
    assert 0.0 <= signal.confidence <= 1.0
    assert signal.source == "interaction-core"
    assert signal.payload["channel_id"] == "5"
    assert signal.payload["message_id"] == "42"
    assert signal.payload["evidence_id"] is None
    assert isinstance(signal.payload["keywords"], list)
    assert isinstance(signal.payload["insights"], list)
    assert isinstance(signal.payload["suggested_actions"], list)


def test_evidence_to_signal_returns_valid_runtime_signal():
    ev = _make_evidence(id=7, channel_id=3, extracted_text="Critical evidence content from uploaded report")
    signal = evidence_to_signal(ev)

    assert isinstance(signal, RuntimeSignal)
    assert signal.type == "evidence_signal"
    assert 0.0 <= signal.confidence <= 1.0
    assert signal.source == "interaction-core"
    assert signal.payload["channel_id"] == "3"
    assert signal.payload["evidence_id"] == "7"
    assert signal.payload["message_id"] is None
    assert signal.payload["summary"] == "Critical evidence content from uploaded report"


def test_analysis_to_signal_returns_valid_runtime_signal():
    an = _make_analysis(channel_id=2, total_messages=20, positive_count=10)
    signal = analysis_to_signal(2, an)

    assert isinstance(signal, RuntimeSignal)
    assert signal.type == "interaction_analysis"
    assert 0.0 <= signal.confidence <= 1.0
    assert signal.source == "interaction-core"
    assert signal.payload["channel_id"] == "2"
    assert signal.payload["message_id"] is None
    assert signal.payload["evidence_id"] is None
    assert signal.payload["summary"] == "Test summary text for signal"
    assert signal.payload["keywords"] == ["ai", "decision", "signal"]
    assert signal.payload["insights"] == ["Key insight A"]
    assert signal.payload["suggested_actions"] == ["Take action B"]


def test_message_to_signal_with_analysis_includes_analysis_data():
    msg = _make_message(id=1, channel_id=1)
    an = _make_analysis()
    an.top_keywords = ["kw1", "kw2"]
    an.insights = ["custom insight"]
    an.suggested_actions = ["custom action"]

    signal = message_to_signal(msg, an)

    assert signal.payload["keywords"] == ["kw1", "kw2"]
    assert signal.payload["insights"] == ["custom insight"]
    assert signal.payload["suggested_actions"] == ["custom action"]


def test_evidence_to_signal_with_extracted_text_has_higher_confidence():
    ev_with = _make_evidence(id=1, channel_id=1, extracted_text="some extracted text content")
    ev_without = _make_evidence(id=2, channel_id=1, extracted_text=None)

    assert evidence_to_signal(ev_with).confidence > evidence_to_signal(ev_without).confidence


def test_evidence_to_signal_falls_back_to_filename_when_no_text():
    ev = _make_evidence(id=3, channel_id=1, extracted_text=None, file_name="spec.pdf")
    signal = evidence_to_signal(ev)

    assert signal.payload["summary"] == "spec.pdf"


def test_idempotency_key_is_stable():
    msg = _make_message(id=10, channel_id=4)
    assert message_to_signal(msg).idempotency_key == message_to_signal(msg).idempotency_key
    assert message_to_signal(msg).idempotency_key == "interaction:4:10:v1"

    ev = _make_evidence(id=20, channel_id=4)
    assert evidence_to_signal(ev).idempotency_key == evidence_to_signal(ev).idempotency_key
    assert evidence_to_signal(ev).idempotency_key == "interaction:4:20:v1"

    an = _make_analysis(channel_id=4)
    assert analysis_to_signal(4, an).idempotency_key == analysis_to_signal(4, an).idempotency_key
    assert analysis_to_signal(4, an).idempotency_key == "interaction:4:analysis:v1"


# ── runtime_client tests ──────────────────────────────────────────────

def test_runtime_client_sends_correct_payload():
    import httpx
    from app.services import runtime_client

    signal = RuntimeSignal(
        type="message_signal",
        confidence=0.85,
        payload={
            "channel_id": "1", "message_id": "1", "evidence_id": None,
            "summary": "test payload", "keywords": [], "insights": [], "suggested_actions": [],
        },
        source="interaction-core",
        idempotency_key="interaction:1:1:v1",
    )

    mock_response = MagicMock()
    mock_response.json.return_value = {
        "flow_id": "test-flow-123",
        "signal_received": True,
        "decision_result": None,
    }
    mock_response.raise_for_status = MagicMock()

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_response)

    with patch("app.services.runtime_client.httpx.AsyncClient") as MockAsyncClient:
        MockAsyncClient.return_value.__aenter__ = AsyncMock(return_value=mock_http)
        MockAsyncClient.return_value.__aexit__ = AsyncMock(return_value=None)

        result = asyncio.get_event_loop().run_until_complete(
            runtime_client.evaluate_signal("test-flow-123", signal)
        )

    call_args = mock_http.post.call_args
    url = call_args[0][0]
    payload = call_args[1]["json"]
    assert url.endswith("/api/runtime/evaluate")
    assert payload["flow_id"] == "test-flow-123"
    assert payload["signal"]["idempotency_key"] == "interaction:1:1:v1"
    assert payload["signal"]["source"] == "interaction-core"
    assert result.flow_id == "test-flow-123"
    assert result.signal_received is True


def test_runtime_unavailable_returns_controlled_error():
    import httpx
    from app.services import runtime_client

    signal = RuntimeSignal(
        type="message_signal",
        confidence=0.7,
        payload={
            "channel_id": "1", "message_id": "1", "evidence_id": None,
            "summary": "test", "keywords": [], "insights": [], "suggested_actions": [],
        },
        source="interaction-core",
        idempotency_key="interaction:1:1:v1",
    )

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(side_effect=httpx.ConnectError("connection refused"))

    with patch("app.services.runtime_client.httpx.AsyncClient") as MockAsyncClient:
        MockAsyncClient.return_value.__aenter__ = AsyncMock(return_value=mock_http)
        MockAsyncClient.return_value.__aexit__ = AsyncMock(return_value=None)

        with pytest.raises(RuntimeError) as exc_info:
            asyncio.get_event_loop().run_until_complete(
                runtime_client.evaluate_signal("flow-1", signal)
            )
        assert "unavailable" in str(exc_info.value).lower()


# ── route integration tests (Docker required) ─────────────────────────

def _auth_headers(user_id: int = 1) -> dict:
    r = _client.post("/auth/dev-login", json={"user_id": user_id})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@_needs_docker
def test_evaluate_message_does_not_create_local_decision():
    from app.services import runtime_client as rc

    headers = _auth_headers()
    msg_resp = _client.post(
        "/channels/1/messages",
        json={"content": "runtime signal test — no decision should be created"},
        headers=headers,
    )
    assert msg_resp.status_code == 201
    message_id = msg_resp.json()["id"]

    decisions_before = {d["id"] for d in _client.get("/decisions?channel_id=1").json()}

    with patch.object(rc, "evaluate_signal", AsyncMock(return_value=_mock_runtime_ok())):
        resp = _client.post(
            "/runtime/evaluate-message",
            json={"message_id": message_id},
            headers=headers,
        )
    assert resp.status_code == 200
    assert resp.json()["signal_received"] is True

    decisions_after = {d["id"] for d in _client.get("/decisions?channel_id=1").json()}
    assert decisions_after == decisions_before, (
        "evaluate-message must not create a local Decision record"
    )


@_needs_docker
def test_evaluate_evidence_does_not_create_local_decision():
    from app.services import runtime_client as rc

    headers = _auth_headers()
    decisions_before = {d["id"] for d in _client.get("/decisions").json()}

    with patch.object(rc, "evaluate_signal", AsyncMock(return_value=_mock_runtime_ok())):
        resp = _client.post(
            "/runtime/evaluate-evidence",
            json={"evidence_id": 99999},
            headers=headers,
        )
    assert resp.status_code == 404  # non-existent evidence → no Decision created

    decisions_after = {d["id"] for d in _client.get("/decisions").json()}
    assert decisions_after == decisions_before, (
        "evaluate-evidence must not create a local Decision record"
    )


@_needs_docker
def test_evaluate_message_nonexistent_returns_404():
    from app.services import runtime_client as rc

    headers = _auth_headers()
    with patch.object(rc, "evaluate_signal", AsyncMock(return_value=_mock_runtime_ok())):
        resp = _client.post(
            "/runtime/evaluate-message",
            json={"message_id": 99999},
            headers=headers,
        )
    assert resp.status_code == 404


@_needs_docker
def test_evaluate_analysis_nonexistent_channel_returns_404():
    from app.services import runtime_client as rc

    headers = _auth_headers()
    with patch.object(rc, "evaluate_signal", AsyncMock(return_value=_mock_runtime_ok())):
        resp = _client.post(
            "/runtime/evaluate-analysis",
            json={"channel_id": 99999},
            headers=headers,
        )
    assert resp.status_code == 404


@_needs_docker
def test_evaluate_message_runtime_error_returns_503():
    from app.services import runtime_client as rc

    headers = _auth_headers()
    msg_resp = _client.post(
        "/channels/1/messages",
        json={"content": "503 test message"},
        headers=headers,
    )
    assert msg_resp.status_code == 201
    message_id = msg_resp.json()["id"]

    async def _raise(*_args, **_kwargs):
        raise RuntimeError("Runtime Core unavailable at http://localhost:9000")

    with patch.object(rc, "evaluate_signal", _raise):
        resp = _client.post(
            "/runtime/evaluate-message",
            json={"message_id": message_id},
            headers=headers,
        )
    assert resp.status_code == 503
