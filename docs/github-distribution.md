# 배포와 갱신

저장소 관리자용 문서입니다. 일반 사용자는 볼 필요가 없습니다.

---

## 1. 저장소 준비

### 이름

```
jbe-press-release-assistant
```

한글 이름은 URL 이 깨지므로 영문으로 둡니다.

### 저장소 설명 (About)

```
전북교육청 보도자료 작성 도우미 — 실제 보도자료 3,826건 전수 분석 기반
```

### 토픽 (Topics)

```
korean  press-release  public-sector  education  claude-skill  custom-gpt  hwp  hwpx
```

### 공개 범위

**Public.** 다른 교육청·기관이 같은 방법으로 만들 수 있도록 공개합니다.

### ⚠ 명의

개인 계정으로 배포한다면 README 의 면책 문구를 **지우지 마십시오.**
기관 명의로 전환할 경우 아래를 함께 검토합니다.

- 공공누리 유형 병기 여부
- 기관 로고·공식 문의처 반영
- `NOTICE` 의 "기관과의 관계" 문단 수정

---

## 2. 올리기 전 확인

```
# 원자료가 실수로 올라가지 않는지 확인
git status --short

# .gitignore 가 걸러야 할 것
#   data/corpus.csv          (7.8MB)
#   data/hwp-*.csv
#   data/metrics-records.csv
#   scripts/__pycache__/
```

| 확인 | 왜 |
|---|---|
| `data/corpus.csv` 가 제외되는가 | 8MB. 원 보도자료 전문이 들어 있음 |
| 개인정보가 든 파일이 없는가 | 수집물에 담당자 성명·연락처가 있음 |
| `templates/*.hwpx` 는 포함되는가 | 양식은 있어야 동작함 |
| 실행 테스트를 했는가 | 아래 3번 |

**`data/corpus.csv` 를 올리지 마십시오.** 기관 보도자료 전문 3,826건이며,
`collect_corpus.py` 로 언제든 다시 만들 수 있습니다.
대신 **집계 결과**(`metrics-summary.csv`, `vocabulary-frequency.csv`)는 올려
기준의 근거를 확인할 수 있게 합니다.

---

## 3. 배포 전 동작 시험

```
cd scripts

# 검수 스크립트
python validate_press_release.py --list-types
python validate_press_release.py ../examples/sample-input.txt

# 양식 파일 생성
python make_hwpx.py ../examples/sample-input.txt -o /tmp/test.hwpx

# 한글파일 읽기
python hwp_text.py ../templates/jbe-press-release-form.hwpx --json
```

만들어진 `.hwpx` 를 **한글에서 직접 열어** 서식이 깨지지 않았는지 확인합니다.
이것만은 자동으로 확인할 수 없습니다.

---

## 4. Release 만들기

### 파일명

```
jbe-press-release-assistant-v1.0.0.zip
```

### ZIP 구성

원자료를 뺀 전체 폴더입니다.

```
jbe-press-release-assistant-v1.0.0/
├─ README.md  LICENSE  NOTICE  CHANGELOG.md  CONTRIBUTING.md
├─ SKILL.md
├─ references/     (9개)
├─ templates/      (8개 + jbe-press-release-form.hwpx)
├─ prompts/        (5개)
├─ scripts/        (6개 + README.md)
├─ examples/
├─ docs/
└─ data/
   ├─ README.md
   ├─ metrics-summary.csv
   └─ vocabulary-frequency.csv
```

만드는 방법:

```
git archive --format=zip --prefix=jbe-press-release-assistant-v1.0.0/ \
    -o jbe-press-release-assistant-v1.0.0.zip v1.0.0
```

`git archive` 는 `.gitignore` 로 제외된 파일을 자동으로 뺍니다.

### Release 설명문 (그대로 붙여 쓰기)

```markdown
## 전북교육청 보도자료 도우미 v1.0.0

계획서를 넣으면 전북교육청 형식의 보도자료를 만들어 주는 도구입니다.
실제 보도자료 **3,826건 전수 분석**(2022~2026년)으로 만든 기준을 씁니다.

### 설치 없이 쓰기 — 일반 사용자
👉 [보도자료 도우미 GPT 열기](링크)

### 내려받아 쓰기 — 고급 사용자
아래 ZIP 을 받아 압축을 풀고 Skill 로 등록하십시오.
완성된 `.hwpx` 파일을 바로 받을 수 있습니다.
→ [설치 안내](docs/installation.md) · [사용법](docs/claude-usage.md)

### 이번 버전에 담긴 것
- 13개 유형별 분량 기준 (분류 성공률 95.5%)
- 부제 기준 (사용률 93.4%, 길이 38~43자)
- 공식 hwpx 양식 자동 생성
- 보도자료 기계 검수 (날짜·요일 불일치, 옛 기관명, 중복 문단 등)
- `pip install` 불필요 — 표준 라이브러리만 사용

### 주의
- 이 도구는 전북교육청의 공식 도구가 아닌 개인 제작 참고용입니다.
- 개인정보가 포함된 자료를 외부 AI 에 입력하지 마십시오.
- 발행 전 담당자의 사실관계 검토가 반드시 필요합니다.

전체 변경 내역: [CHANGELOG.md](CHANGELOG.md)
```

---

### ⚠ 수집이 0건으로 나오면 — 게시판 주소부터 의심한다

**2026년 11월 게시판이 통합됐다.** `news.jbe.go.kr` 이 `www.jbe.go.kr/news` 로 옮겨졌다.
옛 주소로 요청하면 404가 아니라 **본문 없는 대문 페이지(17,861자)** 가 돌아온다.
오류가 아니라 '빈 목록'으로 보이므로 수집 결과만 0건이 된다.

```
cd scripts
python collect_corpus.py --diagnose
```

`news_list` `dataSid` `view.jbe` 가 모두 ✗ 로 나오면 이 증상이다.
브라우저로 보도자료 게시판을 열어 주소창의 실제 주소를 확인하고,
`collect_corpus.py` 의 `BASE` 와 `CPATH` 를 고친다.

```python
BASE = "https://www.jbe.go.kr/news"
CPATH = "/news"
```

## 5. 기준 갱신 (연 1회 권장)

보도자료가 쌓이면 기준도 달라집니다.

```
cd scripts

# 1) 웹 게시본 재수집 (60~90분, 방치 가능)
python collect_corpus.py --out ../data/corpus.csv

# 2) 분석
python analyze_corpus.py --in ../data/corpus.csv --outdir ../data

# 3) 첨부 한글파일 재수집 (40~60분)
python collect_hwp.py --from 2025-01-01 --out ../data/hwp-corpus.csv
```

### 갱신할 파일

| 파일 | 무엇을 |
|---|---|
| `docs/analysis-report.md` | 전체 수치 |
| `references/length-standards.md` | 유형별 분량표 |
| `references/title-and-lead-guide.md` | 제목·부제·리드문 수치 |
| `references/notation-guide.md` | 기관명·날짜·부호 비율 |
| `references/style-guide.md` | 어휘 사용률, 상투표현 판정 |
| `scripts/validate_press_release.py` | `LENGTH_STANDARDS` 상수 |
| `prompts/*` | 지침에 박아 넣은 수치 |
| `CHANGELOG.md` | 갱신 내역 |

### ⚠ 기준을 고쳤으면 `.skill` 파일도 다시 만드십시오

```
cd scripts
python build_skill.py
```

`jbe-press-release.zip` / `.skill` 은 저장소 문서를 **복사해 담은 것**이라 자동으로 갱신되지 않습니다.
다시 만들지 않으면 저장소와 Skill 의 기준이 어긋납니다.

**수치를 고칠 때는 반드시 재분석 결과를 근거로 하십시오.**
[CONTRIBUTING.md](../CONTRIBUTING.md) 의 "기준을 고칠 때의 원칙" 참조.

### 설치 화면이 바뀌었을 때 — 영상 다시 만들기

앱 메뉴 이름이나 위치가 바뀌면 `docs/media/` 의 설치 영상도 다시 찍어야 합니다.

#### 찍기 전에 화면을 정리하십시오

화면녹화에는 생각보다 많은 것이 찍힙니다. **나중에 가리는 것보다 처음부터 안 찍는 편이 낫습니다.**
흐리게 처리하면 읽기가 불편해져 안내 영상으로서의 값어치가 떨어집니다.

| 찍히는 것 | 어떻게 |
|---|---|
| 왼쪽 대화 목록 (업무 프로젝트명이 그대로 보임) | 녹화 전 사이드바를 접습니다 |
| 파일 탐색기의 내려받기 폴더 목록 | 빈 폴더를 하나 만들어 ZIP 만 두고 찍습니다 |
| 계정명 (화면 왼쪽 아래) | 사이드바를 접으면 함께 가려집니다 |
| 작업표시줄의 다른 프로그램 | 앱을 전체화면으로 두고 찍습니다 |

#### 만드는 명령

원본은 화면녹화 그대로(예: 1918×1198, 30fps)를 씁니다.

```
ffmpeg -i 원본.mp4 -vf "fps=10,scale=900:-1:flags=lanczos,palettegen=max_colors=192:stats_mode=diff" -y pal.png
ffmpeg -i 원본.mp4 -i pal.png \
  -lavfi "fps=10,scale=900:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle" \
  -y docs/media/skill-install.gif
```

`palettegen` / `paletteuse` 두 단계를 거쳐야 색이 뭉개지지 않습니다.
`scale=900` 은 GitHub README 본문 너비에 맞춘 값입니다. 이보다 키우면 용량만 늘고 화면에서는 똑같이 보입니다.

**원본 mp4 를 저장소에 커밋하지 마십시오.** `.gitignore` 가 루트의 `*.mp4` 를 거릅니다.

#### 왜 mp4 가 아니라 GIF 인가 — 확인한 사실

| 시도 | 결과 |
|---|---|
| README 에 `<video src="...">` | **태그째 삭제됨.** GitHub 렌더링 API 로 확인 |
| README 에 `<video><source ...></video>` | 마찬가지로 삭제됨 |
| 저장소의 mp4 파일 화면 열기 | 재생기 없이 `View raw` 링크만 표시 |
| GIF | **재생됨** |

README 안에서 움직이는 화면을 보여 주는 방법은 **GIF 뿐**입니다.

재생·정지가 되는 재생기가 꼭 필요하면, GitHub 웹 편집기에 mp4 를 **끌어다 놓아**
GitHub 이 직접 호스팅하게 하는 방법이 있습니다
(`github.com/user-attachments/...` 주소로 자동 변환, 무료 요금제 10MB 한도).
다만 그 주소는 저장소 파일이 아니어서 `git clone` 으로 따라오지 않습니다.

### 서식이 바뀌었을 때

2026년 7월에 한 번 바뀐 적이 있습니다. 또 바뀌면:

1. 새 양식 `.hwpx` 를 `templates/jbe-press-release-form.hwpx` 로 교체
2. `scripts/make_hwpx.py` 의 자리표시 문자열(`PH_TITLE` 등) 확인
3. `python make_hwpx.py --sample` 로 시험 생성 후 한글에서 확인
4. 부제 기준 재산출 (`collect_hwp.py`)
5. `docs/analysis-report.md` 9.1절에 변경 시점 기록

---

## 6. 버전 규칙

| 버전 | 언제 |
|---|---|
| `1.0.0` → `2.0.0` | 사용 방법이 바뀔 때 |
| `1.0.0` → `1.1.0` | 기준 갱신, 기능 추가 |
| `1.0.0` → `1.0.1` | 오탈자, 문서 보완 |

```
git tag -a v1.1.0 -m "2027년 기준 갱신"
git push origin v1.1.0
```

---

## 7. Custom GPT 갱신

기준이 바뀌면 GPT 의 지식 파일도 바꿔야 합니다.

1. ChatGPT → 내 GPT → 편집 → Knowledge
2. 바뀐 `references/*.md` 를 다시 올립니다.
3. `prompts/custom-gpt-instructions.md` 의 Instructions 도 바뀌었으면 함께 반영합니다.
4. 실제로 보도자료 하나를 만들어 보고 확인합니다.

> 저장소만 갱신하고 GPT 를 그대로 두면 **둘의 기준이 어긋납니다.**
> 갱신 작업은 항상 같이 하십시오.
