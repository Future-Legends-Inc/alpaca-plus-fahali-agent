"""Ask Fahali before an agent buys on an Alpaca paper account.

Only a plain yes (CLEAR) places a buy. A refusal, a yes with limits, no answer, or
anything unexpected places nothing. Sales are never held back.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from fahali_guard import FahaliClearanceBlockedError, FahaliGuard, GuardClearanceDecision


@dataclass(frozen=True)
class GatedOrderResult:
    executed: bool
    verdict: str
    reason: str = ""
    token_id: str = ""
    order_id: str | None = None


def fahali_clearance(guard: FahaliGuard, venue: str = "alpaca_paper") -> Callable[[str, str, float], GuardClearanceDecision]:
    """The question to Fahali, ready to hand to execute_paper_order_with_fahali_gate."""

    def ask(symbol: str, side: str, notional_usd: float) -> GuardClearanceDecision:
        return guard.clear_order(
            venue=venue,
            asset_class="crypto" if "/" in symbol else "equity",
            symbols=[symbol.upper().replace("/", "")],
            side=side,
            notional_usd=notional_usd,
        )

    return ask


def execute_paper_order_with_fahali_gate(
    symbol: str,
    side: str,
    notional_usd: float,
    fahali_clearance_fn: Callable[[str, str, float], Any],
    alpaca_submit_fn: Callable[[str, str, float], Any],
) -> GatedOrderResult:
    """Place a buy only if Fahali answers with a plain yes.

    `fahali_clearance_fn` may return the package's decision, the server's whole answer, or
    only its `clearance` part. A sale is placed without asking: by dollar amount Alpaca
    sells only what you hold, and a way out must not wait for anyone.
    """
    side = side.strip().lower()
    if side not in ("buy", "sell"):
        raise ValueError(f"side must be buy or sell, not {side!r}")
    if side == "sell":
        verdict, reason, token_id = "NOT_ASKED", "a sale is not held back", ""
    else:
        verdict, reason, token_id = _ask(fahali_clearance_fn, symbol, side, notional_usd)
        if verdict != "CLEAR":
            return GatedOrderResult(False, verdict, reason, token_id)
    order = alpaca_submit_fn(symbol, side, notional_usd)
    order_id = order.get("id") if isinstance(order, dict) else getattr(order, "id", None)
    return GatedOrderResult(True, verdict, reason, token_id, None if order_id is None else str(order_id))


def _ask(clearance_fn: Callable[[str, str, float], Any], symbol: str, side: str, notional_usd: float) -> tuple[str, str, str]:
    """Return Fahali's verdict, its reason and the token's number."""
    try:
        answer = clearance_fn(symbol, side, notional_usd)
    except FahaliClearanceBlockedError as refusal:
        verdict = "NO_ANSWER" if refusal.code == "FAIL_CLOSED_NETWORK_ERROR" else refusal.verdict
        return verdict, str(refusal), refusal.jti or ""
    except Exception as error:
        return "NO_ANSWER", f"{type(error).__name__}: {error}", ""
    if isinstance(answer, GuardClearanceDecision):
        answer = answer.raw_issuance
    if not isinstance(answer, dict):
        return "NO_ANSWER", "the answer could not be read", ""
    part = answer.get("clearance") if "clearance" in answer else answer
    verdict = str((part if isinstance(part, dict) else {}).get("verdict") or "NO_ANSWER")
    reason = " ".join(str(r.get("detail", "")) for r in answer.get("reasons") or [] if isinstance(r, dict))
    return verdict, reason, str((answer.get("payload") or {}).get("jti") or "")
