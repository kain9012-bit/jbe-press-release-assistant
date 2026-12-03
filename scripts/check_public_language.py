#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_public_language.py — 초안을 공공언어 기준 원자료와 대조한다.

무엇을 보는가
-------------
국립국어원 **공문서등 평가 기준** 원자료 세 가지를 그대로 싣고 대조한다.
요약한 목록이 아니라 원자료 전체를 쓴다.

  1. 2026년 8월 용이성 평가용 용어 목록        1,540개
  2. 『한눈에 알아보는 공공언어 바로 쓰기』(2022) 부록
       필수 개선 행정용어 100개 + 일본어 투 용어 50개
  3. 같은 책 둘째 마당 첨삭 사례                419건 (참고용 검색)

2026년 보도자료 배점
--------------------
  용이성  어려운 외국어·외국 문자 사용   50점   ← 가장 큼
  용이성  정책 용어 등 우리말 사용        10점
  정확성  어문규범·어법 오류              30점
  소통성  이해가능성·공공성               10점

**로마자를 그대로 두는 것이 가장 크게 깎인다.** AI 도 예외가 아니다.
용어 목록에 `AI → 인공 지능` 으로 올라 있다.

쓰는 법
-------
    python check_public_language.py 초안.txt
    python check_public_language.py 초안.hwpx
    python check_public_language.py --stdin < 초안.txt
    python check_public_language.py 초안.txt --all      # 낮은 순위까지 전부
    python check_public_language.py --find 거버넌스     # 용어 하나만 찾아보기

표준 라이브러리만 쓴다. 종료 코드: 고칠 것이 있으면 1.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "references", "public-language")

# 조사 — 한글은 낱말 경계가 없어서, 뒤 글자가 조사일 때만 낱말 끝으로 본다.
JOSA = set("은는이가을를의에도와과로으만부터까지서라며야여인일할한된적화")

# 풀어 쓰지 않는 것 — 우리말 이름이 없거나 풀면 뜻이 달라진다.
KEEP_ROMAN = {
    "HWP", "HWPX", "PDF", "XML", "HTML", "CSV", "JPG", "PNG", "ZIP", "URL",
    "EBS", "KBS", "MBC", "SBS", "JTBC", "NASA", "OECD", "UN", "WHO", "KT",
    "SK", "LG", "KAIST", "POSTECH", "TV", "CCTV", "LED", "USB", "QR",
    "K", "GS", "NGO", "IT",   # IT 는 목록에 있으나 사업명에 굳어 예외로 둔다
}


def load() -> Tuple[List[dict], dict, List[dict]]:
    def j(name):
        p = os.path.join(DATA, name)
        if not os.path.exists(p):
            print("자료 파일이 없습니다: %s" % p)
            print("references/public-language/ 에 terms.json, appendix.json,")
            print("cases.json 이 있어야 합니다.")
            sys.exit(2)
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return j("terms.json"), j("appendix.json"), j("cases.json")


def boundary_ok(text: str, i: int, j: int) -> bool:
    """앞 글자가 한글이면 낱말 안쪽이므로 건너뛴다.
    뒤 글자는 조사일 때만 낱말 끝으로 인정한다.
    '비전문가' 속 '비전' 같은 오탐을 막는다."""
    if i > 0 and "가" <= text[i - 1] <= "힣":
        return False
    if j < len(text):
        c = text[j]
        if "가" <= c <= "힣" and c not in JOSA:
            return False
    return True


def paired_spans(text: str):
    """`인공지능(AI)` 처럼 이미 병기된 자리를 찾아 그 구간을 돌려준다.

    병기는 올바른 표기다. 외국 문자 검사(scan_roman)가 이미 '그대로 두라' 고
    판정한 자리를, 어려운 말 검사(scan_terms)가 다시 잡아 '고쳐야 한다' 고
    세는 일이 있었다. 한 자리를 두 검사가 반대로 판정하면 안 된다."""
    spans = []
    for m in re.finditer(r"[가-힣]+\s?\(\s?([A-Za-z][A-Za-z0-9\-]{0,9})\s?\)", text):
        spans.append((m.start(1), m.end(1)))
    return spans


def scan_terms(text: str, terms, appendix) -> List[dict]:
    """용어 목록·부록과 대조한다."""
    out = []
    seen = set()
    paired = paired_spans(text)

    def add(word, alts, src, rank):
        if not word or len(word) < 2 or word in seen:
            return
        for m in re.finditer(re.escape(word), text):
            if not boundary_ok(text, m.start(), m.end()):
                continue
            # 이미 병기된 자리는 건너뛴다 — 외국 문자 검사가 '그대로 두라' 로 본 곳이다
            if any(a <= m.start() and m.end() <= b for a, b in paired):
                continue
            if True:
                seen.add(word)
                out.append({
                    "w": word,
                    "a": alts,
                    "src": src,
                    "rank": rank,
                    "ctx": text[max(0, m.start() - 16):m.end() + 14].replace("\n", " "),
                })
                return

    # 부록이 우선이다 — '필수 개선' 으로 지정된 것들이다.
    for e in appendix.get("admin100", []):
        add(e["w"], e["r"], "필수 개선 행정용어 100", 1)
    for e in appendix.get("japanese50", []):
        add(e["w"], e["r"], "일본어 투 용어 50", 1)
    for t in terms:
        alts = ", ".join(t.get("a", [])) or "—"
        add(t["w"], alts, "용이성 평가용 용어 목록", 2)
        for mis in t.get("m", []):
            add(mis, alts, "용이성 평가용 용어 목록(이표기)", 2)
    return out


ROMAN = re.compile(r"(?<![A-Za-z])[A-Za-z][A-Za-z0-9\-]{0,9}(?![A-Za-z])")


def scan_roman(text: str, where: str) -> List[dict]:
    """로마자(외국 문자) — 배점 50점짜리 항목이다."""
    out, seen = [], set()
    for m in ROMAN.finditer(text):
        w = m.group(0).rstrip("-")
        if not w or w.upper() in KEEP_ROMAN or w in seen:
            continue
        # 'K-에듀파인' 처럼 로마자 뒤에 붙임표와 한글이 이어지면 고유명사로 본다
        tail = text[m.end():m.end() + 2]
        if m.group(0).endswith("-") and tail and "가" <= tail[0] <= "힣":
            continue
        if len(w) == 1 and w.isdigit():
            continue
        # 바로 앞이 '한글(' 이면 병기다 — 본문 첫 등장에서는 허용된다.
        pre = text[max(0, m.start() - 12):m.start()]
        paired = bool(re.search(r"[가-힣]\s?\($", pre))
        seen.add(w)
        out.append({"w": w, "paired": paired, "where": where,
                    "ctx": text[max(0, m.start() - 16):m.end() + 12].replace("\n", " ")})
    return out


def split_doc(text: str) -> Dict[str, str]:
    """■ 제목 / ■ 부제 / ■ 본문 또는 제목: / 부제: / [본문] 형식을 가른다."""
    d = {"제목": "", "부제": "", "본문": text}
    m = re.search(r"[■□]?\s*제목\s*[:\n]\s*(.+)", text)
    if m:
        d["제목"] = m.group(1).strip()
    m = re.search(r"[■□]?\s*부제\s*[:\n]\s*(.+)", text)
    if m:
        d["부제"] = m.group(1).strip()
    m = re.search(r"(?:\[본문\]|[■□]\s*본문)\s*\n(.*?)(?=\n[■□]|\Z)", text, re.S)
    if m:
        d["본문"] = m.group(1).strip()
    return d


def read_input(path, use_stdin):
    """(전체 텍스트, 구조) 를 돌려준다. 구조를 못 가르면 두 번째는 None."""
    if use_stdin:
        t = sys.stdin.read()
        return t, None
    if path.lower().endswith((".hwp", ".hwpx")):
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import hwp_text
        d = hwp_text.parse_press_release(path)
        doc = {
            "제목": d.get("제목", "") or "",
            "부제": " ".join(d.get("부제", []) or []),
            "본문": "\n".join(d.get("본문", []) or []),
        }
        return "\n".join(v for v in doc.values() if v), doc
    with open(path, encoding="utf-8") as f:
        return f.read(), None


def main() -> int:
    ap = argparse.ArgumentParser(
        description="초안을 공공언어 기준 원자료와 대조합니다.")
    ap.add_argument("path", nargs="?", help="초안 파일 (.txt .md .hwp .hwpx)")
    ap.add_argument("--stdin", action="store_true", help="표준 입력으로 받기")
    ap.add_argument("--all", action="store_true",
                    help="용어 목록 적중까지 전부 보기 (기본은 필수 개선분만 자세히)")
    ap.add_argument("--find", help="용어 하나를 자료에서 찾아본다")
    args = ap.parse_args()

    terms, appendix, cases = load()

    if args.find:
        q = args.find
        print("‘%s’ 를 자료에서 찾습니다.\n" % q)
        for t in terms:
            if q in t["w"] or any(q in x for x in t.get("m", [])):
                print("  [용어 목록] %s → %s" % (t["w"], ", ".join(t.get("a", [])) or "—"))
        for k, label in (("admin100", "필수 개선 행정용어"), ("japanese50", "일본어 투")):
            for e in appendix.get(k, []):
                if q in e["w"]:
                    print("  [%s] %s → %s" % (label, e["w"], e["r"]))
        n = 0
        for c in cases:
            if q in c.get("w", "") or q in c.get("r", ""):
                n += 1
                if n <= 5:
                    print("  [첨삭 사례] %s → %s" % (c.get("w"), c.get("r")))
        if n > 5:
            print("  [첨삭 사례] 외 %d건" % (n - 5))
        return 0

    if not (args.path or args.stdin):
        ap.error("초안 파일을 주거나 --stdin 을 쓰십시오.")

    text, doc = read_input(args.path, args.stdin)
    if doc is None:
        doc = split_doc(text)

    print("=" * 62)
    print("공공언어 대조 결과")
    print("=" * 62)
    print("자료: 용어 목록 %d개 / 부록 %d개 / 첨삭 사례 %d건"
          % (len(terms),
             len(appendix.get("admin100", [])) + len(appendix.get("japanese50", [])),
             len(cases)))
    print("-" * 62)

    n_fix = 0

    # ── 1. 로마자 (용이성 50점) ──
    print("\n[1] 외국 문자 — 용이성 50점, 가장 크게 깎이는 항목\n")
    bad_head = []
    for where in ("제목", "부제"):
        if doc[where]:
            for r in scan_roman(doc[where], where):
                bad_head.append(r)
    body_roman = scan_roman(doc["본문"], "본문")

    if bad_head:
        for r in bad_head:
            print("  ✗ %-6s %-8s 우리말로 바꾸십시오. 제목·부제에는 로마자를 쓰지 않습니다."
                  % (r["where"], r["w"]))
            print("           …%s…" % r["ctx"].strip())
            n_fix += 1
    else:
        print("  ✓ 제목·부제에 로마자가 없습니다")

    unpaired = [r for r in body_roman if not r["paired"]]
    if unpaired:
        print()
        for r in unpaired:
            print("  ✗ 본문   %-8s 우리말로 쓰고, 꼭 필요하면 첫 등장에만 ‘우리말(%s)’ 로 병기하십시오."
                  % (r["w"], r["w"]))
            print("           …%s…" % r["ctx"].strip())
            n_fix += 1
    paired = [r for r in body_roman if r["paired"]]
    if paired:
        print()
        for r in paired:
            print("  · 본문   %-8s 병기 형태입니다. 첫 등장 한 번만이면 그대로 두십시오." % r["w"])

    # ── 2. 어려운 말·행정용어 ──
    hits = scan_terms(text, terms, appendix)
    must = [h for h in hits if h["rank"] == 1]
    opt = [h for h in hits if h["rank"] == 2]

    print("\n[2] 어려운 말 — 필수 개선 행정용어·일본어 투\n")
    if must:
        for h in must:
            print("  ✗ %-10s → %s" % (h["w"], h["a"]))
            print("      [%s]  …%s…" % (h["src"], h["ctx"].strip()))
            n_fix += 1
    else:
        print("  ✓ 없음")

    print("\n[3] 용어 목록 적중 — 우리말로 바꿀 수 있는지 살피십시오\n")
    if opt:
        show = opt if args.all else opt[:15]
        for h in show:
            print("  · %-12s → %s" % (h["w"], h["a"]))
        if not args.all and len(opt) > 15:
            print("  … 외 %d개. 전부 보려면 --all 을 붙이십시오." % (len(opt) - 15))
        print("\n  사업명·고유명사 안에 있으면 그대로 두고, 설명하는 문장에서만 바꿉니다.")
    else:
        print("  ✓ 없음")

    print("\n" + "-" * 62)
    if n_fix:
        print("반드시 고칠 것 %d건. 고친 뒤 다시 돌리십시오." % n_fix)
    else:
        print("반드시 고칠 것 없음. [3] 항목은 사람이 판단하십시오.")
    print("=" * 62)
    return 1 if n_fix else 0


if __name__ == "__main__":
    sys.exit(main())
