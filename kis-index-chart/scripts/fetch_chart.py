#!/usr/bin/env python3
"""
KIS (Korea Investment & Securities) Index Daily Chart Fetcher

Fetches KOSPI / NASDAQ daily chart data via KIS Open API.
Outputs clean, human-and-LLM-readable markdown.

Credentials resolution order:
  1. CLI args (--app-key, --secret-key)
  2. Environment variables (KIS_APP_KEY, KIS_SECRET_KEY)
  3. Config file (~/.config/kis-index-chart/credentials.yaml)

Usage:
  python fetch_chart.py --index kospi --start 20260201 --end 20260228
  python fetch_chart.py --index nasdaq --start 20260201 --end 20260228
  python fetch_chart.py --index both --start 20260201 --end 20260228
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

KIS_BASE_URL = "https://openapi.koreainvestment.com:9443"
CONFIG_DIR = Path.home() / ".config" / "kis-index-chart"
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
    },
}

# ---------------------------------------------------------------------------
# Credentials
# ---------------------------------------------------------------------------


def load_credentials(app_key_arg=None, secret_key_arg=None):
    """Resolve credentials: CLI args > env vars > config file."""
    app_key = app_key_arg or os.environ.get("KIS_APP_KEY")
    secret_key = secret_key_arg or os.environ.get("KIS_SECRET_KEY")

    if app_key and secret_key:
        return app_key, secret_key

    # Try config file
    if CREDENTIALS_FILE.exists():
        try:
            import yaml

            with open(CREDENTIALS_FILE, encoding="UTF-8") as f:
                cfg = yaml.safe_load(f)
            app_key = app_key or cfg.get("app_key")
            secret_key = secret_key or cfg.get("secret_key")
            if app_key and secret_key:
                return app_key, secret_key
        except ImportError:
            # Fallback: parse simple yaml manually
            with open(CREDENTIALS_FILE, encoding="UTF-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("app_key:"):
                        app_key = app_key or line.split(":", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("secret_key:"):
                        secret_key = secret_key or line.split(":", 1)[1].strip().strip('"').strip("'")
            if app_key and secret_key:
                return app_key, secret_key

    print("ERROR: KIS API credentials not found.", file=sys.stderr)
    print("", file=sys.stderr)
    print("Checked sources in this order:", file=sys.stderr)
    print("  1. CLI args (--app-key, --secret-key)", file=sys.stderr)
    print("  2. Environment variables (KIS_APP_KEY, KIS_SECRET_KEY)", file=sys.stderr)
    print(f"  3. Config file ({CREDENTIALS_FILE})", file=sys.stderr)
    print("", file=sys.stderr)
    print("Set up credentials using one of:", file=sys.stderr)
    print("  1. Set environment variables (recommended, add to ~/.bashrc or ~/.zshrc):", file=sys.stderr)
    print('     export KIS_APP_KEY="YOUR_APP_KEY"', file=sys.stderr)
    print('     export KIS_SECRET_KEY="YOUR_SECRET_KEY"', file=sys.stderr)
    print(f"  2. Create {CREDENTIALS_FILE} with:", file=sys.stderr)
    print('     app_key: "YOUR_APP_KEY"', file=sys.stderr)
    print('     secret_key: "YOUR_SECRET_KEY"', file=sys.stderr)
    print("  3. Pass via CLI args as a manual override: --app-key YOUR_KEY --secret-key YOUR_SECRET", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Token Management
# ---------------------------------------------------------------------------


def get_token(app_key, secret_key):
    """Get a valid access token, using cache when possible."""
    # Check cached token
    if TOKEN_CACHE_FILE.exists():
        try:
            with open(TOKEN_CACHE_FILE, encoding="UTF-8") as f:
                cache = json.load(f)
            if cache.get("expires_at", "") > datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
                return cache["token"]
        except (json.JSONDecodeError, KeyError):
            pass

    # Request new token
    url = f"{KIS_BASE_URL}/oauth2/tokenP"
    body = {
        "grant_type": "client_credentials",
        "appkey": app_key,
        "appsecret": secret_key,
    }
    headers = {"Content-Type": "application/json"}
    resp = requests.post(url, json=body, headers=headers, timeout=10)

    if resp.status_code != 200:
        print(f"ERROR: Token request failed ({resp.status_code}): {resp.text}", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    token = data["access_token"]
    expires_at = data["access_token_token_expired"]

    # Cache token
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(TOKEN_CACHE_FILE, "w", encoding="UTF-8") as f:
        json.dump({"token": token, "expires_at": expires_at}, f)

    return token


# ---------------------------------------------------------------------------
# API Call
# ---------------------------------------------------------------------------


def _fetch_single_range(preset, start_date, end_date, token, app_key, secret_key):
    """Fetch a single date range (one API call)."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/plain",
        "charset": "UTF-8",
        "authorization": f"Bearer {token}",
        "appkey": app_key,
        "appsecret": secret_key,
        "tr_id": preset["tr_id"],
        "custtype": "P",
        "tr_cont": "",
    }

    params = dict(preset["params"])
    params["FID_INPUT_DATE_1"] = start_date
    params["FID_INPUT_DATE_2"] = end_date

    url = f"{KIS_BASE_URL}{preset['api_url']}"
    resp = requests.get(url, headers=headers, params=params, timeout=10)

    if resp.status_code != 200:
        print(f"ERROR: API call failed ({resp.status_code}): {resp.text}", file=sys.stderr)
        sys.exit(1)

    body = resp.json()

    if body.get("rt_cd") != "0":
        print(f"ERROR: API error - {body.get('msg_cd')}: {body.get('msg1')}", file=sys.stderr)
        sys.exit(1)

    return body.get("output1"), body.get("output2", [])


def fetch_chart_data(preset_key, start_date, end_date, app_key, secret_key):
    """Fetch daily chart data, auto-splitting date ranges for long periods."""
    preset = INDEX_PRESETS[preset_key]
    token = get_token(app_key, secret_key)

    all_output2 = []
    output1 = None
    seen_dates = set()
    current_end = end_date

    while current_end >= start_date:
        if all_output2:
            time.sleep(0.5)

        o1, o2 = _fetch_single_range(preset, start_date, current_end, token, app_key, secret_key)

        if output1 is None and o1:
            output1 = o1

        if not o2:
            break

        # Deduplicate and collect
        new_rows = [r for r in o2 if r.get("stck_bsop_date") not in seen_dates]
        if not new_rows:
            break

        for r in new_rows:
            seen_dates.add(r.get("stck_bsop_date"))
        all_output2.extend(new_rows)

        # API returns newest-first; last row is oldest date in this batch
        oldest_date = o2[-1].get("stck_bsop_date", "")
        if not oldest_date or oldest_date <= start_date:
            break

        # Move end cursor to day before oldest date for next batch
        prev_day = datetime.strptime(oldest_date, "%Y%m%d") - timedelta(days=1)
        current_end = prev_day.strftime("%Y%m%d")

    return output1, all_output2


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def fmt_num(val, decimal=2):
    """Format a numeric string with commas and decimals."""
    if not val or val.strip() == "":
        return "-"
    try:
        num = float(val)
        if decimal == 0:
            return f"{int(num):,}"
        return f"{num:,.{decimal}f}"
    except (ValueError, TypeError):
        return val


def fmt_date(d):
    """Format YYYYMMDD to YYYY-MM-DD."""
    if len(d) == 8:
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return d


def parse_yyyymmdd(value):
    """Validate and parse a YYYYMMDD date string."""
    try:
        return datetime.strptime(value, "%Y%m%d")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid date '{value}'; expected YYYYMMDD and a real calendar date"
        ) from exc


def validate_date_range(start_date, end_date):
    """Validate that start_date and end_date form a valid inclusive range."""
    start_dt = parse_yyyymmdd(start_date)
    end_dt = parse_yyyymmdd(end_date)
    if start_dt > end_dt:
        raise argparse.ArgumentTypeError("--start must be earlier than or equal to --end")
    return start_dt, end_dt


def format_kospi(output1, output2, start_date, end_date):
    """Format KOSPI data into readable markdown."""
    lines = []
    lines.append(f"## KOSPI Daily Chart ({fmt_date(start_date)} ~ {fmt_date(end_date)})")
    lines.append("")

    if output1:
        sign_map = {"1": "+", "2": "+", "3": "", "4": "-", "5": "-"}
        sign = sign_map.get(output1.get("prdy_vrss_sign", ""), "")
        change = output1.get("bstp_nmix_prdy_vrss", "0")
        change_pct = output1.get("bstp_nmix_prdy_ctrt", "0")

        lines.append("### Latest Summary")
        lines.append(f"- **Index Name**: {output1.get('hts_kor_isnm', 'KOSPI')}")
        lines.append(f"- **Current Price**: {fmt_num(output1.get('bstp_nmix_prpr'))}")
        lines.append(f"- **Change**: {sign}{fmt_num(change)} ({sign}{fmt_num(change_pct)}%)")
        lines.append(f"- **Previous Close**: {fmt_num(output1.get('prdy_nmix'))}")
        lines.append(f"- **Open**: {fmt_num(output1.get('bstp_nmix_oprc'))}")
        lines.append(f"- **High**: {fmt_num(output1.get('bstp_nmix_hgpr'))}")
        lines.append(f"- **Low**: {fmt_num(output1.get('bstp_nmix_lwpr'))}")
        lines.append(f"- **Volume**: {fmt_num(output1.get('acml_vol'), 0)}")
        lines.append(f"- **Trading Value**: {fmt_num(output1.get('acml_tr_pbmn'), 0)} (million KRW)")
        lines.append("")

    if output2:
        lines.append("### Daily Data")
        lines.append("")
        lines.append("| Date | Close | Open | High | Low | Volume | Trading Value |")
        lines.append("|------|-------|------|------|-----|--------|---------------|")
        for row in output2:
            date = fmt_date(row.get("stck_bsop_date", ""))
            close = fmt_num(row.get("bstp_nmix_prpr"))
            open_ = fmt_num(row.get("bstp_nmix_oprc"))
            high = fmt_num(row.get("bstp_nmix_hgpr"))
            low = fmt_num(row.get("bstp_nmix_lwpr"))
            vol = fmt_num(row.get("acml_vol"), 0)
            val = fmt_num(row.get("acml_tr_pbmn"), 0)
            lines.append(f"| {date} | {close} | {open_} | {high} | {low} | {vol} | {val} |")
        lines.append("")

    return "\n".join(lines)


def format_nasdaq(output1, output2, start_date, end_date):
    """Format NASDAQ data into readable markdown."""
    lines = []
    lines.append(f"## NASDAQ Composite Daily Chart ({fmt_date(start_date)} ~ {fmt_date(end_date)})")
    lines.append("")

    if output1:
        sign_map = {"1": "+", "2": "+", "3": "", "4": "-", "5": "-"}
        sign = sign_map.get(output1.get("prdy_vrss_sign", ""), "")
        change = output1.get("ovrs_nmix_prdy_vrss", "0")
        change_pct = output1.get("prdy_ctrt", "0")

        lines.append("### Latest Summary")
        lines.append(f"- **Index Name**: {output1.get('hts_kor_isnm', 'NASDAQ')}")
        lines.append(f"- **Current Price**: {fmt_num(output1.get('ovrs_nmix_prpr'))}")
        lines.append(f"- **Change**: {sign}{fmt_num(change)} ({sign}{fmt_num(change_pct)}%)")
        lines.append(f"- **Previous Close**: {fmt_num(output1.get('ovrs_nmix_prdy_clpr'))}")
        lines.append(f"- **Open**: {fmt_num(output1.get('ovrs_prod_oprc'))}")
        lines.append(f"- **High**: {fmt_num(output1.get('ovrs_prod_hgpr'))}")
        lines.append(f"- **Low**: {fmt_num(output1.get('ovrs_prod_lwpr'))}")
        lines.append(f"- **Volume**: {fmt_num(output1.get('acml_vol'), 0)}")
        lines.append("")

    if output2:
        lines.append("### Daily Data")
        lines.append("")
        lines.append("| Date | Close | Open | High | Low | Volume |")
        lines.append("|------|-------|------|------|-----|--------|")
        for row in output2:
            date = fmt_date(row.get("stck_bsop_date", ""))
            close = fmt_num(row.get("ovrs_nmix_prpr"))
            open_ = fmt_num(row.get("ovrs_nmix_oprc"))
            high = fmt_num(row.get("ovrs_nmix_hgpr"))
            low = fmt_num(row.get("ovrs_nmix_lwpr"))
            vol = fmt_num(row.get("acml_vol"), 0)
            lines.append(f"| {date} | {close} | {open_} | {high} | {low} | {vol} |")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Fetch KIS index daily chart data for an explicit YYYYMMDD date range"
    )
    parser.add_argument(
        "--index",
        required=True,
        choices=["kospi", "nasdaq", "both"],
        help="Which index to fetch",
    )
    parser.add_argument("--start", required=True, help="Start date (required, YYYYMMDD)")
    parser.add_argument("--end", required=True, help="End date (required, YYYYMMDD)")
    parser.add_argument("--app-key", default=None, help="KIS App Key")
    parser.add_argument("--secret-key", default=None, help="KIS Secret Key")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of markdown")
    args = parser.parse_args()
    try:
        validate_date_range(args.start, args.end)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))

    app_key, secret_key = load_credentials(args.app_key, args.secret_key)
    indices = ["kospi", "nasdaq"] if args.index == "both" else [args.index]
    results = []

    for idx in indices:
        output1, output2 = fetch_chart_data(idx, args.start, args.end, app_key, secret_key)

        if args.json:
            results.append({
                "index": idx,
                "summary": output1,
                "daily_data": output2,
            })
        else:
            if idx == "kospi":
                results.append(format_kospi(output1, output2, args.start, args.end))
            else:
                results.append(format_nasdaq(output1, output2, args.start, args.end))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("\n".join(results))


if __name__ == "__main__":
    main()
