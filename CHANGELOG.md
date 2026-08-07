# 변경 이력

이 프로젝트는 [유의적 버전(Semantic Versioning)](https://semver.org/lang/ko/) 을 따릅니다.

- **주 버전(1.x.x)** — 사용 방법이 바뀌는 변경
- **부 버전(x.1.x)** — 기준 갱신, 기능 추가
- **수 버전(x.x.1)** — 오탈자, 문서 보완

---

## [1.0.0] — 2026-08-01

첫 공개 버전.

### 기준 산출

- 웹 게시본 **3,826건 전수** 분석 (2022-07-01 ~ 2026-07-31)
- 첨부 한글파일 **1,586건 전수** 분석 (2025-01-02 ~ 2026-07-31)
- 13개 유형별 분량 기준 확정 (분류 성공률 95.5%)
- 부제 기준 확정 (사용률 93.4%, 길이 38~43자)

### 추가

- `SKILL.md` — Agent Skill 진입점
- `references/` 9개 — 분량·유형·제목·인용문·표기·문체·금지사항·검수·방법론
- `templates/` 8개 + 공식 hwpx 양식
- `prompts/` 5개 — Custom GPT / 범용 / Claude / ChatGPT / Gemini
- `scripts/` 6개
  - `validate_press_release.py` — 보도자료 검수
  - `make_hwpx.py` — 공식 양식 hwpx 파일 생성
  - `hwp_text.py` — `.hwp` / `.hwpx` 텍스트 추출 (표준 라이브러리만)
  - `collect_corpus.py` / `collect_hwp.py` / `analyze_corpus.py` — 기준 갱신용
- `docs/` — 조사 설계, 분석 결과, 설치·사용·배포 안내
- `data/` — 분석 근거 (통계·어휘 빈도)

### 조사 중 확인된 사실

- **2024년 1월** 기관명 변경 — `전라북도교육청` → `전북특별자치도교육청` (전환율 92.6% → 3.8%)
- **2026년 7월** 보도자료 서식 변경 — 배포일·보도시점·사진/영상 머리말 표 도입
- 4년간 분량 중앙값 변동폭 50자(7%) 이내 — 연도별 기준 불필요
- 고빈도 어절 3위가 전임 교육감 성명(4,078회) — 성명 하드코딩 금지 근거

### 조사 중 바로잡은 오류

부제 사용률이 **16.6% → 12.0% → 93.4%** 로 두 차례 수정됐습니다.
원인은 HWP 파서가 옛 서식의 문단 배치를 처리하지 못한 것이었습니다.
경위는 [docs/analysis-report.md](docs/analysis-report.md) 10.1절에 기록했습니다.

---

## 기준 갱신 예정

| 시점 | 할 일 |
|---|---|
| 2027년 상반기 | 수집·분석 재실행, 유형별 분량 기준 갱신 |
| 서식 변경 시 | `templates/jbe-press-release-form.hwpx` 교체, 부제 기준 재산출 |
| 기관명·부서 개편 시 | `references/notation-guide.md` 갱신 |

갱신 방법은 [docs/github-distribution.md](docs/github-distribution.md) 를 보십시오.
