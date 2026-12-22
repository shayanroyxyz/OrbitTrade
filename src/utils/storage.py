"""Safe JSON/CSV persistence helpers for the virtual research engine."""
from __future__ import annotations

import csv
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from src import config
from src.utils.logger import get_logger

log = get_logger(__name__)


def ensure_directories() -> None:
    for directory in (
        config.DATA_DIR, config.REPORTS_DIR, config.DOCS_DIR
    ):
        directory.mkdir(parents=True, exist_ok=True)


def _json_default(value):
    if isinstance(value, (datetime,)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Cannot JSON-serialize {type(value).__name__}")


def atomic_write_json(path: Path | str, payload: Any) -> None:
    """Write JSON atomically so an interrupted run cannot leave half a file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(
                payload, handle, ensure_ascii=False, indent=2,
                default=_json_default, allow_nan=False,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def read_json(path: Path | str, default=None):
    target = Path(path)
    if not target.exists():
        return default
    try:
        with target.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Could not read JSON %s: %s", target, exc)
        return default


def append_csv_rows(path: Path | str, rows: Iterable[dict],
                    fieldnames: list[str]) -> int:
    """Append dictionaries to CSV, writing a header only for a new/empty file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    needs_header = not target.exists() or target.stat().st_size == 0
    with target.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fieldnames, extrasaction="ignore"
        )
        if needs_header:
            writer.writeheader()
        for row in rows:
            writer.writerow({
                key: "" if row.get(key) is None else row.get(key)
                for key in fieldnames
            })
            count += 1
    return count


def write_csv(path: Path | str, rows, fieldnames: list[str]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(list(rows), columns=fieldnames)
    frame.to_csv(target, index=False, encoding="utf-8")


def read_csv(path: Path | str, columns: list[str] | None = None) -> pd.DataFrame:
    target = Path(path)
    if not target.exists():
        return pd.DataFrame(columns=columns or [])
    try:
        return pd.read_csv(target)
    except (OSError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        log.warning("Could not read CSV %s: %s", target, exc)
        return pd.DataFrame(columns=columns or [])


def load_portfolio(default_cash: float | None = None) -> dict:
    """Load persistent portfolio state, or initialise a virtual-only account."""
    fallback_cash = (
        config.INITIAL_CAPITAL if default_cash is None else float(default_cash)
    )
    state = read_json(config.PORTFOLIO_FILE, default=None)
    if not isinstance(state, dict):
        state = {
            "initial_capital": fallback_cash,
            "cash": fallback_cash,
            "positions": {},
            "closed_trades": [],
            "equity_history": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "mode": "VIRTUAL_ONLY",
        }
        save_portfolio(state)
    state.setdefault("initial_capital", fallback_cash)
    state.setdefault("cash", fallback_cash)
    state.setdefault("positions", {})
    state.setdefault("closed_trades", [])
    state.setdefault("equity_history", [])
    state["mode"] = "VIRTUAL_ONLY"
    return state


def save_portfolio(state: dict) -> None:
    state["mode"] = "VIRTUAL_ONLY"
    atomic_write_json(config.PORTFOLIO_FILE, state)


def load_run_state() -> dict:
    state = read_json(config.RUN_STATE_FILE, default={})
    return state if isinstance(state, dict) else {}


def save_run_state(state: dict) -> None:
    atomic_write_json(config.RUN_STATE_FILE, state)
