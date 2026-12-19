"""Security events, one line each, in a fixed shape that an alert can search for: `SECURITY event=<name> key=value ...`.

Never put an email address, a name, an amount, a token or any customer content in a field. Values are cut down to a short
safe alphabet here, so a careless caller still cannot write free text into the log. Warnings and above reach Application
Insights (`traces`), where infrastructure/azure/alerts.bicep counts them.
"""
import logging
import re

log = logging.getLogger("doodoc.security")
_SAFE = re.compile(r"[^A-Za-z0-9_.:\-]")


def _clean(value: object) -> str:
    return _SAFE.sub("", str(value))[:40] or "-"


def event(name: str, level: int = logging.WARNING, **fields: object) -> None:
    extra = " ".join(f"{_clean(k)}={_clean(v)}" for k, v in fields.items())
    log.log(level, "SECURITY event=%s%s", _clean(name), f" {extra}" if extra else "")
