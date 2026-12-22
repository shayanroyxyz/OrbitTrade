"""SEC EDGAR Form 4 fetcher with fair-use pacing and resilient fallbacks.

The SEC User-Agent is always the configured contact-bearing value.
Form 4 XML is parsed into normalized insider transaction dictionaries.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import re
import threading
import time
import xml.etree.ElementTree as ET

import requests

from src import config
from src.utils.logger import get_logger

log = get_logger(__name__)

SEC_SESSION = requests.Session()
SEC_SESSION.headers.update({
    "User-Agent": config.SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
    "Accept": "application/json, text/html, application/xml, text/xml, */*",
})

_rate_lock = threading.Lock()
_last_request_at = 0.0
_ticker_cik_cache: dict[str, str] | None = None


def _pace():
    global _last_request_at
    with _rate_lock:
        delay = config.SEC_REQUEST_DELAY_SECONDS
        wait = delay - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def _sec_get(url: str, *, expect_json: bool = False):
    """GET with bounded retries, 403 header repair, and Retry-After support."""
    last_error = None
    for attempt in range(config.MAX_RETRIES):
        _pace()
        try:
            response = SEC_SESSION.get(
                url, timeout=config.REQUEST_TIMEOUT_SECONDS
            )
            if response.status_code == 403 and config.SEC_RETRY_ON_403:
                # Re-assert the exact compliant identity and negotiate a plain
                # response; do not rotate to a fake or anonymous User-Agent.
                SEC_SESSION.headers.update({
                    "User-Agent": "OrbitTrade/1.0 shayanroy80x@gmail.com",
                    "Accept": (
                        "application/json, text/html, application/xml, "
                        "text/xml, */*"
                    ),
                    "Accept-Encoding": "identity",
                })
                log.warning("SEC returned 403; retrying with corrected SEC headers")
                _pace()
                response = SEC_SESSION.get(
                    url, timeout=config.REQUEST_TIMEOUT_SECONDS
                )

            if response.status_code == 429 or response.status_code >= 500:
                retry_after = response.headers.get("Retry-After")
                wait = min(
                    float(retry_after) if retry_after and retry_after.isdigit()
                    else config.RETRY_BACKOFF_SECONDS * (2 ** attempt),
                    30.0,
                )
                log.warning(
                    "SEC HTTP %s; retry %d/%d in %.1fs",
                    response.status_code, attempt + 1, config.MAX_RETRIES, wait,
                )
                time.sleep(wait)
                last_error = requests.HTTPError(
                    f"SEC HTTP {response.status_code}", response=response
                )
                continue

            response.raise_for_status()
            if expect_json:
                return response.json()
            return response.text

        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt + 1 < config.MAX_RETRIES:
                wait = min(
                    config.RETRY_BACKOFF_SECONDS * (2 ** attempt), 30.0
                )
                log.warning(
                    "SEC request error (%s); retrying in %.1fs", exc, wait
                )
                time.sleep(wait)

    raise RuntimeError(f"SEC request failed after retries: {url}: {last_error}")


def _load_ticker_ciks() -> dict[str, str]:
    global _ticker_cik_cache
    if _ticker_cik_cache is not None:
        return _ticker_cik_cache

    url = f"{config.SEC_BASE_URL}/files/company_tickers.json"
    payload = _sec_get(url, expect_json=True)
    mapping = {}
    records = payload.values() if isinstance(payload, dict) else []
    for record in records:
        ticker = str(record.get("ticker", "")).upper().strip()
        cik = str(record.get("cik_str", "")).strip()
        if ticker and cik.isdigit():
            mapping[ticker] = cik.zfill(10)
    _ticker_cik_cache = mapping
    return mapping


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(node, name: str, default: str = "") -> str:
    for child in node.iter():
        if _local_name(child.tag) == name and child.text:
            return child.text.strip()
    return default


def _filing_xml_url(cik: str, accession: str, primary_document: str) -> str:
    accession_compact = accession.replace("-", "")
    cik_int = str(int(cik))
    if primary_document:
        # SEC's xslF345X05/ownership.xml is rendered HTML despite its .xml
        # suffix. The raw ownership XML is stored at the accession root.
        raw_document = primary_document.rsplit("/", 1)[-1]
        return (
            f"{config.SEC_BASE_URL}/Archives/edgar/data/"
            f"{cik_int}/{accession_compact}/{raw_document}"
        )
    return (
        f"{config.SEC_BASE_URL}/Archives/edgar/data/"
        f"{cik_int}/{accession_compact}/"
    )


def _parse_form4(xml_text: str, symbol: str, filing_date: str,
                 accession: str, filing_url: str) -> list[dict]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid Form 4 XML: {exc}") from exc

    issuer = ""
    owner = ""
    for node in root.iter():
        tag = _local_name(node.tag)
        if tag == "issuer":
            issuer = _child_text(node, "issuerName", "")
        elif tag == "reportingOwner":
            owner = _child_text(node, "rptOwnerName", "")

    rows = []
    for node in root.iter():
        tag = _local_name(node.tag)
        if tag not in ("nonDerivativeTransaction", "derivativeTransaction"):
            continue

        transaction_date = _child_text(node, "value", "")
        transaction_code = _child_text(node, "transactionCode", "").upper()
        acquired_disposed = _child_text(node, "value", "")
        shares_text = ""
        price_text = ""

        for child in node.iter():
            child_tag = _local_name(child.tag)
            if child_tag == "transactionDate":
                transaction_date = _child_text(child, "value", transaction_date)
            elif child_tag == "transactionCode":
                transaction_code = child.text.strip().upper() if child.text else ""
            elif child_tag == "transactionShares":
                shares_text = _child_text(child, "value", "")
            elif child_tag == "transactionPricePerShare":
                price_text = _child_text(child, "value", "")
            elif child_tag == "transactionAcquiredDisposedCode":
                acquired_disposed = _child_text(child, "value", "")

        try:
            shares = float(shares_text.replace(",", ""))
        except (TypeError, ValueError):
            shares = 0.0
        try:
            price = float(price_text.replace(",", "")) if price_text else None
        except (TypeError, ValueError):
            price = None

        # P = open-market purchase, S = open-market sale.
        # Ignore option exercises, gifts, tax withholding and other codes.
        if transaction_code not in ("P", "S"):
            continue
        if config.INSIDER_IGNORE_NON_OPEN_MARKET_TRADES:
            if acquired_disposed not in ("A", "D"):
                continue
        if shares <= 0:
            continue

        rows.append({
            "symbol": symbol,
            "issuer": issuer,
            "insider": owner,
            "filing_date": filing_date,
            "transaction_date": transaction_date,
            "transaction_code": transaction_code,
            "side": "BUY" if transaction_code == "P" else "SELL",
            "shares": shares,
            "price": price,
            "accession": accession,
            "filing_url": filing_url,
        })
    return rows


def fetch_form4_for_symbol(symbol: str, lookback_days: int | None = None) -> list[dict]:
    """Fetch recent Form 4 transactions for a single ticker."""
    ticker = symbol.upper().strip()
    if ticker.endswith("-USD"):
        return []

    ciks = _load_ticker_ciks()
    cik = ciks.get(ticker)
    if not cik:
        log.info("No SEC ticker-to-CIK mapping for %s", ticker)
        return []

    submissions_url = (
        f"{config.SEC_DATA_URL}/submissions/CIK{cik}.json"
    )
    submissions = _sec_get(submissions_url, expect_json=True)
    recent = (submissions.get("filings") or {}).get("recent") or {}
    forms = recent.get("form", [])
    accession_numbers = recent.get("accessionNumber", [])
    filing_dates = recent.get("filingDate", [])
    primary_docs = recent.get("primaryDocument", [])

    cutoff = date.today() - timedelta(
        days=lookback_days or config.SEC_LOOKBACK_DAYS
    )
    transactions = []

    for index, form in enumerate(forms):
        if form not in ("4", "4/A"):
            continue
        try:
            filing_day = date.fromisoformat(filing_dates[index])
        except (IndexError, TypeError, ValueError):
            continue
        if filing_day < cutoff:
            continue

        accession = accession_numbers[index]
        primary = primary_docs[index] if index < len(primary_docs) else ""
        filing_url = _filing_xml_url(cik, accession, primary)

        try:
            xml_text = _sec_get(filing_url, expect_json=False)
            parsed = _parse_form4(
                xml_text, ticker, filing_dates[index], accession, filing_url
            )
            transactions.extend(parsed)
        except Exception as exc:
            log.warning(
                "Could not parse Form 4 %s for %s: %s",
                accession, ticker, exc,
            )
            continue

    return transactions


def fetch_form4_trades(symbols: list[str] | None = None,
                       lookback_days: int | None = None) -> list[dict]:
    """Fetch Form 4 records independently; a failed ticker is skipped."""
    output = []
    for symbol in symbols or config.STOCK_UNIVERSE:
        try:
            rows = fetch_form4_for_symbol(symbol, lookback_days)
            output.extend(rows)
            log.info("SEC Form 4: %s returned %d open-market records", symbol, len(rows))
        except Exception as exc:
            log.error("SEC Form 4 failed for %s; continuing: %s", symbol, exc)
    return output
