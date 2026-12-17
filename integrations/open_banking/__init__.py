"""Open Banking integration boundary (gated behind FCA AISP perimeter & feature flag)."""

from __future__ import annotations

from typing import Any


class OpenBankingAdapter:
    """Placeholder adapter; live access requires FCA-authorised AISP partner & open_banking_live=true."""

    def connection_status(self, enabled: bool) -> dict[str, Any]:
        return {
            "enabled": enabled,
            "fca_perimeter": "Account Information Service Provider (AISP) partner required before live bank feeds.",
            "supported_flows": ["CSV bank statement upload", "Manual financial account tracking"],
        }
