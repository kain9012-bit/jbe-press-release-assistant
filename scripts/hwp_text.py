#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hwp_text.py — 한글(.hwp) 파일에서 텍스트를 뽑아내는 모듈 겸 명령줄 도구. (v1.0)

외부 라이브러리를 전혀 쓰지 않는다. 파이썬 표준 라이브러리만으로
HWP 5.0 문서(OLE 복합문서 + zlib 압축)를 직접 읽는다. pip install 이 필요 없다.

────────────────────────────────────────────────────────────────
[명령줄 사용]

    python hwp_text.py 파일.hwp                 # 본문 텍스트 출력
    python hwp_text.py 파일.hwp --json          # 보도자료 서식 항목까지 구조화해 출력
    python hwp_text.py 폴더 --json              # 폴더 안 .hwp 전부 처리

[모듈 사용]

    from hwp_text import extract_text, parse_press_release
    paragraphs = extract_text("보도자료.hwp")          # 문단 리스트
    info = parse_press_release("보도자료.hwp")         # {제목, 부제, 배포일, 보도시점, 본문...}

[한계]
  - HWP 5.0 형식만 지원한다. 아주 오래된 HWP 3.0(비 OLE)은 지원하지 않는다.
  - 암호가 걸린 문서는 읽을 수 없다.
  - 표·글상자 안의 글도 문단으로 함께 추출된다(보도자료 서식의 배포일 표 등).
  - .hwpx(ZIP 기반)는 다루지 않는다. 필요하면 별도 처리한다.
────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import io
import os
import re
import struct
import sys
import zlib
from html import unescape as html_unescape
from typing import Dict, List, Optional, Tuple

# ─────────────────────────────────────────────────────────────
# 1. OLE 복합문서(CFB) 리더 — 표준 라이브러리만 사용
# ─────────────────────────────────────────────────────────────

CFB_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD
DIFSECT = 0xFFFFFFFC


class OleError(Exception):
    pass


class OleFile:
    """최소 기능의 OLE 복합문서 리더. 스트림을 이름으로 찾아 읽는다."""

    def __init__(self, data: bytes):
        if len(data) < 512 or data[:8] != CFB_SIGNATURE:
            raise OleError("OLE 복합문서가 아닙니다(HWP 5.0 형식이 아닐 수 있습니다).")
        self.data = data

        self.sector_size = 1 << struct.unpack_from("<H", data, 0x1E)[0]
        self.mini_sector_size = 1 << struct.unpack_from("<H", data, 0x20)[0]
        self.num_fat_sectors = struct.unpack_from("<I", data, 0x2C)[0]
        self.first_dir_sector = struct.unpack_from("<I", data, 0x30)[0]
        self.mini_cutoff = struct.unpack_from("<I", data, 0x38)[0]
        self.first_minifat_sector = struct.unpack_from("<I", data, 0x3C)[0]
        self.num_minifat_sectors = struct.unpack_from("<I", data, 0x40)[0]
        self.first_difat_sector = struct.unpack_from("<I", data, 0x44)[0]
        self.num_difat_sectors = struct.unpack_from("<I", data, 0x48)[0]

        if self.sector_size not in (512, 4096):
            raise OleError("지원하지 않는 섹터 크기: %d" % self.sector_size)

        self._fat = self._build_fat()
        self._dir = self._read_directory()
        self._minifat = self._build_minifat()
        self._mini_stream = self._read_mini_stream()

    # --- 저수준 ---
    def _sector_offset(self, n: int) -> int:
        return 512 + n * self.sector_size

    def _sector(self, n: int) -> bytes:
        off = self._sector_offset(n)
        if off < 0 or off + self.sector_size > len(self.data):
            raise OleError("섹터 %d 가 파일 범위를 벗어납니다." % n)
        return self.data[off:off + self.sector_size]

    def _build_fat(self) -> List[int]:
        # DIFAT: 헤더에 109개, 이후 DIFAT 섹터로 이어짐
        difat: List[int] = list(struct.unpack_from("<109I", self.data, 0x4C))
        sect = self.first_difat_sector
        per = self.sector_size // 4
        guard = 0
        while sect not in (ENDOFCHAIN, FREESECT) and guard < 1000000:
            guard += 1
            block = self._sector(sect)
            vals = list(struct.unpack_from("<%dI" % per, block, 0))
            difat.extend(vals[:-1])
            sect = vals[-1]

        fat: List[int] = []
        for s in difat:
            if s in (FREESECT, ENDOFCHAIN, DIFSECT):
                continue
            try:
                block = self._sector(s)
            except OleError:
                continue
            fat.extend(struct.unpack_from("<%dI" % per, block, 0))
        return fat

    def _chain(self, start: int, fat: List[int]) -> List[int]:
        out: List[int] = []
        s = start
        guard = 0
        limit = len(fat) + 16
        while s not in (ENDOFCHAIN, FREESECT) and guard < limit:
            guard += 1
            out.append(s)
            if s >= len(fat):
                break
            s = fat[s]
        return out

    def _read_chain_bytes(self, start: int, size: Optional[int] = None) -> bytes:
        buf = io.BytesIO()
        for s in self._chain(start, self._fat):
            try:
                buf.write(self._sector(s))
            except OleError:
                break
        b = buf.getvalue()
        return b[:size] if size is not None else b

    def _read_directory(self) -> List[Dict[str, object]]:
        raw = self._read_chain_bytes(self.first_dir_sector)
        entries: List[Dict[str, object]] = []
        for off in range(0, len(raw) - 127, 128):
            e = raw[off:off + 128]
            name_len = struct.unpack_from("<H", e, 64)[0]
            etype = e[66]
            if etype == 0 or name_len < 2:
                entries.append({"name": "", "type": 0, "start": 0, "size": 0})
                continue
            name = e[0:max(0, name_len - 2)].decode("utf-16-le", errors="replace")
            start = struct.unpack_from("<I", e, 116)[0]
            size = struct.unpack_from("<Q", e, 120)[0]
            entries.append({"name": name, "type": etype, "start": start, "size": size})
        return entries

    def _build_minifat(self) -> List[int]:
        if self.first_minifat_sector in (ENDOFCHAIN, FREESECT):
            return []
        raw = self._read_chain_bytes(self.first_minifat_sector)
        n = len(raw) // 4
        return list(struct.unpack_from("<%dI" % n, raw, 0)) if n else []

    def _read_mini_stream(self) -> bytes:
        for e in self._dir:
            if e["type"] == 5:  # root storage
                return self._read_chain_bytes(int(e["start"]), int(e["size"]))
        return b""

    # --- 공개 API ---
    def list_streams(self) -> List[str]:
        return [str(e["name"]) for e in self._dir if e["type"] == 2]

    def open_stream(self, name: str) -> bytes:
        for e in self._dir:
            if e["type"] == 2 and e["name"] == name:
                size = int(e["size"])
                if size < self.mini_cutoff:
                    buf = io.BytesIO()
                    for s in self._chain(int(e["start"]), self._minifat):
                        off = s * self.mini_sector_size
                        buf.write(self._mini_stream[off:off + self.mini_sector_size])
                    return buf.getvalue()[:size]
                return self._read_chain_bytes(int(e["start"]), size)
        raise OleError("스트림을 찾을 수 없습니다: %s" % name)


# ─────────────────────────────────────────────────────────────
# 2. HWP 5.0 레코드 파싱
# ─────────────────────────────────────────────────────────────

HWPTAG_BEGIN = 0x010
HWPTAG_PARA_HEADER = HWPTAG_BEGIN + 50   # 66
HWPTAG_PARA_TEXT = HWPTAG_BEGIN + 51     # 67

# HWP 제어문자 분류 (한글 문서 파일 형식 5.0 규격)
CHAR_CTRL = {0, 10, 13, 24, 25, 26, 27, 28, 29, 30, 31}          # 1 wchar
INLINE_CTRL = {4, 5, 6, 7, 8, 9, 19, 20}                          # 8 wchar
EXTENDED_CTRL = {1, 2, 3, 11, 12, 14, 15, 16, 17, 18, 21, 22, 23}  # 8 wchar


def _iter_records(buf: bytes):
    """(tag_id, level, payload) 를 차례로 내보낸다."""
    pos, n = 0, len(buf)
    while pos + 4 <= n:
        header = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        tag = header & 0x3FF
        level = (header >> 10) & 0x3FF
        size = (header >> 20) & 0xFFF
        if size == 0xFFF:
            if pos + 4 > n:
                return
            size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        if pos + size > n:
            return
        yield tag, level, buf[pos:pos + size]
        pos += size


def _decode_para_text(payload: bytes) -> str:
    """PARA_TEXT 레코드를 사람이 읽는 문자열로 변환한다."""
    out: List[str] = []
    i, n = 0, len(payload) // 2
    while i < n:
        code = struct.unpack_from("<H", payload, i * 2)[0]
        if code in CHAR_CTRL:
            if code in (10, 13):
                out.append("\n")
            i += 1
        elif code in INLINE_CTRL or code in EXTENDED_CTRL:
            if code == 9:
                out.append("\t")
            i += 8
        else:
            out.append(chr(code))
            i += 1
    return "".join(out)


HP_NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"


def _extract_hwpx(data: bytes) -> List[str]:
    """.hwpx(ZIP+XML) 문서에서 문단 텍스트 목록을 뽑는다.

    표 안의 문단은 바깥 문단 안에 중첩되어 있으므로, 정규식으로는 두 문단이
    겹쳐 잡힌다. XML 트리로 훑어 **더 안쪽 문단을 갖지 않는 문단만** 취한다.
    """
    import xml.etree.ElementTree as ET
    import zipfile

    p_tag = "{%s}p" % HP_NS
    t_tag = "{%s}t" % HP_NS

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = sorted(
            [n for n in z.namelist() if re.fullmatch(r"Contents/section\d+\.xml", n)],
            key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)),
        )
        if not names:
            raise OleError("hwpx 안에 Contents/section*.xml 이 없습니다.")

        paragraphs: List[str] = []
        for n in names:
            try:
                root = ET.fromstring(z.read(n).decode("utf-8", errors="replace"))
            except ET.ParseError as e:
                raise OleError("%s 를 읽지 못했습니다: %s" % (n, e))
            for p in root.iter(p_tag):
                # 표·글상자를 품은 바깥 문단은 건너뛴다(안쪽 문단이 따로 잡힌다)
                if any(True for _ in p.iter(p_tag) if _ is not p):
                    continue
                text = "".join(t.text or "" for t in p.iter(t_tag))
                text = re.sub(r"[ \t ]+", " ", text).strip()
                if text:
                    paragraphs.append(text)
    return paragraphs


def extract_paragraphs(path_or_bytes) -> List[str]:
    """HWP(.hwp) 또는 HWPX(.hwpx) 파일에서 문단 텍스트 목록을 뽑는다(빈 문단 제외)."""
    if isinstance(path_or_bytes, (bytes, bytearray)):
        data = bytes(path_or_bytes)
    else:
        with open(path_or_bytes, "rb") as f:
            data = f.read()

    if data[:4] == b"PK\x03\x04":          # ZIP → hwpx
        return _extract_hwpx(data)

    ole = OleFile(data)

    # 압축 여부 확인
    compressed = True
    try:
        fh = ole.open_stream("FileHeader")
        if len(fh) >= 40:
            flags = struct.unpack_from("<I", fh, 36)[0]
            compressed = bool(flags & 0x01)
            if flags & 0x02:
                raise OleError("암호가 설정된 문서라 읽을 수 없습니다.")
    except OleError as e:
        if "암호" in str(e):
            raise

    sections = sorted(
        [s for s in ole.list_streams() if re.fullmatch(r"Section\d+", s)],
        key=lambda s: int(s[7:]),
    )
    if not sections:
        raise OleError("본문(Section) 스트림이 없습니다.")

    paragraphs: List[str] = []
    for name in sections:
        raw = ole.open_stream(name)
        if compressed:
            try:
                raw = zlib.decompress(raw, -15)
            except zlib.error:
                try:
                    raw = zlib.decompress(raw)
                except zlib.error:
                    continue
        for tag, _level, payload in _iter_records(raw):
            if tag == HWPTAG_PARA_TEXT:
                text = _decode_para_text(payload)
                for line in text.split("\n"):
                    line = re.sub(r"[ \t ]+", " ", line).strip()
                    if line:
                        paragraphs.append(line)
    return paragraphs


def extract_text(path_or_bytes) -> str:
    return "\n".join(extract_paragraphs(path_or_bytes))


# ─────────────────────────────────────────────────────────────
# 3. 전북교육청 보도자료 서식 해석
# ─────────────────────────────────────────────────────────────

# 전북교육청 보도자료 본문은 ○ 로 시작한다(2025~2026년 실측 99.8%).
BODY_BULLETS_MAIN = ("○", "◯")
BODY_BULLETS_ALT = ("□", "■", "▷", "◇", "·")
DIST_DATE_RE = re.compile(r"(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})")
WEEKDAY_RE = re.compile(r"\(([월화수목금토일])\)")
PHOTO_RE = re.compile(r"사진\s*\(\s*([^)]{0,10})\s*\)")
VIDEO_RE = re.compile(r"영상\s*\(\s*([^)]{0,10})\s*\)")

# 서식의 라벨 칸. 값이 같은 문단에 있을 수도, 다음 문단에 있을 수도 있다.
FIELD_LABELS = ("배포일", "보도시점", "배포부서", "담당자", "연락처")

# 머리 영역에서 제목·부제 후보로 보지 않을 줄 (표 칸·라벨·머리글)
# 옛 서식은 '보 도 자 료' 처럼 글자 사이에 공백을 넣으므로 공백을 허용해 맞춘다.
SKIP_IN_HEAD = re.compile(
    r"배\s*포\s*일|보\s*도\s*시\s*점|사진\s*\(|영상\s*\(|담\s*당\s*부\s*서|"
    r"\(\s*문\s*의\s*\)|연\s*락\s*처|담\s*당\s*자|^보\s*도\s*자\s*료$|^즉시\s*보도|"
    r"^\d{4}\s*\.\s*\d{1,2}\s*\.|^\d{2,3}-\d{3,4}-\d{4}$|^0\d{1,2}-\d{3,4}-\d{4}|"
    r"^전화|^팩스|^Tel|^www\.|"
    r"^(?:[가-힣]{2,12})?(?:과장|국장|관장|센터장|팀장|장학관|장학사|주무관|사무관|담당)$|"
    r"^전북특별자치도교육청$|^전라북도교육청$|^전북교육청$"
)

# 사람 이름만 있는 칸(2~4자 한글)도 제목·부제가 아니다
NAME_ONLY = re.compile(r"^[가-힣]{2,4}$")


def _spaced(s: str) -> str:
    """'보도시점' → '보\\s*도\\s*시\\s*점'. 한글 사이에 공백을 넣는 서식에 대응한다."""
    return r"\s*".join(re.escape(c) for c in s if not c.isspace())


def _field_value(lines: List[str], label: str, lookahead: int = 20) -> str:
    """표 형태 서식에서 라벨에 해당하는 값을 찾는다.

    HWP 표는 칸마다 별도 문단으로 저장되므로
    「배포일」 / 「: 2026. 7. 30. (목)」 처럼 라벨과 값이 나뉘는 경우가 많다.
    같은 줄에 있으면 그 줄에서, 없으면 바로 다음 줄에서 값을 가져온다.
    다른 라벨을 만나면 거기서 끊는다.
    """
    pat = re.compile(_spaced(label))
    for i, line in enumerate(lines[:lookahead]):
        m = pat.search(line)
        if not m:
            continue
        tail = line[m.end():].lstrip(" :：\t")
        if tail:
            value = tail
        elif i + 1 < len(lines):
            nxt = lines[i + 1]
            if any(nxt.lstrip(" :：").startswith(l) for l in FIELD_LABELS):
                return ""
            value = nxt.lstrip(" :：\t")
        else:
            return ""
        # 같은 문단에 다음 항목이 이어 붙은 경우 잘라낸다
        cut = len(value)
        for other in FIELD_LABELS + ("사진(", "영상(", "사진 (", "영상 ("):
            if other == label:
                continue
            j = value.find(other)
            if 0 <= j < cut:
                cut = j
        return value[:cut].strip(" :：\t").strip()
    return ""


def _norm(s: str) -> str:
    return re.sub(r"[\s·・,.\"'“”‘’\[\]()]", "", s or "")


def _similar(a: str, b: str) -> float:
    import difflib
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _longest_run_start(indices: List[int]) -> int:
    """연속된 번호 구간 중 가장 긴 구간의 시작 위치를 돌려준다.

    옛 서식은 맨 앞에 ○ 요약문이 한 줄 떨어져 있으므로,
    가장 긴 연속 구간을 본문 블록으로 본다. 길이가 같으면 뒤쪽을 택한다.
    """
    if not indices:
        return 0
    best_start, best_len = indices[0], 1
    cur_start, cur_len = indices[0], 1
    for prev, cur in zip(indices, indices[1:]):
        if cur == prev + 1:
            cur_len += 1
        else:
            cur_start, cur_len = cur, 1
        if cur_len >= best_len:
            best_start, best_len = cur_start, cur_len
    return best_start


def _body_indices(paras: List[str]) -> List[int]:
    """본문 문단의 위치를 찾는다.

    ○ 로 시작하는 문단이 있으면 그것만 본문으로 본다(길이 제한 없음).
    ○ 가 하나도 없으면 다른 문단부호를 찾되, 표 칸을 걸러내려고 길이 조건을 건다.
    """
    main = [i for i, p in enumerate(paras) if p.startswith(BODY_BULLETS_MAIN)]
    if main:
        return main
    return [i for i, p in enumerate(paras)
            if p.startswith(BODY_BULLETS_ALT) and len(p) > 12]


def parse_press_release(path_or_bytes, web_title: str = "") -> Dict[str, object]:
    """보도자료 HWP 를 구조화해 반환한다.

    반환 키: ok, error, paragraphs, header_text, 배포일, 요일, 보도시점,
             사진, 영상, 제목, 부제(list), 본문(list), 본문_문단부호
    """
    result: Dict[str, object] = {
        "ok": False, "error": "", "paragraphs": [], "header_text": "",
        "배포일": "", "요일": "", "보도시점": "", "사진": "", "영상": "",
        "제목": "", "부제": [], "본문": [], "본문_문단부호": "", "서식": "",
    }
    try:
        paras = extract_paragraphs(path_or_bytes)
    except Exception as e:  # noqa: BLE001
        result["error"] = str(e)
        return result

    result["paragraphs"] = paras
    if not paras:
        result["error"] = "본문 문단을 찾지 못했습니다."
        return result

    head = " ".join(paras[:14])
    result["header_text"] = head

    dist = _field_value(paras, "배포일")
    embargo = _field_value(paras, "보도시점")

    # 옛 서식(2026-06 이전)은 '보 도 시 점' 칸에 배포 날짜를 적는다.
    # 새 서식(2026-07 이후)은 '배포일' 과 '보도시점' 이 따로 있다.
    if not dist and embargo and DIST_DATE_RE.search(embargo):
        dist, embargo = embargo, ""

    if dist:
        m = DIST_DATE_RE.search(dist)
        if m:
            y, mo, d = m.groups()
            result["배포일"] = "%s-%02d-%02d" % (y, int(mo), int(d))
        w = WEEKDAY_RE.search(dist)
        if w:
            result["요일"] = w.group(1)

    result["보도시점"] = embargo

    m = PHOTO_RE.search(head)
    if m:
        result["사진"] = m.group(1).strip()
    m = VIDEO_RE.search(head)
    if m:
        result["영상"] = m.group(1).strip()

    # ── 본문 = 문단부호(○)로 시작하는 문단 전부 ──
    # 담당부서 표의 칸들은 문단부호가 없으므로 자연히 빠진다.
    bullets = _body_indices(paras)
    if bullets:
        result["본문"] = [paras[i] for i in bullets]
        result["본문_문단부호"] = paras[bullets[0]][0]

    # ── 제목·부제 찾기 ──
    # 서식마다 위치가 다르다.
    #   옛 서식 : [0] ○ 요약문 → 보도자료 표 → 제목 → 부제 → ○ 본문
    #   새 서식 : 배포일 표 → 제목 → 부제 → ○ 본문
    # 두 경우 모두 「○ 문단이 가장 길게 이어지는 구간」이 본문이고,
    # 그 바로 앞에서부터 거꾸로 훑어 표 항목을 만나기 전까지가 제목·부제다.
    block_start = _longest_run_start(bullets) if bullets else len(paras)

    head: List[str] = []
    i = block_start - 1
    while i >= 0 and len(head) < 4:
        p = paras[i]
        if (p.startswith(BODY_BULLETS_MAIN) or SKIP_IN_HEAD.search(p)
                or NAME_ONLY.match(p) or len(p) < 6):
            break
        head.insert(0, p)
        i -= 1

    if head:
        title_pos = 0
        if web_title and len(head) > 1:
            best = 0.0
            for j, p in enumerate(head):
                r = _similar(p, web_title)
                if r > best:
                    best, title_pos = r, j
            if best < 0.5:
                title_pos = 0
        result["제목"] = head[title_pos]
        result["부제"] = head[title_pos + 1:]

    result["서식"] = "2026-07 이후" if _field_value(paras, "배포일") else "이전 서식"
    result["ok"] = bool(result["제목"] or result["본문"])
    return result


# ─────────────────────────────────────────────────────────────
# 4. 명령줄
# ─────────────────────────────────────────────────────────────

def _cli() -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser(description="HWP 파일에서 텍스트 추출")
    ap.add_argument("path", help=".hwp 파일 또는 폴더")
    ap.add_argument("--json", action="store_true", help="보도자료 서식 항목을 구조화해 출력")
    ap.add_argument("--title", default="", help="제목 찾기 보조용(웹 게시 제목)")
    args = ap.parse_args()

    targets: List[str] = []
    if os.path.isdir(args.path):
        for root, _d, files in os.walk(args.path):
            targets.extend(os.path.join(root, f) for f in sorted(files)
                           if f.lower().endswith(".hwp"))
    else:
        targets = [args.path]

    if not targets:
        print("처리할 .hwp 파일이 없습니다.")
        return 1

    for t in targets:
        if len(targets) > 1:
            print("\n===== %s =====" % os.path.basename(t))
        if args.json:
            info = parse_press_release(t, args.title)
            info.pop("paragraphs", None)
            info.pop("header_text", None)
            print(json.dumps(info, ensure_ascii=False, indent=2))
        else:
            try:
                print(extract_text(t))
            except Exception as e:  # noqa: BLE001
                print("읽기 실패: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
