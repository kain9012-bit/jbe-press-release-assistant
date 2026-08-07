# 분석 근거 자료

기준의 근거를 확인할 수 있도록 집계 결과를 공개합니다.

## 들어 있는 파일

| 파일 | 내용 |
|---|---|
| `metrics-summary.csv` | 유형별 분량 통계 (n, 중앙값, Q1, Q3, P10, P90, Tukey 경계) |
| `vocabulary-frequency.csv` | 어휘·표현 빈도, 상투표현 실측 사용률 |

## 저장소에 없는 파일

용량과 저작권 때문에 원자료는 올리지 않습니다. **직접 만들 수 있습니다.**

| 파일 | 만드는 법 | 크기 |
|---|---|---|
| `corpus.csv` | `python scripts/collect_corpus.py --out data/corpus.csv` | 약 8MB |
| `metrics-records.csv` | `python scripts/analyze_corpus.py --in data/corpus.csv --outdir data` | 약 0.8MB |
| `hwp-corpus.csv` | `python scripts/collect_hwp.py --from 2025-01-01 --out data/hwp-corpus.csv` | 약 0.6MB |

원 보도자료의 저작권은 전북특별자치도교육청에 있습니다.
이 저장소는 원문을 재배포하지 않고 통계값만 공개합니다.

## 수집 시점과 범위

| 자료 | 범위 | 건수 |
|---|---|---|
| 웹 게시본 | 2022-07-01 ~ 2026-07-31 | 3,826건 전수 |
| 첨부 한글파일 | 2025-01-02 ~ 2026-07-31 | 1,586건 (수집 1,597건 중 파싱 성공 99.3%) |

산출일: 2026-08-01

## 측정 규칙

| 구분 | 포함 | 제외 |
|---|---|---|
| 본문 글자수 | 리드문 + 본문 + 인용문 + 향후계획 | 제목, 부제, 담당부서·연락처, 사진설명 |
| 공백 | 포함 (기본 기준) | — |
| 문단부호 `○ ` | — | 제외 |

자세한 내용은 [../docs/analysis-report.md](../docs/analysis-report.md) 와
[../references/analysis-methodology.md](../references/analysis-methodology.md) 를 보십시오.
