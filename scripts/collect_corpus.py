#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
collect_corpus.py — 전북특별자치도교육청 보도자료 수집기  (v1.1)

전북교육청 공개 보도자료 게시판(BBS_0000222)에서 보도자료 본문과 메타데이터를
수집하여 CSV로 저장합니다. 이 CSV는 보도자료 작성 기준(특히 분량 기준)을
산출하는 원자료가 되며, 같은 스크립트를 다시 실행하면 누구나 기준을 재현·검증할 수 있습니다.

────────────────────────────────────────────────────────────────
[실행 방법 — 윈도우 기준]

  1) 파이썬 3.8 이상 필요 (확인: python --version)
  2) 이 파일이 있는 폴더에서 명령프롬프트를 열고 입력

     python collect_corpus.py --out ..\\data\\corpus.csv

  3) 약 60~90분 뒤 corpus.csv 가 만들어집니다.
  4) 중간에 창을 닫아도 됩니다. 다시 실행하면 이어서 받습니다.

[문제가 생겼을 때 — 진단 모드]

     python collect_corpus.py --diagnose

  서버 응답을 점검하고 debug_list.html / debug_view.html 을 저장합니다.

[의존성] 파이썬 표준 라이브러리만 사용합니다. pip install 불필요.
────────────────────────────────────────────────────────────────

v1.1 변경점
  - 세션 쿠키 유지(HTTPCookieProcessor) 및 첫 진입 시 게시판 초기 페이지 방문
  - 브라우저 User-Agent 사용 (일부 방화벽이 비브라우저 요청을 차단함)
  - 게시판 정식 파라미터(menuCd, contentsSid, cpath) 반영
  - 목록 파싱 3단계 폴백: ul.news_list → 일반 <li> 블록 → dataSid 주변 청크
  - --diagnose 진단 모드 및 --debug 원본 저장 추가
"""

from __future__ import annotations

import argparse
import csv
import html as html_mod
import http.cookiejar
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Dict, Iterable, List, Optional

# ─────────────────────────────────────────────────────────────
# 설정
# ─────────────────────────────────────────────────────────────

# 2026-11 게시판 통합 — news.jbe.go.kr 가 www.jbe.go.kr/news 로 옮겨졌다.
# 옛 주소로 요청하면 본문 없는 대문 페이지(17,861자)가 돌아온다. 오류가 아니라
# 빈 목록으로 보이므로, 수집이 0건이면 먼저 --diagnose 로 이 증상인지 확인할 것.
BASE = "https://www.jbe.go.kr/news"
CPATH = "/news"
BOARD_ID = "BBS_0000222"

# 게시판 정식 진입 파라미터 (담당자 확인분)
MENU_CD = "DOM_000001201001000000"
CONTENTS_SID = "2105"

ENTRY_URL = (
    BASE + "/board/list.jbe?boardId=" + BOARD_ID +
    "&menuCd=" + MENU_CD + "&contentsSid=" + CONTENTS_SID + "&cpath=" + CPATH
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

CSV_FIELDS = [
    "data_sid", "title", "dept", "contact", "date",
    "author", "views", "n_paragraphs", "n_images", "body", "url",
]


def list_url(page: int, rows: int) -> str:
    q = {
        "boardId": BOARD_ID,
        "menuCd": MENU_CD,
        "contentsSid": CONTENTS_SID,
        "cpath": CPATH,
        "listRow": str(rows),
        "listCel": "1",
        "paging": "ok",
        "searchOperation": "AND",
        "startPage": str(page),
    }
    return BASE + "/board/list.jbe?" + urllib.parse.urlencode(q)


def view_url(sid: str) -> str:
    q = {
        "boardId": BOARD_ID,
        "menuCd": MENU_CD,
        "contentsSid": CONTENTS_SID,
        "cpath": CPATH,
        "dataSid": str(sid),
    }
    return BASE + "/board/view.jbe?" + urllib.parse.urlencode(q)


# ─────────────────────────────────────────────────────────────
# HTML 파서 유틸 — 표준 라이브러리 html.parser 기반
# ─────────────────────────────────────────────────────────────

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class ElementExtractor(HTMLParser):
    """지정한 (태그, class) 요소들의 innerHTML 을 모두 수집한다."""

    def __init__(self, tag: str, cls: Optional[str] = None):
        super().__init__(convert_charrefs=False)
        self.tag = tag.lower()
        self.cls = cls
        self.results: List[str] = []
        self._buf: Optional[List[str]] = None
        self._depth = 0

    def _matches(self, tag: str, attrs) -> bool:
        if tag != self.tag:
            return False
        if self.cls is None:
            return True
        return self.cls in (dict(attrs).get("class") or "").split()

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if self._buf is None:
            if self._matches(tag, attrs):
                self._buf = []
                self._depth = 1
            return
        if tag == self.tag and tag not in VOID_TAGS:
            self._depth += 1
        self._buf.append(self.get_starttag_text() or "")

    def handle_startendtag(self, tag, attrs):
        if self._buf is None:
            if self._matches(tag.lower(), attrs):
                self.results.append("")
            return
        self._buf.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self._buf is None:
            return
        if tag == self.tag and tag not in VOID_TAGS:
            self._depth -= 1
            if self._depth == 0:
                self.results.append("".join(self._buf))
                self._buf = None
                return
        self._buf.append("</%s>" % tag)

    def handle_data(self, data):
        if self._buf is not None:
            self._buf.append(data)

    def handle_entityref(self, name):
        if self._buf is not None:
            self._buf.append("&%s;" % name)

    def handle_charref(self, name):
        if self._buf is not None:
            self._buf.append("&#%s;" % name)

    def handle_comment(self, data):
        pass


def extract(html: str, tag: str, cls: Optional[str] = None) -> List[str]:
    p = ElementExtractor(tag, cls)
    try:
        p.feed(html)
        p.close()
    except Exception:
        pass
    return p.results


def extract_first(html: str, tag: str, cls: Optional[str] = None) -> str:
    r = extract(html, tag, cls)
    return r[0] if r else ""


TAG_RE = re.compile(r"<[^>]*>")
WS_RE = re.compile(r"[ \t 　]+")


def to_text(fragment: str) -> str:
    if not fragment:
        return ""
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", fragment)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = TAG_RE.sub("", s)
    s = html_mod.unescape(s)
    s = s.replace(" ", " ").replace("​", "")
    s = WS_RE.sub(" ", s)
    return s.strip()


def count_tag(fragment: str, tag: str) -> int:
    return len(re.findall(r"(?i)<%s[\s>]" % re.escape(tag), fragment or ""))


# ─────────────────────────────────────────────────────────────
# 네트워크 (세션 쿠키 유지)
# ─────────────────────────────────────────────────────────────

_OPENER: Optional[urllib.request.OpenerDirector] = None
_SESSION_READY = False


def get_opener() -> urllib.request.OpenerDirector:
    global _OPENER
    if _OPENER is None:
        jar = http.cookiejar.CookieJar()
        _OPENER = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar),
            urllib.request.HTTPRedirectHandler(),
        )
        _OPENER.addheaders = []
    return _OPENER


def fetch(url: str, retries: int = 3, timeout: int = 30,
          referer: Optional[str] = None) -> str:
    """URL 을 GET 하여 문자열로 반환. 세션 쿠키를 유지하고 실패 시 재시도."""
    global _SESSION_READY
    opener = get_opener()

    if not _SESSION_READY:
        _SESSION_READY = True  # 재귀 방지
        try:
            fetch(ENTRY_URL, retries=1, timeout=timeout)
        except Exception:
            pass

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }
    if referer:
        headers["Referer"] = referer

    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "") or ""
            charset = "utf-8"
            m = re.search(r"charset=([\w\-]+)", ctype, re.I)
            if m:
                charset = m.group(1)
            text = raw.decode(charset, errors="replace")
            # <meta charset> 이 헤더와 다를 경우 재디코딩
            m2 = re.search(r'charset=["\']?([\w\-]+)', text[:1500], re.I)
            if m2 and m2.group(1).lower() not in (charset.lower(), "utf-8"):
                try:
                    text = raw.decode(m2.group(1), errors="replace")
                except Exception:
                    pass
            return text
        except Exception as e:  # noqa: BLE001
            last_err = e
            wait = 2 ** attempt
            sys.stderr.write("  [재시도 %d/%d] %s (%d초 후)\n"
                             % (attempt + 1, retries, e, wait))
            time.sleep(wait)
    raise RuntimeError("요청 실패: %s (%s)" % (url, last_err))


# ─────────────────────────────────────────────────────────────
# 목록 페이지 파싱  (3단계 폴백)
# ─────────────────────────────────────────────────────────────

SID_RE = re.compile(r"dataSid=(\d+)")
DEPT_RE = re.compile(r"담당부서\s*:?\s*([^:<\n]{1,30}?)\s*(?:연락처|</|\n)")
CONTACT_RE = re.compile(r"연락처\s*:?\s*([0-9][0-9\-,\s]{6,30}?)\s*(?:작성일|</|\n)")
DATE2_RE = re.compile(r"작성일\s*:?\s*(\d{2,4})[.\-](\d{1,2})[.\-](\d{1,2})")


def normalize_date(s: str) -> str:
    s = (s or "").strip()
    m = re.match(r"^(\d{2})[.\-](\d{1,2})[.\-](\d{1,2})$", s)
    if m:
        yy, mm, dd = m.groups()
        return "20%s-%02d-%02d" % (yy, int(mm), int(dd))
    m = re.match(r"^(\d{4})[.\-](\d{1,2})[.\-](\d{1,2})$", s)
    if m:
        y, mm, dd = m.groups()
        return "%s-%02d-%02d" % (y, int(mm), int(dd))
    return s


def parse_total(html: str) -> Optional[int]:
    for frag in (extract_first(html, "p", "bbs_total"), html):
        if not frag:
            continue
        m = re.search(r"총\s*<?[^>]*>?\s*([\d,]+)\s*<?[^>]*>?\s*건", frag)
        if m:
            try:
                return int(m.group(1).replace(",", ""))
            except ValueError:
                pass
        t = to_text(frag)
        m = re.search(r"총\s*([\d,]+)\s*건", t)
        if m:
            return int(m.group(1).replace(",", ""))
    return None


def _looks_like_title(s: str) -> bool:
    """숫자·페이지표시 등 제목이 아닌 문자열을 걸러낸다."""
    s = (s or "").strip()
    if len(s) < 4:
        return False
    if re.fullmatch(r"[\d,\s./~\-]+", s):        # '3,826', '1/77' 등
        return False
    if re.fullmatch(r"(?:총\s*)?[\d,]+\s*건.*", s):
        return False
    return True


def _row_from_block(sid: str, block: str) -> Dict[str, str]:
    title = ""
    for cand in extract(block, "strong"):
        t = to_text(cand)
        if _looks_like_title(t):
            title = t
            break
    if not title:
        # <a title="..."> 또는 <img alt="..."> 폴백
        m = re.search(r'title="([^"]{4,})"', block)
        if m:
            title = html_mod.unescape(m.group(1)).strip()
    if not title:
        m = re.search(r'alt="([^"]{4,})"', block)
        if m:
            title = html_mod.unescape(m.group(1)).strip()

    dept = contact = date = ""
    info = extract_first(block, "em", "info")
    spans = [to_text(s) for s in extract(info, "span")] if info else []
    for s in spans:
        if "담당부서" in s:
            dept = s.split(":", 1)[-1].strip()
        elif "연락처" in s:
            contact = s.split(":", 1)[-1].strip()
        elif "작성일" in s:
            date = s.split(":", 1)[-1].strip()

    text = to_text(block)
    if not dept:
        m = DEPT_RE.search(text)
        if m:
            dept = m.group(1).strip()
    if not contact:
        m = CONTACT_RE.search(text)
        if m:
            contact = m.group(1).strip()
    if not date:
        m = DATE2_RE.search(text)
        if m:
            y, mo, d = m.groups()
            date = ("%s.%s.%s" % (y, mo, d))

    return {
        "data_sid": sid,
        "title": title,
        "dept": dept,
        "contact": contact,
        "date": normalize_date(date),
    }


def _dedup(rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    seen, out = set(), []
    for r in rows:
        if not r["data_sid"] or r["data_sid"] in seen:
            continue
        seen.add(r["data_sid"])
        out.append(r)
    return out


def parse_list_page(html: str) -> List[Dict[str, str]]:
    """3단계 폴백으로 목록 항목을 파싱한다."""

    # ── 1단계: ul.news_list > li  (현재 스킨)
    ul = extract_first(html, "ul", "news_list")
    if ul:
        rows = [_row_from_block(SID_RE.search(li).group(1), li)
                for li in extract(ul, "li")
                if "view.jbe" in li and SID_RE.search(li)]
        rows = _dedup(rows)
        if rows:
            return rows

    # ── 2단계: 문서 전체의 <li> 중 view.jbe 를 포함한 것
    rows = []
    for li in extract(html, "li"):
        if "view.jbe" not in li:
            continue
        m = SID_RE.search(li)
        if not m:
            continue
        # 첨부파일 목록 li(download.jbe만 있는 경우) 제외
        rows.append(_row_from_block(m.group(1), li))
    rows = _dedup(rows)
    if rows:
        return rows

    # ── 3단계: dataSid 주변 청크 (구조가 완전히 다를 때)
    # 제목·부서는 링크 뒤쪽에 오므로 매치 지점부터 다음 매치 직전까지를 창으로 잡는다.
    hits = list(re.finditer(r"view\.jbe[^\"'<>]*dataSid=(\d+)", html))
    rows = []
    for i, m in enumerate(hits):
        start = m.start()
        end = hits[i + 1].start() if i + 1 < len(hits) else min(len(html), m.end() + 3000)
        rows.append(_row_from_block(m.group(1), html[start:end]))
    return _dedup(rows)


# ─────────────────────────────────────────────────────────────
# 상세 페이지 파싱
# ─────────────────────────────────────────────────────────────

def parse_view_page(html: str) -> Dict[str, object]:
    view = extract_first(html, "div", "bbs_view") or html

    vtop = extract_first(view, "div", "bbs_vtop")
    title = ""
    for tag in ("h4", "h3", "h5", "h2"):
        title = to_text(extract_first(vtop or view, tag))
        if title:
            break

    author = date = views = ""
    col = extract_first(vtop or view, "ul", "col")
    for li in extract(col, "li"):
        t = to_text(li)
        if "작성자" in t:
            author = t.split(":", 1)[-1].strip()
        elif "작성일" in t:
            date = normalize_date(t.split(":", 1)[-1].strip())
        elif "조회" in t:
            views = re.sub(r"[^\d]", "", t)
    if not date:
        m = DATE2_RE.search(to_text(vtop or view[:3000]))
        if m:
            date = normalize_date("%s.%s.%s" % m.groups())

    con = extract_first(view, "div", "bbs_con")
    if not con:
        con = extract_first(view, "div", "bbs_content") or ""

    paragraphs: List[str] = []
    for p in extract(con, "p"):
        t = to_text(p)
        if t:
            paragraphs.append(t)

    if not paragraphs and con:
        stripped = re.sub(r"(?is)<figure.*?</figure>", " ", con)
        for line in to_text(stripped).split("\n"):
            line = line.strip()
            if line:
                paragraphs.append(line)

    return {
        "title": title,
        "author": author,
        "date": date,
        "views": views,
        "n_images": count_tag(con, "img"),
        "n_paragraphs": len(paragraphs),
        "body": "\n\n".join(paragraphs),
    }


# ─────────────────────────────────────────────────────────────
# 저장 / 재개
# ─────────────────────────────────────────────────────────────

def load_done(path: str) -> set:
    done = set()
    if not os.path.exists(path):
        return done
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                sid = (row.get("data_sid") or "").strip()
                if sid:
                    done.add(sid)
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("기존 파일을 읽지 못했습니다(무시하고 진행): %s\n" % e)
    return done


def open_writer(path: str):
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0
    f = open(path, "a", encoding="utf-8-sig", newline="")
    w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
    if is_new:
        w.writeheader()
        f.flush()
    return f, w


# ─────────────────────────────────────────────────────────────
# 진단 모드
# ─────────────────────────────────────────────────────────────

def diagnose() -> int:
    print("=" * 60)
    print("진단 모드 — 서버 응답을 점검합니다")
    print("=" * 60)

    url = list_url(1, 50)
    print("\n[1] 목록 페이지 요청")
    print("    주소: %s" % url)
    try:
        html = fetch(url)
    except Exception as e:  # noqa: BLE001
        print("    ✗ 요청 자체가 실패했습니다: %s" % e)
        print("\n    → 기관망 방화벽 또는 프록시 문제일 가능성이 높습니다.")
        return 1

    with open("debug_list.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("    ✓ 응답 수신: %d 글자  (debug_list.html 로 저장)" % len(html))

    # 있어야 정상인 신호
    expect = [
        ("news_list 클래스", "news_list" in html),
        ("bbs_skin 클래스", "bbs_skin" in html),
        ("dataSid 문자열", "dataSid" in html),
        ("view.jbe 링크", "view.jbe" in html),
        ("담당부서 표시", "담당부서" in html),
    ]
    # 없어야 정상인 신호 (머리글·메뉴의 '로그인' 링크와 구분하기 위해 문구를 특정)
    warn = [
        ("로그인 요구 페이지", bool(re.search(r"로그인\s*(?:후|이)\s*(?:이용|가능)", html))),
        ("접근 차단 응답", bool(re.search(
            r"(허용되지\s*않은|비정상적인\s*접근|Access Denied|403 Forbidden)", html))),
    ]
    print("\n[2] 응답 내용 점검  (있어야 정상)")
    for name, ok in expect:
        print("    %s %s" % ("○" if ok else "✗", name))
    print("   (없어야 정상)")
    for name, bad in warn:
        print("    %s %s" % ("⚠" if bad else "○ 해당 없음 —", name))

    total = parse_total(html)
    print("\n[3] 총 건수 파싱: %s" % (total if total else "실패"))

    rows = parse_list_page(html)
    print("[4] 목록 항목 파싱: %d건" % len(rows))
    for r in rows[:3]:
        print("    - sid=%s | %s | %s | %s"
              % (r["data_sid"], r["title"][:34], r["dept"], r["date"]))

    if not rows:
        head = re.sub(r"\s+", " ", to_text(html))[:400]
        print("\n    응답 본문 앞부분(참고):")
        print("    " + head)
        print("\n    → debug_list.html 파일을 담당자에게 전달해 주십시오.")
        return 1

    print("\n[5] 상세 페이지 요청 (sid=%s)" % rows[0]["data_sid"])
    try:
        vhtml = fetch(view_url(rows[0]["data_sid"]), referer=url)
        with open("debug_view.html", "w", encoding="utf-8") as f:
            f.write(vhtml)
        v = parse_view_page(vhtml)
        print("    ✓ 제목      : %s" % v["title"][:50])
        print("    ✓ 작성자    : %s" % v["author"])
        print("    ✓ 작성일    : %s" % v["date"])
        print("    ✓ 문단 수   : %s" % v["n_paragraphs"])
        print("    ✓ 본문 글자 : %d자" % len(v["body"]))
        print("    ✓ 본문 앞부분: %s" % v["body"][:60].replace("\n", " "))
        if not v["body"]:
            print("    ✗ 본문이 비어 있습니다. debug_view.html 을 전달해 주십시오.")
            return 1
    except Exception as e:  # noqa: BLE001
        print("    ✗ 상세 페이지 실패: %s" % e)
        return 1

    print("\n" + "=" * 60)
    print("진단 결과: 정상입니다. 아래 명령으로 수집을 시작하십시오.")
    print("  python collect_corpus.py --out ..\\data\\corpus.csv")
    print("=" * 60)
    return 0


# ─────────────────────────────────────────────────────────────
# 메인
# ─────────────────────────────────────────────────────────────

def iter_list_pages(rows_per_page: int, from_page: int, to_page: Optional[int],
                    delay: float, debug: bool) -> Iterable[Dict[str, str]]:
    page = from_page
    total_pages: Optional[int] = to_page
    empty_streak = 0

    while True:
        if total_pages is not None and page > total_pages:
            return
        url = list_url(page, rows_per_page)
        html = fetch(url, referer=ENTRY_URL)

        if debug and page == from_page:
            with open("debug_list.html", "w", encoding="utf-8") as f:
                f.write(html)
            print("    (debug_list.html 저장)", flush=True)

        if total_pages is None:
            total = parse_total(html)
            if total:
                total_pages = (total + rows_per_page - 1) // rows_per_page
                print("총 %d건 / 목록 %d페이지" % (total, total_pages), flush=True)
            else:
                total_pages = 10 ** 6

        items = parse_list_page(html)
        print("[목록 %d/%s] %d건" % (page, total_pages, len(items)), flush=True)

        if not items:
            empty_streak += 1
            if page == from_page:
                print("\n※ 목록을 하나도 읽지 못했습니다. 아래 명령으로 원인을 확인하십시오.",
                      flush=True)
                print("   python collect_corpus.py --diagnose\n", flush=True)
                return
            if empty_streak >= 2:
                return
            page += 1
            time.sleep(delay)
            continue

        empty_streak = 0
        for it in items:
            yield it
        page += 1
        time.sleep(delay)


def main() -> int:
    ap = argparse.ArgumentParser(description="전북교육청 보도자료 게시판 수집기")
    ap.add_argument("--out", default="corpus.csv", help="저장할 CSV 경로")
    ap.add_argument("--delay", type=float, default=1.0, help="요청 간격(초). 기본 1.0, 최소 0.5")
    ap.add_argument("--rows", type=int, default=50, help="목록 페이지당 건수 (10/30/50)")
    ap.add_argument("--from-page", type=int, default=1, help="시작 목록 페이지")
    ap.add_argument("--to-page", type=int, default=None, help="마지막 목록 페이지")
    ap.add_argument("--limit", type=int, default=None, help="이번 실행 최대 수집 건수")
    ap.add_argument("--list-only", action="store_true", help="본문 없이 목록만 수집")
    ap.add_argument("--diagnose", action="store_true", help="진단 모드 실행")
    ap.add_argument("--debug", action="store_true", help="첫 페이지 원본 HTML 저장")
    args = ap.parse_args()

    if args.diagnose:
        return diagnose()

    if args.delay < 0.5:
        print("요청 간격이 너무 짧습니다. 0.5초로 조정합니다.", flush=True)
        args.delay = 0.5

    out = args.out
    done = load_done(out)
    if done:
        print("이미 수집된 %d건은 건너뜁니다." % len(done), flush=True)

    f, w = open_writer(out)
    collected = 0
    failed: List[str] = []
    started = time.time()

    try:
        for meta in iter_list_pages(args.rows, args.from_page, args.to_page,
                                    args.delay, args.debug):
            if args.limit is not None and collected >= args.limit:
                break
            sid = meta["data_sid"]
            if sid in done:
                continue

            record = {
                "data_sid": sid,
                "title": meta["title"],
                "dept": meta["dept"],
                "contact": meta["contact"],
                "date": meta["date"],
                "author": "", "views": "",
                "n_paragraphs": "", "n_images": "", "body": "",
                "url": view_url(sid),
            }

            if not args.list_only:
                try:
                    v = parse_view_page(fetch(view_url(sid), referer=ENTRY_URL))
                    if v["title"]:
                        record["title"] = v["title"]
                    if v["date"]:
                        record["date"] = v["date"]
                    record["author"] = v["author"]
                    record["views"] = v["views"]
                    record["n_paragraphs"] = v["n_paragraphs"]
                    record["n_images"] = v["n_images"]
                    record["body"] = v["body"]
                except Exception as e:  # noqa: BLE001
                    failed.append(sid)
                    sys.stderr.write("본문 수집 실패 sid=%s: %s\n" % (sid, e))
                time.sleep(args.delay)

            w.writerow(record)
            f.flush()
            done.add(sid)
            collected += 1

            if collected % 25 == 0:
                el = time.time() - started
                print("  ... %d건 수집 (경과 %d분 %d초)" % (collected, el // 60, el % 60),
                      flush=True)

    except KeyboardInterrupt:
        print("\n중단했습니다. 지금까지 수집한 내용은 저장되어 있습니다.", flush=True)
    finally:
        f.close()

    el = time.time() - started
    print("\n" + "=" * 56, flush=True)
    print("수집 완료: %d건" % collected, flush=True)
    print("저장 위치: %s" % os.path.abspath(out), flush=True)
    print("소요 시간: %d분 %d초" % (el // 60, el % 60), flush=True)
    if failed:
        print("본문 실패 %d건 (재실행 시 재시도): %s"
              % (len(failed), ", ".join(failed[:20])), flush=True)
    print("=" * 56, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
