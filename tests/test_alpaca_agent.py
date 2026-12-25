"""What the gate does with the answers Fahali's server really gives."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1])]
from alpaca_fahali_agent import execute_paper_order_with_fahali_gate, fahali_clearance
from fahali_guard import FahaliGuard
from fahali_stub import ANSWERS, FahaliStub

ANSWER_TO_BUY = [
    ("clear", True), ("trial_key_clear", True), ("clear_with_limits", False), ("blocked", False),
    ("feeds_down", False), ("over_the_firms_limit", False), ("wrong_key", False),
]


class Alpaca:
    def __init__(self, reply=None):
        self.orders, self.reply = [], {"id": "order-1"} if reply is None else reply

    def submit(self, symbol, side, notional_usd):
        self.orders.append((symbol, side, notional_usd))
        return self.reply


def buy(clearance, alpaca, side="buy", symbol="AAPL"):
    return execute_paper_order_with_fahali_gate(symbol, side, 500.0, clearance, alpaca.submit)


@pytest.mark.parametrize("answer, bought", ANSWER_TO_BUY)
def test_the_whole_answer(answer, bought):
    alpaca = Alpaca()
    result = buy(lambda *order: ANSWERS[answer]["body"], alpaca)
    assert (result.executed, len(alpaca.orders)) == (bought, int(bought))


@pytest.mark.parametrize("answer, bought", ANSWER_TO_BUY[:6])
def test_the_clearance_part_alone(answer, bought):
    alpaca = Alpaca()
    result = buy(lambda *order: ANSWERS[answer]["body"]["clearance"], alpaca)
    assert (result.executed, len(alpaca.orders)) == (bought, int(bought))


@pytest.mark.parametrize("answer, bought", ANSWER_TO_BUY)
@pytest.mark.parametrize("symbol, asset_class, sent_as", [("AAPL", "equity", "AAPL"), ("BTC/USD", "crypto", "BTCUSD")])
def test_asking_the_server_through_the_package(answer, bought, symbol, asset_class, sent_as):
    alpaca = Alpaca()
    with FahaliStub(answer) as fahali:
        result = buy(fahali_clearance(FahaliGuard(api_key="a-key", base_url=fahali.url)), alpaca, symbol=symbol)
    assert (result.executed, len(alpaca.orders)) == (bought, int(bought))
    sent = fahali.asked[0]
    assert (sent["venue"], sent["asset_class"], sent["symbols"], sent["side"], sent["max_notional_usd"]) == ("alpaca_paper", asset_class, [sent_as], "buy", 500.0)


@pytest.mark.parametrize("nothing_useful", [None, {}, "CLEAR", {"clearance": None}, {"clearance": {"verdict": "SOMETHING_NEW"}}])
def test_no_answer_or_an_unknown_one_buys_nothing(nothing_useful):
    alpaca = Alpaca()
    assert buy(lambda *order: nothing_useful, alpaca).executed is False
    assert alpaca.orders == []


def test_a_question_that_fails_buys_nothing_and_says_why():
    def fails(*order):
        raise TimeoutError("no answer in 5 seconds")

    alpaca = Alpaca()
    result = buy(fails, alpaca)
    assert (result.executed, result.verdict, alpaca.orders) == (False, "NO_ANSWER", [])
    assert "no answer in 5 seconds" in result.reason


@pytest.mark.parametrize("side", ["sell", "SELL"])
def test_a_sale_is_never_held_back(side):
    def never(*order):
        raise AssertionError("a sale must not wait for Fahali")

    alpaca = Alpaca()
    result = buy(never, alpaca, side=side)
    assert (result.executed, result.verdict) == (True, "NOT_ASKED")
    assert alpaca.orders == [("AAPL", "sell", 500.0)]


def test_only_buy_and_sell_are_orders():
    alpaca = Alpaca()
    with pytest.raises(ValueError, match="buy or sell"):
        buy(lambda *order: ANSWERS["clear"]["body"], alpaca, side="short")
    assert alpaca.orders == []


def test_a_refusal_carries_its_reason_and_token():
    with FahaliStub("blocked") as fahali:
        result = buy(fahali_clearance(FahaliGuard(api_key="a-key", base_url=fahali.url)), Alpaca())
    assert result.verdict == "BLOCK_ESCALATE" and "CONTAGION_ALERT" in result.reason
    assert result.token_id.startswith("frct_")


@pytest.mark.parametrize("reply, order_id", [({"id": "abc"}, "abc"), (SimpleNamespace(id="abc"), "abc"), ({}, None)])
def test_the_order_number_is_alpacas_or_nothing(reply, order_id):
    assert buy(lambda *order: ANSWERS["clear"]["body"], Alpaca(reply)).order_id == order_id
