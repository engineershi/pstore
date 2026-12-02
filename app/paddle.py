# -*- coding: utf-8 -*-
"""Paddle Billing (merchant of record) for the done-for-you report offer.

Why hosted transactions and not Paddle.js: the report is a one-off service sold
from a server-rendered page. The buyer submits the order form, the server creates
a Paddle transaction whose ``custom_data`` carries the local order id, and the
buyer is redirected to the ``checkout.url`` Paddle returns. That checkout lives
on Paddle's domain, so no approved-domain / Paddle.js setup is needed on ours.

Nothing talks to the network unless both vars below are set. If Paddle refuses
to create a transaction (for example the account is still finishing onboarding,
which returns ``transaction_checkout_not_enabled``), ``create_checkout`` returns
``None`` plus a reason and the caller must fall back to the email-order path —
never send a buyer to a checkout that will error.

Environment
-----------
  PADDLE_API_KEY   pdl_live_... / sandbox key        (required)
  PADDLE_PRICE_ID  pri_... one-time report price     (required)
  PADDLE_ENV       "live" | "sandbox"                (default sandbox)
"""
import json
import os
import urllib.error
import urllib.request

LIVE_API = "https://api.paddle.com"
SANDBOX_API = "https://sandbox-api.paddle.com"


def _env(name, default=""):
    return (os.environ.get(name) or "").strip() or default


def environment():
    """'sandbox' (default) or 'live'."""
    return (_env("PADDLE_ENV", "sandbox") or "sandbox").lower()


def configured():
    """True only when both the API key and the report price id are present."""
    return bool(_env("PADDLE_API_KEY") and _env("PADDLE_PRICE_ID"))


def _api_base():
    return SANDBOX_API if environment() == "sandbox" else LIVE_API


def create_checkout(order, email="", timeout=8):
    """Create a Paddle transaction and return ``(checkout_url, info)``.

    ``checkout_url`` is Paddle's hosted checkout for this one-time purchase, or
    ``None`` when Paddle is unconfigured, unreachable, or refuses checkout. The
    ``info`` dict carries a non-secret reason (e.g. the Paddle error code) so the
    caller can log it and fall back.
    """
    if not configured():
        return None, {"error": "not_configured"}
    body = {
        "items": [{"price_id": _env("PADDLE_PRICE_ID"), "quantity": 1}],
        "collection_mode": "automatic",
        "custom_data": {
            "order_id": str(order.get("id") or ""),
            "source": str(order.get("source") or "report")[:40],
            "niche": str(order.get("niche") or "")[:120],
        },
    }
    req = urllib.request.Request(
        _api_base() + "/transactions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + _env("PADDLE_API_KEY"),
                 "Content-Type": "application/json",
                 "Accept": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        code = ""
        try:
            code = (json.loads(exc.read().decode("utf-8")).get("error") or {}).get(
                "code", "")
        except Exception:
            code = ""
        return None, {"error": code or ("http_%s" % exc.code)}
    except Exception as exc:  # network/timeout/JSON — all mean "fall back"
        return None, {"error": type(exc).__name__}
    tx = data.get("data") or {}
    url = ((tx.get("checkout") or {}).get("url") or "").strip()
    return (url or None), {"transaction_id": tx.get("id"),
                           "status": tx.get("status")}
