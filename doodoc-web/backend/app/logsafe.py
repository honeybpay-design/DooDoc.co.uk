"""Keeps secrets that travel in URLs out of the logs.

The sign-in return URL carries a one-time authorization code and state, and the Stripe return URL carries a Checkout session id.
Uvicorn's access log prints the whole URL, and the log goes to Log Analytics, so those values are masked there.
"""
import logging
import re

SECRET_PARAMS = re.compile(r"([?&](?:token|session_id|code|state|id_token|session_state)=)[^&\s\"]+")


def redact(text: str) -> str:
    return SECRET_PARAMS.sub(r"\1[redacted]", text)


class RedactQuerySecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(redact(a) if isinstance(a, str) else a for a in record.args)
        if isinstance(record.msg, str):
            record.msg = redact(record.msg)
        return True


def install() -> None:
    for name in ("uvicorn.access", "uvicorn.error", "uvicorn"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, RedactQuerySecrets) for f in lg.filters):
            lg.addFilter(RedactQuerySecrets())
