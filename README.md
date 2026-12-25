# alpaca-plus-fahali-agent

Your agent asks [Fahali](https://fahaliai.com) before it buys on an Alpaca paper account. Unless the answer is a plain yes, no order is placed.

> **If you downloaded this before 25 December 2026, please replace it.** The old version did not work. Given Fahali's whole answer it never bought, not even on a yes. Given only the clearance part, it bought even when Fahali had refused. Its links to a receipt led nowhere.

## Use it

```bash
pip install -r requirements.txt alpaca-py
```

Get paper-trading keys from Alpaca and a trial key from Fahali. The trial key needs no sign-up, lasts 24 hours and answers 100 questions:

```bash
python -c "from fahali_guard import FahaliGuard; print(FahaliGuard.mint_sandbox_key()['apiKey'])"
```

Put them in the environment variables named below. For longer use, get an ordinary key at [app.fahaliai.com/developer](https://app.fahaliai.com/developer).

```python
import os

from alpaca.trading.client import TradingClient
from alpaca.trading.enums import TimeInForce
from alpaca.trading.requests import MarketOrderRequest
from fahali_guard import FahaliGuard

from alpaca_fahali_agent import execute_paper_order_with_fahali_gate, fahali_clearance

alpaca = TradingClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"], paper=True)
ask_fahali = fahali_clearance(FahaliGuard(api_key=os.environ["FAHALI_API_KEY"]))


def submit(symbol, side, dollars):
    good_for = TimeInForce.GTC if "/" in symbol else TimeInForce.DAY  # crypto pairs contain a slash
    return alpaca.submit_order(MarketOrderRequest(symbol=symbol, notional=dollars, side=side, time_in_force=good_for))


result = execute_paper_order_with_fahali_gate("AAPL", "buy", 500, ask_fahali, submit)
print(result)
```

## What it does with each answer

| Fahali answers | A buy |
|---|---|
| `CLEAR` | is placed |
| `CLEAR_WITH_CONSTRAINTS`: a smaller size, spread over time | is not placed, because this sends one order at once and can't keep to that |
| `BLOCK_ESCALATE` | is not placed |
| no answer in time, a wrong key, an error, or an answer it doesn't know | is not placed |

The result says why, and carries the number of Fahali's token.

Sales are placed without asking. Orders here are by dollar amount, and [Alpaca doesn't allow short sales in fractional orders](https://docs.alpaca.markets/docs/fractional-trading), so a sale can only reduce what you hold. A way out should not wait for anyone.

## `.mcp.json` is not a gate

It lets an assistant such as Claude use Fahali and Alpaca side by side. Nothing in it makes the assistant ask Fahali first: it can place an Alpaca order without asking. If every buy must be checked, let your agent trade only through the function above.

## Good to know

- Expect refusals. When prices fall together, Fahali can refuse most names at once, and a yes with limits is common. It also refuses when many callers ask about the same name within 15 minutes.
- Fahali emails the owner of an ordinary key about refused orders, at most once a day. In a workspace with a Risk Officer, that person hears about each new refused order instead. A trial key sends none.
- For a stock or coin Fahali doesn't follow, the answer covers the market as a whole and your limits, not the name itself.
- A free key allows 100 questions a day. When they are used up, the answer is no.
- A yes is not a promise that the trade will work. Fahali only reads: it can't place orders or move money, and this is not investment advice.

## Tests

```bash
pip install -r requirements.txt pytest
python -m pytest
```

They run against a small web server on your computer that repeats answers recorded from a test copy of Fahali's server (`tests/answers.json`). No order was sent to Alpaca.

MIT licence.
