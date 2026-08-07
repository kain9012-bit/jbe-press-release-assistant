#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyze_corpus.py — 수집한 보도자료를 실측 분석하여 작성 기준의 근거를 산출한다. (v1.0)

collect_corpus.py 가 만든 corpus.csv 를 읽어
 (1) 보도자료 유형을 규칙 기반으로 분류하고
 (2) 유형별 분량 통계(중앙값·사분위수·백분위수·Tukey 이상치)를 산출하고
 (3) 제목·리드문·인용문 구조와 어휘 사용 실태를 집계한다.

평균을 목표 분량으로 쓰지 않는다. 보도자료 분량은 소수의 초장문 때문에
오른쪽 꼬리가 긴 비대칭 분포이므로, 중앙값과 사분위범위(IQR)를 기준으로 삼는다.

────────────────────────────────────────────────────────────────
[실행]
    python analyze_corpus.py --in ..\\data\\corpus.csv --outdir ..\\data

[산출물]
    data/metrics-records.csv     건별 측정값 + 분류된 유형
    data/metrics-summary.csv     유형별 분량 통계 (기준표의 근거)
    data/vocabulary-frequency.csv 어휘·표현 빈도
    data/analysis-output.md      사람이 읽는 분석 결과 요약

[의존성] 파이썬 표준 라이브러리만 사용. pip install 불필요.
────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

csv.field_size_limit(10 ** 7)

# ─────────────────────────────────────────────────────────────
# 1. 보도자료 유형 분류 규칙
#    위에서부터 순서대로 검사하여 첫 번째로 맞는 유형을 주유형으로 삼는다.
#    맞는 규칙이 여러 개면 두 번째 것을 보조유형으로 기록한다.
#    어디에도 걸리지 않으면 'unclassified' 로 남긴다 — 임의로 배정하지 않는다.
# ─────────────────────────────────────────────────────────────

TYPE_RULES: List[Tuple[str, str, str, str]] = [
    # (코드, 한글명, 제목에서 찾을 패턴, 리드문에서 찾을 패턴)
    ("clarify", "긴급안내·사실설명형",
     r"설명자료|해명|바로잡|사실과\s*다|입장문|보도에\s*대한|알려드립니다",
     r"보도와\s*관련|사실과\s*다르|해명"),

    ("personnel", "인사·조직 발표형",
     r"인사\s*(?:발표|단행|이동)|지방공무원\s*인사|합격자\s*?발표|임용|위촉|부임|취임|"
     r"명예퇴임|부교육감|교육장\s*(?:임명|인사)|채용\s*(?:공고|평균|경쟁률)|직원\s*채용",
     r"인사를?\s*(?:발표|단행)|위촉했다|합격자를?\s*발표|임용(?:했|한다|장)|부임했다|취임했다"),

    ("visit", "교육감 현장 행보형",
     r"^\S{2,4}\s*교육감[,\s“\"']|교육감,\s|교육감\s*[“\"']|교육감이?\s*(?:방문|찾|격려|점검|만난)|"
     r"권한대행[,\s“\"']",
     r"^\S{2,4}\s*(?:전북특별자치도|전라북도)?교육감(?:이|은|께서)|교육감이\s*(?:방문|찾)|"
     r"^\S{2,4}\s*(?:부교육감|권한대행)"),

    ("agreement", "협약·간담회형",
     r"협약|업무\s*협약|MOU|맞손|손\s*(?:을)?\s*맞잡|손잡|간담회|협의회|협의체|공감\s*토크|"
     r"업무\s*협력|자매결연|상생|함께\s*(?:연다|한다)|교육협력",
     r"협약을?\s*체결|간담회를?\s*(?:개최|열)|협약식|협의회를?\s*(?:개최|열)|맞손|손을\s*맞잡"),

    ("recruit", "공모·모집형",
     r"모집|공모|신청하세요|참가자\s*모집|접수|참여\s*(?:학생|학교)\s*모집|지원자\s*모집|선발한다",
     r"모집한다|신청을?\s*받|공모한다|접수한다|선발한다|참가자를?\s*모집"),

    ("award", "수상·선정·평가결과형",
     r"수상|표창|장관상|대통령상|최우수|우수기관|영예|쾌거|우승|금상|은상|동상|메달|감사패|"
     r"1위|대상\s*수상|인증(?:\s*획득)?|승인|선정(?:됐|된|되)|최종\s*선정|모두\s*선정|"
     r"신규\s*지정|지정(?:됐|돼|되)",
     r"선정됐다|수상했다|표창을?\s*받|차지했다|인증(?:을)?\s*받|승인(?:을)?\s*받|우승"),

    ("notice", "공고·안내형",
     r"공고|안내|시험장|원서\s*접수|고시|일정\s*변경|휴업|예비소집|수험표|유의사항|개통|배부",
     r"공고했다|안내했다|공고한다|배부한다|개통한다|개통했다"),

    ("plan", "기획·종합정책형",
     r"종합\s*계획|기본\s*계획|중장기|비전\s*(?:선포|발표)|백서|마스터플랜|로드맵|종합\s*대책|"
     r"경영\s*계획|결산\]|10대\s*제안|정책\s*제안",
     r"종합\s*계획을?|기본\s*계획을?|비전을?\s*발표|경영계획"),

    ("result", "성과·결과 발표형",
     r"성과|결과|절감|효과|향상|증가|감소|전국\s*최초|국내\s*최초|전북\s*최초|최다|분석|집계|"
     r"달성|돌파|나타나|기록|경쟁률|등급|만점|난도|[↑↓]",
     r"나타났다|분석한\s*결과|집계됐다|절감했다|것으로\s*조사|효과가|늘어났다|증가했다|돌파했다"),

    ("event", "행사·연수 개최형",
     r"개최|운영|실시|열려|열린다|열어|마무리|마쳐|성료|캠프|연수|축제|대회|워크숍|설명회|"
     r"발대식|한마당|체험|특강|박람회|콘퍼런스|컨퍼런스|포럼|세미나|토론회|공청회|시상식|"
     r"전시|공연|페스티벌|첫\s*걸음|첫걸음|출범|선포|제정",
     r"개최했다|개최한다|운영했다|운영한다|실시했다|실시한다|열렸다|열린다|진행했다|가졌다|"
     r"마무리했다|마쳤다"),

    ("donation", "기증·나눔형",
     r"기증|기탁|위문|후원|성금|장학금|나눔|헌혈|봉사|전달(?:한다|했다|식)",
     r"기증했다|기탁했다|전달했다|후원한다|성금을|장학금을?\s*(?:지급|전달)"),

    ("campaign", "캠페인·홍보형",
     r"캠페인|확산|문화\s*조성|함께해요|응원|근절|예방\s*(?:운동|캠페인)|동참",
     r"캠페인을?|확산에?\s*나선다|나섰다|동참한다"),

    ("policy", "정책·사업 발표형",
     r"추진|도입|시행|지원|확대|강화|구축|마련|배포|제작|증원|개선|나선다|총력|박차|높인다|"
     r"높여|돕는다|키운다|키워|앞장|지킨다|지키다|넓힌다|이끈다|만든다|만들어|만들|실현|조성|"
     r"활성화|개발|가동|모색|머리\s*맞|보듬|잇는다|잇고|선도|개방|추천|지정|전환|모은다|막는다|"
     r"완료|제공|꾸려|문\s*열|착수|운용|정비|확충|신설|증설|개편|시작|본격",
     r"추진한다|도입한다|시행한다|지원한다|확대한다|밝혔다|마련했다|나선다|제공한다|구축한다|"
     r"강화한다|개선한다"),
]

# 위 규칙에 하나도 걸리지 않을 때만 적용하는 최종 폴백 (리드문의 종결 표현 기준)
FALLBACK_RULES: List[Tuple[str, str]] = [
    ("event", r"개최|운영|실시|열렸|열린다|진행했다|가졌다"),
    ("policy", r"밝혔다|추진|지원|마련|계획이다|방침이다"),
]

TYPE_NAMES: Dict[str, str] = {c: n for c, n, _, _ in TYPE_RULES}
TYPE_NAMES["unclassified"] = "미분류"


def classify(title: str, lead: str) -> Tuple[str, str]:
    """(주유형, 보조유형) 을 반환.

    규칙을 순서대로 검사해 첫 번째로 맞는 것을 주유형, 두 번째를 보조유형으로 삼는다.
    아무것도 맞지 않으면 리드문 종결 표현으로 한 번 더 시도하고(보조유형에 'fallback' 표시),
    그래도 맞지 않으면 'unclassified' 로 남긴다. 임의로 배정하지 않는다.
    """
    hits: List[str] = []
    for code, _name, tpat, lpat in TYPE_RULES:
        if (tpat and re.search(tpat, title)) or (lpat and re.search(lpat, lead)):
            hits.append(code)
    if hits:
        return hits[0], (hits[1] if len(hits) > 1 else "")
    for code, pat in FALLBACK_RULES:
        if re.search(pat, lead):
            return code, "fallback"
    return "unclassified", ""


# ─────────────────────────────────────────────────────────────
# 2. 텍스트 측정
# ─────────────────────────────────────────────────────────────

SENT_END = re.compile(r"(?<=[다요])\.(?=\s|$)|(?<=[”\"'’])\.(?=\s|$)|[!?](?=\s|$)|\.(?=\s+[가-힣A-Z])")
QUOTE_RE = re.compile(r"[““]([^””]{2,400})[””]")
BULLET_RE = re.compile(r"[△▲◦○□■]")
NUMBER_RE = re.compile(r"\d[\d,\.]*")
ORG_FULL = "전북특별자치도교육청"
ORG_OLD = "전라북도교육청"
ORG_SHORT = "전북교육청"


def split_paragraphs(body: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", body or "") if p.strip()]


def split_sentences(text: str) -> List[str]:
    if not text.strip():
        return []
    parts = SENT_END.split(text)
    return [s.strip() for s in parts if s and s.strip()]


def nospace(s: str) -> int:
    return len(re.sub(r"\s", "", s or ""))


def measure(rec: Dict[str, str]) -> Optional[Dict[str, object]]:
    title = (rec.get("title") or "").strip()
    body = (rec.get("body") or "").strip()
    if not title or not body:
        return None

    paras = split_paragraphs(body)
    if not paras:
        return None
    lead = paras[0]
    sentences = split_sentences(body)

    quotes = QUOTE_RE.findall(body)
    quote_lens = [len(q) for q in quotes]

    # 인용문이 처음 등장하는 문단의 상대 위치(0.0=처음, 1.0=끝)
    quote_pos = ""
    for i, p in enumerate(paras):
        if QUOTE_RE.search(p):
            quote_pos = round(i / max(1, len(paras) - 1), 3) if len(paras) > 1 else 0.0
            break

    d = (rec.get("date") or "").strip()
    year = d[:4] if len(d) >= 4 and d[:4].isdigit() else ""

    main_type, sub_type = classify(title, lead)

    return {
        "data_sid": rec.get("data_sid", ""),
        "date": d,
        "year": year,
        "dept": (rec.get("dept") or "").strip(),
        "type": main_type,
        "type_name": TYPE_NAMES.get(main_type, main_type),
        "subtype": sub_type,
        "title": title,
        "title_chars": len(title),
        "title_chars_nospace": nospace(title),
        "title_has_org": int(ORG_FULL in title or ORG_SHORT in title or ORG_OLD in title),
        "title_has_quote": int(bool(re.search(r"[“”‘’\"']", title))),
        "title_has_number": int(bool(NUMBER_RE.search(title))),
        "body_chars": len(body),
        "body_chars_nospace": nospace(body),
        "n_paragraphs": len(paras),
        "n_sentences": len(sentences),
        "avg_sentence_chars": round(len(body) / len(sentences), 1) if sentences else 0,
        "sentences_per_para": round(len(sentences) / len(paras), 2),
        "lead_chars": len(lead),
        "lead_sentences": len(split_sentences(lead)),
        "lead_starts_with_org": int(lead.startswith(ORG_FULL) or lead.startswith(ORG_OLD)
                                    or lead.startswith(ORG_SHORT)),
        "n_quotes": len(quotes),
        "quote_chars_total": sum(quote_lens),
        "quote_chars_max": max(quote_lens) if quote_lens else 0,
        "quote_first_pos": quote_pos,
        "n_bullets": len(BULLET_RE.findall(body)),
        "n_numbers": len(NUMBER_RE.findall(body)),
        "uses_org_full": int(ORG_FULL in body),
        "uses_org_old": int(ORG_OLD in body),
        "uses_org_short": int(ORG_SHORT in body),
        "has_supt_paren": int(bool(re.search(r"\(교육감\s*\S{2,4}\)", body))),
        "body": body,   # 어휘 분석용 (CSV 에는 저장하지 않음)
    }


# ─────────────────────────────────────────────────────────────
# 3. 통계
# ─────────────────────────────────────────────────────────────

def percentile(sorted_vals: Sequence[float], p: float) -> float:
    """선형보간 백분위수. p 는 0~100."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * (p / 100.0)
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    if lo == hi:
        return float(sorted_vals[lo])
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo))


def describe(values: Sequence[float]) -> Dict[str, float]:
    v = sorted(float(x) for x in values)
    n = len(v)
    if n == 0:
        return {k: 0 for k in
                ("n", "mean", "sd", "min", "p10", "q1", "median", "q3", "p90", "max",
                 "iqr", "tukey_low", "tukey_high", "n_outliers")}
    mean = sum(v) / n
    sd = (sum((x - mean) ** 2 for x in v) / (n - 1)) ** 0.5 if n > 1 else 0.0
    q1, med, q3 = percentile(v, 25), percentile(v, 50), percentile(v, 75)
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "n": n,
        "mean": round(mean, 1),
        "sd": round(sd, 1),
        "min": v[0],
        "p10": round(percentile(v, 10), 1),
        "q1": round(q1, 1),
        "median": round(med, 1),
        "q3": round(q3, 1),
        "p90": round(percentile(v, 90), 1),
        "max": v[-1],
        "iqr": round(iqr, 1),
        "tukey_low": round(lo, 1),
        "tukey_high": round(hi, 1),
        "n_outliers": sum(1 for x in v if x < lo or x > hi),
    }


def rounded_range(lo: float, hi: float, step: int = 10) -> str:
    """기준표에 실을 사람이 읽기 쉬운 범위 문자열."""
    a = int(round(lo / step) * step)
    b = int(round(hi / step) * step)
    return "%d~%d자" % (a, b)


MIN_N_FOR_STANDARD = 20   # 이보다 표본이 적으면 독립 기준을 만들지 않는다


# ─────────────────────────────────────────────────────────────
# 4. 어휘 분석
# ─────────────────────────────────────────────────────────────

TARGET_EXPRESSIONS = [
    ("통해", r"통해"),
    ("위해", r"위해"),
    ("밝혔다", r"밝혔다"),
    ("계획이다", r"계획이다"),
    ("방침이다", r"방침이다"),
    ("기대된다/기대한다", r"기대(?:된다|한다|하고\s*있다)"),
    ("전망이다", r"전망이다"),
    ("나섰다/나선다", r"나(?:섰다|선다)"),
    ("마련됐다/마련했다", r"마련(?:됐다|했다|된)"),
    ("△ 나열", r"△"),
    ("~라며 인용", r"라며\s*[“\"]"),
    ("~고 말했다", r"고\s*말했다"),
    ("~고 강조했다", r"고\s*강조했다"),
    ("~고 당부했다", r"고\s*당부했다"),
    ("도교육청 약칭", r"도교육청"),
    ("이번", r"이번"),
    ("적극", r"적극"),
    ("최선을 다하", r"최선을\s*다하"),
    ("아낌없이/아끼지 않", r"아(?:낌없이|끼지\s*않)"),
    ("총력", r"총력"),
]

CLICHE_WATCHLIST = [
    ("귀추가 주목된다", r"귀추가\s*주목"),
    ("~에 다름 아니다", r"에\s*다름\s*아니"),
    ("되어지다(이중피동)", r"되어(?:지|졌|진)"),
    ("불리우다", r"불리우"),
    ("~로 사료된다", r"사료된다"),
    ("한 마음 한 뜻", r"한\s*마음\s*한\s*뜻"),
    ("뜨거운 관심", r"뜨거운\s*(?:관심|호응)"),
    ("호평을 받았다", r"호평을\s*받"),
    ("성황리에", r"성황리에"),
    ("첫 걸음/힘찬 발걸음", r"(?:첫\s*걸음|힘찬\s*발걸음)"),
]

TOKEN_RE = re.compile(r"[가-힣A-Za-z][가-힣A-Za-z0-9]*")
STOP = {"및", "등", "이", "그", "저", "것", "수", "때", "위한", "대한", "있는", "있다", "한다", "했다"}


def vocabulary(records: List[Dict[str, object]]) -> Tuple[List[Tuple[str, int, int]],
                                                          List[Tuple[str, int, int, float]],
                                                          List[Tuple[str, int, int, float]]]:
    total_docs = len(records)
    tok_counter: Counter = Counter()
    tok_docs: Counter = Counter()
    for r in records:
        toks = TOKEN_RE.findall(str(r["body"]))
        tok_counter.update(t for t in toks if len(t) > 1 and t not in STOP)
        tok_docs.update(set(t for t in toks if len(t) > 1 and t not in STOP))
    top = [(w, c, tok_docs[w]) for w, c in tok_counter.most_common(200)]

    def scan(patterns):
        out = []
        for label, pat in patterns:
            rx = re.compile(pat)
            total = docs = 0
            for r in records:
                hits = len(rx.findall(str(r["body"])))
                total += hits
                if hits:
                    docs += 1
            out.append((label, total, docs,
                        round(100.0 * docs / total_docs, 1) if total_docs else 0.0))
        return out

    return top, scan(TARGET_EXPRESSIONS), scan(CLICHE_WATCHLIST)


# ─────────────────────────────────────────────────────────────
# 5. 출력
# ─────────────────────────────────────────────────────────────

RECORD_FIELDS = [
    "data_sid", "date", "year", "dept", "type", "type_name", "subtype", "title",
    "title_chars", "title_chars_nospace", "title_has_org", "title_has_quote",
    "title_has_number", "body_chars", "body_chars_nospace", "n_paragraphs",
    "n_sentences", "avg_sentence_chars", "sentences_per_para", "lead_chars",
    "lead_sentences", "lead_starts_with_org", "n_quotes", "quote_chars_total",
    "quote_chars_max", "quote_first_pos", "n_bullets", "n_numbers",
    "uses_org_full", "uses_org_old", "uses_org_short", "has_supt_paren",
]

SUMMARY_FIELDS = [
    "type", "type_name", "metric", "n", "mean", "sd", "min", "p10", "q1",
    "median", "q3", "p90", "max", "iqr", "tukey_low", "tukey_high", "n_outliers",
]

SUMMARY_METRICS = [
    ("body_chars", "본문 글자수(공백포함)"),
    ("body_chars_nospace", "본문 글자수(공백제외)"),
    ("title_chars", "제목 글자수"),
    ("lead_chars", "리드문 글자수"),
    ("n_paragraphs", "문단 수"),
    ("n_sentences", "문장 수"),
    ("avg_sentence_chars", "평균 문장 길이"),
    ("quote_chars_max", "최장 인용문 길이"),
]


def write_csv(path: str, fields: List[str], rows: List[Dict[str, object]]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    ap = argparse.ArgumentParser(description="보도자료 코퍼스 실측 분석")
    ap.add_argument("--in", dest="infile", default="../data/corpus.csv")
    ap.add_argument("--outdir", default="../data")
    ap.add_argument("--min-body", type=int, default=100,
                    help="본문이 이보다 짧으면 분석에서 제외(기본 100자)")
    args = ap.parse_args()

    if not os.path.exists(args.infile):
        print("입력 파일이 없습니다: %s" % os.path.abspath(args.infile))
        print("먼저 collect_corpus.py 를 실행하십시오.")
        return 1

    raw, records, skipped = 0, [], 0
    with open(args.infile, "r", encoding="utf-8-sig", newline="") as f:
        for rec in csv.DictReader(f):
            raw += 1
            m = measure(rec)
            if m is None or int(m["body_chars"]) < args.min_body:
                skipped += 1
                continue
            records.append(m)

    if not records:
        print("분석할 자료가 없습니다.")
        return 1

    os.makedirs(args.outdir, exist_ok=True)
    lines: List[str] = []

    def emit(s: str = "") -> None:
        print(s)
        lines.append(s)

    dates = sorted(r["date"] for r in records if r["date"])
    emit("# 전북교육청 보도자료 실측 분석 결과")
    emit()
    emit("- 분석일: %s" % date.today().isoformat())
    emit("- 원자료: `%s`" % os.path.basename(args.infile))
    emit("- 수집 건수: %d건 / 분석 대상: **%d건** (본문 %d자 미만 등 %d건 제외)"
         % (raw, len(records), args.min_body, skipped))
    if dates:
        emit("- 기간: %s ~ %s" % (dates[0], dates[-1]))
    emit()
    emit("> 측정 기준: 본문 글자수는 리드문·본문·인용문·향후계획을 포함하고,")
    emit("> 제목·부제·담당부서·연락처·첨부목록은 제외한다. 기본 기준은 **공백 포함**이다.")
    emit()

    # ── 유형 분포
    emit("## 1. 보도자료 유형 분포")
    emit()
    by_type: Dict[str, List[Dict[str, object]]] = defaultdict(list)
    for r in records:
        by_type[str(r["type"])].append(r)
    emit("| 유형 | 코드 | 건수 | 비율 |")
    emit("|---|---|---:|---:|")
    order = [c for c, _, _, _ in TYPE_RULES] + ["unclassified"]
    for code in order:
        grp = by_type.get(code, [])
        if not grp:
            continue
        emit("| %s | `%s` | %d | %.1f%% |"
             % (TYPE_NAMES[code], code, len(grp), 100.0 * len(grp) / len(records)))
    unc = len(by_type.get("unclassified", []))
    emit()
    emit("분류 성공률: **%.1f%%** (미분류 %d건)"
         % (100.0 * (len(records) - unc) / len(records), unc))
    emit()

    # ── 전체 분량
    emit("## 2. 전체 분량 분포")
    emit()
    emit("| 측정 항목 | n | 최소 | P10 | Q1 | **중앙값** | Q3 | P90 | 최대 | 평균 | 표준편차 |")
    emit("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key, label in SUMMARY_METRICS:
        s = describe([float(r[key]) for r in records])
        emit("| %s | %d | %g | %g | %g | **%g** | %g | %g | %g | %g | %g |"
             % (label, s["n"], s["min"], s["p10"], s["q1"], s["median"],
                s["q3"], s["p90"], s["max"], s["mean"], s["sd"]))
    emit()

    whole = describe([float(r["body_chars"]) for r in records])
    emit("평균(%g자)과 중앙값(%g자)의 차이는 %g자입니다. "
         "차이가 클수록 소수의 초장문이 평균을 끌어올린다는 뜻이며, "
         "이 때문에 기준으로 중앙값을 사용합니다."
         % (whole["mean"], whole["median"], round(whole["mean"] - whole["median"], 1)))
    emit()

    # ── 유형별 분량 기준
    emit("## 3. 유형별 분량 기준 (본문 글자수, 공백 포함)")
    emit()
    emit("| 유형 | n | 최소 권장(Q1) | **표준 권장(Q1~Q3)** | 상한선(Tukey) | 중앙값 | 채택 |")
    emit("|---|---:|---:|---|---:|---:|---|")
    summary_rows: List[Dict[str, object]] = []
    for code in order:
        grp = by_type.get(code, [])
        if not grp:
            continue
        s = describe([float(r["body_chars"]) for r in grp])
        usable = s["n"] >= MIN_N_FOR_STANDARD and code != "unclassified"
        if usable:
            emit("| %s | %d | %d자 | **%s** | %d자 | %d자 | ○ 독립 기준 |"
                 % (TYPE_NAMES[code], s["n"], int(s["q1"]),
                    rounded_range(s["q1"], s["q3"]), int(s["tukey_high"]),
                    int(s["median"])))
        else:
            # 표본이 적으면 사분위수·Tukey 경계가 의미를 갖지 못하므로 아예 제시하지 않는다.
            emit("| %s | %d | — | — | — | (%d자) | × 표본부족(<%d) → 전체 기준 적용 |"
                 % (TYPE_NAMES[code], s["n"], int(s["median"]), MIN_N_FOR_STANDARD))
        for key, label in SUMMARY_METRICS:
            st = describe([float(r[key]) for r in grp])
            row = {"type": code, "type_name": TYPE_NAMES[code], "metric": label}
            row.update(st)
            summary_rows.append(row)
    st = describe([float(r["body_chars"]) for r in records])
    emit("| **전체(기준 미달 유형에 적용)** | %d | %d자 | **%s** | %d자 | %d자 | ○ |"
         % (st["n"], int(st["q1"]), rounded_range(st["q1"], st["q3"]),
            int(st["tukey_high"]), int(st["median"])))
    for key, label in SUMMARY_METRICS:
        row = {"type": "__ALL__", "type_name": "전체", "metric": label}
        row.update(describe([float(r[key]) for r in records]))
        summary_rows.append(row)
    emit()
    emit("- **최소 권장** 미만이면 정보가 부족한 것이므로 내용을 보강한다.")
    emit("- **표준 권장**은 실제 보도자료의 절반이 속하는 구간이다. 기본 목표로 삼는다.")
    emit("- **상한선**을 넘으면 분할 발행을 검토한다. 분량을 채우려고 같은 내용을 반복하지 않는다.")
    emit("- 표본 20건 미만 유형은 독립 기준을 만들지 않고 전체 기준을 적용한다.")
    emit()

    # ── 제목
    emit("## 4. 제목")
    emit()
    ts = describe([float(r["title_chars"]) for r in records])
    emit("- 길이: 중앙값 **%d자**, 표준 구간 %s (Q1 %d ~ Q3 %d), 최대 %d자"
         % (ts["median"], rounded_range(ts["q1"], ts["q3"], 1),
            int(ts["q1"]), int(ts["q3"]), int(ts["max"])))
    emit("- 기관명 포함: **%.1f%%**"
         % (100.0 * sum(int(r["title_has_org"]) for r in records) / len(records)))
    emit("- 따옴표 사용: **%.1f%%**"
         % (100.0 * sum(int(r["title_has_quote"]) for r in records) / len(records)))
    emit("- 숫자 포함: **%.1f%%**"
         % (100.0 * sum(int(r["title_has_number"]) for r in records) / len(records)))
    emit()

    # ── 리드문
    emit("## 5. 리드문 (첫 문단)")
    emit()
    ls = describe([float(r["lead_chars"]) for r in records])
    lsent = describe([float(r["lead_sentences"]) for r in records])
    emit("- 길이: 중앙값 **%d자**, 표준 구간 %s"
         % (ls["median"], rounded_range(ls["q1"], ls["q3"], 5)))
    emit("- 문장 수: 중앙값 **%g개** (Q1 %g ~ Q3 %g)"
         % (lsent["median"], lsent["q1"], lsent["q3"]))
    emit("- 기관명으로 시작하는 비율: **%.1f%%**"
         % (100.0 * sum(int(r["lead_starts_with_org"]) for r in records) / len(records)))
    emit()

    # ── 인용문
    emit("## 6. 인용문")
    emit()
    withq = [r for r in records if int(r["n_quotes"]) > 0]
    emit("- 인용문 사용 비율: **%.1f%%** (%d/%d건)"
         % (100.0 * len(withq) / len(records), len(withq), len(records)))
    if withq:
        qn = describe([float(r["n_quotes"]) for r in withq])
        qm = describe([float(r["quote_chars_max"]) for r in withq])
        qp = describe([float(r["quote_first_pos"]) for r in withq
                       if r["quote_first_pos"] != ""])
        emit("- 인용문 개수(사용 건 기준): 중앙값 **%g개**" % qn["median"])
        emit("- 최장 인용문 길이: 중앙값 **%d자**, 표준 구간 %s"
             % (qm["median"], rounded_range(qm["q1"], qm["q3"], 5)))
        emit("- 첫 인용문 위치(0=처음 문단, 1=마지막 문단): 중앙값 **%.2f**" % qp["median"])
        emit("  → 값이 1에 가까울수록 인용문을 글 뒤쪽에 배치한다는 뜻입니다.")
    emit()

    # ── 표기
    emit("## 7. 기관명·표기 관행")
    emit()
    n = len(records)
    emit("| 표기 | 사용 건수 | 비율 |")
    emit("|---|---:|---:|")
    for label, key in (("전북특별자치도교육청", "uses_org_full"),
                       ("전북교육청(약칭)", "uses_org_short"),
                       ("전라북도교육청(옛 명칭)", "uses_org_old"),
                       ("(교육감 ○○○) 병기", "has_supt_paren")):
        c = sum(int(r[key]) for r in records)
        emit("| %s | %d | %.1f%% |" % (label, c, 100.0 * c / n))
    emit()
    byyear: Dict[str, Dict[str, int]] = defaultdict(lambda: {"old": 0, "full": 0, "n": 0})
    for r in records:
        y = str(r["year"])
        if not y:
            continue
        byyear[y]["n"] += 1
        byyear[y]["old"] += int(r["uses_org_old"])
        byyear[y]["full"] += int(r["uses_org_full"])
    emit("연도별 기관명 사용 (2024년 1월 전북특별자치도 출범 전후 확인용)")
    emit()
    emit("| 연도 | 건수 | 전라북도교육청 | 전북특별자치도교육청 |")
    emit("|---|---:|---:|---:|")
    for y in sorted(byyear):
        v = byyear[y]
        emit("| %s | %d | %.1f%% | %.1f%% |"
             % (y, v["n"], 100.0 * v["old"] / v["n"], 100.0 * v["full"] / v["n"]))
    emit()

    # ── 부서
    emit("## 8. 발행 부서 상위 15개")
    emit()
    dept_c = Counter(str(r["dept"]) for r in records if r["dept"])
    emit("| 부서 | 건수 | 비율 |")
    emit("|---|---:|---:|")
    for d, c in dept_c.most_common(15):
        emit("| %s | %d | %.1f%% |" % (d, c, 100.0 * c / n))
    emit()

    # ── 어휘
    top, targets, cliches = vocabulary(records)
    emit("## 9. 어휘·표현 사용 실태")
    emit()
    emit("### 9.1 자주 쓰는 표현 (전체 %d건 기준)" % n)
    emit()
    emit("| 표현 | 총 출현 | 사용 문서 | 문서 사용률 |")
    emit("|---|---:|---:|---:|")
    for label, total, docs, rate in sorted(targets, key=lambda x: -x[3]):
        emit("| %s | %d | %d | %.1f%% |" % (label, total, docs, rate))
    emit()
    emit("### 9.2 상투·비문 감시 목록")
    emit()
    emit("| 표현 | 총 출현 | 사용 문서 | 문서 사용률 | 판정 |")
    emit("|---|---:|---:|---:|---|")
    for label, total, docs, rate in cliches:
        verdict = ("실제로 쓰임 → 금지 목록에 넣되 사유 명시" if rate >= 1.0
                   else ("드물게 쓰임" if docs else "사용 사례 없음 → 금지 목록 유지"))
        emit("| %s | %d | %d | %.1f%% | %s |" % (label, total, docs, rate, verdict))
    emit()
    emit("### 9.3 고빈도 어절 상위 40")
    emit()
    emit("| 순위 | 어절 | 총 출현 | 사용 문서 |")
    emit("|---:|---|---:|---:|")
    for i, (w, c, dc) in enumerate(top[:40], 1):
        emit("| %d | %s | %d | %d |" % (i, w, c, dc))
    emit()

    # ── 미분류 표본
    if unc:
        emit("## 10. 미분류 표본 (분류 규칙 보완용)")
        emit()
        for r in by_type["unclassified"][:15]:
            emit("- (%s) %s" % (r["date"], r["title"]))
        emit()

    # ── 파일 저장
    rec_path = os.path.join(args.outdir, "metrics-records.csv")
    sum_path = os.path.join(args.outdir, "metrics-summary.csv")
    voc_path = os.path.join(args.outdir, "vocabulary-frequency.csv")
    md_path = os.path.join(args.outdir, "analysis-output.md")

    write_csv(rec_path, RECORD_FIELDS, records)
    write_csv(sum_path, SUMMARY_FIELDS, summary_rows)
    write_csv(voc_path, ["kind", "item", "total_count", "doc_count", "doc_rate_pct"],
              [{"kind": "target", "item": l, "total_count": t,
                "doc_count": d, "doc_rate_pct": r} for l, t, d, r in targets] +
              [{"kind": "cliche", "item": l, "total_count": t,
                "doc_count": d, "doc_rate_pct": r} for l, t, d, r in cliches] +
              [{"kind": "token", "item": w, "total_count": c,
                "doc_count": dc, "doc_rate_pct": round(100.0 * dc / n, 1)}
               for w, c, dc in top])
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print()
    print("=" * 56)
    print("저장 완료")
    for p in (rec_path, sum_path, voc_path, md_path):
        print("  - %s" % os.path.abspath(p))
    print("=" * 56)
    return 0


if __name__ == "__main__":
    sys.exit(main())
