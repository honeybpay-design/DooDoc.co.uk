"""Foundry-backed DooDoc HTTP service."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential, ManagedIdentityCredential
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


def _credential():
    if os.getenv("AZURE_CREDENTIAL_MODE", "cli").lower() == "managed-identity":
        return ManagedIdentityCredential()
    return AzureCliCredential()


@asynccontextmanager
async def lifespan(app: Starlette):
    credential = _credential()
    client = FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.getenv("FOUNDRY_MODEL", "gpt-6-astra"),
        credential=credential,
    )
    app.state.agent = Agent(
        client=client,
        name="DooDocAssistant",
        instructions=(
            "You are DooDoc's UK self-employed document assistant. "
            "Give practical, concise guidance. Do not invent financial or tax facts. "
            "Clearly label estimates and recommend an accountant for regulated advice."
        ),
    )
    try:
        yield
    finally:
        await client.close()
        await credential.close()


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "doodoc-agent"})


async def chat(request: Request) -> JSONResponse:
    payload = await request.json()
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return JSONResponse({"error": "message must be a non-empty string"}, status_code=400)
    result = await request.app.state.agent.run(message.strip())
    return JSONResponse({"output": result.text})


app = Starlette(
    routes=[Route("/healthz", health, methods=["GET"]), Route("/v1/chat", chat, methods=["POST"])],
    lifespan=lifespan,
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8090")))
