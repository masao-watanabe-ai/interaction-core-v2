import httpx
from app.config import settings
from app.schemas.runtime import RuntimeSignal, RuntimeEvaluateRequest, RuntimeEvaluateResponse

_TIMEOUT = 10.0


async def evaluate_signal(flow_id: str, signal: RuntimeSignal) -> RuntimeEvaluateResponse:
    request = RuntimeEvaluateRequest(flow_id=flow_id, signal=signal)
    url = f"{settings.runtime_core_url}/api/runtime/evaluate"
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.post(url, json=request.model_dump())
            response.raise_for_status()
            return RuntimeEvaluateResponse(**response.json())
    except httpx.TimeoutException:
        raise RuntimeError(
            f"Runtime Core timed out after {_TIMEOUT}s (url={url})"
        )
    except httpx.ConnectError:
        raise RuntimeError(
            f"Runtime Core unavailable at {settings.runtime_core_url}"
        )
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"Runtime Core returned {exc.response.status_code}: {exc.response.text}"
        )
