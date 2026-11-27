"""Local Microsoft Agent Framework workflow for Foundry Toolkit Agent Inspector.

This starter workflow is intentionally deterministic so the Inspector can be
verified without credentials or a remote model. Replace the executor body with
the real document workflow once the model deployment is selected.
"""

from __future__ import annotations

import os

import uvicorn
from agent_framework import Message, WorkflowBuilder, WorkflowContext, executor
from agentdev.localdebug import configure_agent_server
from starlette.applications import Starlette


@executor(id="document_intake", input=Message, output=str, workflow_output=str)
async def document_intake(message: Message, ctx: WorkflowContext[str, str]) -> None:
    """Return a safe deterministic response for Inspector smoke testing."""

    text = getattr(message, "text", None) or "No input supplied."
    result = f"DooDoc workflow received: {text.strip()}"
    await ctx.yield_output(result)


workflow = WorkflowBuilder(start_executor=document_intake, name="DooDocDocumentWorkflow").build()

# agentdev.localdebug mounts the Inspector-compatible HTTP and WebSocket
# endpoints under /agentdev and /v1/responses on this Starlette application.
app = Starlette()
app._agent = workflow  # type: ignore[attr-defined]
configure_agent_server(app)


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8088")),
        log_level="info",
    )
