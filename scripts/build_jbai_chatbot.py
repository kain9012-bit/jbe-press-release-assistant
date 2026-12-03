#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전북AI 챗봇에 올릴 것들을 만든다 — 프롬프트 1개 + 지식 파일 12개.

왜 따로 만드는가
----------------
Custom GPT 와 전북AI 는 칸 이름만 다른 게 아니라 **할 수 있는 일이 다르다.**

  · 전북AI 는 .hwp/.hwpx 를 직접 읽는다. ChatGPT 는 못 읽어서
    "복사해 붙여 넣어 달라" 고 안내하게 해 뒀는데, 그 문구를 쓰면 안 된다.
  · 지식 파일 지원 목록에 .md 가 명시돼 있지 않다. .txt 로 바꿔 올린다.
    (확장자만 바뀌고 내용은 같다)
  · 프롬프트에서 지식 파일을 부를 때 확장자를 떼고 부른다.
    .md 로 적어 두면 올린 파일(.txt)과 이름이 어긋난다.

전북AI 제약 (2026-12 확인)
  첨부: 한 번에 10개, 총 100개, 각 200MB
  추천 질문: 10개, 각 100자

쓰는 법
  python build_jbai_chatbot.py
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "jbai-chatbot")

KNOWLEDGE = [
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

    # 지식 파일 이름에서 확장자를 뗀다 (.txt 로 올리므로)
    for path in KNOWLEDGE:
        name = os.path.basename(path)
        body = body.replace(name, name[:-3])

    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, "프롬프트.txt")
    io.open(dst, "w", encoding="utf-8").write(body)

    n = 0
    for path in KNOWLEDGE:
        s = os.path.join(ROOT, path)
        if not os.path.exists(s):
            print("  ✗ 원본 없음: %s" % path)
            continue
        base = os.path.basename(path)[:-3] + ".txt"
        io.open(os.path.join(OUT, base), "w", encoding="utf-8").write(
            io.open(s, encoding="utf-8").read())
        n += 1

    print("만들었습니다 → %s" % OUT)
    print("  프롬프트.txt      %d자" % len(body))
    print("  지식 파일         %d개 (.txt)" % n)
    if n > 10:
        print("                   ※ 한 번에 10개까지만 올라갑니다. 두 번에 나눠 올리십시오.")
    print()
    print("올리는 곳")
    print("  프롬프트   전북AI > 스튜디오 > 챗봇 > 동작 탭 > 프롬프트")
    print("  지식 파일  같은 챗봇 > 지식·연결 탭 > 파일 가져오기")
    return 0


if __name__ == "__main__":
    sys.exit(main())
