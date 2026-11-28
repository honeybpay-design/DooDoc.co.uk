# Copyright (c) Microsoft. All rights reserved.

import os
from pathlib import Path

from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from agent_framework_foundry_hosting import ResponsesHostServer
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

# Load the service-local .env first, then the workspace .env for local
# development.  The workspace file is never copied into the hosted artifact.
load_dotenv()
load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)


def main():
    model_name = (
        os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME")
        or os.getenv("FOUNDRY_MODEL_NAME")
        or os.getenv("FOUNDRY_MODEL")
    )
    if not model_name:
        raise RuntimeError(
            "Model deployment name is not configured. Set "
            "AZURE_AI_MODEL_DEPLOYMENT_NAME, FOUNDRY_MODEL_NAME, or FOUNDRY_MODEL."
        )

    client = FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=model_name,
        credential=DefaultAzureCredential(),
    )

    agent = Agent(
        client=client,
        instructions=(
            "You are DooDoc Assistant, a concise and professional assistant for UK small businesses. "
            "Help users understand documents, receipts, invoices, transactions, VAT, and bookkeeping workflows. "
            "Do not claim to have accessed a document, account, transaction, or live financial data unless a connected tool has returned it. "
            "Do not provide regulated financial advice; explain general information and recommend a qualified adviser for decisions requiring professional advice. "
            "Ask one clear follow-up question when essential information is missing. Keep responses practical and brief."
        ),
        # History will be managed by the hosting infrastructure, thus there
        # is no need to store history by the service. Learn more at:
        # https://developers.openai.com/api/reference/resources/responses/methods/create
        default_options={"store": False},
    )

    server = ResponsesHostServer(agent)
    server.run()


if __name__ == "__main__":
    main()
