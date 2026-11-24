"""
V-ALPHA Quantitative System — Single-File Parquet Data Lake & vnstock Gen 6 Ingestion.

Manages local single-file Parquet storage (`data/market_panel.parquet`) for the
30 VN30 constituents plus the `VN30` index benchmark, with:
- Keyed vnstock Generation 6 source discovery (`dnse` primary + fallback chain)
- Configurable API throttling (`0.5s` per symbol) and exponential backoff retries
- Equity OHLC normalization to full VND (`thousand_vnd` * 1000) while keeping
  `VN30` index in raw index points
- Strict local data-safety: timestamped backup to `backups/` before overwrite,
  atomic temp-file replace, and zero synthetic pollution on API errors
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
import pandas as pd

from config import (
    BACKUPS_DIR,
    DATA_DIR,
    DEFAULT_SOURCE_CHAIN,
    LOGS_DIR,
    META_PATH,
    PARQUET_PATH,
    VN30_INDEX_SYMBOL,
    VN30_TICKERS,
)

PANEL_COLUMNS: tuple[str, ...] = (
    "Date",
    "Ticker",
    "Open",
    "High",
    "Low",
    "Close",
    "Volume",
)

ProgressCallback = Callable[[int, int, str, str], None]


@dataclass
class UpdateReport:
    """Summary returned after an incremental or full EOD Parquet update."""

    updated_at: str
    parquet_path: str
    total_symbols: int
    succeeded_symbols: int
    failed_tickers: list[str] = field(default_factory=list)
    sources_used: list[str] = field(default_factory=list)
    rows_total: int = 0
    rows_added_or_updated: int = 0
    date_min: str | None = None
    date_max: str | None = None
    backup_path: str | None = None
    citation: str = ""
    errors: dict[str, str] = field(default_factory=dict)


def _get_logger() -> logging.Logger:
    """Configures a file logger under `logs/data_manager.log` without duplicate handlers."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("valpha.data_manager")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fh = logging.FileHandler(LOGS_DIR / "data_manager.log", encoding="utf-8")
        fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def validate_panel_df(df: pd.DataFrame, *, allow_empty: bool = False) -> pd.DataFrame:
    """Validates and normalizes the flat panel DataFrame schema and invariants."""
    missing = [c for c in PANEL_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Market panel missing required columns: {missing}")

    if df.empty:
        if allow_empty:
            return pd.DataFrame(columns=list(PANEL_COLUMNS))
        raise ValueError("Market panel DataFrame is empty.")

    out = df.loc[:, list(PANEL_COLUMNS)].copy()
    dates = pd.to_datetime(out["Date"], errors="coerce")
    if dates.dt.tz is not None:
        dates = dates.dt.tz_convert("Asia/Ho_Chi_Minh").dt.tz_localize(None)
    out["Date"] = dates.dt.normalize().astype("datetime64[ns]")
    out["Ticker"] = out["Ticker"].astype(str).str.strip().str.upper()

    for col in ("Open", "High", "Low", "Close", "Volume"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")

    # Drop invalid/corrupt rows
    valid_mask = (
        out["Date"].notna()
        & (out["Ticker"] != "")
        & np.isfinite(out["Open"])
        & np.isfinite(out["High"])
        & np.isfinite(out["Low"])
        & np.isfinite(out["Close"])
        & (out["Close"] > 0.0)
        & np.isfinite(out["Volume"])
        & (out["Volume"] >= 0.0)
    )
    out = out.loc[valid_mask].sort_values(["Ticker", "Date"]).reset_index(drop=True)

    if out.duplicated(subset=["Date", "Ticker"]).any():
        raise ValueError("Duplicate (Date, Ticker) rows detected in market panel.")

    return out


def get_available_sources(
    preferred_chain: Sequence[str] = DEFAULT_SOURCE_CHAIN,
) -> list[str]:
    """Returns Gen 6 sources from preferred_chain that have credentials configured.

    Never reads or prints raw credential values.
    """
    preferred = [s.strip().lower() for s in preferred_chain if s and s.strip()]
    try:
        from vnstock_oapi import keys as oapi_keys  # type: ignore[import-not-found]

        status_fn = getattr(oapi_keys, "status", None) or getattr(oapi_keys, "list_status", None)
        if callable(status_fn):
            info = status_fn()
            if isinstance(info, dict):
                ready = {
                    str(k).lower()
                    for k, v in info.items()
                    if (isinstance(v, bool) and v)
                    or (isinstance(v, dict) and (v.get("ready") or v.get("configured") or v.get("has_key")))
                }
                filtered = [s for s in preferred if s in ready]
                if filtered:
                    return filtered
    except Exception:
        pass

    # Fallback: check via vnstock.sources if available, else default to primary configured source.
    env_override = os.environ.get("VNSTOCK_SOURCE", "").strip().lower()
    if env_override and env_override in preferred:
        return [env_override] + [s for s in preferred if s != env_override]
    return [preferred[0]] if preferred else ["dnse"]


def normalize_ohlcv_frame(
    raw: pd.DataFrame,
    symbol: str,
    *,
    is_index: bool,
    logger: logging.Logger | None = None,
) -> pd.DataFrame:
    """Converts a vnstock Gen 6 OHLCV DataFrame into the V-ALPHA flat panel schema.

    Equities are normalized to full VND (`* 1000.0` when unit is `thousand_vnd`).
    Index series (`VN30`) are strictly preserved in raw index points.
    """
    if raw is None or raw.empty:
        return pd.DataFrame(columns=list(PANEL_COLUMNS))

    df = raw.copy()
    col_map = {c.lower(): c for c in df.columns}
    time_col = col_map.get("time") or col_map.get("date")
    if time_col is None:
        raise ValueError(f"{symbol}: OHLCV missing time/date column: {list(df.columns)}")

    t = pd.to_datetime(df[time_col], errors="coerce")
    if t.dt.tz is not None:
        t = t.dt.tz_convert("Asia/Ho_Chi_Minh").dt.tz_localize(None)
    t = t.dt.normalize().astype("datetime64[ns]")

    out = pd.DataFrame(
        {
            "Date": t,
            "Ticker": symbol.strip().upper(),
            "Open": pd.to_numeric(df[col_map["open"]], errors="coerce").astype("float64"),
            "High": pd.to_numeric(df[col_map["high"]], errors="coerce").astype("float64"),
            "Low": pd.to_numeric(df[col_map["low"]], errors="coerce").astype("float64"),
            "Close": pd.to_numeric(df[col_map["close"]], errors="coerce").astype("float64"),
            "Volume": pd.to_numeric(df[col_map["volume"]], errors="coerce").astype("float64"),
        }
    )

    if not is_index:
        attrs = getattr(raw, "attrs", {}) or {}
        price_unit = str(attrs.get("price_unit", "")).strip().lower()
        median_close = float(out["Close"].dropna().median()) if out["Close"].notna().any() else 0.0
        should_scale = price_unit == "thousand_vnd" or (price_unit == "" and 0.0 < median_close < 1000.0)
        if should_scale:
            for col in ("Open", "High", "Low", "Close"):
                out[col] = out[col] * 1000.0
            if price_unit == "" and logger is not None:
                logger.warning(
                    "%s: price_unit attr missing; scaled OHLC x1000 based on median close %.2f",
                    symbol,
                    median_close,
                )

    out = out.drop_duplicates(subset=["Date", "Ticker"], keep="last")
    return validate_panel_df(out, allow_empty=True)


def resolve_vn30_tickers(sources: Sequence[str]) -> tuple[str, ...]:
    """Returns VN30 constituents, optionally refreshing live if `ssi` or `fhsc` is keyed."""
    try:
        from vnstock import Reference  # type: ignore[import-not-found]

        for src in sources:
            if src == "ssi":
                df = Reference("ssi").index(VN30_INDEX_SYMBOL).members()
            elif src == "fhsc":
                df = Reference("fhsc").index(VN30_INDEX_SYMBOL).constituents()
            else:
                continue
            if df is not None and not df.empty:
                sym_col = next((c for c in ("symbol", "ticker", "code") if c in df.columns), None)
                if sym_col:
                    syms = tuple(sorted(df[sym_col].astype(str).str.strip().str.upper().unique().tolist()))
                    if len(syms) == 30:
                        return syms
    except Exception:
        pass
    return VN30_TICKERS


def _fetch_symbol_with_retry(
    symbol: str,
    start_str: str,
    end_str: str,
    *,
    is_index: bool,
    sources: Sequence[str],
    max_retries: int = 3,
    logger: logging.Logger | None = None,
) -> tuple[pd.DataFrame | None, str | None, str, str | None]:
    """Fetches OHLCV for one symbol across the source chain with exponential backoff.

    Returns: `(normalized_df, source_used, citation_str, error_detail)`.
    """
    import vnstock  # type: ignore[import-not-found]
    from vnstock import Market  # type: ignore[import-not-found]
    from vnstock.errors import VnstockError  # type: ignore[import-not-found]

    last_error = "No configured data source succeeded."
    for src in sources:
        for attempt in range(max_retries):
            try:
                mkt = Market(src)
                if is_index:
                    raw = mkt.index(symbol).ohlcv(
                        start=start_str,
                        end=end_str,
                        interval="1D",
                        compat="v5",
                    )
                else:
                    raw = mkt.equity(symbol).ohlcv(
                        start=start_str,
                        end=end_str,
                        interval="1D",
                        compat="v5",
                    )
                if raw is not None and len(raw) > 0:
                    norm = normalize_ohlcv_frame(raw, symbol, is_index=is_index, logger=logger)
                    citation = ""
                    try:
                        citation = str(vnstock.cite(raw))
                    except Exception:
                        citation = f"vnstock Gen 6 · source={src}"
                    return norm, src, citation, None
                last_error = f"{src}: returned 0 rows"
            except VnstockError as exc:
                code = getattr(exc, "code", None)
                action = getattr(exc, "action", None)
                last_error = f"{src} [{code}] {exc}" if code else f"{src}: {exc}"
                if action:
                    last_error = f"{last_error} ({action})"
                # Credential or unsupported-route errors won't resolve by retrying the same source
                if code in ("VNSTOCK_CREDENTIAL_MISSING", "VNSTOCK_ROUTE_UNSUPPORTED", "VNSTOCK_INPUT_SYMBOL"):
                    break
            except Exception as exc:
                last_error = f"{src}: {type(exc).__name__}: {exc}"

            if attempt < max_retries - 1:
                time.sleep(float(2**attempt))

    if logger is not None:
        logger.error("Failed fetching %s (%s -> %s): %s", symbol, start_str, end_str, last_error)
    return None, None, "", last_error


def backup_parquet_if_exists(
    parquet_path: Path = PARQUET_PATH,
    backups_dir: Path = BACKUPS_DIR,
) -> Path | None:
    """Creates a timestamped copy in `backups/` before modifying an existing Parquet file."""
    if not parquet_path.exists():
        return None
    backups_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backups_dir / f"{ts}_{parquet_path.name}"
    shutil.copy2(parquet_path, dst)
    return dst


def save_market_panel_atomic(
    df: pd.DataFrame,
    parquet_path: Path = PARQUET_PATH,
    backups_dir: Path = BACKUPS_DIR,
) -> Path | None:
    """Validates, backs up existing file, and writes `market_panel.parquet` atomically."""
    clean = validate_panel_df(df)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path = backup_parquet_if_exists(parquet_path, backups_dir)

    tmp_path = parquet_path.with_suffix(".parquet.tmp")
    # Compact ticker storage in Parquet while keeping clean string readback
    to_write = clean.copy()
    to_write["Ticker"] = to_write["Ticker"].astype("category")
    to_write.to_parquet(tmp_path, index=False, engine="pyarrow")
    os.replace(tmp_path, parquet_path)
    return backup_path


def load_market_panel(parquet_path: Path = PARQUET_PATH) -> pd.DataFrame:
    """Loads and validates the single-file Parquet Data Lake."""
    if not parquet_path.exists():
        raise FileNotFoundError(
            f"Market data lake not found at {parquet_path}. Run EOD Update first."
        )
    raw = pd.read_parquet(parquet_path, engine="pyarrow")
    return validate_panel_df(raw)


def load_panel_metadata(meta_path: Path = META_PATH) -> dict[str, object]:
    """Loads sidecar metadata (last update timestamp, citation, coverage) if available."""
    if not meta_path.exists():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def update_market_panel(
    *,
    parquet_path: Path = PARQUET_PATH,
    backups_dir: Path = BACKUPS_DIR,
    meta_path: Path = META_PATH,
    history_years: int = 5,
    api_sleep_seconds: float = 0.5,
    source_chain: Sequence[str] = DEFAULT_SOURCE_CHAIN,
    tickers: Sequence[str] | None = None,
    progress_cb: ProgressCallback | None = None,
) -> UpdateReport:
    """Incrementally fetches missing recent dates (or full 5Y history) into `market_panel.parquet`."""
    logger = _get_logger()
    sources = get_available_sources(source_chain)
    universe = tuple(tickers) if tickers is not None else resolve_vn30_tickers(sources)
    all_symbols: list[tuple[str, bool]] = [(sym, False) for sym in universe] + [
        (VN30_INDEX_SYMBOL, True)
    ]

    existing_df = pd.DataFrame(columns=list(PANEL_COLUMNS))
    last_dates: dict[str, pd.Timestamp] = {}
    if parquet_path.exists():
        try:
            existing_df = load_market_panel(parquet_path)
            last_dates = (
                existing_df.groupby("Ticker", observed=True)["Date"].max().to_dict()
            )
        except Exception as exc:
            logger.warning("Could not read existing Parquet (%s); starting fresh fetch.", exc)

    today = date.today()
    end_str = today.strftime("%Y-%m-%d")
    full_start = (today - timedelta(days=int(history_years * 365.25) + 30)).strftime("%Y-%m-%d")

    fetched_frames: list[pd.DataFrame] = []
    failed_tickers: list[str] = []
    errors: dict[str, str] = {}
    sources_used: set[str] = set()
    sample_citation = ""
    rows_new = 0

    total = len(all_symbols)
    for idx, (sym, is_index) in enumerate(all_symbols, start=1):
        if sym in last_dates and pd.notna(last_dates[sym]):
            # 5-day overlap bridges weekends/holidays and refreshes latest settled bars
            start_dt = (pd.Timestamp(last_dates[sym]) - pd.Timedelta(days=5)).date()
            start_str = start_dt.strftime("%Y-%m-%d")
        else:
            start_str = full_start

        if progress_cb is not None:
            progress_cb(idx, total, sym, f"Fetching {sym} ({start_str} -> {end_str})...")

        df_sym, src_used, citation, err = _fetch_symbol_with_retry(
            sym,
            start_str,
            end_str,
            is_index=is_index,
            sources=sources,
            logger=logger,
        )
        if df_sym is not None and not df_sym.empty:
            fetched_frames.append(df_sym)
            rows_new += len(df_sym)
            if src_used:
                sources_used.add(src_used)
            if citation and not sample_citation:
                sample_citation = citation
        else:
            failed_tickers.append(sym)
            errors[sym] = err or "Unknown fetch error"

        if idx < total and api_sleep_seconds > 0:
            time.sleep(api_sleep_seconds)

    if not fetched_frames and existing_df.empty:
        raise RuntimeError(
            f"All {total} symbol fetches failed and no existing Parquet cache is present. "
            f"First error: {next(iter(errors.values()), 'unknown')}"
        )

    parts = [df for df in [existing_df, *fetched_frames] if not df.empty]
    combined = pd.concat(parts, ignore_index=True)
    combined = combined.drop_duplicates(subset=["Date", "Ticker"], keep="last")
    combined = validate_panel_df(combined)

    backup_path = save_market_panel_atomic(combined, parquet_path=parquet_path, backups_dir=backups_dir)

    updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_min = combined["Date"].min().strftime("%Y-%m-%d")
    date_max = combined["Date"].max().strftime("%Y-%m-%d")

    report = UpdateReport(
        updated_at=updated_at,
        parquet_path=str(parquet_path),
        total_symbols=total,
        succeeded_symbols=total - len(failed_tickers),
        failed_tickers=failed_tickers,
        sources_used=sorted(sources_used),
        rows_total=len(combined),
        rows_added_or_updated=rows_new,
        date_min=date_min,
        date_max=date_max,
        backup_path=str(backup_path) if backup_path else None,
        citation=sample_citation,
        errors=errors,
    )

    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_payload = {
        "updated_at": report.updated_at,
        "sources_used": report.sources_used,
        "rows_total": report.rows_total,
        "date_min": report.date_min,
        "date_max": report.date_max,
        "succeeded_symbols": report.succeeded_symbols,
        "total_symbols": report.total_symbols,
        "failed_tickers": report.failed_tickers,
        "citation": report.citation,
    }
    meta_path.write_text(json.dumps(meta_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(
        "Parquet updated: %d rows (%s -> %s), %d/%d symbols OK, failed=%s",
        report.rows_total,
        date_min,
        date_max,
        report.succeeded_symbols,
        report.total_symbols,
        failed_tickers,
    )
    return report
