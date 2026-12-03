#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
collect_hwp.py — 보도자료 첨부 HWP 원본에서 부제·배포일·보도시점을 수집한다. (v1.0)

웹 게시본에는 없고 HWP 원본에만 있는 정보를 모은다.

  · 부제              (웹 게시본에 필드가 없음)
  · 배포일 / 요일      (게시일과 다를 수 있음)
  · 보도시점(엠바고)
  · 사진·영상 유무
  · 본문 문단부호 `○`  (웹 게시 과정에서 제거됨)

────────────────────────────────────────────────────────────────
[실행 방법 — 윈도우 기준]

  1) 먼저 정상 작동을 확인한다 (30초, 3건만 시험):

        python collect_hwp.py --diagnose

  2) 확인되면 본 수집을 실행한다 (2025~2026년, 약 1,600건, 40~60분):

        python collect_hwp.py --from 2025-01-01 --out ..\\data\\hwp-corpus.csv

  3) 중간에 창을 닫아도 된다. 다시 실행하면 이어서 받는다.

[내려받는 파일에 대하여]
  · 공개 게시판의 첨부 .hwp 파일만 내려받는다.
  · 파일은 임시 폴더에 받아 **텍스트를 뽑은 즉시 삭제**한다. (디스크에 쌓이지 않는다)
  · 파일을 남기려면 --keep-files 를 붙인다.
  · 사진(.jpg/.png)은 내려받지 않는다.

[의존성] 파이썬 표준 라이브러리 + 같은 폴더의 hwp_text.py, collect_corpus.py
────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import argparse
import csv
import html as html_mod
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    import collect_corpus as cc
    import hwp_text as hwp
except ImportError as e:  # noqa: BLE001
    print("같은 폴더에 collect_corpus.py 와 hwp_text.py 가 있어야 합니다: %s" % e)
    raise SystemExit(1)


CSV_FIELDS = [
    "data_sid", "date", "dept", "title_web", "hwp_filename",
    "ok", "error", "서식",
    "배포일", "요일", "게시일과_배포일_차이",
    "보도시점", "사진", "영상",
    "제목_hwp", "제목_길이",
    "부제_유무", "부제_개수", "부제", "부제_길이", "부제_최장",
    "제목_부제_중복어절수",
    "본문_문단부호", "본문_문단수", "본문_글자수",
]


def download_url(sid: str, file_sid: str) -> str:
    q = {
        "boardId": cc.BOARD_ID,
        "menuCd": cc.MENU_CD,
        "contentsSid": cc.CONTENTS_SID,
        "cpath": cc.CPATH,
        "dataSid": str(sid),
        "fileSid": str(file_sid),
    }
    return cc.BASE + "/board/download.jbe?" + urllib.parse.urlencode(q)


def fetch_bytes(url: str, retries: int = 3, timeout: int = 60) -> bytes:
    """이진 파일을 받는다. collect_corpus 의 세션(쿠키)을 그대로 쓴다."""
    if not cc._SESSION_READY:  # noqa: SLF001
        try:
            cc.fetch(cc.ENTRY_URL, retries=1)   # 세션 쿠키 확보
        except Exception:  # noqa: BLE001
            pass
    opener = cc.get_opener()
    headers = {
        "User-Agent": cc.USER_AGENT,
        "Accept": "*/*",
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": cc.ENTRY_URL,
    }
    last: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with opener.open(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 ** attempt)
    raise RuntimeError("다운로드 실패: %s" % last)


A_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.S | re.I)
HREF_RE = re.compile(r'href="([^"]*download\.jbe[^"]*)"', re.I)
TITLE_ATTR_RE = re.compile(r'title="([^"]*)"', re.I)
FILESID_RE = re.compile(r"fileSid=(\d+)")


def find_hwp_attachment(li_html: str) -> Tuple[str, str]:
    """목록 항목 HTML 에서 (fileSid, 파일명) 을 고른다. 없으면 ('','')."""
    candidates: List[Tuple[str, str]] = []
    for m in A_RE.finditer(li_html):
        attrs, inner = m.group(1), m.group(2)
        h = HREF_RE.search(attrs)
        if not h:
            continue
        fs = FILESID_RE.search(html_mod.unescape(h.group(1)))
        if not fs:
            continue
        t = TITLE_ATTR_RE.search(attrs)
        name = html_mod.unescape(t.group(1)) if t else cc.to_text(inner)
        name = name.strip()
        if name.lower().endswith(".hwp"):
            candidates.append((fs.group(1), name))
    if not candidates:
        return "", ""
    # 날짜 접두(260731-)가 붙은 파일이 보도자료 본문일 확률이 높다
    for fsid, name in candidates:
        if re.match(r"^\d{6}[-_.]", name):
            return fsid, name
    return candidates[0]


def iter_items(from_date: str, to_date: str, rows: int, delay: float,
               limit: Optional[int]) -> List[Dict[str, str]]:
    """게시일 내림차순 목록을 훑어 기간에 해당하는 항목을 모은다."""
    out: List[Dict[str, str]] = []
    page = 1
    total_pages: Optional[int] = None
    while True:
        if total_pages is not None and page > total_pages:
            break
        html = cc.fetch(cc.list_url(page, rows), referer=cc.ENTRY_URL)
        if total_pages is None:
            total = cc.parse_total(html)
            total_pages = ((total + rows - 1) // rows) if total else 10 ** 6

        ul = cc.extract_first(html, "ul", "news_list")
        blocks = cc.extract(ul, "li") if ul else cc.extract(html, "li")
        picked = older = 0
        for li in blocks:
            if "view.jbe" not in li:
                continue
            m = cc.SID_RE.search(li)
            if not m:
                continue
            row = cc._row_from_block(m.group(1), li)  # noqa: SLF001
            d = row["date"]
            if d and d < from_date:
                older += 1
                continue
            if d and to_date and d > to_date:
                continue
            fsid, fname = find_hwp_attachment(li)
            row["file_sid"] = fsid
            row["hwp_filename"] = fname
            out.append(row)
            picked += 1
        print("[목록 %d/%s] 대상 %d건 (누적 %d)" % (page, total_pages, picked, len(out)),
              flush=True)
        if limit and len(out) >= limit:
            return out[:limit]
        if older and picked == 0:
            break  # 기간을 완전히 벗어났다
        page += 1
        time.sleep(delay)
    return out


def measure(info: Dict[str, object], row: Dict[str, str]) -> Dict[str, object]:
    subs: List[str] = list(info.get("부제") or [])
    body: List[str] = list(info.get("본문") or [])
    title_hwp = str(info.get("제목") or "")

    dist = str(info.get("배포일") or "")
    diff = ""
    if dist and row.get("date"):
        try:
            from datetime import date as _d
            a = _d(*map(int, dist.split("-")))
            b = _d(*map(int, row["date"].split("-")))
            diff = (b - a).days
        except Exception:  # noqa: BLE001
            diff = ""

    overlap = 0
    if subs and title_hwp:
        tw = set(w for w in re.findall(r"[가-힣A-Za-z0-9]+", title_hwp) if len(w) > 1)
        sw = set(w for w in re.findall(r"[가-힣A-Za-z0-9]+", " ".join(subs)) if len(w) > 1)
        overlap = len(tw & sw)

    return {
        "data_sid": row.get("data_sid", ""),
        "date": row.get("date", ""),
        "dept": row.get("dept", ""),
        "title_web": row.get("title", ""),
        "hwp_filename": row.get("hwp_filename", ""),
        "ok": int(bool(info.get("ok"))),
        "error": info.get("error", ""),
        "서식": info.get("서식", ""),
        "배포일": dist,
        "요일": info.get("요일", ""),
        "게시일과_배포일_차이": diff,
        "보도시점": info.get("보도시점", ""),
        "사진": info.get("사진", ""),
        "영상": info.get("영상", ""),
        "제목_hwp": title_hwp,
        "제목_길이": len(title_hwp),
        "부제_유무": int(bool(subs)),
        "부제_개수": len(subs),
        "부제": " || ".join(subs),
        "부제_길이": sum(len(s) for s in subs),
        "부제_최장": max((len(s) for s in subs), default=0),
        "제목_부제_중복어절수": overlap,
        "본문_문단부호": info.get("본문_문단부호", ""),
        "본문_문단수": len(body),
        "본문_글자수": sum(len(b) for b in body),
    }


def process_one(row: Dict[str, str], tmpdir: str, keep: bool) -> Dict[str, object]:
    fsid = row.get("file_sid") or ""
    if not fsid:
        return measure({"ok": False, "error": "hwp 첨부 없음"}, row)
    try:
        data = fetch_bytes(download_url(row["data_sid"], fsid))
    except Exception as e:  # noqa: BLE001
        return measure({"ok": False, "error": "다운로드 실패: %s" % e}, row)

    if keep:
        safe = re.sub(r'[\\/:*?"<>|]', "_", row.get("hwp_filename") or (row["data_sid"] + ".hwp"))
        with open(os.path.join(tmpdir, safe), "wb") as f:
            f.write(data)
    try:
        info = hwp.parse_press_release(data, web_title=row.get("title", ""))
    except Exception as e:  # noqa: BLE001
        info = {"ok": False, "error": "파싱 실패: %s" % e}
    return measure(info, row)


def diagnose(delay: float) -> int:
    print("=" * 60)
    print("진단 모드 — HWP 첨부 3건을 시험 처리합니다")
    print("=" * 60)
    print("\n[1] 목록에서 HWP 첨부 찾기")
    try:
        items = iter_items("2000-01-01", "", 10, delay, limit=3)
    except Exception as e:  # noqa: BLE001
        print("    ✗ 목록 조회 실패: %s" % e)
        return 1
    if not items:
        print("    ✗ 대상 항목이 없습니다.")
        return 1
    for it in items:
        print("    - %s | %s | 첨부: %s"
              % (it["data_sid"], it["title"][:28], it.get("hwp_filename") or "(없음)"))

    tmp = tempfile.mkdtemp(prefix="jbe_hwp_")
    ok_count = 0
    print("\n[2] 내려받아 파싱")
    for it in items:
        time.sleep(delay)
        r = process_one(it, tmp, keep=False)
        print("\n    ── %s ──" % r["title_web"][:40])
        if not r["ok"]:
            print("       ✗ 실패: %s" % r["error"])
            continue
        ok_count += 1
        print("       배포일   : %s (%s)   게시일: %s   차이: %s일"
              % (r["배포일"], r["요일"], r["date"], r["게시일과_배포일_차이"]))
        print("       보도시점 : %s" % r["보도시점"])
        print("       사진/영상: (%s) / (%s)" % (r["사진"], r["영상"]))
        print("       제목     : %s" % r["제목_hwp"][:50])
        print("       부제     : %s" % (r["부제"][:70] if r["부제"] else "(없음)"))
        print("       본문     : %s %d문단 %d자"
              % (r["본문_문단부호"] or "?", r["본문_문단수"], r["본문_글자수"]))

    print("\n" + "=" * 60)
    if ok_count == len(items):
        print("진단 결과: 정상입니다. 아래 명령으로 수집을 시작하십시오.")
        print("  python collect_hwp.py --from 2025-01-01 --out ..\\data\\hwp-corpus.csv")
        print("=" * 60)
        return 0
    print("진단 결과: %d/%d건만 성공했습니다. 위 실패 내용을 알려 주십시오."
          % (ok_count, len(items)))
    print("=" * 60)
    return 1


def dump(n: int, from_date: str, delay: float) -> int:
    """서식 구조 확인용 — 기간에 걸쳐 고르게 N건을 골라 앞부분 문단을 그대로 보여준다."""
    print("=" * 66)
    print("구조 확인 모드 — %d건의 문단을 있는 그대로 출력합니다" % n)
    print("=" * 66)
    items = iter_items(from_date, "", 50, delay, limit=None)
    items = [i for i in items if i.get("file_sid")]
    if not items:
        print("대상이 없습니다.")
        return 1
    step = max(1, len(items) // n)
    picked = items[::step][:n]
    print("\n전체 %d건 중 %d건을 기간에 걸쳐 고르게 선택했습니다.\n" % (len(items), len(picked)))

    tmp = tempfile.mkdtemp(prefix="jbe_dump_")
    for it in picked:
        time.sleep(delay)
        print("=" * 66)
        print("[%s] %s" % (it["date"], it["title"][:50]))
        print("파일: %s" % it.get("hwp_filename", ""))
        print("-" * 66)
        try:
            data = fetch_bytes(download_url(it["data_sid"], it["file_sid"]))
            paras = hwp.extract_paragraphs(data)
        except Exception as e:  # noqa: BLE001
            print("  읽기 실패: %s" % e)
            continue
        print("  총 %d문단" % len(paras))
        for i, p in enumerate(paras[:18]):
            print("  %2d | %s" % (i, p[:88]))
        if len(paras) > 18:
            print("  ...")
            for i, p in enumerate(paras[-6:], start=len(paras) - 6):
                print("  %2d | %s" % (i, p[:88]))
        print()
    print("=" * 66)
    print("위 내용을 그대로 복사해 전달해 주십시오.")
    print("=" * 66)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="보도자료 HWP 원본 수집·분석")
    ap.add_argument("--out", default="../data/hwp-corpus.csv")
    ap.add_argument("--from", dest="from_date", default="2025-01-01",
                    help="이 날짜 이후 게시물만 (YYYY-MM-DD)")
    ap.add_argument("--to", dest="to_date", default="", help="이 날짜 이전 게시물만")
    ap.add_argument("--delay", type=float, default=1.0)
    ap.add_argument("--rows", type=int, default=50)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--keep-files", action="store_true", help="내려받은 .hwp 를 남긴다")
    ap.add_argument("--files-dir", default="../data/hwp_files")
    ap.add_argument("--diagnose", action="store_true")
    ap.add_argument("--dump", type=int, default=0,
                    help="서식 구조 확인용. 지정한 건수만큼 문단을 그대로 출력한다")
    args = ap.parse_args()

    if args.diagnose:
        return diagnose(max(args.delay, 0.5))
    if args.dump:
        return dump(args.dump, args.from_date, max(args.delay, 0.5))
    if args.delay < 0.5:
        args.delay = 0.5

    done = set()
    if os.path.exists(args.out):
        try:
            with open(args.out, "r", encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    if r.get("data_sid"):
                        done.add(r["data_sid"])
        except Exception:  # noqa: BLE001
            pass
    if done:
        print("이미 처리한 %d건은 건너뜁니다." % len(done), flush=True)

    print("목록에서 대상 항목을 찾는 중… (%s ~ %s)"
          % (args.from_date, args.to_date or "현재"), flush=True)
    items = iter_items(args.from_date, args.to_date, args.rows, args.delay, args.limit)
    todo = [i for i in items if i["data_sid"] not in done]
    print("\n대상 %d건 중 %d건 처리 예정\n" % (len(items), len(todo)), flush=True)

    if args.keep_files:
        tmp = os.path.abspath(args.files_dir)
        os.makedirs(tmp, exist_ok=True)
        print("내려받은 파일 보관 위치: %s" % tmp, flush=True)
    else:
        tmp = tempfile.mkdtemp(prefix="jbe_hwp_")

    parent = os.path.dirname(os.path.abspath(args.out))
    if parent:
        os.makedirs(parent, exist_ok=True)
    is_new = not os.path.exists(args.out) or os.path.getsize(args.out) == 0
    f = open(args.out, "a", encoding="utf-8-sig", newline="")
    w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
    if is_new:
        w.writeheader()

    n_ok = n_sub = 0
    started = time.time()
    try:
        for i, it in enumerate(todo, 1):
            r = process_one(it, tmp, args.keep_files)
            w.writerow(r)
            f.flush()
            if r["ok"]:
                n_ok += 1
                n_sub += int(r["부제_유무"])
            if i % 25 == 0 or i == len(todo):
                el = time.time() - started
                print("  %d/%d 처리 (성공 %d, 부제 있음 %d) — 경과 %d분 %d초"
                      % (i, len(todo), n_ok, n_sub, el // 60, el % 60), flush=True)
            time.sleep(args.delay)
    except KeyboardInterrupt:
        print("\n중단했습니다. 지금까지 결과는 저장되어 있습니다.", flush=True)
    finally:
        f.close()

    el = time.time() - started
    print("\n" + "=" * 56)
    print("완료: 처리 %d건 / 파싱 성공 %d건 / 부제 확인 %d건" % (len(todo), n_ok, n_sub))
    if n_ok:
        print("부제 사용률(파싱 성공 기준): %.1f%%" % (100.0 * n_sub / n_ok))
    print("저장 위치: %s" % os.path.abspath(args.out))
    print("소요 시간: %d분 %d초" % (el // 60, el % 60))
    print("=" * 56)
    return 0


if __name__ == "__main__":
    sys.exit(main())
