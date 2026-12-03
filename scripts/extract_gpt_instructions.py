#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""custom-gpt-instructions.md 의 코드블록만 뽑아 .txt 로 저장한다.

Custom GPT 의 Instructions 칸에 붙여 넣을 때, .md 는 앞뒤 설명이 붙어 있어
어디까지 복사할지 헷갈린다. 그래서 코드블록 안쪽만 담은 .txt 를 함께 둔다.

.md 를 고쳤으면 이것을 돌려 .txt 를 다시 뽑는다. 두 파일이 어긋나면
어느 쪽이 맞는지 알 수 없게 된다.

    python extract_gpt_instructions.py
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "prompts", "custom-gpt-instructions.md")
DST = os.path.join(ROOT, "prompts", "custom-gpt-instructions.txt")
LIMIT = 8000  # ChatGPT Instructions 칸 제한


def main() -> int:
    if not os.path.exists(SRC):
        print("원본이 없습니다: %s" % SRC)
        return 1
    text = io.open(SRC, encoding="utf-8").read()
    m = re.search(r"^```\n(.*?)\n```", text, re.S | re.M)
    if not m:
        print("코드블록을 찾지 못했습니다. ``` 로 감싼 지침 본문이 있어야 합니다.")
        return 1
    body = m.group(1)
    io.open(DST, "w", encoding="utf-8").write(body)

    print("뽑았습니다 → %s" % DST)
    print("  %d자 (제한 %d자)" % (len(body), LIMIT))
    if len(body) > LIMIT:
        print("  ⚠ 제한을 넘었습니다. 줄여야 붙여넣을 수 있습니다.")
        return 1
    print()
    print("붙여넣는 곳: ChatGPT > 내 GPT > 편집 > Configure > Instructions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
