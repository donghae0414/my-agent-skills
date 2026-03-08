# My Agent Skills

[English](./README.en.md)

## 개요

개인적으로 개발한 Agent Skills를 공유하기 위한 프로젝트입니다. 각 스킬은 특정 도메인에 특화된 워크플로우와 스크립트로 구성되어 있으며, Claude Code나 Codex 같은 AI 코딩 에이전트에 장착하여 사용할 수 있습니다.

## 설치

전체 스킬을 설치하려면:

```bash
npx skills add donghae0414/my-agent-skills
```

특정 스킬만 설치하려면:

```bash
npx skills add donghae0414/my-agent-skills --skill <skill-name>
```

## 스킬 목록

| 스킬 | 설명 |
|---|---|
| [`event-impact-analyzer`](#event-impact-analyzer) | 과거 유사 사건을 비교해 Nasdaq/KOSPI 시장 반응을 투자 관점 리포트로 분석합니다. |
| [`kis-index-chart`](#kis-index-chart) | KIS Open API로 지정한 기간의 KOSPI/NASDAQ 일봉 지수 데이터를 조회합니다. |

## event-impact-analyzer

### 목적
- 전쟁, 지정학, 제재, 관세, 위기 같은 이벤트를 과거 유사 사례와 비교해 Nasdaq과 KOSPI의 충격, 낙폭, 반등 패턴을 분석합니다.

### 필요 사항
- 한국투자증권 KIS Open API 인증 정보가 필요합니다.
- `KIS_APP_KEY`, `KIS_SECRET_KEY`를 환경 변수로 설정하거나 config 파일(`~/.config/event-impact-analyzer/credentials.yaml`)에 설정해야 합니다.

### 사용 시점
- 사용자가 특정 사건이 시장에 어떤 영향을 줬는지 묻는 경우
- KOSPI 또는 Nasdaq이 유사 사건에서 어떻게 움직였는지 묻는 경우
- 키워드, 자연어 요청, 기사 링크 URL로 시장 맥락 분석을 요청하는 경우

### 출력
- 채팅에 바로 반환되는 Markdown 형식의 투자 리포트
- 유사 사건 비교, 이벤트 날짜 검증, 지수 반응 분석, 투자 시사점 포함
- 기본적으로 파일 생성 없음

### 주요 파일
- [`event-impact-analyzer/SKILL.md`](./event-impact-analyzer/SKILL.md)
- [`event-impact-analyzer/scripts/analyze_event_impact.py`](./event-impact-analyzer/scripts/analyze_event_impact.py)

## kis-index-chart

### 목적
- KIS Open API를 이용해 KOSPI와 NASDAQ Composite의 일봉 데이터를 조회하고, 지정한 기간의 지수 흐름을 확인합니다.

### 필요 사항
- 한국투자증권 KIS Open API 인증 정보가 필요합니다.
- `KIS_APP_KEY`, `KIS_SECRET_KEY`를 환경 변수로 설정하거나 config 파일(`~/.config/kis-index-chart/credentials.yaml`)에 설정해야 합니다.

### 사용 시점
- 사용자가 지수 데이터, 일봉 차트, 기간별 시세, 시장 흐름을 요청하는 경우
- `지수`, `차트`, `코스피`, `나스닥`, `일봉`, `주가지수` 같은 표현이 포함된 경우
- 특정 기간의 KOSPI/NASDAQ 성과나 가격 데이터를 묻는 경우

### 출력
- 최신 요약과 일별 데이터 표가 포함된 Markdown 응답
- 필요 시 raw JSON 출력 가능
- 날짜 범위 기준의 KOSPI, NASDAQ 또는 둘 다의 시세 데이터

### 주요 파일
- [`kis-index-chart/SKILL.md`](./kis-index-chart/SKILL.md)
- [`kis-index-chart/scripts/fetch_chart.py`](./kis-index-chart/scripts/fetch_chart.py)

## 라이선스

이 프로젝트는 MIT 라이선스를 따릅니다.

전체 라이선스 전문은 [`LICENSE`](./LICENSE)에서 확인할 수 있습니다.
