# DooDoc Inspector agent

This is a local deterministic Microsoft Agent Framework workflow used to
verify Foundry Toolkit Agent Inspector wiring. It does not call a model or
access production data.

## Run locally

From the repository root:

```powershell
agent\.venv\Scripts\python.exe -m debugpy --listen 127.0.0.1:5679 -m agentdev run agent\main.py --verbose --port 8088
```

Then press **F5** in VS Code and choose **Debug Local Agent/Workflow HTTP
Server**. The Inspector connects to `http://127.0.0.1:8088`.

The workflow is intentionally a smoke-test starter. Before connecting a model,
add the selected Foundry deployment and required authentication through the
project's approved environment configuration; never commit credentials.
