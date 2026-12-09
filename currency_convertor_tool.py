import re
import threading
import time

import requests
from decimal import Decimal, InvalidOperation
from langchain_core.tools import tool

API = "https://api.frankfurter.dev/v2"
REFUSAL = "I can't help with that."
CODE_RE = re.compile(r"^[A-Z]{3}$")
LIST_TTL = 24 * 60 * 60          # refresh the supported-currency list once a day

_currencies: dict[str, str] = {}  # ISO code -> type ("currency", "crypto" or "metal")
_loaded_at = 0.0
_lock = threading.Lock()


def supported_currencies() -> dict[str, str]:
    """Frankfurter's list of codes and their type, cached for a day. Empty if it can't be fetched,
    in which case only the three-letter format is checked and the rate request decides."""
    global _currencies, _loaded_at
    with _lock:
        if not _currencies or time.time() - _loaded_at > LIST_TTL:
            try:
                response = requests.get(f"{API}/currencies", timeout=10)
                response.raise_for_status()
                _currencies = {c["iso_code"].upper(): c.get("type", "currency") for c in response.json()}
                _loaded_at = time.time()
            except (requests.exceptions.RequestException, ValueError, KeyError, TypeError, AttributeError):
                pass  # keep the old list (or none) and try again next time
        return _currencies


def check_code(code: str) -> str | None:
    """Return an error/refusal message for a code that can't be used, or None when it's fine."""
    known = supported_currencies()
    kind = known.get(code)
    if kind in ("crypto", "metal"):          # Bitcoin, Ethereum, gold...: out of scope
        return REFUSAL
    if not CODE_RE.match(code):
        return f"Error: '{code}' is not a valid currency code. Use a three-letter code such as USD, EUR or INR."
    if known and kind is None:
        return f"Error: '{code}' is not a supported currency code. Check the code (for example INR, not RS)."
    return None


@tool
def convert_currency(
    amount: float,
    from_currency: str,
    to_currency: str,
) -> str:
    """
    Convert an amount from one currency to another at today's (latest) exchange rate.
    Only the latest rate is available: historical or past-date conversions are not supported.

    Args:
        amount: Amount to convert. Must be greater than zero.
        from_currency: Three-letter source currency code (e.g. USD).
        to_currency: Three-letter target currency code (e.g. INR).

    Returns:
        Conversion result, exchange rate and rate date, or an error message.
    """

    # 1. Check the input. Each problem gets its own message.
    try:
        value = Decimal(str(amount))
    except InvalidOperation:
        return "Error: The amount must be a number, for example 100."
    if not value.is_finite() or value <= 0:
        return "Error: The amount must be greater than zero."

    source = str(from_currency or "").upper().strip()
    target = str(to_currency or "").upper().strip()
    for code in (source, target):
        problem = check_code(code)
        if problem:
            return problem

    if source == target:
        return f"{value} {source} = {value} {target} (same currency, no conversion needed)"

    # 2. Ask the rate service. Never show its web address or raw error text to the user.
    try:
        response = requests.get(f"{API}/rate/{source}/{target}", timeout=10)
    except requests.exceptions.Timeout:
        return "Error: The exchange-rate service did not respond in time. Please try again in a moment."
    except requests.exceptions.RequestException:
        return "Error: The exchange-rate service could not be reached. Check your internet connection and try again."

    if response.status_code in (404, 422):
        return (f"Error: No exchange rate is available for {source} to {target}. "
                "One of these currency codes is not supported.")
    if response.status_code >= 400:
        return (f"Error: The exchange-rate service returned an error (HTTP {response.status_code}). "
                "Please try again later.")

    # 3. Read the reply. Anything unexpected is reported as such, not as a date or amount problem.
    try:
        result = response.json()
        rate = Decimal(str(result["rate"]))
        rate_date = str(result["date"])
        if not rate.is_finite() or rate <= 0:
            raise ValueError("bad rate")
    except (ValueError, KeyError, TypeError, InvalidOperation):
        return "Error: The exchange-rate service sent an unexpected reply. Please try again later."

    converted_amount = value * rate

    return (
        f"Original Amount: {value} {source}\n"
        f"Converted Amount: {converted_amount:.2f} {target}\n"
        f"Exchange Rate: 1 {source} = {rate} {target}\n"
        f"Rate Date: {rate_date}\n"
        f"Source: Frankfurter API"
    )
