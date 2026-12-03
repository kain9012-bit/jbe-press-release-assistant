#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_hwpx.py — 전북교육청 보도자료 양식(.hwpx)에 내용을 채워 넣어 파일로 만든다. (v1.0)

`templates/jbe-press-release-form.hwpx` 의 서식(글꼴·크기·표·여백)을 그대로 두고
글자만 갈아 끼운다. 담당자는 결과 파일을 한글에서 열어 바로 쓰면 된다.

외부 라이브러리를 쓰지 않는다. 파이썬 표준 라이브러리만 필요하다.

────────────────────────────────────────────────────────────────
[사용법]

    python make_hwpx.py 작성내용.txt -o 보도자료.hwpx
    python make_hwpx.py 작성내용.json -o 보도자료.hwpx --json
    python make_hwpx.py --sample                # 입력 양식 예시 출력

[입력 파일 형식 — 작성내용.txt]

    배포일: 2026-08-05
    보도시점: 배포 즉시 가능
    사진: 3
    영상: 0
    제목: 전북교육청, 서·논술형 평가 전문가 양성 박차
    부제: 중고교 교사 대상 30차시 심화 연수 운영… 수업·평가 혁신 강화
    부서: 중등교육과
    과장: 김○○ | 063-000-0000
    담당: 이○○ | 063-000-0001
    장학사: 박○○ | 063-000-0002

    [본문]
    전북특별자치도교육청은 …… 양성한다.
    전북교육청은 …… 운영했다.
    ○○○ 중등교육과장은 “……”이라며 “……”고 말했다.

  · `[본문]` 아래 한 줄이 한 문단이다. (전북교육청 보도자료는 한 문단 한 문장)
  · 문단 앞의 `○` 는 자동으로 붙는다. 직접 붙여도 된다.
  · 요일은 배포일에서 자동 계산한다.
  · 값을 비워 두면 양식의 해당 칸이 빈칸이 된다.
  · `부제:` 를 여러 줄 쓰면 부제도 여러 줄이 된다.
────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import zipfile
from datetime import date
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

SECTION = "Contents/section0.xml"
PREVIEW = "Preview/PrvText.txt"

WEEKDAYS = "월화수목금토일"

# 양식에 들어 있는 자리표시 문자열 (templates/jbe-press-release-form.hwpx 기준)
PH_TITLE = "제목(HY헤드라인 24포인트)"
PH_SUBTITLE = "부제목(HY헤드라인 14포인트)"
PH_DIST = "배포일: 2026. 7. 6. (월)"
PH_EMBARGO = "보도시점: 배포 즉시 가능"
PH_MEDIA = " 사진(0) 영상(0)"
PH_DEPT = "000000과"
PH_ROLE1, PH_NAME1 = "과장", "김xx"
PH_ROLE2, PH_NAME2 = "담당", "이xx"
PH_ROLE3, PH_NAME3 = "장학사", "박xx"
PH_TEL = "063-239-3xxx"

BODY_PARA_ATTR = 'paraPrIDRef="38"'
SUB_PARA_ATTR = 'paraPrIDRef="40"'

SAMPLE_INPUT = """배포일: 2026-08-05
보도시점: 배포 즉시 가능
사진: 3
영상: 0
제목: 전북교육청, 서·논술형 평가 전문가 양성 박차
부제: 중고교 교사 대상 30차시 심화 연수 운영… 수업·평가 혁신 및 현장 지원 강화
부서: 중등교육과
과장: 김○○ | 063-000-0000
담당: 이○○ | 063-000-0001
장학사: 박○○ | 063-000-0002

[본문]
전북특별자치도교육청(교육감 [확인 필요])은 현장 중심의 수업·평가 혁신을 이끌어갈 전문가를 양성한다.
전북교육청은 서·논술형 평가 기본 과정을 이수한 도내 중·고등학교 교사 100명을 대상으로 ‘심화 과정 직무연수’를 28~30일까지 운영했다.
연수 대상은 국어 영어 수학 사회 과학 등 5개 주요 과목 교사들이었다.
"""


class TemplateError(Exception):
    pass


# ─────────────────────────────────────────────────────────────
# 1. 입력 파싱
# ─────────────────────────────────────────────────────────────

KEY_ALIASES = {
    "배포일": "배포일", "배포": "배포일",
    "보도시점": "보도시점", "엠바고": "보도시점",
    "사진": "사진", "영상": "영상",
    "제목": "제목", "부제": "부제", "부제목": "부제",
    "부서": "부서", "담당부서": "부서",
    "과장": "과장", "담당": "담당", "장학사": "장학사",
}


def parse_input_text(text: str) -> Dict[str, object]:
    data: Dict[str, object] = {"부제": [], "본문": []}
    in_body = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if re.match(r"^\s*\[\s*본문\s*\]\s*$", line):
            in_body = True
            continue
        if in_body:
            s = line.strip()
            if s:
                data["본문"].append(s)  # type: ignore[union-attr]
            continue
        if not line.strip():
            continue
        m = re.match(r"^\s*([가-힣A-Za-z]+)\s*[:：]\s*(.*)$", line)
        if not m:
            continue
        key = KEY_ALIASES.get(m.group(1).strip())
        if not key:
            continue
        val = m.group(2).strip()
        if key == "부제":
            if val:
                data["부제"].append(val)  # type: ignore[union-attr]
        else:
            data[key] = val
    return data


def parse_input_json(text: str) -> Dict[str, object]:
    d = json.loads(text)
    if isinstance(d.get("부제"), str):
        d["부제"] = [d["부제"]] if d["부제"] else []
    d.setdefault("부제", [])
    if isinstance(d.get("본문"), str):
        d["본문"] = [p for p in re.split(r"\n\s*\n|\n", d["본문"]) if p.strip()]
    d.setdefault("본문", [])
    return d


def split_person(value: str) -> Tuple[str, str]:
    """'김○○ | 063-000-0000' → ('김○○', '063-000-0000')"""
    if not value:
        return "", ""
    parts = re.split(r"\s*[|｜/,]\s*", value, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    m = re.search(r"(0\d{1,2}[-\s]?\d{3,4}[-\s]?\d{4})", value)
    if m:
        return value[:m.start()].strip(), m.group(1).strip()
    return value.strip(), ""


def format_dist_date(value: str) -> str:
    """'2026-08-05' → '배포일: 2026. 8. 5. (수)'"""
    if not value:
        return "배포일: "
    v = value.strip()
    m = re.match(r"^(\d{4})[-.\s/]+(\d{1,2})[-.\s/]+(\d{1,2})", v)
    if not m:
        return "배포일: %s" % v
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        w = WEEKDAYS[date(y, mo, d).weekday()]
        return "배포일: %d. %d. %d. (%s)" % (y, mo, d, w)
    except ValueError:
        return "배포일: %s" % v


# ─────────────────────────────────────────────────────────────
# 2. section0.xml 채우기
# ─────────────────────────────────────────────────────────────

def _replace_t(xml: str, old: str, new: str, count: int = 1) -> str:
    """<hp:t>old</hp:t> 를 <hp:t>new</hp:t> 로 바꾼다. 없으면 예외."""
    target = "<hp:t>%s</hp:t>" % xml_escape(old)
    if target not in xml:
        raise TemplateError("양식에서 자리표시를 찾지 못했습니다: %r" % old)
    if new:
        repl = "<hp:t>%s</hp:t>" % xml_escape(new)
    else:
        repl = "<hp:t></hp:t>"
    return xml.replace(target, repl, count)


def _find_blocks(xml: str, attr: str) -> List[Tuple[int, int, str]]:
    pat = re.compile(r'<hp:p\b[^>]*' + re.escape(attr) + r'[^>]*>.*?</hp:p>', re.S)
    return [(m.start(), m.end(), m.group(0)) for m in pat.finditer(xml)]


def _make_para(prototype: str, text: str) -> str:
    """자리표시 문단을 본떠 새 문단 XML 을 만든다.

    linesegarray(계산된 줄 배치 정보)는 제거한다. 한글이 파일을 열 때 다시 계산한다.
    """
    p = re.sub(r"<hp:linesegarray>.*?</hp:linesegarray>", "", prototype, flags=re.S)
    p = re.sub(r"<hp:linesegarray\s*/>", "", p)
    if "<hp:t>" in p:
        p = re.sub(r"<hp:t>.*?</hp:t>", "<hp:t>%s</hp:t>" % xml_escape(text), p, count=1, flags=re.S)
    else:
        # 빈 문단(<hp:run .../>)이면 run 을 열어 텍스트를 넣는다
        p = re.sub(r'(<hp:run\b[^>]*)/>',
                   r'\1><hp:t>%s</hp:t></hp:run>' % xml_escape(text), p, count=1)
    return p


def _replace_block_run(xml: str, blocks: List[Tuple[int, int, str]],
                       texts: List[str]) -> str:
    """연속된 문단 블록 전체를 texts 개수만큼의 문단으로 교체한다."""
    if not blocks:
        raise TemplateError("교체할 문단 블록을 찾지 못했습니다.")
    prototype = blocks[0][2]
    if "<hp:t>" not in prototype:
        for _s, _e, b in blocks:
            if "<hp:t>" in b:
                prototype = b
                break
    start, end = blocks[0][0], blocks[-1][1]
    new_xml = "".join(_make_para(prototype, t) for t in texts) if texts else ""
    return xml[:start] + new_xml + xml[end:]


def fill_section(xml: str, data: Dict[str, object]) -> str:
    # ── 머리말 표 ──
    xml = _replace_t(xml, PH_DIST, format_dist_date(str(data.get("배포일", ""))))
    embargo = str(data.get("보도시점", "") or "배포 즉시 가능")
    xml = _replace_t(xml, PH_EMBARGO, "보도시점: %s" % embargo)
    photo = str(data.get("사진", "") or "0")
    video = str(data.get("영상", "") or "0")
    xml = _replace_t(xml, PH_MEDIA, " 사진(%s) 영상(%s)" % (photo, video))

    # ── 담당 부서 표 ──
    xml = _replace_t(xml, PH_DEPT, str(data.get("부서", "")))
    people = [
        (PH_ROLE1, PH_NAME1, str(data.get("과장", ""))),
        (PH_ROLE2, PH_NAME2, str(data.get("담당", ""))),
        (PH_ROLE3, PH_NAME3, str(data.get("장학사", ""))),
    ]
    for role_ph, name_ph, raw in people:
        name, tel = split_person(raw)
        xml = _replace_t(xml, name_ph, name)
        # 전화번호 3칸은 순서대로 하나씩 채운다
        xml = xml.replace("<hp:t>%s</hp:t>" % PH_TEL,
                          "<hp:t>%s</hp:t>" % xml_escape(tel) if tel else "<hp:t></hp:t>", 1)
        if not name and not tel:
            xml = _replace_t(xml, role_ph, "")   # 사람이 없으면 직위 칸도 비운다

    # ── 제목 ──
    xml = _replace_t(xml, PH_TITLE, str(data.get("제목", "")))

    # ── 부제 (여러 줄 가능) ──
    subs = [s for s in (data.get("부제") or []) if str(s).strip()]  # type: ignore[union-attr]
    sub_blocks = _find_blocks(xml, SUB_PARA_ATTR)
    if sub_blocks:
        xml = _replace_block_run(xml, sub_blocks, [str(s) for s in subs] or [""])

    # ── 본문 ──
    body = [str(p).strip() for p in (data.get("본문") or []) if str(p).strip()]  # type: ignore[union-attr]
    body = [p if p.startswith(("○", "◯")) else "○ " + p for p in body]
    body_blocks = _find_blocks(xml, BODY_PARA_ATTR)
    if not body_blocks:
        raise TemplateError("본문 문단(paraPrIDRef=38)을 찾지 못했습니다. 양식이 바뀐 것 같습니다.")
    xml = _replace_block_run(xml, body_blocks, body or [""])
    return xml


def build_preview(data: Dict[str, object]) -> str:
    subs = [str(s) for s in (data.get("부제") or [])]  # type: ignore[union-attr]
    body = [str(p) for p in (data.get("본문") or [])]  # type: ignore[union-attr]
    lines = ["<>",
             "<%s><보도시점: %s>< 사진(%s) 영상(%s)>" % (
                 format_dist_date(str(data.get("배포일", ""))),
                 data.get("보도시점", "") or "배포 즉시 가능",
                 data.get("사진", "") or "0", data.get("영상", "") or "0"),
             "", "<%s>" % data.get("제목", "")]
    lines += ["<%s>" % s for s in subs]
    lines += [p if p.startswith(("○", "◯")) else "○ " + p for p in body]
    return "\r\n".join(lines) + "\r\n"


# ─────────────────────────────────────────────────────────────
# 3. hwpx 쓰기
# ─────────────────────────────────────────────────────────────

def write_hwpx(template_path: str, out_path: str, data: Dict[str, object]) -> None:
    with zipfile.ZipFile(template_path, "r") as z:
        names = z.namelist()
        if SECTION not in names:
            raise TemplateError("%s 가 없습니다. hwpx 양식이 맞습니까?" % SECTION)
        contents = {n: z.read(n) for n in names}
        infos = {i.filename: i for i in z.infolist()}

    xml = contents[SECTION].decode("utf-8")
    xml = fill_section(xml, data)

    # linesegarray 는 글자가 들어가기 전에 계산해 둔 줄 배치 정보다.
    # 글자를 갈아 끼운 문단에 옛 배치가 남으면 글자가 겹쳐 찍힌다.
    # 복제한 문단에서만 지우면 모자란다 — 문서 전체에서 지워야 한다.
    # 지워도 한글이 파일을 열 때 다시 계산한다.
    xml = re.sub(r"<hp:linesegarray>.*?</hp:linesegarray>", "", xml, flags=re.S)
    xml = re.sub(r"<hp:linesegarray\s*/>", "", xml)
    assert "linesegarray" not in xml, "linesegarray 가 남았습니다 — 글자가 겹칩니다"

    contents[SECTION] = xml.encode("utf-8")
    if PREVIEW in contents:
        contents[PREVIEW] = build_preview(data).encode("utf-8")

    parent = os.path.dirname(os.path.abspath(out_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    # mimetype 은 반드시 첫 항목이면서 무압축이어야 한다 (OCF 규약)
    order = [n for n in names if n == "mimetype"] + [n for n in names if n != "mimetype"]
    with zipfile.ZipFile(out_path, "w") as z:
        for n in order:
            info = infos[n]
            zi = zipfile.ZipInfo(n, date_time=info.date_time)
            zi.external_attr = info.external_attr
            if n == "mimetype":
                zi.compress_type = zipfile.ZIP_STORED
            else:
                zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, contents[n])


# ─────────────────────────────────────────────────────────────
# 4. 명령줄
# ─────────────────────────────────────────────────────────────

def default_template() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "templates", "jbe-press-release-form.hwpx")


INVALID_FILENAME = re.compile(r'[\\/:*?"<>|\r\n\t]')


def default_filename(data: Dict[str, object]) -> str:
    """전북교육청 첨부파일 관행에 맞춘 파일명: '260805-제목.hwpx'"""
    title = INVALID_FILENAME.sub("", str(data.get("제목", "") or "보도자료")).strip()
    title = re.sub(r"\s+", " ", title)[:60] or "보도자료"
    prefix = ""
    m = re.match(r"^(\d{4})[-.\s/]+(\d{1,2})[-.\s/]+(\d{1,2})",
                 str(data.get("배포일", "") or "").strip())
    if m:
        prefix = "%02d%02d%02d-" % (int(m.group(1)) % 100, int(m.group(2)), int(m.group(3)))
    return "%s%s.hwpx" % (prefix, title)


def main() -> int:
    ap = argparse.ArgumentParser(description="전북교육청 보도자료 hwpx 양식 채우기")
    ap.add_argument("input", nargs="?",
                    help="작성내용 파일 (.txt 또는 .json). '-' 를 주면 표준입력에서 읽는다")
    ap.add_argument("-o", "--out", default=None,
                    help="저장할 hwpx 경로 (생략하면 '배포일-제목.hwpx' 로 자동 지정)")
    ap.add_argument("-t", "--template", default=None, help="양식 hwpx 경로")
    ap.add_argument("--json", action="store_true", help="입력이 JSON 형식")
    ap.add_argument("--sample", action="store_true", help="입력 양식 예시를 출력하고 끝낸다")
    args = ap.parse_args()

    if args.sample:
        print(SAMPLE_INPUT)
        return 0
    if not args.input:
        ap.print_help()
        return 1

    tpl = args.template or default_template()
    if not os.path.exists(tpl):
        print("양식 파일이 없습니다: %s" % os.path.abspath(tpl))
        return 1

    if args.input == "-":
        raw = sys.stdin.read()
        is_json = args.json
    else:
        if not os.path.exists(args.input):
            print("입력 파일이 없습니다: %s" % os.path.abspath(args.input))
            return 1
        with open(args.input, "r", encoding="utf-8-sig") as f:
            raw = f.read()
        is_json = args.json or args.input.lower().endswith(".json")

    data = parse_input_json(raw) if is_json else parse_input_text(raw)

    if not data.get("제목"):
        print("경고: 제목이 비어 있습니다.")
    if not data.get("본문"):
        print("경고: 본문이 비어 있습니다.")

    out = args.out or default_filename(data)
    if not out.lower().endswith(".hwpx"):
        out += ".hwpx"

    try:
        write_hwpx(tpl, out, data)
    except TemplateError as e:
        print("만들지 못했습니다: %s" % e)
        return 1

    body = data.get("본문") or []
    chars = sum(len(str(p)) for p in body)
    print("만들었습니다: %s" % os.path.abspath(out))
    print("  제목 %d자 / 부제 %d개 / 본문 %d문단 %d자(문단부호 포함)"
          % (len(str(data.get("제목", ""))), len(data.get("부제") or []), len(body), chars))
    return 0


if __name__ == "__main__":
    sys.exit(main())
