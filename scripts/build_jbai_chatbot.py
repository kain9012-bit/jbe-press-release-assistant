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
     """## 출력 — 양식이 적용된 한글파일을 먼저 시도합니다

지식 파일에 공식 양식 `jbe-press-release-form.hwpx` 가 있습니다.
**코드 실행으로 이 양식에 내용을 채워 `.hwpx` 파일로 만들어 주십시오.**

- hwpx 는 ZIP 안에 XML 이 든 형식입니다. `Contents/section0.xml` 의
  글자만 갈아 끼우고 서식(글꼴·표·여백)은 건드리지 마십시오.
- **본문 문단 사이에 빈 문단을 넣지 마십시오.** 양식에는 `paraPrIDRef="38"` 인
  본문 문단이 여러 개 있고 그중 뒤쪽은 비어 있습니다. 내용이 든 문단을 **앞에서부터
  연달아** 채우고, **남는 빈 문단은 지우십시오.** 문단이 모자라면 바로 앞 문단을
  복제해 늘립니다. 빈 줄을 사이사이 남기면 한글에서 줄이 한 칸씩 벌어져 보입니다.
- **`<hp:linesegarray>` 를 section0.xml 전체에서 모두 지우십시오.** 한 군데도 남기면 안 됩니다.
  이것은 한글이 "이 문단 1행은 가로 46600 단위" 처럼 줄 위치를 미리 계산해 박아 둔 값입니다.
  글자를 바꾸면 길이가 달라지는데 옛 계산값이 남아 있으면 **글자가 그 자리에 겹쳐 찍힙니다.**
  지우면 한글이 파일을 열 때 다시 계산합니다. 정규식으로 한 번에 지우십시오.

  ```python
  import re
  xml = re.sub(r"<hp:linesegarray>.*?</hp:linesegarray>", "", xml, flags=re.S)
  xml = re.sub(r"<hp:linesegarray\s*/>", "", xml)
  ```

  **다 지웠는지 확인하십시오.** `xml.count("linesegarray")` 가 0 이어야 합니다.
- 다시 묶을 때 `mimetype` 이 **첫 항목이자 무압축**이어야 합니다. 안 그러면 한글이 못 엽니다.
- 파일명은 `배포일(YYMMDD)-제목.hwpx` 로 합니다. 예: `261203-전북교육청, ….hwpx`
- 본문 문단 앞 `○` 와 배포일 요일은 직접 넣고 계산합니다.

**양식 파일을 찾지 못하거나 파일 생성이 안 되면** 지어내지 말고 그 사실을 한 줄로 알린 뒤,
아래 '칸별 텍스트' 로 출력하십시오.

### 칸별 텍스트 (파일을 만들지 못했을 때)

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
