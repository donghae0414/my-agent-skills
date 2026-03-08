# My Agent Skills

[한국어](./README.md)

## Overview

This project shares Agent Skills developed for personal use. Each skill bundles domain-specific workflows and scripts that can be used with AI coding agents such as Claude Code and Codex.

## Installation

To install all skills:

```bash
npx skills add donghae0414/my-agent-skills
```

To install a specific skill:

```bash
npx skills add donghae0414/my-agent-skills --skill <skill-name>
```

## Skill List

| Skill | Description |
|---|---|
| [`event-impact-analyzer`](#event-impact-analyzer) | Compares historical analog events and analyzes Nasdaq/KOSPI market reactions in an investor-oriented report. |
| [`kis-index-chart`](#kis-index-chart) | Fetches KOSPI/NASDAQ daily index data for a requested date range through the KIS Open API. |

## event-impact-analyzer

### Purpose
- Compares wars, geopolitical conflicts, sanctions, tariffs, crises, and similar events against historical analogs to analyze shock, drawdown, and rebound patterns in Nasdaq and KOSPI.

### Requirements
- Korea Investment & Securities KIS Open API credentials are required.
- Set `KIS_APP_KEY` and `KIS_SECRET_KEY` as environment variables or store them in the config file (`~/.config/event-impact-analyzer/credentials.yaml`).

### When to Use
- When the user asks how a specific event affected the market
- When the user asks how KOSPI or Nasdaq moved during similar historical events
- When the user requests market-context analysis from a keyword, natural-language request, or article URL

### Output
- A Markdown investment report returned directly in chat
- Includes analog-event comparison, event-date verification, index reaction analysis, and investment takeaways
- No file creation by default

### Main Files
- [`event-impact-analyzer/SKILL.md`](./event-impact-analyzer/SKILL.md)
- [`event-impact-analyzer/scripts/analyze_event_impact.py`](./event-impact-analyzer/scripts/analyze_event_impact.py)

## kis-index-chart

### Purpose
- Uses the KIS Open API to fetch daily KOSPI and NASDAQ Composite index data and review index movements for a specified date range.

### Requirements
- Korea Investment & Securities KIS Open API credentials are required.
- Set `KIS_APP_KEY` and `KIS_SECRET_KEY` as environment variables or store them in the config file (`~/.config/kis-index-chart/credentials.yaml`).

### When to Use
- When the user asks for index data, daily charts, period-based prices, or market-trend data
- When the request includes terms such as `지수`, `차트`, `코스피`, `나스닥`, `일봉`, or `주가지수`
- When the user asks for KOSPI/NASDAQ performance or price data for a specific period

### Output
- A Markdown response with a latest summary and daily data table
- Raw JSON output when needed
- Price data for KOSPI, NASDAQ, or both over the requested date range

### Main Files
- [`kis-index-chart/SKILL.md`](./kis-index-chart/SKILL.md)
- [`kis-index-chart/scripts/fetch_chart.py`](./kis-index-chart/scripts/fetch_chart.py)

## License

This project is licensed under the MIT License.

See [`LICENSE`](./LICENSE) for the full license text.
