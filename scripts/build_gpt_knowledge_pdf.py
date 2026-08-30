#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Custom GPT 에 올릴 지식 파일 10개를 PDF 로 만든다.

왜 PDF 인가
-----------
ChatGPT 의 Knowledge 는 .md 도 받지만, 담당자가 내용을 눈으로 확인하고
결재·공유하기에는 PDF 가 편하다. 이 스크립트는 저장소의 원본 .md 를
그대로 변환하므로 **PDF 와 저장소 내용이 어긋날 일이 없다.**

기준 문서(references/*.md)를 고쳤으면 이 스크립트를 다시 돌린 뒤
Custom GPT 의 Knowledge 파일도 새로 올려야 한다.

필요한 것
---------
pandoc 과 xelatex, 그리고 한글 폰트(Noto Sans CJK KR).

  Ubuntu/Debian
    sudo apt install pandoc texlive-xetex fonts-noto-cjk
  Windows
    https://pandoc.org/installing.html  와  https://miktex.org/
    (한글 폰트는 윈도우에 이미 있으므로 --font "맑은 고딕" 으로 바꿔 쓴다)
  macOS
    brew install pandoc && brew install --cask mactex

쓰는 법
-------
  python build_gpt_knowledge_pdf.py
  python build_gpt_knowledge_pdf.py --font "맑은 고딕" --mono "D2Coding"
  python build_gpt_knowledge_pdf.py --outdir ../gpt-knowledge-pdf
"""

import argparse
import io
import os
import shutil
import subprocess
import tempfile
import sys

# (순번, 저장소 경로, PDF 파일명, 이 문서를 왜 올리는가)
KNOWLEDGE = [
    ("01", "references/length-standards.md",      "01-분량기준.pdf",
     "유형별 분량표 — 가장 중요"),
    ("02", "references/press-release-types.md",   "02-유형판별.pdf",
     "13개 유형 판별 + 유형별 필수 요소"),
    ("03", "references/title-and-lead-guide.md",  "03-제목과리드문.pdf",
     "제목·부제·리드문 작성 기준"),
    ("04", "references/quotation-guide.md",       "04-인용문.pdf",
     "인용문 처리 — 사실 창작 방지의 핵심"),
    ("05", "references/notation-guide.md",        "05-표기법.pdf",
     "기관명·날짜·숫자 표기"),
    ("06", "references/prohibited-practices.md",  "06-금지사항.pdf",
     "쓰면 안 되는 표현과 행위"),
    ("07", "references/quality-checklist.md",     "07-검수목록.pdf",
     "출력 전 점검 항목"),
    ("08", "templates/standard-output.md",        "08-출력형식.pdf",
     "한글 양식 칸별 출력 형식"),
    ("09", "references/public-language-guide.md", "09-공공언어기준.pdf",
     "국립국어원 공문서등 평가 대비 — 실측으로 추린 규칙"),
    ("10", "docs/analysis-report.md",             "10-분석근거.pdf",
     "모든 수치의 근거 — 사용자가 근거를 물었을 때"),
]

# 한글 글꼴(Noto Sans CJK KR)에 없는 글자를 PDF 에서만 바꿔 쓴다.
#
# 저장소의 .md 원본은 건드리지 않는다. 원본은 GitHub 웹 글꼴에서 잘 보이고,
# 검수 스크립트도 ✗ 를 그대로 출력하므로 원본을 바꾸면 오히려 어긋난다.
# 바꾸지 않으면 PDF 에서 그 자리가 빈칸으로 나온다.
#
# 글꼴을 바꿔 쓸 때(--font) 이 표가 맞지 않을 수 있다. 변환 뒤 경고가 뜨면
# 그 글자를 여기에 추가하면 된다.
GLYPH_FALLBACK = {
    "✗": "×",   # ✗ → ×   (오류 표시)
    "↳": "└",   # ↳ → └   (표 안의 하위 항목 표시)
    "✘": "×",   # ✘ → ×
    "✔": "✓",   # ✔ → ✓
}

FOLDER_README = """# Custom GPT 지식 파일 (PDF)

전북교육청 보도자료 도우미 GPT 의 **Knowledge** 칸에 올리는 파일 10개입니다.

> 이 PDF 들은 저장소의 `.md` 원본을 그대로 변환한 것입니다.
> 내용을 고칠 때는 **PDF 가 아니라 원본 `.md` 를 고치고** 다시 만드십시오.
>
> ```
> cd scripts
> python build_gpt_knowledge_pdf.py
> ```

## 올릴 파일

| 파일 | 무엇 |
|---|---|
{table}

## 올리는 방법

1. ChatGPT → 내 GPT → 해당 GPT → **편집**
2. **Configure** 탭 → **Knowledge**
3. **Upload files** → 위 10개를 모두 선택해 올립니다
4. 기존 파일이 있으면 **먼저 지우고** 올리십시오. 옛 기준이 섞이면 안 됩니다

## 함께 확인할 것

- `Web Browsing` 은 **꺼 두십시오.** 켜 두면 다른 기관 보도자료를 검색해 와
  전북교육청 형식이 흐려집니다.
- 기준을 갱신했다면 `prompts/custom-gpt-instructions.md` 의 Instructions 도
  함께 바꿔야 합니다. 하나만 바꾸면 둘의 기준이 어긋납니다.
- 갱신 뒤에는 `docs/custom-gpt-setup.md` 9번의 시험을 다시 하십시오.

## 올리지 않는 것

| | 왜 |
|---|---|
| `scripts/*.py` | GPT 는 스크립트를 실행하지 않습니다 |
| `templates/*.hwpx` | GPT 는 파일을 만들지 않습니다 |
| `data/*.csv` | 용량이 크고 GPT 가 쓸 일이 없습니다 |
| `templates/*-release.md` (유형별) | 파일 수 제한에 맞추려고 뺐습니다.<br>자주 쓰는 유형이 있으면 2~3개만 추가하십시오 |
"""


def check_tools(engine):
    missing = [t for t in ("pandoc", engine) if shutil.which(t) is None]
    if missing:
        print("아래 프로그램이 없습니다: %s" % ", ".join(missing))
        print()
        print("  Ubuntu/Debian : sudo apt install pandoc texlive-xetex fonts-noto-cjk")
        print("  Windows       : pandoc.org/installing.html 와 miktex.org")
        print("  macOS         : brew install pandoc && brew install --cask mactex")
        return False
    return True


def prepare(src_path, tmpdir):
    """원본을 건드리지 않고, 글꼴에 없는 글자만 바꾼 임시본을 만든다."""
    text = io.open(src_path, encoding="utf-8").read()
    swapped = {}
    for bad, good in GLYPH_FALLBACK.items():
        n = text.count(bad)
        if n:
            text = text.replace(bad, good)
            swapped[bad] = (good, n)

    tmp_path = os.path.join(tmpdir, os.path.basename(src_path))
    with io.open(tmp_path, "w", encoding="utf-8") as f:
        f.write(text)
    return tmp_path, swapped


def convert(root, src, dst, font, mono, engine, tmpdir):
    src_path = os.path.join(root, src)
    if not os.path.exists(src_path):
        return "원본 없음: %s" % src, {}

    src_path, swapped = prepare(src_path, tmpdir)

    cmd = [
        "pandoc", src_path, "-o", dst,
        "--pdf-engine=" + engine,
        "-V", "mainfont=" + font,
        "-V", "sansfont=" + font,
        "-V", "monofont=" + mono,
        "-V", "geometry:a4paper,margin=2.2cm",
        "-V", "fontsize=10pt",
        "-V", "colorlinks=true",
        "-V", "linkcolor=black",
        "-V", "urlcolor=black",
        "-M", "lang=ko",
        "--wrap=preserve",
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        tail = (p.stderr or p.stdout).strip().splitlines()
        return "변환 실패:\n    " + "\n    ".join(tail[-6:]), swapped

    # 글꼴에 없는 글자가 남아 있으면 빈칸으로 나온다. 조용히 넘기지 않는다.
    missing = sorted({
        line.split("There is no ", 1)[1].split(" ", 1)[0]
        for line in (p.stderr or "").splitlines()
        if "Missing character" in line and "There is no " in line
    })
    if missing:
        return ("글꼴에 없는 글자가 있어 빈칸으로 나옵니다: %s\n"
                "      → 스크립트의 GLYPH_FALLBACK 에 추가하십시오."
                % " ".join(missing)), swapped
    return None, swapped


def main():
    ap = argparse.ArgumentParser(
        description="Custom GPT 지식 파일 10개를 PDF 로 만듭니다.")
    ap.add_argument("--outdir", default=None,
                    help="내보낼 폴더 (기본: 저장소의 gpt-knowledge-pdf)")
    ap.add_argument("--font", default="Noto Sans CJK KR",
                    help="본문 한글 글꼴 (윈도우는 '맑은 고딕')")
    ap.add_argument("--mono", default="Noto Sans Mono CJK KR",
                    help="코드블록 글꼴 (윈도우는 'D2Coding' 또는 '나눔고딕코딩')")
    ap.add_argument("--engine", default="xelatex", help="PDF 엔진")
    ap.add_argument("--only", default=None,
                    help="일부만 만들 때. 순번을 쉼표로 (예: --only 01,02,09)")
    args = ap.parse_args()

    todo = KNOWLEDGE
    if args.only:
        want = {s.strip().zfill(2) for s in args.only.split(",") if s.strip()}
        todo = [k for k in KNOWLEDGE if k[0] in want]
        unknown = want - {k[0] for k in KNOWLEDGE}
        if unknown:
            print("그런 순번이 없습니다: %s" % ", ".join(sorted(unknown)))
            return 1

    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, ".."))
    outdir = args.outdir or os.path.join(root, "gpt-knowledge-pdf")
    outdir = os.path.abspath(outdir)

    if not check_tools(args.engine):
        return 1

    os.makedirs(outdir, exist_ok=True)

    print("만드는 중 — 글꼴 %s" % args.font)
    print("한 파일에 20~30초쯤 걸립니다. 10개면 4~5분쯤 걸립니다.")
    print()

    tmpdir = tempfile.mkdtemp(prefix="gptpdf_")
    fails = 0
    all_swapped = {}
    try:
        for _no, src, name, why in todo:
            dst = os.path.join(outdir, name)
            err, swapped = convert(
                root, src, dst, args.font, args.mono, args.engine, tmpdir)
            all_swapped.update(swapped)
            if err:
                print("  ✗ %-22s %s" % (name, err))
                fails += 1
            else:
                print("  ✓ %-22s %5.0fKB   %s" % (
                    name, os.path.getsize(dst) / 1024, why))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    if all_swapped:
        print()
        print("  글꼴에 없어 PDF 에서만 바꾼 글자 (원본 .md 는 그대로입니다)")
        for bad, (good, n) in sorted(all_swapped.items()):
            print("    %s → %s   %d곳" % (bad, good, n))

    # 한 파일로 합친 판(지침.pdf) — 통째로 읽거나 인쇄할 때 쓴다
    try:
        from pypdf import PdfWriter
        w = PdfWriter()
        n_merged = 0
        for _no, _src, name, _why in KNOWLEDGE:
            f = os.path.join(outdir, name)
            if os.path.exists(f):
                w.append(f)
                n_merged += 1
        if n_merged == len(KNOWLEDGE):
            with open(os.path.join(outdir, "지침.pdf"), "wb") as fh:
                w.write(fh)
            print()
            print("  ✓ 지침.pdf              %d개를 한 파일로 합쳤습니다" % n_merged)
        else:
            print()
            print("  · 지침.pdf 는 만들지 않았습니다 (%d/%d 개만 있음)"
                  % (n_merged, len(KNOWLEDGE)))
    except ImportError:
        print()
        print("  · 지침.pdf 를 만들려면 pypdf 가 필요합니다 (pip install pypdf)")

    rows = "\n".join(
        "| `%s` | %s |" % (name, why) for _no, _src, name, why in KNOWLEDGE)
    with open(os.path.join(outdir, "README.md"), "w", encoding="utf-8") as f:
        f.write(FOLDER_README.format(table=rows))

    print()
    if fails:
        print("%d개 실패했습니다." % fails)
        return 1

    print("끝났습니다 → %s" % outdir)
    print()
    print("올리는 곳: ChatGPT > 내 GPT > 편집 > Configure > Knowledge")
    print("기존 파일이 있으면 먼저 지우고 올리십시오.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
