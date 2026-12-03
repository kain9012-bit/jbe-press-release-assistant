#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_press_release.py — 작성한 보도자료를 기계로 검수한다. (v1.0)

전북교육청 보도자료 4,212건 전수 분석에서 나온 기준과 대조해
사람 눈으로 놓치기 쉬운 것을 잡아낸다.

  · 분량 (제목·부제·본문·문단·문장)      · 날짜와 요일 불일치
  · 옛 기관명 사용                        · 금지·주의 표현
  · 중복 문장                             · 인용문 유무
  · 개인정보 의심                         · 문단부호 누락

외부 인터넷 연결이나 API 를 쓰지 않는다. 표준 라이브러리만 필요하다.

────────────────────────────────────────────────────────────────
[사용법]

    python validate_press_release.py 초안.txt
    python validate_press_release.py 초안.txt --type event
    python validate_press_release.py 초안.hwpx
    python validate_press_release.py --list-types

  --type 을 주지 않으면 제목·본문을 보고 유형을 스스로 추정한다.

[읽을 수 있는 입력]
  · ■ 제목 / ■ 부제 / ■ 본문 형식 (Custom GPT 출력)
  · 제목: / 부제: / [본문] 형식 (Skill 의 draft.txt)
  · .hwpx / .hwp 파일
  · 그냥 붙여넣은 보도자료 본문

[결과 표시]
  ✗ 오류   고쳐야 한다
  ⚠ 경고   사람이 확인해야 한다 (자동으로 판단할 수 없는 것)
  ✓ 통과

종료 코드: 오류가 있으면 1, 없으면 0
────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date
from typing import Dict, List, Optional, Tuple

# ─────────────────────────────────────────────────────────────
# 기준값 — docs/analysis-report.md 에서 산출
# ─────────────────────────────────────────────────────────────

# 유형: (한글명, 경고하한 P10, 목표하한 Q1, 목표상한 Q3, 경고상한 Tukey)
# 2026-12-03 재산출 — 보도자료 4,212건 전수 (2022-07-01~2026-12-03)
#
#   목표 구간(Q1~Q3) = 작성할 때 노리는 범위. 실제 보도자료의 절반이 여기 속한다.
#   경고 임계(P10~Tukey) = 검수에서 경고를 띄우는 선. 실제의 약 90%가 이 안에 든다.
#
#   두 값을 구분하는 이유: 목표 구간을 그대로 경고 임계로 쓰면
#   정상적인 보도자료의 절반에 경고가 떠서, 담당자가 경고를 무시하게 된다.
LENGTH_STANDARDS: Dict[str, Tuple[str, int, int, int, int]] = {
    "event":     ("행사·연수 개최형",    504, 595, 846, 1223),
    "policy":    ("정책·사업 발표형",    562, 654, 941, 1372),
    "visit":     ("교육감 현장 행보형",   461, 576, 924, 1446),
    "agreement": ("협약·간담회형",      510, 605, 891, 1320),
    "recruit":   ("공모·모집형",       561, 648, 922, 1333),
    "result":    ("성과·결과 발표형",    597, 674, 966, 1405),
    "personnel": ("인사·조직 발표형",    431, 539, 766, 1105),
    "award":     ("수상·선정·평가결과형",  550, 654, 902, 1273),
    "notice":    ("공고·안내형",       555, 672, 938, 1336),
    "campaign":  ("캠페인·홍보형",      580, 651, 939, 1371),
    "donation":  ("기증·나눔형",       407, 468, 690, 1024),
    "plan":      ("기획·종합정책형",     740, 852, 1336, 2061),
    "all":       ("전체 기준",        518, 618, 898, 1318),
}

# (목표 Q1~Q3, 경고 P10~P90, 오류 임계)  ← 위 설명과 같은 원칙
TITLE_MIN, TITLE_MAX = 23, 27          # 목표
TITLE_WARN_LO, TITLE_WARN_HI = 20, 31  # P5~P95
TITLE_HARD_MAX = 35                    # 관측 상위 1% 밖 → 오류

SUB_MIN, SUB_MAX = 38, 43              # 목표 (새 서식)
SUB_WARN_LO, SUB_WARN_HI = 31, 45      # P5~P95
SUB_HARD_MIN, SUB_HARD_MAX = 20, 60    # 이 밖은 오류

LEAD_MIN, LEAD_MAX = 56, 88            # 목표
LEAD_WARN_LO, LEAD_WARN_HI = 37, 114   # P5~P95

PARA_MIN, PARA_MAX = 6, 9              # 목표
PARA_WARN_LO, PARA_WARN_HI = 5, 12     # P5~P95

QUOTE_MIN, QUOTE_MAX = 62, 84          # 목표
QUOTE_WARN_LO, QUOTE_WARN_HI = 49, 104 # P5~P95

WEEKDAYS = "월화수목금토일"

# 4,212건에서 단 한 번도 쓰이지 않은 표현 → 오류
# (옛 기관명만 예외 — 2024년 1월 폐기 전 자료에 1,208건 남아 있다)
BANNED = [
    ("귀추가 주목", r"귀추가\s*주목"),
    ("~에 다름 아니다", r"에\s*다름\s*아니"),
    ("되어지다(이중피동)", r"되어(?:지|졌|진|질)"),
    ("불리우다", r"불리우"),
    ("~로 사료된다", r"사료된다"),
    ("전라북도교육청(2024.1 폐기)", r"전라북도교육청"),
]

# 실측 1% 미만이거나 과장 위험 → 경고
CAUTION = [
    ("성황리에", r"성황리에"),
    ("뜨거운 관심/호응", r"뜨거운\s*(?:관심|호응)"),
    ("호평을 받", r"호평을\s*받"),
    ("한 마음 한 뜻", r"한\s*마음\s*한\s*뜻"),
    ("첫 걸음/힘찬 발걸음", r"(?:첫\s*걸음|힘찬\s*발걸음)"),
    ("최고/최상", r"최고|최상(?!위)"),
    ("획기적", r"획기적"),
    ("역대급", r"역대급"),
    ("대폭", r"대폭"),
    ("크게 향상/개선", r"크게\s*(?:향상|개선|증가)"),
    ("만족도가 높", r"만족도가\s*높"),
    ("전망이다", r"전망이다"),
]

# ─────────────────────────────────────────────────────────────
# 공공언어 (국립국어원 공문서등 평가 기준)
#
# 세 자료(한눈에 알아보는 공공언어 바로 쓰기 2022 / 2026년 공문서 평가 설명회 /
# 2026년 8월 용이성 평가용 용어 목록 1,540개)의 규칙을 보도자료 3,826건에
# 대조해 **실제로 걸린 것만** 남겼다. 괄호 안은 3,826건 중 적발 건수.
#
# 넣지 않은 것: `년간 → 연간`. 135회 중 125회(93%)가 `3년간`처럼 숫자 뒤라
# 두음 법칙이 적용되지 않는 자리였다. 규칙으로 넣으면 오탐이 된다.
# ─────────────────────────────────────────────────────────────

# 문맥과 상관없이 틀린 것 → 오류
PL_ERROR = [
    ("제고 → 높임·향상 (284건)",           r"제고"),
    ("일환으로 → 하나로 (92건)",           r"일환으로"),
    ("성료 → 성공적으로 마침 (10건)",       r"성료"),
    ("시간을 갖는다 → 시간을 보낸다 (61건)", r"[을를]\s*갖는다|시간도\s*갖"),
    ("향상시키다 → 높이다 (68건)",          r"향상시[키킬켜켰켠]"),
    ("조속히 → 빨리",                      r"조속히"),
    ("소요 → 드는·필요한",                 r"소요(?:되|\s*예산|\s*시간)"),
    ("당해 연도 → 해당 연도",              r"당해\s*연도"),
    ("동 기간 → 같은 기간",                r"(?<![가-힣])동\s+기간"),
    ("아무리 강조해도 지나치지 않다",        r"아무리\s*강조해도"),
]

# 띄어쓰기 → 오류
PL_SPACING = [
    ("필요시 → 필요 시 (22건)",             r"필요시"),
    ("추진중·운영중·진행중 → 띄어 쓴다 (46건)",
     r"(?:추진|운영|진행|검토|시행)중(?![간요])"),
    ("차질없이 → 차질 없이 (17건)",         r"차질없이"),
    ("기관간·부서간 → 띄어 쓴다",            r"(?:기관|부서|학교|지역|교사)간(?=[\s,.\u00b7]|$)"),
    ("보다 나은 → 더 나은 (16건)",          r"보다\s+나은"),
    ("함께 하는 → 함께하는 (14건)",         r"함께\s+하[는던]|함께\s+한\s"),
    ("한 걸음 더 → 한걸음 더 (12건)",       r"한\s+걸음\s*더"),
    ("제 3차 → 제3차 (접두사)",             r"(?<![가-힣])제\s+\d+\s*[차회기]"),
]

# 외래어 표기법
PL_LOANWORD = [
    ("리더쉽 → 리더십", r"리더쉽"),
    ("멤버쉽 → 멤버십", r"멤버쉽"),
    ("파트너쉽 → 파트너십", r"파트너쉽"),
    ("컨텐츠 → 콘텐츠", r"컨텐츠"),
    ("레크레이션 → 레크리에이션", r"레크레이션"),
    ("워크샵 → 워크숍", r"워크샵|워크샾"),
    ("메세지 → 메시지", r"메세지"),
    ("비젼 → 비전", r"비젼"),
    ("타겟 → 타깃", r"타겟"),
    ("컨셉 → 콘셉트", r"컨셉(?!트)"),
]

# 번역 투 → 경고
#
# `~을/를 통해` 는 3,826건 중 2,503건(65%)에 나온다. 오류로 잡으면 정상적인
# 보도자료 셋 중 둘에 오류가 떠서 담당자가 검수를 통째로 무시하게 된다.
# 없앨 수 있으면 없애는 것이 맞지만, 문맥을 봐야 하므로 경고로 둔다.
PL_TRANS = [
    ("~을/를 통해 → ~(으)로·~해 (65%)", r"[을를]\s*통[해하]"),
    ("~로부터 → ~에게서·~에서", r"로부터"),
    ("~에 대해서 → ~에게·~을(를)", r"에\s*대해서"),
    ("~하에 → ~아래에서", r"하에\s"),
    ("~에 위치한 → ~에 있는", r"에\s*위치한"),
    ("~에 의해 → ~이(가)·~(으)로", r"에\s*의해"),
]

# 권위적·차별적 → 경고 (문맥을 봐야 함)
PL_TONE = [
    ("독려 → 권장·북돋움", r"독려"),
    ("계도 → 안내·알림", r"(?<![가-힣])계도"),
    ("지도 점검 → 점검", r"지도\s*점검"),
    ("일반인 → 비장애인·일반 시민", r"일반인"),
]

# 사업명이면 그대로 두는 것 → 검토 (경고보다 약함)
# 이 목록은 2026년 공식 용어 목록에 없는 것도 있어 강제하지 않는다.
PL_LOAN_SOFT = [
    ("프로그램 → 과정·행사", r"프로그램"),
    ("온라인 → 비대면", r"온라인"),
    ("시스템 → 체계·제도", r"시스템"),
    ("모델 → 본보기·유형", r"모델"),
    ("글로벌 → 국제·세계", r"글로벌"),
    ("비전 → 전망·방향", r"비전"),
    ("프로젝트 → 사업·과제", r"프로젝트"),
    ("콘텐츠 → 내용·자료", r"콘텐츠"),
    ("네트워크 → 연결망·협력망", r"네트워크"),
    ("캠페인 → 운동·홍보 활동", r"캠페인"),
    ("플랫폼 → 기반·통합 창구", r"플랫폼"),
    ("매뉴얼 → 지침·안내서", r"매뉴얼"),
    ("거버넌스 → 협치·민관 협력", r"거버넌스"),
    ("리터러시 → 문해력", r"리터러시"),
    ("바우처 → 이용권", r"바우처"),
    ("제로화 → 없애기", r"제로화"),
]

PERSONAL_INFO = [
    ("휴대전화 번호", r"01[016789][-\s]?\d{3,4}[-\s]?\d{4}"),
    ("이메일 주소", r"[\w.+-]+@[\w-]+\.[\w.]+"),
    ("주민등록번호", r"\d{6}\s*[-–]\s*[1-4]\d{6}"),
    ("학년·반 표기", r"\d\s*학년\s*\d\s*반"),
]

SENT_END = re.compile(r"(?<=[다요])\.(?=\s|$)|(?<=[”\"'’])\.(?=\s|$)|[!?](?=\s|$)")
QUOTE_RE = re.compile(r"[“]([^”]{2,400})[”]|\"([^\"]{2,400})\"")
DATE_YMD = re.compile(r"(\d{4})\s*[.\-년]\s*(\d{1,2})\s*[.\-월]\s*(\d{1,2})\s*[.일]?\s*\(?([월화수목금토일])?\)?")
DATE_MD_W = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*\(\s*([월화수목금토일])\s*\)")
ORG_FULL = "전북특별자치도교육청"


# ─────────────────────────────────────────────────────────────
# 입력 파싱
# ─────────────────────────────────────────────────────────────

def load(path: str) -> Dict[str, object]:
    """파일을 읽어 구조를 잡는다. hwp/hwpx 는 전용 파서를 쓴다."""
    if path.lower().endswith((".hwp", ".hwpx")):
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        try:
            import hwp_text
        except ImportError:
            raise SystemExit("hwp 파일을 읽으려면 같은 폴더에 hwp_text.py 가 있어야 합니다.")
        info = hwp_text.parse_press_release(path)
        if info.get("error"):
            raise SystemExit("파일을 읽지 못했습니다: %s" % info["error"])
        return {
            "제목": info.get("제목", ""),
            "부제": list(info.get("부제") or []),
            "본문": list(info.get("본문") or []),
            "배포일": info.get("배포일", ""),
            "보도시점": info.get("보도시점", ""),
            "부서": "",
            "raw": "\n".join(info.get("paragraphs") or []),
            "fmt": "hwp",
        }
    with open(path, "r", encoding="utf-8-sig") as f:
        return parse(f.read())


def parse(text: str) -> Dict[str, object]:
    """세 가지 입력 형식을 모두 받아 구조를 잡는다."""
    doc: Dict[str, object] = {
        "제목": "", "부제": [], "본문": [],
        "배포일": "", "보도시점": "", "부서": "", "raw": text, "fmt": "plain",
    }
    lines = text.splitlines()

    # ① ■ 머리표 형식
    if re.search(r"^\s*■\s*본문", text, re.M):
        doc["fmt"] = "paste"
        section = ""
        for ln in lines:
            m = re.match(r"^\s*■\s*(제목|부제|본문|머리말\s*표|담당\s*부서)", ln)
            if m:
                section = re.sub(r"\s+", "", m.group(1))
                continue
            s = ln.strip()
            if not s:
                continue
            if section == "제목" and not doc["제목"]:
                doc["제목"] = s
            elif section == "부제":
                doc["부제"].append(s)          # type: ignore[union-attr]
            elif section == "본문":
                doc["본문"].append(s)          # type: ignore[union-attr]
            elif section == "머리말표":
                if "배포일" in s:
                    doc["배포일"] = s
                elif "보도시점" in s:
                    doc["보도시점"] = s
            elif section == "담당부서" and not doc["부서"]:
                doc["부서"] = s
        return doc

    # ② draft.txt 형식 (제목: / 부제: / [본문])
    if re.search(r"^\s*\[\s*본문\s*\]", text, re.M):
        doc["fmt"] = "draft"
        in_body = False
        for ln in lines:
            if re.match(r"^\s*\[\s*본문\s*\]\s*$", ln):
                in_body = True
                continue
            s = ln.strip()
            if in_body:
                if s:
                    doc["본문"].append(s)      # type: ignore[union-attr]
                continue
            m = re.match(r"^\s*([가-힣]+)\s*[:：]\s*(.*)$", ln)
            if not m:
                continue
            k, v = m.group(1), m.group(2).strip()
            if k == "제목":
                doc["제목"] = v
            elif k in ("부제", "부제목"):
                if v:
                    doc["부제"].append(v)      # type: ignore[union-attr]
            elif k == "배포일":
                doc["배포일"] = v
            elif k == "보도시점":
                doc["보도시점"] = v
            elif k in ("부서", "담당부서"):
                doc["부서"] = v
        return doc

    # ③ 그냥 붙여넣은 본문
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        paras = [l.strip() for l in lines if l.strip()]
    body_idx = [i for i, p in enumerate(paras) if p.startswith(("○", "◯"))]
    if body_idx:
        start = body_idx[0]
        head = [p for p in paras[:start] if len(p) >= 6]
        if head:
            doc["제목"] = head[0]
            doc["부제"] = head[1:]
        doc["본문"] = [paras[i] for i in body_idx]
    else:
        if len(paras) >= 2:
            doc["제목"] = paras[0]
            doc["본문"] = paras[1:]
        else:
            doc["본문"] = paras
    return doc


# ─────────────────────────────────────────────────────────────
# 유형 추정
# ─────────────────────────────────────────────────────────────

TYPE_HINTS = [
    ("personnel", r"인사\s*(?:발표|단행)|임용|위촉|부임|취임|합격자\s*발표|부교육감"),
    ("visit", r"^\S{2,4}\s*교육감[,\s“\"]|교육감,\s|권한대행[,\s]"),
    ("agreement", r"협약|MOU|맞손|손잡|간담회|협의회|공감\s*토크"),
    ("recruit", r"모집|공모|신청하세요|접수"),
    ("award", r"수상|표창|선정(?:됐|된)|인증|승인|최우수|우승|메달"),
    ("notice", r"공고|시험장|원서\s*접수|예비소집|개통"),
    ("plan", r"종합\s*계획|기본\s*계획|중장기|비전\s*발표|로드맵"),
    ("result", r"성과|결과|절감|향상|증가|전국\s*최초|분석|달성|돌파"),
    ("event", r"개최|운영|실시|열려|마무리|성료|캠프|연수|설명회|워크숍|대회"),
    ("donation", r"기증|기탁|위문|후원|성금|장학금"),
    ("campaign", r"캠페인|확산|근절|동참"),
    ("policy", r"추진|도입|시행|지원|확대|강화|구축|마련|높인다|돕는다|앞장"),
]


def guess_type(doc: Dict[str, object]) -> str:
    hay = str(doc["제목"]) + " " + " ".join(str(x) for x in doc["부제"])  # type: ignore[union-attr]
    body = " ".join(str(x) for x in doc["본문"])                          # type: ignore[union-attr]
    for code, pat in TYPE_HINTS:
        if re.search(pat, hay) or re.search(pat, body[:200]):
            return code
    return "all"


# ─────────────────────────────────────────────────────────────
# 검사
# ─────────────────────────────────────────────────────────────

class Report:
    def __init__(self) -> None:
        self.items: List[Tuple[str, str, str]] = []   # (level, 항목, 설명)

    def err(self, name: str, msg: str) -> None:
        self.items.append(("✗", name, msg))

    def warn(self, name: str, msg: str) -> None:
        self.items.append(("⚠", name, msg))

    def ok(self, name: str, msg: str) -> None:
        self.items.append(("✓", name, msg))

    def count(self, level: str) -> int:
        return sum(1 for l, _, _ in self.items if l == level)


def strip_bullet(s: str) -> str:
    return re.sub(r"^[○◯]\s*", "", s)


def check(doc: Dict[str, object], type_code: str) -> Report:
    r = Report()
    title = str(doc["제목"]).strip()
    subs = [str(s).strip() for s in doc["부제"]]          # type: ignore[union-attr]
    body = [str(p).strip() for p in doc["본문"]]          # type: ignore[union-attr]
    body_plain = [strip_bullet(p) for p in body]
    body_text = "\n\n".join(body_plain)
    full_text = str(doc["raw"])

    name, warn_lo, target_lo, target_hi, warn_hi = LENGTH_STANDARDS[type_code]

    # ── 분량 ──
    chars = len(body_text.replace("\n\n", ""))
    chars_ns = len(re.sub(r"\s", "", body_text))
    if not body:
        r.err("본문", "본문을 찾지 못했습니다. 입력 형식을 확인하세요.")
    elif chars < warn_lo:
        r.warn("본문 분량", "%d자 — %s 하위 10%% 미만입니다(목표 %d~%d자). "
                            "글을 늘리지 말고 빠진 정보를 확인하세요."
               % (chars, name, target_lo, target_hi))
    elif chars > warn_hi:
        r.warn("본문 분량", "%d자 — 상한선 %d자를 넘었습니다. 두 건으로 나눌지 검토하세요."
               % (chars, warn_hi))
    elif target_lo <= chars <= target_hi:
        r.ok("본문 분량", "%d자 (공백 제외 %d자) — %s 목표 %d~%d자 안"
             % (chars, chars_ns, name, target_lo, target_hi))
    else:
        r.ok("본문 분량", "%d자 (공백 제외 %d자) — %s 목표 %d~%d자에서 벗어나나 정상 범위"
             % (chars, chars_ns, name, target_lo, target_hi))

    # ── 제목 ──
    if not title:
        r.err("제목", "제목이 없습니다.")
    else:
        n = len(title)
        if n > TITLE_HARD_MAX:
            r.err("제목 길이", "%d자 — %d자를 넘었습니다. 줄이세요. (목표 %d~%d자)"
                  % (n, TITLE_HARD_MAX, TITLE_MIN, TITLE_MAX))
        elif not (TITLE_WARN_LO <= n <= TITLE_WARN_HI):
            r.warn("제목 길이", "%d자 — 실측 상·하위 5%% 밖입니다. (목표 %d~%d자)"
                   % (n, TITLE_MIN, TITLE_MAX))
        elif TITLE_MIN <= n <= TITLE_MAX:
            r.ok("제목 길이", "%d자 — 목표 %d~%d자 안" % (n, TITLE_MIN, TITLE_MAX))
        else:
            r.ok("제목 길이", "%d자 — 목표(%d~%d자)에서 벗어나나 정상 범위"
                 % (n, TITLE_MIN, TITLE_MAX))
        if re.search(r"[!?]\s*$", title):
            r.warn("제목 부호", "느낌표·물음표로 끝납니다. 실측 0.7%로 거의 쓰지 않습니다.")

    # ── 부제 ──
    if not subs:
        r.err("부제", "부제가 없습니다. 실측 93.4%가 부제를 씁니다.")
    else:
        if len(subs) > 2:
            r.warn("부제 개수", "%d개 — 1개가 기본(73.5%%), 2개까지 권장" % len(subs))
        longest = max(len(s) for s in subs)
        if not (SUB_HARD_MIN <= longest <= SUB_HARD_MAX):
            r.err("부제 길이", "%d자 — 실측 범위를 크게 벗어났습니다. (목표 %d~%d자)"
                  % (longest, SUB_MIN, SUB_MAX))
        elif not (SUB_WARN_LO <= longest <= SUB_WARN_HI):
            r.warn("부제 길이", "%d자 — 실측 상·하위 5%% 밖입니다. (목표 %d~%d자)"
                   % (longest, SUB_MIN, SUB_MAX))
        elif SUB_MIN <= longest <= SUB_MAX:
            r.ok("부제 길이", "%d자 — 목표 %d~%d자 안" % (longest, SUB_MIN, SUB_MAX))
        else:
            r.ok("부제 길이", "%d자 — 목표(%d~%d자)에서 벗어나나 정상 범위"
                 % (longest, SUB_MIN, SUB_MAX))
        if not any("…" in s for s in subs):
            r.warn("부제 구조", "‘…’ 로 두 정보를 잇는 구조를 권장합니다. (새 서식 80.0%)")
        if not any(re.search(r"\d", s) for s in subs):
            r.warn("부제 숫자", "숫자가 없습니다. 실측 79.3%가 숫자를 넣습니다.")

    # ── 문단 구조 ──
    if body:
        n = len(body)
        if not (PARA_WARN_LO <= n <= PARA_WARN_HI):
            r.warn("문단 수", "%d문단 — 실측 상·하위 5%% 밖입니다. (목표 %d~%d문단)"
                   % (n, PARA_MIN, PARA_MAX))
        elif PARA_MIN <= n <= PARA_MAX:
            r.ok("문단 수", "%d문단 — 목표 %d~%d문단 안" % (n, PARA_MIN, PARA_MAX))
        else:
            r.ok("문단 수", "%d문단 — 목표(%d~%d)에서 벗어나나 정상 범위"
                 % (n, PARA_MIN, PARA_MAX))

        multi = [i + 1 for i, p in enumerate(body_plain)
                 if len([s for s in SENT_END.split(p) if s.strip()]) > 1]
        if multi:
            r.err("한 문단 한 문장", "%s번 문단에 문장이 2개 이상입니다. "
                                     "실측 90.8%%가 한 문단 한 문장입니다."
                  % ", ".join(map(str, multi)))
        else:
            r.ok("한 문단 한 문장", "모든 문단이 한 문장입니다")

        no_bullet = [i + 1 for i, p in enumerate(body) if not p.startswith(("○", "◯"))]
        if no_bullet and doc.get("fmt") == "draft":
            r.ok("문단부호 ○", "draft 형식 — make_hwpx.py 가 자동으로 붙입니다")
        elif no_bullet:
            r.warn("문단부호 ○", "%s번 문단에 ○ 가 없습니다. HWP 본문은 99.8%%가 ○ 로 시작합니다."
                   % ", ".join(map(str, no_bullet)))

    # ── 리드문 ──
    if body_plain:
        lead = body_plain[0]
        if not (LEAD_WARN_LO <= len(lead) <= LEAD_WARN_HI):
            r.warn("리드문 길이", "%d자 — 실측 상·하위 5%% 밖입니다. (목표 %d~%d자)"
                   % (len(lead), LEAD_MIN, LEAD_MAX))
        else:
            r.ok("리드문", "%d자 (목표 %d~%d자)" % (len(lead), LEAD_MIN, LEAD_MAX))
        if not lead.startswith(ORG_FULL):
            if re.match(r"^(전북교육청|도교육청)", lead):
                r.err("리드문 시작", "약칭으로 시작합니다. 첫 등장은 ‘%s’ 여야 합니다. "
                                     "(4,212건 중 약칭 시작은 4건뿐)" % ORG_FULL)
            else:
                r.warn("리드문 시작", "기관 정식명칭으로 시작하지 않습니다. (실측 78.9%가 정식명칭)")

    # ── 인용문 ──
    quotes = [m.group(1) or m.group(2) for m in QUOTE_RE.finditer(body_text)]
    if not quotes:
        r.warn("인용문", "인용문이 없습니다. 실측 95.3%가 인용문을 씁니다. "
                         "발언 자료가 없어도 [검토용] 표시를 달아 초안을 넣으세요.")
    else:
        if body_plain and not QUOTE_RE.search(body_plain[-1]):
            r.warn("인용문 위치", "마지막 문단이 인용문이 아닙니다. 실측 86.5%가 인용문으로 끝맺습니다.")
        bad = [len(q) for q in quotes if not (QUOTE_WARN_LO <= len(q) <= QUOTE_WARN_HI)]
        if bad:
            r.warn("인용문 길이", "%s자 도막이 실측 상·하위 5%% 밖입니다. (목표 %d~%d자)"
                   % (", ".join(map(str, bad)), QUOTE_MIN, QUOTE_MAX))
        else:
            r.ok("인용문", "%d도막 (목표 %d~%d자)" % (len(quotes), QUOTE_MIN, QUOTE_MAX))

    # ── 날짜와 요일 ──
    mismatch, checked = [], 0
    for m in DATE_YMD.finditer(full_text):
        y, mo, d, w = m.group(1), m.group(2), m.group(3), m.group(4)
        if not w:
            continue
        checked += 1
        try:
            real = WEEKDAYS[date(int(y), int(mo), int(d)).weekday()]
        except ValueError:
            r.err("날짜 오류", "%s. %s. %s. 은 없는 날짜입니다." % (y, mo, d))
            continue
        if real != w:
            mismatch.append("%s.%s.%s.(%s) → 실제 %s요일" % (y, mo, d, w, real))
    this_year = date.today().year
    for m in DATE_MD_W.finditer(full_text):
        mo, d, w = int(m.group(1)), int(m.group(2)), m.group(3)
        checked += 1
        try:
            real = WEEKDAYS[date(this_year, mo, d).weekday()]
        except ValueError:
            r.err("날짜 오류", "%d월 %d일 은 없는 날짜입니다." % (mo, d))
            continue
        if real != w:
            mismatch.append("%d월 %d일(%s) → %d년 기준 실제 %s요일" % (mo, d, w, this_year, real))
    if mismatch:
        r.err("날짜·요일 불일치", " / ".join(mismatch))
    elif checked:
        r.ok("날짜·요일", "%d건 확인, 모두 일치" % checked)

    # ── 금지·주의 표현 ──
    found_ban = [n for n, p in BANNED if re.search(p, full_text)]
    if found_ban:
        r.err("금지 표현", "%s — 4,212건에서 0회이거나 폐기된 표기입니다."
              % ", ".join(found_ban))
    else:
        r.ok("금지 표현", "없음")
    # 제목·부제·본문을 함께 본다 (과장 표현은 제목에서 더 자주 나온다)
    checked_text = "\n".join([title] + subs + body_plain)
    found_caution = [n for n, p in CAUTION if re.search(p, checked_text)]
    if found_caution:
        r.warn("주의 표현", "%s — 근거가 있는지 확인하세요." % ", ".join(found_caution))

    # ── 공공언어 (국립국어원 공문서등 평가 기준) ──
    hit_err = [n for n, p in PL_ERROR if re.search(p, checked_text)]
    hit_sp = [n for n, p in PL_SPACING if re.search(p, checked_text)]
    hit_lw = [n for n, p in PL_LOANWORD if re.search(p, checked_text)]
    if hit_err:
        r.err("공공언어 — 어휘·번역 투", " / ".join(hit_err))
    if hit_sp:
        r.err("공공언어 — 띄어쓰기", " / ".join(hit_sp))
    if hit_lw:
        r.err("공공언어 — 외래어 표기법", " / ".join(hit_lw))
    if not (hit_err or hit_sp or hit_lw):
        r.ok("공공언어", "어휘·번역 투·띄어쓰기·외래어 표기 이상 없음")

    hit_tr = [n for n, p in PL_TRANS if re.search(p, checked_text)]
    if hit_tr:
        r.warn("공공언어 — 번역 투",
               "%s — 없앨 수 있으면 없애세요." % " / ".join(hit_tr))

    hit_tone = [n for n, p in PL_TONE if re.search(p, checked_text)]
    if hit_tone:
        r.warn("공공언어 — 권위적·차별적 표현", "%s — 문맥을 확인하세요." % " / ".join(hit_tone))

    # 사업명 안에 있으면 그대로 두는 것이라 오류로 잡지 않는다
    hit_soft = [n for n, p in PL_LOAN_SOFT if re.search(p, checked_text)]
    if hit_soft:
        r.warn("공공언어 — 외래어 (검토)",
               "%s — 공식 사업명 안이면 그대로 두고, 설명하는 문장이면 바꾸세요."
               % " / ".join(hit_soft[:8])
               + (" 외 %d건" % (len(hit_soft) - 8) if len(hit_soft) > 8 else ""))

    # ── 중복 문장 ──
    norm = [re.sub(r"\s+", "", p) for p in body_plain]
    dup = []
    for i in range(len(norm)):
        for j in range(i + 1, len(norm)):
            if not norm[i] or not norm[j]:
                continue
            if norm[i] == norm[j]:
                dup.append("%d·%d번 문단이 같습니다" % (i + 1, j + 1))
            else:
                a, b = set(norm[i]), set(norm[j])
                if len(a) > 12 and len(a & b) / max(1, len(a | b)) > 0.82:
                    dup.append("%d·%d번 문단이 매우 비슷합니다" % (i + 1, j + 1))
    if dup:
        r.warn("중복·유사 문단", " / ".join(dup[:5]))

    # ── [검토용] 잔존 ──
    n_draft = len(re.findall(r"\[검토용\]", full_text))
    if n_draft:
        r.warn("검토용 발언 초안",
               "%d곳에 [검토용] 이 남아 있습니다. 발언자에게 확인한 뒤 "
               "표시를 지우십시오. 확인 전에는 배포하면 안 됩니다." % n_draft)

    # ── 개인정보 ──
    hits = []
    for n, p in PERSONAL_INFO:
        found = re.findall(p, full_text)
        if found:
            hits.append("%s %d건" % (n, len(found)))
    if hits:
        r.warn("개인정보 의심", "%s — 공개해도 되는 정보인지 확인하세요." % ", ".join(hits))

    # ── 확인 필요 ──
    need = len(re.findall(r"\[확인\s*필요[^\]]*\]", full_text))
    if need:
        r.warn("확인 필요 항목", "%d곳이 남아 있습니다. 발행 전에 채우세요." % need)

    return r


# ─────────────────────────────────────────────────────────────
# 출력
# ─────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="전북교육청 보도자료 검수")
    ap.add_argument("path", nargs="?", help="검수할 파일 (.txt / .md / .hwpx / .hwp)")
    ap.add_argument("--type", dest="type_code", default=None,
                    help="보도자료 유형 코드 (생략하면 자동 추정)")
    ap.add_argument("--list-types", action="store_true", help="유형 코드 목록을 보여준다")
    ap.add_argument("--quiet", action="store_true", help="통과 항목은 숨긴다")
    args = ap.parse_args()

    if args.list_types:
        print("유형 코드           이름                   표준 분량")
        print("-" * 58)
        for code, (name, _p10, t1, t2, _hi) in LENGTH_STANDARDS.items():
            print("%-18s %-20s %d~%d자" % (code, name, t1, t2))
        return 0

    if not args.path:
        ap.print_help()
        return 1
    if not os.path.exists(args.path):
        print("파일이 없습니다: %s" % os.path.abspath(args.path))
        return 1

    doc = load(args.path)
    code = args.type_code or guess_type(doc)
    if code not in LENGTH_STANDARDS:
        print("알 수 없는 유형 코드: %s  (--list-types 로 확인)" % code)
        return 1
    guessed = args.type_code is None

    rep = check(doc, code)

    print("=" * 62)
    print("보도자료 검수 결과")
    print("=" * 62)
    print("파일   : %s" % os.path.basename(args.path))
    print("유형   : %s (%s)%s" % (LENGTH_STANDARDS[code][0], code,
                                  "  ※ 자동 추정" if guessed else ""))
    print("제목   : %s" % (doc["제목"] or "(없음)"))
    print("-" * 62)

    for level, name, msg in rep.items:
        if args.quiet and level == "✓":
            continue
        print(" %s %-14s %s" % (level, name, msg))

    n_err, n_warn = rep.count("✗"), rep.count("⚠")
    print("-" * 62)
    print("오류 %d건 / 경고 %d건 / 통과 %d건" % (n_err, n_warn, rep.count("✓")))
    if n_err:
        print("\n✗ 오류는 고쳐야 합니다.")
    if n_warn:
        print("⚠ 경고는 자동으로 판단할 수 없는 항목입니다. 사람이 확인하세요.")
    print("\n※ 이 검수는 형식만 봅니다. 사실관계와 인용문 진위는 담당자가 확인해야 합니다.")
    print("=" * 62)
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
