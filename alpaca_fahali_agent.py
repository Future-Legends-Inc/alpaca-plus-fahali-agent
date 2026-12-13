"""ENG-304: Alpaca execution agent gated by Fahali's read-only pre-trade risk clearance."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class GatedOrderResult:
    executed: bool
    verdict: str
    receipt_hash: str
    verify_url: str
    order_id: str | None = None


def execute_paper_order_with_fahali_gate(
    symbol: str,
    side: str,
    notional_usd: float,
    fahali_clearance_fn: Callable[[str, str, float], dict[str, Any]],
    alpaca_submit_fn: Callable[[str, str, float], dict[str, Any]],
) -> GatedOrderResult:
    """Mandatory pre-trade clearance check before any Alpaca paper order executes."""
    clearance = fahali_clearance_fn(symbol, side, notional_usd)
    verdict = str(clearance.get("verdict") or clearance.get("remediationAction") or "HEDGE").upper()
    receipt_hash = str(clearance.get("receipt_hash") or clearance.get("receiptHash") or "")
    verify_url = f"https://fahaliai.com/verify/{receipt_hash}" if receipt_hash else "https://fahaliai.com/verify"

    if side.lower() == "buy" and verdict in {"HEDGE", "REDUCE", "DEFEND", "ESCALATE_TO_CRO_OR_ABORT"}:
        return GatedOrderResult(
            executed=False,
            verdict=verdict,
            receipt_hash=receipt_hash,
            verify_url=verify_url,
            order_id=None,
        )

    order = alpaca_submit_fn(symbol, side, notional_usd)
    return GatedOrderResult(
        executed=True,
        verdict=verdict,
        receipt_hash=receipt_hash,
        verify_url=verify_url,
        order_id=str(order.get("id") or "paper-order"),
    )
