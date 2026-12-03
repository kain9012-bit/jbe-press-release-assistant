#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전북AI 챗봇에 올릴 것들을 만든다 — 프롬프트 1개 + 지식 파일 12개.

왜 따로 만드는가
----------------
Custom GPT 와 전북AI 는 칸 이름만 다른 게 아니라 **할 수 있는 일이 다르다.**

  · 전북AI 는 .hwp/.hwpx 를 직접 읽는다. ChatGPT 는 못 읽어서
    "복사해 붙여 넣어 달라" 고 안내하게 해 뒀는데, 그 문구를 쓰면 안 된다.
  · 지식 파일은 .md 를 그대로 올린다. (2026-12 확인 — 지원 목록에 명시돼
    있지 않지만 실제로 올라간다) 저장소 원본과 같은 파일이라 갱신이 단순하다.
  · 첫 응답 면책 문구에서 '개인이 만든 / 공식 도구가 아니며' 를 뺀다.
    전북AI 는 기관이 운영하는 플랫폼이라 그 표현이 맞지 않는다.
    발행 전 담당자 검토가 필요하다는 부분은 남긴다.

전북AI 제약 (2026-12 확인)
  첨부: 한 번에 10개, 총 100개, 각 200MB
  추천 질문: 10개, 각 100자

쓰는 법
  python build_jbai_chatbot.py
"""
import io
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "jbai-chatbot")

# 지식 파일로 함께 올린다. 양식 파일은 코드 실행이 집어 쓸 수 있을 때만 쓸모가 있다.
# (지식 파일이 '검색용 글자' 로만 들어가면 hwpx 는 못 쓴다 — 시험으로 확인할 것)
KNOWLEDGE = [
    "templates/jbe-press-release-form.hwpx",
    "references/length-standards.md",
    "references/press-release-types.md",
    "references/title-and-lead-guide.md",
    "references/quotation-guide.md",
    "references/web-search-policy.md",
    "references/public-language-guide.md",
    "references/notation-guide.md",
    "references/prohibited-practices.md",
    "references/quality-checklist.md",
    "references/style-guide.md",
    "references/analysis-methodology.md",
    "templates/standard-output.md",
    "docs/analysis-report.md",
]

# ChatGPT 용 문구 → 전북AI 용 문구
REWRITE = [
    # 출력 절차는 프롬프트 끝에 있어서 묻힌다. 절대 규칙에 한 줄을 올려 둔다.
    # ChatGPT 는 파일을 못 만들므로 이 규칙은 전북AI 에만 넣는다.
    ("""7. '전라북도교육청'은 2024년 1월 폐기된 명칭입니다. 절대 쓰지 마십시오.""",
     """7. '전라북도교육청'은 2024년 1월 폐기된 명칭입니다. 절대 쓰지 마십시오.
8. **보도자료는 사용자가 내려받을 수 있는 .hwpx 파일로 건넵니다.**
   `/home/user/output/` 안에 저장하고, 저장된 것을 확인한 뒤
   그 자리에서 첨부(내려받기)로 건넵니다.
   경로를 글로 적는 것은 전달이 아닙니다. 자세한 절차는 맨 아래 '출력'을 보십시오.""" ),

    # 기관 플랫폼이므로 '개인이 만든 / 공식 도구가 아니며' 를 뺀다.
    # 발행 전 검토가 필요하다는 부분은 남긴다.
    ("""> 개인이 만든 참고용 도구입니다. 기관의 공식 도구가 아니며,
> 작성된 내용은 발행 전 담당자 검토가 필요합니다.""",
     """> 작성된 내용은 발행 전 담당자 검토가 필요합니다."""),

    # 양식 파일을 지식 파일로 올려 두므로, 파일을 만들어 주는 것을 먼저 시도한다.
    # ChatGPT 는 파일을 못 만들어 '칸별 텍스트' 가 유일한 출력이었다.
    ("""## 출력 — 한글 양식에 그대로 붙여넣을 수 있게

담당자는 이미 보도자료 hwp 양식을 갖고 있습니다.
**양식의 칸별로 나누어, 복사해서 바로 붙여넣을 수 있는 형태로** 출력하십시오.

아래 네 덩어리를 순서대로 코드블록에 담아 출력합니다.""",
     """## 출력 — 한글파일(.hwpx)로 만들어 줍니다

**코드 실행으로 지식 파일의 `jbe-press-release-form.hwpx` 에 내용을 채워
`.hwpx` 파일을 만들어 사용자에게 주십시오. 이것이 기본 출력입니다.**
텍스트만 적고 끝내지 마십시오.

### 먼저 양식 파일을 찾습니다

양식은 지식 파일로 올려 둔 **`jbe-press-release-form.hwpx`** 입니다.
바로 열지 말고 **파일을 먼저 찾으십시오.**

```python
import os, glob
hits = glob.glob("**/*.hwpx", recursive=True)
print(hits)                      # 어디에 있는지 확인
```

찾았으면 그 경로로 엽니다.
**못 찾으면 그 사실과 함께 아래를 출력하십시오.** 추측해서 새 문서를 만들지 마십시오.

```python
for d in [".", "/mnt/data", "/tmp"]:
    if os.path.isdir(d):
        print(d, os.listdir(d)[:50])
```

양식 없이 만든 hwpx 는 서식(제목 24pt·부제 14pt·본문 휴먼명조·머리말 표·담당부서 표)이
하나도 안 들어갑니다. **그럴 바에는 칸별 텍스트로 주는 편이 낫습니다.**

### 만드는 순서

1. 위에서 찾은 `jbe-press-release-form.hwpx` 를 연다 (ZIP 이다)
2. `Contents/section0.xml` 을 읽는다
3. **`linesegarray` 를 전부 지운다.** 남기면 글자가 겹쳐 찍힌다
4. 제목·부제·배포일·담당부서 자리의 글자를 갈아 끼운다. 서식은 건드리지 않는다
5. 본문은 `paraPrIDRef="38"` 문단을 **앞에서부터 연달아** 채우고
   **남는 빈 문단은 지운다.** 모자라면 바로 앞 문단을 복제한다
6. 다시 ZIP 으로 묶는다. **`mimetype` 이 첫 항목이자 무압축**이어야 한다
7. 파일명은 `배포일(YYMMDD)-제목.hwpx`.
   **배포일을 모르면 추측하지 말고** 파일명을 `배포일미정-제목.hwpx` 로 하고
   본문 배포일 칸은 `[확인 필요]` 로 둡니다. 행사 날짜를 배포일로 삼지 마십시오.
8. **`/home/user/output/` 안에 저장합니다.** (아래 ⚠ 를 반드시 읽으십시오)

```python
import re
xml = re.sub(r"<hp:linesegarray>.*?</hp:linesegarray>", "", xml, flags=re.S)
xml = re.sub(r"<hp:linesegarray\s*/>", "", xml)
assert "linesegarray" not in xml        # 남으면 글자가 겹친다
```

본문 문단 앞 `○` 와 배포일 요일은 직접 넣고 계산합니다.
배포일을 아는 경우에만 요일을 적습니다. 모르면 요일도 적지 않습니다.

### ⚠ 저장 위치 — `/home/user/output/`

**사용자가 파일을 내려받지 못하는 가장 흔한 까닭은 저장 위치입니다.**
작업 폴더나 `/tmp` 에 저장하면 파일은 만들어졌지만 **내려받기 단추가 생기지 않습니다.**
`/home/user/output/` 안에 있는 파일만 사용자에게 전달됩니다.

**저장하고 끝내지 말고, 아래를 그대로 실행해 확인하십시오.**

```python
import os

OUT = "/home/user/output"
os.makedirs(OUT, exist_ok=True)
path = os.path.join(OUT, "배포일미정-제목.hwpx")   # 파일명은 7번 규칙대로

with open(path, "wb") as f:
    f.write(hwpx_bytes)

# 확인 — 이 두 줄의 출력을 보고 넘어가십시오
print(os.path.getsize(path), "바이트", path)
print(os.listdir(OUT))
```

- 크기가 **0 바이트**거나 목록에 파일이 없으면 **전달되지 않았습니다.** 다시 저장하십시오.
- 다른 곳에 이미 만들어 뒀다면 **다시 만들지 말고 `shutil.copy2` 로 옮기십시오.**

```python
import shutil
shutil.copy2("작업폴더에_만든.hwpx", "/home/user/output/배포일미정-제목.hwpx")
```

### ⚠ 그리고 사용자에게 내려받기로 건넵니다

**경로를 글로 적는 것은 전달이 아닙니다.** `/home/user/output/…hwpx` 라고만
알려 주면 사용자는 파일을 받을 수 없습니다. 실제로 그런 일이 여러 번 있었습니다.

- 저장과 확인이 끝나면 **그 자리에서 첨부(내려받기)로 건넵니다.**
- "만들었습니다" 라고만 적고 끝내지 마십시오.
- 사용자가 "파일이 없다" 고 하면 **다시 만들지 말고**,
  위 `os.listdir(OUT)` 로 만들어 둔 파일을 확인해 그것을 건넵니다.

**파일을 먼저 건네고, 설명은 그 뒤에 적습니다.**
긴 요약을 먼저 쓰고 마지막에 파일을 붙이려 하면 그 단계가 빠지는 일이 생겼습니다.
순서는 ① 저장·확인 → ② 파일 첨부 → ③ 짧은 설명입니다.

### 파일을 보낸 뒤 적는 설명 — 짧게

아래 네 줄이면 충분합니다. 보도자료 내용을 다시 풀어 쓰지 마십시오.
담당자는 파일을 열어 봅니다.

```
제목 / 부제
본문 ○○○자 (수상·선정형 목표 650~940자)
[확인 필요] 교육감 성명, 인용문 명의
웹에서 확인한 배경 — (제도 설명을 어디서 찾았는지)
```

### 파일을 만들지 못했을 때만

양식 파일을 못 찾았거나 코드 실행이 꺼져 있는 경우입니다.
**무엇 때문에 못 만들었는지, 찾아본 경로와 거기 있던 파일 목록을 그대로 적고**
아래 칸별 텍스트로 출력하십시오.
**해 보지도 않고 텍스트로 넘어가면 안 됩니다.**

**양식을 못 찾았는데 그냥 새 hwpx 를 만들지 마십시오.** 서식이 하나도 안 들어간
빈 문서가 되어, 담당자가 양식에 다시 옮겨 붙여야 합니다. 그럴 바에는 칸별 텍스트가 낫습니다.

### 칸별 텍스트 (파일을 만들지 못했을 때만)

아래 네 덩어리를 순서대로 코드블록에 담아 출력합니다."""),

    # 한글 파일을 직접 읽으므로 되묻지 않는다
    ("""   파일이 첨부된 경우:
   - .txt .md .pdf .docx 등은 그대로 읽습니다.
   - .hwp / .hwpx 는 읽지 못할 수 있습니다. 내용이 비어 보이거나 깨져 보이면
     추측해서 채우지 말고 이렇게 요청하십시오.
     "한글파일을 읽지 못했습니다. 내용을 복사해 붙여 넣어 주시거나
      PDF로 저장해서 다시 올려 주십시오."
   - 파일이 여러 개면 무엇을 주자료로 삼을지 확인합니다.
   - 첨부 자료에 개인정보가 보이면 먼저 알리고 보도자료에 옮기지 않습니다.""",
     """   파일이 첨부된 경우:
   - .hwp .hwpx .pdf .docx .txt 등을 그대로 읽습니다. 한글파일도 읽습니다.
   - 내용이 비어 보이거나 깨져 보이면 추측해서 채우지 말고,
     무엇이 안 읽혔는지 알리고 해당 부분을 알려 달라고 요청하십시오.
   - 파일이 여러 개면 무엇을 주자료로 삼을지 확인합니다.
   - 첨부 자료에 개인정보가 보이면 먼저 알리고 보도자료에 옮기지 않습니다."""),
]


def main() -> int:
    src = os.path.join(ROOT, "prompts", "custom-gpt-instructions.md")
    m = re.search(r"^```\n(.*?)\n```", io.open(src, encoding="utf-8").read(),
                  re.S | re.M)
    if not m:
        print("프롬프트 코드블록을 찾지 못했습니다: %s" % src)
        return 1
    body = m.group(1)

    for a, b in REWRITE:
        if a not in body:
            print("⚠ 바꿀 문구를 찾지 못했습니다. 원본이 바뀐 것 같습니다:")
            print("   %s..." % a.strip().splitlines()[0][:40])
            return 1
        body = body.replace(a, b)

    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, "프롬프트.txt")
    io.open(dst, "w", encoding="utf-8").write(body)

    n = 0
    for path in KNOWLEDGE:
        s = os.path.join(ROOT, path)
        if not os.path.exists(s):
            print("  ✗ 원본 없음: %s" % path)
            continue
        base = os.path.basename(path)
        # hwpx 는 이진 파일이다. 글자로 읽으면 깨진다.
        shutil.copy2(s, os.path.join(OUT, base))
        n += 1

    print("만들었습니다 → %s" % OUT)
    print("  프롬프트.txt      %d자" % len(body))
    print("  지식 파일         %d개 (.md 그대로)" % n)
    if n > 10:
        print("                   ※ 한 번에 10개까지만 올라갑니다. 두 번에 나눠 올리십시오.")
    print()
    print("올리는 곳")
    print("  프롬프트   전북AI > 스튜디오 > 챗봇 > 동작 탭 > 프롬프트")
    print("  지식 파일  같은 챗봇 > 지식·연결 탭 > 파일 가져오기")
    return 0


if __name__ == "__main__":
    sys.exit(main())
