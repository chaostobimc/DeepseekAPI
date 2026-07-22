from __future__ import annotations

from collections.abc import AsyncIterator
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse, StreamingResponse

from .auth import require_api_key
from .providers import complete
from .schemas import ChatCompletionRequest
from .settings import settings

app = FastAPI(title="DeepseekAPI", version="1.0.0", description="Simple OpenAI-compatible DeepSeek/g4f gateway")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "backend": settings.backend}


@app.get("/v1/models", dependencies=[Depends(require_api_key)])
async def models() -> dict:
    ids = ["deepseek-chat", "deepseek-reasoner"]
    return {"object": "list", "data": [{"id": model, "object": "model", "owned_by": settings.backend} for model in ids]}


@app.post("/v1/chat/completions", dependencies=[Depends(require_api_key)])
async def chat_completions(request: ChatCompletionRequest):
    result = await complete(request)
    if request.stream:
        return StreamingResponse(result, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    return JSONResponse(result)
