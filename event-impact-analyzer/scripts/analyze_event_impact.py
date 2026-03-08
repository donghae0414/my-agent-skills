#!/usr/bin/env python3
"""
Analyze Nasdaq and KOSPI market impact around a calendar event date.

The script fetches configurable daily windows around the event date, corrects
each index to the first trading day on or after the event, and computes
investor-facing drawdown/rebound metrics. It returns raw candles plus metrics as JSON.
"""

from __future__ import annotations

import argparse
import calendar
import json
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import requests

KIS_BASE_URL = "https://openapi.koreainvestment.com:9443"
CONFIG_DIR = Path.home() / ".config" / "event-impact-analyzer"
TOKEN_CACHE_FILE = CONFIG_DIR / ".token_cache.json"
CREDENTIALS_FILE = CONFIG_DIR / "credentials.yaml"

INDEX_PRESETS = {
    "kospi": {
        "api_url": "/uapi/domestic-stock/v1/quotations/inquire-daily-indexchartprice",
        "tr_id": "FHKUP03500100",
        "params": {
            "FID_COND_MRKT_DIV_CODE": "U",
            "FID_INPUT_ISCD": "0001",
            "FID_PERIOD_DIV_CODE": "D",
        },
        "label": "KOSPI",
        "type": "domestic",
        "field_map": {
            "close": "bstp_nmix_prpr",
            "open": "bstp_nmix_oprc",
            "high": "bstp_nmix_hgpr",
            "low": "bstp_nmix_lwpr",
            "volume": "acml_vol",
        },
    },
    "nasdaq": {
        "api_url": "/uapi/overseas-price/v1/quotations/inquire-daily-chartprice",
        "tr_id": "FHKST03030100",
        "params": {
            "FID_COND_MRKT_DIV_CODE": "N",
            "FID_INPUT_ISCD": "COMP",
            "FID_PERIOD_DIV_CODE": "D",
        },
        "label": "NASDAQ Composite",
        "type": "overseas",
        "field_map": {
            "close": "ovrs_nmix_prpr",
            "open": "ovrs_nmix_oprc",
            "high": "ovrs_nmix_hgpr",
            "low": "ovrs_nmix_lwpr",
            "volume": "acml_vol",
        },
    },
}


@dataclass
class Candle:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float | None


def parse_yyyymmdd(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y%m%d")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid date '{value}'; expected YYYYMMDD"
        ) from exc


def format_date(value: str) -> str:
    if len(value) == 8:
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return value


def add_months(base: datetime, months: int) -> datetime:
    month_index = base.month - 1 + months
    year = base.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    day = min(base.day, last_day)
    return base.replace(year=year, month=month, day=day)


def load_credentials(
    app_key_arg: str | None = None, secret_key_arg: str | None = None
) -> tuple[str, str]:
    app_key = app_key_arg or os.environ.get("KIS_APP_KEY")
    secret_key = secret_key_arg or os.environ.get("KIS_SECRET_KEY")
    if app_key and secret_key:
        return app_key, secret_key

    if CREDENTIALS_FILE.exists():
        try:
            import yaml

            with open(CREDENTIALS_FILE, encoding="utf-8") as file:
                cfg = yaml.safe_load(file) or {}
            app_key = app_key or cfg.get("app_key")
            secret_key = secret_key or cfg.get("secret_key")
        except ImportError:
            with open(CREDENTIALS_FILE, encoding="utf-8") as file:
                for line in file:
                    key, _, raw_value = line.partition(":")
                    value = raw_value.strip().strip('"').strip("'")
                    if key.strip() == "app_key" and not app_key:
                        app_key = value
                    if key.strip() == "secret_key" and not secret_key:
                        secret_key = value

    if app_key and secret_key:
        return app_key, secret_key

    print("ERROR: KIS API credentials not found.", file=sys.stderr)
    print("", file=sys.stderr)
    print("Checked sources in this order:", file=sys.stderr)
    print("  1. Environment variables (KIS_APP_KEY, KIS_SECRET_KEY)", file=sys.stderr)
    print(f"  2. Config file ({CREDENTIALS_FILE})", file=sys.stderr)
    print("", file=sys.stderr)
    print("Provide the values directly or store them using one of:", file=sys.stderr)
    print('  export KIS_APP_KEY="YOUR_APP_KEY"', file=sys.stderr)
    print('  export KIS_SECRET_KEY="YOUR_SECRET_KEY"', file=sys.stderr)
    print(f"  {CREDENTIALS_FILE}", file=sys.stderr)
    sys.exit(1)


def get_token(app_key: str, secret_key: str) -> str:
    if TOKEN_CACHE_FILE.exists():
        try:
            with open(TOKEN_CACHE_FILE, encoding="utf-8") as file:
                cache = json.load(file)
            if cache.get("expires_at", "") > datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
                return cache["token"]
        except (json.JSONDecodeError, KeyError):
            pass

    response = requests.post(
        f"{KIS_BASE_URL}/oauth2/tokenP",
        json={
            "grant_type": "client_credentials",
            "appkey": app_key,
            "appsecret": secret_key,
        },
        headers={"Content-Type": "application/json"},
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("access_token") is None:
        raise RuntimeError(f"token request failed: {payload}")

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(TOKEN_CACHE_FILE, "w", encoding="utf-8") as file:
        json.dump(
            {
                "token": payload["access_token"],
                "expires_at": payload["access_token_token_expired"],
            },
            file,
        )
    return payload["access_token"]


def fetch_single_range(
    preset: dict[str, Any],
    start_date: str,
    end_date: str,
    token: str,
    app_key: str,
    secret_key: str,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    response = requests.get(
        f"{KIS_BASE_URL}{preset['api_url']}",
        headers={
            "Content-Type": "application/json",
            "Accept": "text/plain",
            "charset": "UTF-8",
            "authorization": f"Bearer {token}",
            "appkey": app_key,
            "appsecret": secret_key,
            "tr_id": preset["tr_id"],
            "custtype": "P",
            "tr_cont": "",
        },
        params={
            **preset["params"],
            "FID_INPUT_DATE_1": start_date,
            "FID_INPUT_DATE_2": end_date,
        },
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("rt_cd") != "0":
        raise RuntimeError(
            f"KIS API error for {preset['label']}: {payload.get('msg_cd')} {payload.get('msg1')}"
        )
    return payload.get("output1"), payload.get("output2", [])


def fetch_chart_data(
    preset_key: str, start_date: str, end_date: str, app_key: str, secret_key: str
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    preset = INDEX_PRESETS[preset_key]
    token = get_token(app_key, secret_key)
    all_rows: list[dict[str, Any]] = []
    output1: dict[str, Any] | None = None
    seen_dates: set[str] = set()
    current_end = end_date

    while current_end >= start_date:
        if all_rows:
            time.sleep(0.5)
        partial_output1, partial_rows = fetch_single_range(
            preset, start_date, current_end, token, app_key, secret_key
        )
        if output1 is None and partial_output1:
            output1 = partial_output1
        if not partial_rows:
            break

        fresh_rows = [row for row in partial_rows if row.get("stck_bsop_date") not in seen_dates]
        if not fresh_rows:
            break
        for row in fresh_rows:
            seen_dates.add(row.get("stck_bsop_date", ""))
        all_rows.extend(fresh_rows)

        oldest_date = partial_rows[-1].get("stck_bsop_date", "")
        if not oldest_date or oldest_date <= start_date:
            break
        current_end = (datetime.strptime(oldest_date, "%Y%m%d") - timedelta(days=1)).strftime(
            "%Y%m%d"
        )

    return output1, all_rows


def parse_float(value: Any) -> float:
    if value in (None, ""):
        return 0.0
    return float(str(value).replace(",", ""))


def normalize_rows(preset_key: str, rows: list[dict[str, Any]]) -> list[Candle]:
    mapping = INDEX_PRESETS[preset_key]["field_map"]
    normalized = [
        Candle(
            date=row["stck_bsop_date"],
            open=parse_float(row.get(mapping["open"])),
            high=parse_float(row.get(mapping["high"])),
            low=parse_float(row.get(mapping["low"])),
            close=parse_float(row.get(mapping["close"])),
            volume=parse_float(row.get(mapping["volume"])) if row.get(mapping["volume"]) else None,
        )
        for row in rows
        if row.get("stck_bsop_date")
    ]
    return sorted(normalized, key=lambda candle: candle.date)


def pct_change(current: float, base: float) -> float | None:
    if not base:
        return None
    return ((current / base) - 1.0) * 100.0


def find_first_index_on_or_after(candles: list[Candle], event_date: str) -> int | None:
    for index, candle in enumerate(candles):
        if candle.date >= event_date:
            return index
    return None


def find_first_index_on_or_after_date(candles: list[Candle], target_date: str) -> int | None:
    return find_first_index_on_or_after(candles, target_date)


def serializable_candle(candle: Candle) -> dict[str, Any]:
    return {
        "date": format_date(candle.date),
        "open": candle.open,
        "high": candle.high,
        "low": candle.low,
        "close": candle.close,
        "volume": candle.volume,
    }


def build_current_snapshot(
    app_key: str, secret_key: str, lookback_days: int = 14
) -> dict[str, Any]:
    runtime_date = datetime.now().strftime("%Y%m%d")
    runtime_dt = parse_yyyymmdd(runtime_date)
    start_date = (runtime_dt - timedelta(days=lookback_days)).strftime("%Y%m%d")

    snapshots = []
    for preset_key in ("nasdaq", "kospi"):
        _, rows = fetch_chart_data(preset_key, start_date, runtime_date, app_key, secret_key)
        candles = normalize_rows(preset_key, rows)
        if not candles:
            raise RuntimeError(f"not enough current snapshot data returned for {preset_key}")
        latest_candle = candles[-1]
        snapshots.append(
            {
                "index": preset_key,
                "label": INDEX_PRESETS[preset_key]["label"],
                "runtime_date": format_date(runtime_date),
                "latest_trading_date": format_date(latest_candle.date),
                "close": latest_candle.close,
                "open": latest_candle.open,
                "high": latest_candle.high,
                "low": latest_candle.low,
            }
        )

    return {
        "runtime_date": format_date(runtime_date),
        "lookback_days": lookback_days,
        "indices": snapshots,
    }


def analyze_index(preset_key: str, candles: list[Candle], event_date: str) -> dict[str, Any]:
    trading_index = find_first_index_on_or_after(candles, event_date)
    if trading_index is None:
        raise RuntimeError(
            f"{INDEX_PRESETS[preset_key]['label']} has no trading date on or after {format_date(event_date)}"
        )
    if trading_index == 0:
        raise RuntimeError(
            f"{INDEX_PRESETS[preset_key]['label']} has no prior trading day before {format_date(event_date)}"
        )

    event_candle = candles[trading_index]
    previous_candle = candles[trading_index - 1]
    post_event_candles = candles[trading_index:]
    trough_candle = min(post_event_candles, key=lambda candle: (candle.low, candle.date))
    trough_index = candles.index(trough_candle)

    one_month_after_trough = add_months(datetime.strptime(trough_candle.date, "%Y%m%d"), 1).strftime(
        "%Y%m%d"
    )
    rebound_index = find_first_index_on_or_after_date(candles, one_month_after_trough)
    truncated = False
    if rebound_index is None:
        rebound_candle = candles[-1]
        truncated = True
    else:
        rebound_candle = candles[rebound_index]

    return {
        "index": preset_key,
        "label": INDEX_PRESETS[preset_key]["label"],
        "event_calendar_date": format_date(event_date),
        "event_trading_date": format_date(event_candle.date),
        "previous_trading_date": format_date(previous_candle.date),
        "window_start": format_date(candles[0].date),
        "window_end": format_date(candles[-1].date),
        "event_day": {
            "close_return_pct": pct_change(event_candle.close, previous_candle.close),
            "low_return_pct": pct_change(event_candle.low, previous_candle.close),
            "candle": serializable_candle(event_candle),
        },
        "downtrend_end": {
            "date": format_date(trough_candle.date),
            "candle": serializable_candle(trough_candle),
            "trading_days_from_event": trough_index - trading_index,
        },
        "max_drawdown": {
            "low_return_pct": pct_change(trough_candle.low, previous_candle.close),
            "close_return_pct": pct_change(trough_candle.close, previous_candle.close),
        },
        "rebound": {
            "reference_date": format_date(rebound_candle.date),
            "window_truncated": truncated,
            "one_month_from_trough_close_return_pct": pct_change(
                rebound_candle.close, trough_candle.close
            ),
            "one_month_from_trough_low_return_pct": pct_change(
                rebound_candle.close, trough_candle.low
            ),
            "vs_pre_event_previous_close_pct": pct_change(
                rebound_candle.close, previous_candle.close
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze market impact around an event date")
    parser.add_argument("--event-date", help="Calendar event date in YYYYMMDD")
    parser.add_argument("--event-name", default="", help="Event name for display")
    parser.add_argument("--event-label", default="", help="Short title used in markdown output")
    parser.add_argument(
        "--pre-months",
        type=int,
        default=1,
        help="Calendar months of history to fetch before the event date (default: 1)",
    )
    parser.add_argument(
        "--post-months",
        type=int,
        default=3,
        help="Calendar months of forward data to fetch after the event date (default: 3)",
    )
    parser.add_argument("--app-key", default=None, help="KIS App Key")
    parser.add_argument("--secret-key", default=None, help="KIS Secret Key")
    parser.add_argument(
        "--current-snapshot",
        action="store_true",
        help="Return only the current KOSPI/Nasdaq snapshot using the script runtime date",
    )
    args = parser.parse_args()
    app_key, secret_key = load_credentials(args.app_key, args.secret_key)

    if args.current_snapshot:
        payload = {
            "current_snapshot": build_current_snapshot(app_key, secret_key),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    if not args.event_date:
        parser.error("the following arguments are required: --event-date")

    event_dt = parse_yyyymmdd(args.event_date)
    start_date = add_months(event_dt, -args.pre_months).strftime("%Y%m%d")
    end_date = add_months(event_dt, args.post_months).strftime("%Y%m%d")

    results = []
    for preset_key in ("nasdaq", "kospi"):
        _, rows = fetch_chart_data(preset_key, start_date, end_date, app_key, secret_key)
        candles = normalize_rows(preset_key, rows)
        if len(candles) < 3:
            raise RuntimeError(f"not enough data returned for {preset_key}")
        analysis = analyze_index(preset_key, candles, args.event_date)
        analysis["raw_daily_data"] = [serializable_candle(candle) for candle in candles]
        results.append(analysis)

    payload = {
        "event_name": args.event_name or args.event_label or f"Event {format_date(args.event_date)}",
        "event_label": args.event_label or args.event_name or f"Event {format_date(args.event_date)}",
        "event_calendar_date": format_date(args.event_date),
        "window": {
            "start": format_date(start_date),
            "end": format_date(end_date),
            "pre_months": args.pre_months,
            "post_months": args.post_months,
        },
        "indices": results,
    }

    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
