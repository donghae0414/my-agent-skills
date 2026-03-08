---
name: kis-index-chart
description: Fetch KOSPI and NASDAQ daily chart data from KIS (Korea Investment & Securities) API. Use this skill whenever the user wants stock market index data, daily price charts, KOSPI index, NASDAQ composite index, market trend data, or historical index prices. Also trigger when the user mentions "지수", "차트", "코스피", "나스닥", "일봉", "주가지수", or asks about market performance over a date range.
---

# KIS Index Chart Fetcher

Fetches KOSPI (code: 0001) and NASDAQ Composite (code: COMP) daily candlestick chart data from the Korea Investment & Securities (KIS) Open API.

## Prerequisites

The user needs KIS API credentials.

### Credential Resolution Flow

When this skill triggers, handle credentials in this order so the user experiences a clear "checked first, asked last" workflow:

1. Check environment variables: `KIS_APP_KEY`, `KIS_SECRET_KEY`
2. Check config file: `~/.config/kis-index-chart/credentials.yaml`
3. If neither source has both values, ask the user to provide them or set them up

CLI args `--app-key` and `--secret-key` are supported by the script, but they are a manual override. Do not ask the user for CLI args first. Prefer discovering existing credentials before asking for input.

### Agent Behavior

Before running the fetch script:

1. Check whether both `KIS_APP_KEY` and `KIS_SECRET_KEY` exist in the environment.
2. If not, check whether `~/.config/kis-index-chart/credentials.yaml` exists and contains both `app_key` and `secret_key`.
3. Only after both checks fail, ask the user for the missing values or ask them to store the credentials.

When asking the user, make the status explicit:

- Say that you checked environment variables first.
- Say that you checked the config file next.
- Say which source was missing or incomplete.
- Then ask for the values or suggest one of the setup methods below.

If credentials are not found, guide the user to set them up:

```bash
# Recommended: add to ~/.bashrc or ~/.zshrc for persistence
export KIS_APP_KEY="YOUR_APP_KEY"
export KIS_SECRET_KEY="YOUR_SECRET_KEY"
```

Or create a config file:
```yaml
# ~/.config/kis-index-chart/credentials.yaml
app_key: "YOUR_APP_KEY"
secret_key: "YOUR_SECRET_KEY"
```

## How to Use

Run the fetch script located at `scripts/fetch_chart.py` relative to this skill directory.

### Command Format

```bash
python <skill-dir>/scripts/fetch_chart.py --index <kospi|nasdaq|both> --start <YYYYMMDD> --end <YYYYMMDD>
```

### Examples

```bash
# Fetch KOSPI daily chart for February 2026
python <skill-dir>/scripts/fetch_chart.py --index kospi --start 20260201 --end 20260228

# Fetch NASDAQ daily chart for last 30 days
python <skill-dir>/scripts/fetch_chart.py --index nasdaq --start 20260201 --end 20260302

# Fetch both indices
python <skill-dir>/scripts/fetch_chart.py --index both --start 20260201 --end 20260228

# Output as raw JSON
python <skill-dir>/scripts/fetch_chart.py --index kospi --start 20260201 --end 20260228 --json
```

### Date Resolution Rule

`--start` and `--end` are required. This skill accepts absolute dates only in `YYYYMMDD` format.

If the user asks with relative date expressions such as "today", "최근 30일", "이번 달", or "연초 이후":

1. First resolve the reference date using the system clock.
2. Convert the relative range into absolute `YYYYMMDD` values.
3. Call the script with explicit `--start` and `--end`.

Linux/WSL reference command:

```bash
date +%Y%m%d
```

Guidance for any agent using this skill:

- Do not guess today's date from model memory.
- Always check the system date before converting relative date requests.
- In the final answer, include a reference date when helpful, for example `기준일: 2026-03-08`.

### Credential Check Example

Use this interaction pattern when credentials are missing:

1. Check env vars.
2. Check config file.
3. Tell the user what was checked.
4. Ask for input only after both checks fail.

Example wording:

> `KIS_APP_KEY`, `KIS_SECRET_KEY` 환경변수를 먼저 확인했고, 없어서 `~/.config/kis-index-chart/credentials.yaml`도 확인했습니다. 현재 이 머신에서는 두 위치 모두에서 KIS 인증 정보를 찾지 못했습니다. 값을 직접 알려주시거나, 환경변수 또는 config 파일에 설정해 주세요.

### Output Format

The script outputs clean markdown with:

1. **Latest Summary** - current price, change, change %, previous close, open/high/low, volume
2. **Daily Data Table** - date, close, open, high, low, volume for each trading day

This format is designed to be easily readable by both humans and LLM models.

## Supported Indices

| Index | Code | Market Type | API Param |
|-------|------|-------------|-----------|
| KOSPI | 0001 | Domestic (U) | `FID_INPUT_ISCD=0001` |
| NASDAQ Composite | COMP | Overseas (N) | `FID_INPUT_ISCD=COMP` |

## Dependencies

- Python 3.8+
- `requests` package (install via `pip install requests`)
- Optional: `PyYAML` for config file parsing (falls back to manual parsing if unavailable)

## Token Management

Access tokens are automatically cached at `~/.config/kis-index-chart/.token_cache.json` and reused until expiration (24 hours). No manual token management needed.
