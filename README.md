# 전북교육청 보도자료 도우미

계획서·행사자료·정책자료를 넣으면 **전북특별자치도교육청 형식의 보도자료**를 만들어 주는 도구입니다.

전북교육청이 실제로 발행한 **보도자료 4,212건(2022~2026년)** 과
**첨부 한글파일 1,586건**을 전수 조사해 만든 기준을 씁니다.
"보통 이렇게 씁니다" 가 아니라 **실제로 이렇게 쓰고 있습니다** 를 근거로 합니다.

📦 <https://github.com/kain9012-bit/jbe-press-release-assistant>

> ⚠ 이 저장소는 개인이 만든 참고용 도구입니다. 전북특별자치도교육청의 공식 도구가 아니며,
> 기관의 공식 입장을 대변하지 않습니다. 자세한 내용은 [면책](#면책과-검토-책임) 을 보십시오.

---

## 어떤 도구인가

전북교육청 보도자료에는 다른 기관과 뚜렷이 구별되는 형식이 있습니다.
전수 조사에서 확인된 것 중 여섯 가지입니다.

| 특징 | 실측 |
|---|---|
| **한 문단에 한 문장만 쓴다** | 90.8% |
| **인용문으로 끝맺는다** | 마지막 문단이 인용문 86.5% |
| 제목은 명사형으로 끝난다 | 78.0% |
| 리드문은 `전북특별자치도교육청` 으로 시작하는 한 문장 | 78.9% |
| 날짜는 일자만 쓴다 (`31일`) | 96.7% (요일 병기는 3.9%) |
| 본문은 740자 안팎 | 절반이 620~900자 |

일반적인 생성형 AI 는 3~4문장짜리 문단을 만들고, 분량이 들쭉날쭉하며,
**자료에 없는 일정·수치·발언을 지어냅니다.** 이 도구는 그것을 막습니다.

---

## 가장 쉬운 사용 방법

**Custom GPT 링크를 열고, 계획서를 붙여 넣고, 결과를 복사하면 끝입니다.**
설치할 것도, 내려받을 것도 없습니다.

> 🔗 **[전북교육청 보도자료 도우미 GPT 열기](https://chatgpt.com/g/g-6a75b74c3fe88191a9f242ef99b0f522-jeonbuggyoyugceong-bodojaryo-doumi)**

결과는 한글 양식의 칸별로 나뉘어 나옵니다. 그대로 복사해 붙여넣으면 됩니다.

```
■ 제목
전북교육청, ‘서·논술형 평가 전문가’ 양성 박차

■ 부제
중고교 교사 대상 30차시 심화 연수 운영… 수업·평가 혁신 및 현장 지원 강화

■ 본문   ← 이 부분을 통째로 복사해 양식에 붙여넣으면 됩니다
○ 전북특별자치도교육청은 현장 중심의 수업·평가 혁신을 이끌어갈 전문가를 양성한다.
○ ...
```

자세한 사용법은 **[docs/chatgpt-usage.md](docs/chatgpt-usage.md)** 를 보십시오.

---

## 이용 방법 고르기

| | 일반 사용자 | 고급 사용자 |
|---|---|---|
| **도구** | Custom GPT | Agent Skill |
| **준비** | 없음 (링크만) | ZIP 받아 업로드 (코드 실행 필요) |
| **결과물** | 양식에 붙여넣을 완성 텍스트 | **완성된 `.hwpx` 파일** |
| **`○` 부호·요일** | GPT 가 붙여서 출력 | 스크립트가 자동 처리 |
| **기계 검수** | 없음 | 있음 (`validate_press_release.py`) |
| **한글파일 읽기** | 어려움 | 됨 (`.hwp` / `.hwpx`) |
| **안내 문서** | [chatgpt-usage.md](docs/chatgpt-usage.md) | [claude-usage.md](docs/claude-usage.md) |

### Skill 설치 — 1분

📥 **[jbe-press-release.zip 내려받기](https://github.com/kain9012-bit/jbe-press-release-assistant/raw/main/jbe-press-release.zip)**

내려받은 ZIP 을 Claude 데스크톱 앱에 올리면 끝입니다. **압축을 풀지 마십시오.**

| | 하는 일 |
|---|---|
| 1 | 입력창 왼쪽 **`+`** → **`스킬`** → **`스킬 관리`** |
| 2 | 스킬 창 오른쪽 위 **`추가 ▾`** → **`스킬 업로드`** |
| 3 | 내려받은 **`jbe-press-release.zip`** 을 끌어다 놓기 |
| 4 | 보안 검사 **1~2분** 대기 → 목록에 `jbe-press-release` 가 생깁니다 |
| 5 | 새 대화에서 **`/jbe-press-release`** 로 부릅니다 |

#### 설치 화면 (56초, 소리 없음)

![Skill 설치 과정](docs/media/skill-install.gif)

> 잘 안 되면 `설정 > 기능` 에서 **코드 실행 및 파일 생성**이 켜져 있는지 확인하십시오.
> 꺼져 있으면 스킬 메뉴가 보이지 않습니다.

**이미 설치하셨다면** — 기준이 갱신돼도 설치해 둔 스킬은 옛 기준으로 계속 씁니다.
대화창에 `/jbe-press-release 버전 알려줘` 로 확인하고,
[CHANGELOG.md](CHANGELOG.md) 맨 위 버전과 다르면 위 ZIP 을 다시 올리십시오.
자세한 절차는 [docs/installation.md](docs/installation.md) 의 `0-1` 항목에 있습니다.

사용법은 **[docs/claude-usage.md](docs/claude-usage.md)** 를 보십시오.

Skill 을 지원하지 않는 AI 를 쓴다면
**[prompts/universal-prompt.txt](prompts/universal-prompt.txt)** 를 복사해 붙여 넣으십시오.

---

## 주요 기능

- **유형 판별** — 13개 유형으로 분류하고 유형에 맞는 구성과 분량을 적용합니다.
- **분량 기준** — 유형별 목표 글자 수를 실측 중앙값·사분위수로 제시합니다.
- **사실 창작 방지** — 자료에 없는 일정·수치·발언을 만들지 않고 `[확인 필요]` 로 표시합니다.
- **인용문 안전장치** — 발언 자료가 없으면 `[검토용 발언 초안]` 으로 분리 표시합니다.
- **한글 양식 출력** — 공식 `.hwpx` 양식에 채워 넣은 파일을 만듭니다. (Skill)
- **기계 검수** — 날짜·요일 불일치, 옛 기관명, 중복 문단 등을 잡아냅니다. (Skill)
- **공공언어 기준** — 국립국어원 공문서등 평가 기준(용이성·정확성·소통성)에 맞춰 다듬습니다.
  기준 자료의 규칙을 보도자료 3,826건에 대조해 **실제로 걸리는 것만** 넣었습니다.

---

## 지원 환경

| 환경 | 지원 | 비고 |
|---|---|---|
| ChatGPT (Custom GPT) | ○ | 링크만 열면 됨 |
| 전북AI 스튜디오 챗봇 | ○ | 기관 내부 플랫폼. 한글파일 직접 읽음 |
| Claude (Skill) | ○ | 파일 생성·검수까지 |
| Claude / ChatGPT / Gemini (프롬프트) | ○ | `prompts/` 참고 |
| 파이썬 3.8 이상 | 선택 | 스크립트를 쓸 때만 |

스크립트는 **표준 라이브러리만** 씁니다. `pip install` 이 필요 없습니다.

---

## 폴더 구조

```
jbe-press-release-assistant/
├─ jbe-press-release.zip      ★ Skill 설치 파일 (Claude 에 업로드)
├─ SKILL.md                   Skill 진입점 (작성 절차와 규칙)
│
├─ references/                세부 기준 — Skill 이 필요할 때만 읽음
│  ├─ length-standards.md        유형별 분량 기준표 ★
│  ├─ press-release-types.md     13개 유형 판별 + 필수 요소
│  ├─ title-and-lead-guide.md    제목·부제·리드문
│  ├─ quotation-guide.md         인용문 (사실 창작 방지)
│  ├─ public-language-guide.md   공공언어 기준 (국립국어원 공문서등 평가)
│  ├─ web-search-policy.md       웹 검색을 쓰는 범위
│  ├─ notation-guide.md          기관명·날짜·숫자 표기
│  ├─ style-guide.md             문체
│  ├─ prohibited-practices.md    금지 사항
│  ├─ quality-checklist.md       검수 목록
│  └─ analysis-methodology.md    기준의 산출 방법
│
├─ templates/                 유형별 문단 구성과 예시
│  ├─ input-form.md              무엇을 주면 되는가
│  ├─ standard-output.md         출력 형식
│  ├─ event / policy / performance / agreement / recruitment / visit-release.md
│  └─ jbe-press-release-form.hwpx   공식 양식 파일
│
├─ prompts/                   AI 별 지침
│  ├─ universal-prompt.txt       복사·붙여넣기용 (Skill 미지원 환경)
│  ├─ custom-gpt-instructions.md Custom GPT 설정
│  ├─ custom-gpt-instructions.txt  └ 붙여넣기용 (코드블록만 뽑은 것)
│  ├─ claude-project-instructions.md
│  ├─ chatgpt-project-instructions.md
│  └─ gemini-gem-instructions.md
│
├─ scripts/                   파이썬 도구 (표준 라이브러리만)
│  ├─ validate_press_release.py  보도자료 검수 ★ 평소 업무용
│  ├─ make_hwpx.py               공식 양식 hwpx 파일 만들기
│  ├─ hwp_text.py                .hwp / .hwpx 에서 글자 뽑기
│  ├─ collect_corpus.py          게시판 수집 (기준 갱신용)
│  ├─ collect_hwp.py             첨부 한글파일 수집 (기준 갱신용)
│  ├─ analyze_corpus.py          분량 통계 산출 (기준 갱신용)
│  ├─ build_skill.py             설치용 ZIP 다시 만들기
│  ├─ build_gpt_knowledge_pdf.py Custom GPT 지식 파일 PDF 만들기
│  ├─ extract_gpt_instructions.py .md 에서 붙여넣기용 .txt 뽑기
│  ├─ build_jbai_chatbot.py      전북AI 챗봇용 프롬프트·지식파일 만들기
│  └─ README.md                  초보자용 실행 안내
│
├─ gpt-knowledge-pdf/         Custom GPT 에 올릴 지식 파일 10개 (PDF)
├─ jbai-chatbot/              전북AI 챗봇에 올릴 프롬프트 + 지식 파일 13개(양식 포함)
├─ data/                      분석 근거 (기준을 검증할 수 있게 공개)
├─ examples/                  입력·출력 예시
└─ docs/                      설치·사용·배포 안내
   ├─ analysis-plan.md            조사 설계
   ├─ analysis-report.md          분석 결과 전문 ★ 모든 수치의 근거
   ├─ installation.md             설치
   ├─ claude-usage.md             Skill 사용법
   ├─ chatgpt-usage.md            Custom GPT 사용법 (사용자용)
   ├─ custom-gpt-setup.md         Custom GPT 만들기 (관리자용)
   ├─ jbai-setup.md               전북AI 챗봇 만들기 (관리자용)
   ├─ jbai-model-test.md          모델 고르는 시험지
   ├─ github-distribution.md      배포·갱신
   └─ data-hub-post.html          데이터 도구실 게시글 (HTML)
```

---

## 예시

**입력** — 담당자가 가진 계획서 일부

```
2026년 서·논술형 평가 심화 과정 직무연수 운영 계획
· 기간: 2026. 7. 28.(화) ~ 7. 30.(목), 30차시
· 장소: 전주대학교 사범대학 평화관
· 대상: 서·논술형 평가 기본과정 이수 중·고 교사 100명 (국어 영어 수학 사회 과학)
· 협력: 한국교원대학교 종합교육연수원
· 주요 내용: AI 기반 평가도구 이해 / 교과별 성취기준 분석 / 문항 개발·채점·피드백 실습
```

**출력** — 위 6가지 형식이 모두 적용된 보도자료

전체 예시는 **[examples/](examples/)** 폴더를 보십시오.

---

## ⚠ 개인정보 및 보안 주의

이 도구는 **외부 생성형 AI 서비스**를 이용합니다. 입력한 내용은 외부로 전송됩니다.

**입력하기 전에 반드시 제거하십시오.**

- 학생·학부모의 성명, 연락처, 주소, 학교·학년·반
- 주민등록번호, 생년월일
- 건강정보, 상담 내용, 가정 형편
- 교직원의 개인 휴대전화 번호
- 비공개 내부 검토자료 (기관 보안정책을 먼저 확인)

보도자료에 들어갈 수 있는 개인정보는
**공개가 전제된 직위·성명·업무용 연락처**로 한정합니다.

기관의 AI 활용 보안지침이 있다면 **그 지침이 우선**입니다.

---

## 면책과 검토 책임

1. **이 저장소는 개인이 만든 참고용 도구입니다.**
   전북특별자치도교육청의 공식 도구가 아니며, 기관의 공식 입장을 대변하지 않습니다.
2. **AI 가 만든 문장은 기관의 공식 발표가 아닙니다.**
   발행 전에 담당자가 사실관계와 표현을 반드시 검토해야 합니다.
3. **인용문은 특히 주의하십시오.**
   발언 자료가 없는 경우 도구는 `[검토용 발언 초안]` 으로 표시합니다.
   발언자 본인 또는 담당 부서의 확인 없이 사용하면 안 됩니다.
4. **분량·문체 기준은 실측값이지 규정이 아닙니다.**
   대변인실의 공식 지침이 있다면 그 지침이 우선합니다.
5. 이 도구를 사용해 발생한 문제에 대해 제작자는 책임지지 않습니다.

---

## 기준의 근거

모든 수치는 실제 조사에서 나왔습니다. 추정치나 예시값이 아닙니다.

| 항목 | 내용 |
|---|---|
| 분량·문체 | 웹 게시본 **4,212건 전수** (2022-07-01 ~ 2026-12-03) |
| 부제·서식 | 첨부 한글파일 **1,586건 전수** (2025-01-02 ~ 2026-07-31) |
| 분석 결과 | [docs/analysis-report.md](docs/analysis-report.md) |
| 산출 방법 | [references/analysis-methodology.md](references/analysis-methodology.md) |
| 원자료 | [data/](data/) |

**직접 다시 확인할 수 있습니다.**

```
python scripts/collect_corpus.py --out data/corpus.csv
python scripts/analyze_corpus.py --in data/corpus.csv --outdir data
```

연 1회 다시 실행해 기준을 갱신할 것을 권합니다.
서식이나 기관명이 바뀌면 이 조사가 기준점이 됩니다.

---

## 기여

오류 제보와 개선 제안을 환영합니다.
특히 다음이 도움이 됩니다.

- 실제로 써 보고 어색했던 문장
- 유형 분류가 맞지 않는 사례
- 대변인실 공식 지침과 어긋나는 부분

방법은 [CONTRIBUTING.md](CONTRIBUTING.md) 를 보십시오.

---

## 버전

현재 **v1.8.0** (2026-12-03) — [CHANGELOG.md](CHANGELOG.md)

설치해 둔 스킬이 몇 버전인지는 대화창에서 `/jbe-press-release 버전 알려줘` 로 확인합니다.

기준 산출일: 2026-12-03
다음 갱신 권장: 2027년 상반기

---

## 라이선스

[Apache License 2.0](LICENSE)

자유롭게 쓰고 고치고 재배포할 수 있습니다.
다만 **기관이 보증한 도구인 것처럼 배포하지 마십시오.**
Apache-2.0 의 상표 조항(§6)에 따라 `전북특별자치도교육청` 명칭 사용은 허락되지 않습니다.

기준 문서(`references/`, `docs/`)의 분석 결과는
전북교육청이 공개한 보도자료를 분석한 것으로, 원 보도자료의 저작권은 해당 기관에 있습니다.
