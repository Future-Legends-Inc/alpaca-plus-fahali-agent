from alpaca_fahali_agent import execute_paper_order_with_fahali_gate


def test_refuses_paper_buy_on_hedge_and_logs_receipt():
    submitted = []
    res = execute_paper_order_with_fahali_gate(
        symbol="BTCUSD",
        side="buy",
        notional_usd=5000.0,
        fahali_clearance_fn=lambda s, sd, n: {"verdict": "HEDGE", "receipt_hash": "e" * 64},
        alpaca_submit_fn=lambda s, sd, n: submitted.append((s, sd, n)) or {"id": "ord-1"},
    )
    assert res.executed is False
    assert submitted == []
    assert res.receipt_hash == "e" * 64
    assert res.verify_url == f"https://fahaliai.com/verify/{'e' * 64}"


def test_submits_paper_buy_on_proceed_with_signed_frct():
    res = execute_paper_order_with_fahali_gate(
        symbol="BTCUSD",
        side="buy",
        notional_usd=5000.0,
        fahali_clearance_fn=lambda s, sd, n: {
            "remediationAction": "PROCEED_WITH_SIGNED_FRCT",
            "receiptHash": "f" * 64,
        },
        alpaca_submit_fn=lambda s, sd, n: {"id": "paper-123"},
    )
    assert res.executed is True
    assert res.order_id == "paper-123"
    assert res.receipt_hash == "f" * 64
