"""Provider adapters. The public contract remains OpenAI chat-completions."""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import HTTPException

from .schemas import ChatCompletionRequest
from .settings import settings


def _payload(req: ChatCompletionRequest) -> dict[str, Any]:
    data = req.model_dump(exclude_none=True, exclude={"mode", "web_search", "extra_body"})
    data.update(req.extra_body)
    if req.selected_mode() == "think":
        # Official DeepSeek reasoning model. Ignore a chat model selected by clients.
        data["model"] = "deepseek-reasoner"
    return data


async def deepseek(req: ChatCompletionRequest) -> dict[str, Any] | AsyncIterator[bytes]:
    if req.selected_mode() == "web_search":
        raise HTTPException(400, "web_search requires BACKEND=g4f (install g4f) or a search-capable custom provider")
    if not settings.deepseek_api_key:
        raise HTTPException(503, "DEEPSEEK_API_KEY is not configured on this server")
    payload = _payload(req)
    headers = {"Authorization": f"Bearer {settings.deepseek_api_key}", "Content-Type": "application/json"}
    url = settings.deepseek_base_url.rstrip("/") + "/chat/completions"
    if not req.stream:
        try:
            async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            raise HTTPException(exc.response.status_code, exc.response.text[:2000]) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(502, f"DeepSeek connection failed: {exc}") from exc

    async def stream() -> AsyncIterator[bytes]:
        async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
            try:
                async with client.stream("POST", url, headers=headers, json=payload) as response:
                    if response.status_code >= 400:
                        detail = await response.aread()
                        yield b"data: " + json.dumps({"error": {"message": detail.decode(errors="replace")}}).encode() + b"\n\n"
                        return
                    async for line in response.aiter_lines():
                        if line:
                            yield (line + "\n\n").encode()
            except httpx.HTTPError as exc:
                yield b"data: " + json.dumps({"error": {"message": str(exc)}}).encode() + b"\n\n"
    return stream()


def _g4f_call(req: ChatCompletionRequest) -> Any:
    try:
        from g4f.client import Client
    except ImportError as exc:
        raise HTTPException(503, "g4f is not installed. Run: pip install 'g4f>=0.5'") from exc
    data = _payload(req)
    # g4f provider argument names evolve. The current client accepts these standard fields;
    # search is passed only when requested and unsupported providers simply are not selected.
    if req.selected_mode() == "web_search":
        data["web_search"] = True
    try:
        return Client().chat.completions.create(**data)
    except Exception as exc:
        raise HTTPException(502, f"g4f provider failed: {exc}") from exc


def _g4f_response(result: Any, model: str) -> dict[str, Any]:
    content = result.choices[0].message.content
    return {"id": "chatcmpl-" + uuid.uuid4().hex, "object": "chat.completion", "created": int(time.time()), "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}]}


async def g4f(req: ChatCompletionRequest) -> dict[str, Any] | AsyncIterator[bytes]:
    result = await asyncio.to_thread(_g4f_call, req)
    if not req.stream:
        return _g4f_response(result, req.model)

    def next_chunk(iterator: Any) -> tuple[bool, Any]:
        # Do not let StopIteration escape a Future (asyncio treats that as an error).
        try:
            return True, next(iterator)
        except StopIteration:
            return False, None

    async def stream() -> AsyncIterator[bytes]:
        # g4f streams synchronously; one next() at a time avoids blocking the event loop.
        iterator = iter(result)
        while True:
            available, chunk = await asyncio.to_thread(next_chunk, iterator)
            if not available:
                break
            text = getattr(getattr(chunk.choices[0], "delta", None), "content", None) or ""
            if text:
                event = {"id": "chatcmpl-g4f", "object": "chat.completion.chunk", "created": int(time.time()), "model": req.model,
                         "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}
                yield b"data: " + json.dumps(event).encode() + b"\n\n"
        yield b"data: [DONE]\n\n"
    return stream()


async def complete(req: ChatCompletionRequest) -> dict[str, Any] | AsyncIterator[bytes]:
    if settings.backend == "g4f":
        return await g4f(req)
    if settings.backend == "deepseek":
        return await deepseek(req)
    raise HTTPException(500, "Invalid BACKEND. Use 'deepseek' or 'g4f'.")
