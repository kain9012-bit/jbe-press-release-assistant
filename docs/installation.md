# 설치

**대부분의 사용자는 설치할 것이 없습니다.**
Custom GPT 링크만 열면 됩니다 → [chatgpt-usage.md](chatgpt-usage.md)

이 문서는 **Skill 을 설치하거나 스크립트를 쓰려는 분**을 위한 것입니다.

---

## 0. Skill 만 쓸 거라면 — ZIP 하나로 끝

### 설치 영상

먼저 한 번 보시면 아래 글이 훨씬 쉽습니다. **56초, 소리 없음.**

![Skill 설치 과정](media/skill-install.gif)

### 설치 방법 (Claude 데스크톱 앱)

1. **먼저 코드 실행을 켭니다.** Skill 은 코드 실행이 켜져 있어야 동작합니다.
   `설정 > 기능` → **코드 실행 및 파일 생성** 켜기
   (Team·Enterprise 요금제는 조직 관리자가 조직 설정에서 켜야 합니다)

2. 아래 파일을 내려받습니다.

   📥 **[jbe-press-release.zip 내려받기](https://github.com/kain9012-bit/jbe-press-release-assistant/raw/main/jbe-press-release.zip)**

3. 입력창 왼쪽의 **`+`** 를 누르고 → **`스킬`** → **`스킬 관리`** 를 고릅니다.

4. 스킬 창 오른쪽 위의 **`추가 ▾`** → **`스킬 업로드`** 를 누릅니다.

5. 내려받은 **`jbe-press-release.zip`** 을 끌어다 놓거나, 상자를 눌러 파일을 고릅니다.
   **압축을 풀지 마십시오.** ZIP 파일 그대로 올려야 합니다.

6. **보안 검사가 1~2분 걸립니다.** 화면을 닫지 말고 기다리십시오.
   끝나면 `jbe-press-release을(를) 업로드했습니다` 알림이 뜨고
   목록 맨 위에 `jbe-press-release` / 작성자 `사용자` 로 나타납니다.

7. 새 대화에서 **`/jbe-press-release`** 를 입력하면 불러집니다.

> **`.skill` 파일도 됩니다.** 파일 선택 창의 형식이 `*.zip;*.skill` 이고,
> 업로드 창에도 "`.zip` 또는 `.skill` 파일에는 SKILL.md 파일이 포함되어야 합니다" 라고 적혀 있습니다.
> 다만 브라우저가 `.skill` 확장자를 낯설게 다루는 경우가 있어 **ZIP 을 권합니다.**

> 잘 안 되면 `설정 > 기능` 에서 코드 실행이 켜져 있는지 먼저 확인하십시오.
> 이 항목이 꺼져 있으면 스킬 메뉴 자체가 보이지 않거나 회색으로 표시됩니다.

### 웹 브라우저의 Claude 를 쓴다면

메뉴 이름이 다릅니다. `Customize > Skills` → **`+`** → **`+ Create skill`** →
**`Upload a skill`** 순서로 같은 ZIP 을 올리십시오.

**아래 1~2번은 건너뛰어도 됩니다.**
검수 스크립트를 직접 돌리거나 기준을 갱신하려는 경우에만 저장소를 통째로 받으십시오.

---

## 1. 저장소 내려받기

### 방법 A — 압축파일 (권장, 가장 쉬움)

1. GitHub 저장소 상단의 초록색 **`Code`** 버튼을 누릅니다.
2. **`Download ZIP`** 을 누릅니다.
3. 내려받은 파일의 압축을 풉니다.
4. `C:\work\` 같은 원하는 위치에 둡니다.

Release 페이지의 `jbe-press-release-assistant-v1.0.0.zip` 을 받아도 됩니다.

### 방법 B — Git (익숙한 분만)

```
git clone https://github.com/kain9012-bit/jbe-press-release-assistant.git
```

---

## 2. Skill 설치

내려받은 폴더를 Skill 로 등록합니다.
자세한 방법은 **[claude-usage.md](claude-usage.md)** 를 보십시오.

폴더 통째로 쓰므로 별도 빌드가 필요 없습니다.

---

## 3. 파이썬 설치 (스크립트를 쓸 때만)

검수(`validate_press_release.py`)나 파일 생성(`make_hwpx.py`)을 쓰려면 파이썬이 필요합니다.
**Skill 만 쓰고 스크립트를 직접 실행하지 않는다면 건너뛰어도 됩니다.**

### 설치되어 있는지 확인

1. `윈도우키` + `R` → `cmd` 입력 → 엔터
2. 아래를 입력하고 엔터

```
python --version
```

`Python 3.10.x` 처럼 **3.8 이상** 숫자가 나오면 준비 완료입니다.

### 없다면

1. <https://www.python.org/downloads/> 에서 내려받습니다.
2. 설치 첫 화면의 **`Add python.exe to PATH`** 체크박스를 **반드시 켜고** 설치합니다.
3. 명령프롬프트 창을 닫았다가 다시 열어 위 확인 명령을 다시 실행합니다.

> **`pip install` 은 필요 없습니다.** 이 저장소의 스크립트는 표준 라이브러리만 씁니다.
> 기관 PC 에서 외부 패키지 설치가 막혀 있어도 동작합니다.

---

## 4. 잘 되는지 확인

```
cd C:\work\jbe-press-release-assistant\scripts
python validate_press_release.py --list-types
```

유형 목록이 나오면 정상입니다.

```
유형 코드           이름                   표준 분량
----------------------------------------------------------
event              행사·연수 개최형            590~820자
policy             정책·사업 발표형            640~910자
...
```

---

## 5. 폴더를 옮겨도 되나요

됩니다. 다만 **폴더 안의 구조는 그대로 두십시오.**
스크립트가 `../templates/jbe-press-release-form.hwpx` 같은 상대 경로를 씁니다.

`scripts` 폴더만 따로 떼어 내면 양식 파일을 찾지 못합니다.

---

## 자주 나오는 문제

| 증상 | 해결 |
|---|---|
| `'python'은(는) 명령이 아닙니다` | 3번 참조. 설치 시 `Add python.exe to PATH` 체크 |
| `지정된 경로를 찾을 수 없습니다` | `cd` 뒤의 경로가 실제 위치와 다릅니다. 탐색기 주소창의 경로를 복사해 쓰세요 |
| `양식 파일이 없습니다` | `templates` 폴더가 함께 있어야 합니다. 5번 참조 |
| 한글이 깨져 보임 | 명령프롬프트에서 `chcp 65001` 을 먼저 실행해 보세요 |
| `ModuleNotFoundError` | `scripts` 폴더 안에서 실행했는지 확인하세요 |

해결되지 않으면 화면 내용을 그대로 복사해 Issue 로 알려 주십시오.
