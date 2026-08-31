#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_skill.py — 저장소를 Skill 설치 파일(.skill)로 묶는다. (v1.0)

`.skill` 은 Skill 폴더를 압축한 것으로, 받는 사람이 파일 하나만 열면 설치된다.
기준 문서나 스크립트를 고쳤으면 이 스크립트를 다시 돌려 파일을 갱신한다.

────────────────────────────────────────────────────────────────
[실행]

    cd scripts
    python build_skill.py

  저장소 루트에 jbe-press-release.skill 이 만들어진다.

[담기는 것]
  SKILL.md · references/ · templates/ · 실행 스크립트 3개 ·
  근거 문서(analysis-report) · 사용법(claude-usage) · 예시 · LICENSE · NOTICE

[담지 않는 것]
  수집·분석 스크립트, 원자료 CSV, 배포 문서, prompts/
  → 기준을 갱신할 때만 쓰는 것들이라 평소 작성에는 필요 없다.
────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import zipfile

SKILL_NAME = "jbe-press-release"

INCLUDE_FILES = [
    "SKILL.md",
    "LICENSE",
    "NOTICE",
    "docs/analysis-report.md",
    "docs/claude-usage.md",
    "examples/README.md",
    "examples/input-example.md",
    "examples/output-example.md",
    "examples/sample-input.txt",
    "scripts/validate_press_release.py",
    "scripts/make_hwpx.py",
    "scripts/hwp_text.py",
    "scripts/check_public_language.py",
    "scripts/README.md",
]

INCLUDE_DIRS = [
    ("references", None),                 # 전부
    ("references/public-language", None),  # 공공언어 기준 원자료 3종
    ("templates", (".md", ".hwpx")),      # 확장자 제한
]


def read_version(root):
    """SKILL.md · CHANGELOG.md · README.md 세 곳의 버전을 읽어 견준다.

    둘이 어긋난 채로 배포하면 사용자가 어느 판을 쓰는지 알 수 없게 된다.
    실제로 .skill 파일과 저장소가 어긋난 적이 있어 검사를 넣었다."""
    import re
    skill = changelog = None
    try:
        t = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
        m = re.search(r"\*\*버전 (v[\d.]+)\*\*", t)
        skill = m.group(1) if m else None
    except OSError:
        pass
    try:
        t = open(os.path.join(root, "CHANGELOG.md"), encoding="utf-8").read()
        m = re.search(r"^## \[([\d.]+)\]", t, re.M)
        changelog = "v" + m.group(1) if m else None
    except OSError:
        pass
    readme = None
    try:
        t = open(os.path.join(root, "README.md"), encoding="utf-8").read()
        m = re.search(r"현재 \*\*(v[\d.]+)\*\*", t)
        readme = m.group(1) if m else None
    except OSError:
        pass
    return skill, changelog, readme


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, ".."))
    out = os.path.join(root, "%s.skill" % SKILL_NAME)

    missing = [f for f in INCLUDE_FILES if not os.path.exists(os.path.join(root, f))]
    if missing:
        print("아래 파일이 없습니다. 저장소 루트에서 실행했는지 확인하세요.")
        for m in missing:
            print("  -", m)
        return 1

    tmp = tempfile.mkdtemp(prefix="skillbuild_")
    stage = os.path.join(tmp, SKILL_NAME)
    os.makedirs(stage)

    n = 0
    for f in INCLUDE_FILES:
        dst = os.path.join(stage, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(root, f), dst)
        n += 1
    for d, exts in INCLUDE_DIRS:
        src_dir = os.path.join(root, d)
        if not os.path.isdir(src_dir):
            print("폴더가 없습니다: %s" % d)
            return 1
        for name in sorted(os.listdir(src_dir)):
            if exts and not name.endswith(exts):
                continue
            src = os.path.join(src_dir, name)
            if not os.path.isfile(src):
                continue
            dst = os.path.join(stage, d, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1

    zip_out = os.path.join(root, "%s.zip" % SKILL_NAME)
    for path in (out, zip_out):
        if os.path.exists(path):
            os.remove(path)
    with zipfile.ZipFile(zip_out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _dirs, files in os.walk(stage):
            for name in sorted(files):
                p = os.path.join(base, name)
                z.write(p, os.path.relpath(p, tmp))
    shutil.copy2(zip_out, out)          # 대화창 공유용 사본 (확장자만 다름)
    shutil.rmtree(tmp, ignore_errors=True)

    sv, cv, rv = read_version(root)
    found = {"SKILL.md": sv, "CHANGELOG.md": cv, "README.md": rv}
    vals = {v for v in found.values() if v}
    if len(vals) > 1:
        print("⚠ 버전이 어긋납니다. 셋을 맞춘 뒤 다시 만드십시오.")
        for k, v in found.items():
            print("    %-14s %s" % (k, v or "(못 찾음)"))
        print("  어긋난 채 배포하면 사용자가 자기가 쓰는 판을 알 수 없습니다.")
        print()
    elif sv:
        print("버전 %s  (SKILL.md · CHANGELOG.md · README.md 일치)" % sv)

    print("만들었습니다 (파일 %d개 / %.0fKB)" % (n, os.path.getsize(zip_out) / 1024))
    print("  %s   ← Claude 에 업로드해 설치할 때" % os.path.basename(zip_out))
    print("  %s ← 대화창으로 파일을 건넬 때" % os.path.basename(out))
    print()
    print("설치 방법: Customize > Skills > [+] > + Create skill > Upload a skill")
    print("           → %s 업로드" % os.path.basename(zip_out))
    print()
    print("GitHub 내려받기 주소:")
    print("  https://github.com/kain9012-bit/jbe-press-release-assistant/raw/main/%s.zip" % SKILL_NAME)
    return 0


if __name__ == "__main__":
    sys.exit(main())
