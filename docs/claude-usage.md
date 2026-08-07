# Skill 사용법 — 고급 사용자용

**Custom GPT 와 다른 점: 완성된 `.hwpx` 파일을 바로 받습니다.**

| | Custom GPT | Skill |
|---|---|---|
| 준비 | 없음 | ZIP 받아 업로드 (코드 실행 필요) |
| 결과물 | 붙여넣을 텍스트 | **완성된 `.hwpx` 파일** |
| `○` 부호·요일 | GPT 가 붙여서 출력 | 스크립트가 자동 처리 |
| 기계 검수 | 없음 | 있음 |
| 한글파일 읽기 | 어려움 | `.hwp` / `.hwpx` 됨 |

---

## 1. 설치

**56초짜리 영상 그대로 따라 하시면 됩니다.** 소리는 없습니다.

![Skill 설치 과정](https://raw.githubusercontent.com/kain9012-bit/jbe-press-release-assistant/main/docs/media/skill-install.gif)

### 설치 방법 (Claude 데스크톱 앱)

1. **먼저 코드 실행을 켭니다.** Skill 은 코드 실행이 켜져 있어야 동작합니다.
   `설정 > 기능` → **코드 실행 및 파일 생성** 켜기

2. 아래 파일을 내려받습니다.

   📥 **[jbe-press-release.zip 내려받기](https://github.com/kain9012-bit/jbe-press-release-assistant/raw/main/jbe-press-release.zip)**

3. 입력창 왼쪽 **`+`** → **`스킬`** → **`스킬 관리`**

4. 스킬 창 오른쪽 위 **`추가 ▾`** → **`스킬 업로드`**

5. **`jbe-press-release.zip`** 을 끌어다 놓습니다. 압축을 풀지 마십시오.

6. **보안 검사 1~2분** 을 기다립니다.
   `jbe-press-release을(를) 업로드했습니다` 알림이 뜨면 끝입니다.

7. 새 대화에서 **`/jbe-press-release`** 로 부릅니다.

> 웹 브라우저의 Claude 는 메뉴 이름이 다릅니다.
> `Customize > Skills` → `+` → `+ Create skill` → `Upload a skill`

> 잘 안 되면 `설정 > 기능` 에서 코드 실행이 켜져 있는지 먼저 확인하십시오.
> 이 항목이 꺼져 있으면 스킬 메뉴 자체가 보이지 않거나 회색으로 표시됩니다.

> 검수 스크립트(`validate_press_release.py`)를 명령줄에서 직접 돌리려면
> 저장소도 함께 받아 두십시오. Skill 안에도 들어 있지만 경로를 찾기 번거롭습니다.

### 직접 폴더로 설치하려면

[installation.md](installation.md) 대로 저장소를 받아 압축을 풀고,
`SKILL.md` 가 있는 폴더를 등록하십시오.

- **Claude 데스크톱** — 설정에서 Skill 폴더를 추가합니다.
- **Claude Code** — 프로젝트의 `.claude/skills/` 아래에 폴더를 둡니다.

> Skill 지원 방식은 앱 버전에 따라 다릅니다.
> 등록 위치를 모르겠으면 해당 앱의 Skill 안내 문서를 확인하십시오.

### 3) 확인

```
보도자료 도우미 있어?
```

Skill 이 잡히면 전북교육청 보도자료 작성 절차를 안내합니다.

---

## 2. 사용

### 자료를 주고 요청합니다

파일을 첨부해도 되고, 붙여 넣어도 됩니다.

```
(계획서.hwp 첨부)
이걸로 보도자료 만들어 줘
```

한글파일은 `scripts/hwp_text.py` 로 읽으므로 `.hwp` `.hwpx` 모두 됩니다.

### 결과

**`.hwpx` 파일**을 받습니다. 파일명은 실제 관행대로 자동 지정됩니다.

```
260805-전북교육청, ‘서·논술형 평가 전문가’ 양성 박차.hwpx
```

한글에서 열면 서식(제목 24pt, 부제 14pt, 본문 휴먼명조 14pt, 표)이 그대로 적용되어 있습니다.

채팅에는 이것만 짧게 나옵니다.

```
행사·연수형 / 목표 590~820자 / 실제 742자

확인 필요
· 교육감 성명 — 인용문에 넣으려면 알려주세요

발언 초안 1건을 별도 표시했습니다.
```

---

## 3. 검수 돌리기

작성한 보도자료(AI 가 만든 것이든 직접 쓴 것이든)를 점검합니다.

```
cd C:\work\jbe-press-release-assistant\scripts
python validate_press_release.py "260805-보도자료.hwpx"
```

잡아내는 것:

```
✗ 리드문 시작       약칭으로 시작합니다. 첫 등장은 '전북특별자치도교육청' 여야 합니다
✗ 날짜·요일 불일치   8월 11일(수) → 2026년 기준 실제 화요일
✗ 금지 표현         전라북도교육청(2024.1 폐기)
⚠ 부제 길이         44자 — 권장 38~43자
⚠ 개인정보 의심      휴대전화 번호 1건
```

자세한 내용은 [scripts/README.md](../scripts/README.md) 를 보십시오.

---

## 4. 한글파일에서 글자만 뽑기

계획서든 보도자료든, 어떤 한글파일이든 텍스트를 뽑을 수 있습니다.

```
python hwp_text.py "C:\work\계획서.hwp"
python hwp_text.py "C:\work\보도자료.hwpx" --json
```

`--json` 을 붙이면 제목·부제·배포일·본문을 구조화해 보여 줍니다.

---

## 5. Skill 이 하는 일 (내부 동작)

궁금하실 때만 보십시오.

```
1단계  입력자료에서 목적·일시·장소·대상·수치·발언·문의처를 뽑고
       빠진 항목을 정리한다
2단계  references/press-release-types.md 로 13개 유형 중 하나를 판별
3단계  반드시 포함 / 권장 / 생략 가능 / 확인 필요 로 내용을 나눈다
4단계  references/length-standards.md 에서 그 유형의 목표 분량만 읽는다
5단계  templates/{유형}-release.md 구성에 맞춰 초안 작성
       인용문이 필요하면 quotation-guide.md 를 반드시 먼저 읽는다
6단계  quality-checklist.md 로 검수 + validate_press_release.py 실행
7단계  make_hwpx.py 로 .hwpx 파일 생성
```

**참고문서를 매번 전부 읽지 않습니다.** 필요한 것만 골라 읽습니다.
그래서 Custom GPT 보다 정확하고 빠릅니다.

---

## 6. Skill 없이 Claude 를 쓸 때

프로젝트 지침만으로도 쓸 수 있습니다.
[prompts/claude-project-instructions.md](../prompts/claude-project-instructions.md) 참조.

다만 **코드 실행이 되는 환경에서만 hwpx 파일이 만들어집니다.**
웹 브라우저의 Claude 는 대체로 안 되므로 붙여넣기 텍스트로 나옵니다.

---

## ⚠ 주의

- 입력 자료에서 **개인정보를 먼저 지우십시오.** (README 참조)
- AI 가 만든 문장은 **기관의 공식 발표가 아닙니다.**
- 인용문은 발언자 확인 없이 쓰지 마십시오.
- 발행 전 담당자 검토는 생략할 수 없습니다.
