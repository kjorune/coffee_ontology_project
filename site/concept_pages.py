"""Render the concept detail pages from public parts of the notes."""

import csv
import html
import re
from collections import defaultdict
from urllib.parse import urlencode, urlsplit


WIKI_LINK = re.compile(r"(?<!!)\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]+)?\]\]")
HEADING = re.compile(r"^##\s+(.+?)\s*$")
READING_BRANCH_LABEL = "읽는 갈래로 둔다"
FOOTNOTE = re.compile(r"^\[\^(\d+)\]:[ \t]*(.+?)[ \t]*$", re.M)


def public_url(value):
    try:
        url = str(value or "").strip()
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme in ("http", "https") and parts.hostname and not parts.username and not parts.password:
        return url
    return None


def sections(body):
    """Keep H3 and lower headings in their surrounding H2 sections."""
    out = []
    title, lines, fence = "", [], None
    for line in body.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            run = marker.group(1)
            if fence is None:
                fence = run
            elif run.startswith(fence):
                fence = None
        heading = HEADING.fullmatch(line) if fence is None else None
        if heading:
            if title or any(text.strip() for text in lines):
                out.append((title, "\n".join(lines)))
            title, lines = heading.group(1), []
        else:
            lines.append(line)
    if title or any(text.strip() for text in lines):
        out.append((title, "\n".join(lines)))
    return out


def sources_for(note, sources):
    evidence = "\n".join(body for title, body in sections(note["body"]) if title == "근거")
    names = dict.fromkeys(wiki_target(match) for match in WIKI_LINK.finditer(evidence))
    return [sources[name] for name in names if name in sources]


EVIDENCE_LABELS = {
    "Additional agronomic information": "추가 재배 정보",
    "Affective Assessment": "품질 인상 평가",
    "Arabica 품종 목록의 Typica 및 Bourbon 항목": "아라비카 품종 목록의 티피카와 부르봉 항목",
    "Brand Architecture": "브랜드 구조",
    "Certification Standards": "인증 기준",
    "Coffee Berry Disease": "커피열매병",
    "Coffee Leaf Rust": "커피잎녹병",
    "Coffee plantations": "커피 농장",
    "Coffee sector business archetypes and characteristics": "커피 업계의 사업 유형과 특징",
    "Delivery Modalities": "유통·배송 방식",
    "Descriptive Assessment": "묘사 평가",
    "Genetic Description": "유전적 특성",
    "How much caffeine is it safe to consume": "안전한 카페인 섭취량",
    "Instant or soluble coffee": "인스턴트 커피",
    "Quality and coffee cultivation": "품질과 커피 재배",
    "Quality Potential": "품질 잠재력",
    "Roasted coffee assessment": "로스팅 커피 평가",
    "The Coffee Ceremony": "커피 의식",
    "The CVA Framework": "커피 가치 평가 체계",
    "The Newly Adopted Standards": "새로 채택한 표준",
    "The Original Coffee Brewing Control Chart": "커피 추출 관리표 원본",
    "The Waves of Coffee": "커피 문화의 변화 흐름",
    "Turkish Coffee Culture and Tradition": "튀르키예 커피 문화와 전통",
    "Vending and Office Coffee Service": "자판기와 사무실 커피 서비스",
    "Accepted Species": "인정된 종",
    "High and upper ends": "고가·최상위 시장",
    "The SCA defines specialty coffee as": "SCA의 스페셜티 커피 정의",
    "Yield Potential": "잠재 수량",
    "Sales Channels": "판매 경로",
    "Published standards": "발표된 표준",
    "Daily Prices": "일별 가격",
    "Dry process": "내추럴 가공",
    "Magazine Issue": "잡지 호",
    "Bean Size": "콩 크기",
    "Crop Area": "재배 면적",
    "Box C": "글상자 C",
    "Box D": "글상자 D",
    "Please Note": "참고 사항",
    "Low end": "저가 시장",
    "Strategize Step": "전략 수립 단계",
    "Field performance": "현장 재배 성과",
    "Disease resistance": "병 저항성",
    "Growing altitude": "재배 고도",
    "Stature": "나무 크기",
    "Lineage": "계보",
    "History": "이력",
    "Background": "배경",
    "Breeder": "육종자",
    "Abstract": "초록",
    "Introduction": "서론",
    "Methods": "연구 방법",
    "Results": "결과",
    "Discussion": "논의",
    "Conclusions": "결론",
    "Conclusion": "결론",
    "Description": "설명",
    "Ecology": "생태",
    "Classification": "분류",
    "Processing": "가공",
    "Processes": "공정",
    "Production": "생산",
    "Trade": "무역",
    "Marketing": "마케팅",
    "Branding": "브랜드 전략",
    "Retail": "소매",
    "Scope": "적용 범위",
    "Preface": "머리말",
    "Figure": "그림",
    "Table": "표",
    "Rule": "규칙",
    "Dehusking": "껍질 제거",
    "Coffee Summary": "커피 현황 요약",
    "Annex": "부록",
    "Application dates": "적용 시작일",
    "Applications and Concluding Remarks": "활용 사례와 맺음말",
    "About 4C": "4C 소개",
    "Our journey": "4C의 발자취",
    "Area and production": "재배 면적과 생산량",
    "Brief synthesis": "종합 설명",
    "Brew ratio": "추출 비율",
    "Brew time, flow rate, dose, grind size": "추출 시간, 유량, 커피 투입량, 분쇄도",
    "Climate change": "기후 변화",
    "Coffee auctions": "커피 경매",
    "Coffee cups": "커피 컵",
    "Coffee grinds after use": "추출 후 커피 찌꺼기",
    "Coffee pods/capsules": "커피 포드와 캡슐",
    "Coffee Value Assessment": "커피 가치 평가",
    "Common diseases and pests": "주요 병해충",
    "Common names": "통용 이름",
    "Common pests and diseases": "주요 병해충",
    "Conclusion and outlook": "결론과 전망",
    "Contract Size": "계약 단위",
    "Contract Series": "거래 가능한 계약 월",
    "Contract Specifications": "계약 명세",
    "Criterion": "등재 기준",
    "Defect count": "결점 수",
    "Detailed history of the Sarchimor group of varieties": "사르치모르 계통 품종의 상세 이력",
    "Differences between hedging and speculation": "헤지와 투기의 차이",
    "Direct trade": "직거래",
    "Domestic Consumption": "국내 소비",
    "Espresso Coffee Preparation": "에스프레소 추출",
    "Exports": "수출",
    "Extrinsic Assessment": "외재적 평가",
    "Farming Information": "재배 정보",
    "First Buyer Approach": "첫 구매자의 인증 적용 방식",
    "flow extractions": "유체가 흐르는 추출",
    "Forms of coffee": "커피의 형태",
    "French press": "프렌치 프레스",
    "Futures and options": "선물과 옵션",
    "General Terms": "일반 용어",
    "Growth opportunities remain limited": "제한된 성장 기회",
    "Hedging explained": "헤지의 개념",
    "Hospitality Rituals and Customs": "환대 의례와 관습",
    "How does the SCA define specialty coffee": "SCA는 스페셜티 커피를 어떻게 정의하는가",
    "How much caffeine is there in": "식품별 카페인 함량",
    "Hulling": "탈각",
    "India Coffee Production Overview": "인도 커피 생산 개요",
    "Indicator prices": "지표 가격",
    "Links between elevation, climate and quality": "고도와 기후, 품질의 관계",
    "Materials and Methods": "재료와 연구 방법",
    "Mechanical demucilation": "기계식 점액질 제거",
    "Mid range": "중가 시장",
    "Mouthfeel Lexicon": "입안 감촉 용어집",
    "Mouthfeel": "입안 감촉",
    "New business models for trading coffee": "커피 거래의 새 사업 모델",
    "New trends in coffee products": "커피 제품의 새 흐름",
    "Organic certification": "유기농 인증",
    "Paying with a letter of credit": "신용장으로 결제하기",
    "Per capita consumption": "1인당 소비",
    "Physical measurements of coffee samples": "커피 시료의 물리적 측정값",
    "Poverty benchmarks": "빈곤 기준",
    "Predicting climate change impact": "기후 변화의 영향 예측",
    "Premium": "추가 지급금",
    "Preparation": "준비 방법",
    "Price and Fairtrade Premium": "가격과 페어트레이드 추가 지급금",
    "Price for green or physical coffee": "생두 또는 실물 커피의 가격",
    "Process of Monsooning": "몬순 가공 과정",
    "Pruning and tree management": "가지치기와 나무 관리",
    "Region": "지역",
    "Report Highlights": "보고서 주요 내용",
    "Screen sizes": "스크린 규격",
    "Second wave": "제2의 물결",
    "Sensory assessment: Coffee cupping": "감각 평가: 커피 커핑",
    "Settlement": "결제",
    "shaded coffee": "그늘에서 재배한 커피",
    "shared responsibility requirements": "공동 책임 요건",
    "Shipping in containers": "컨테이너 운송",
    "Social and cultural functions": "사회적·문화적 기능",
    "soluble coffee": "인스턴트 커피",
    "Specifying price": "가격 정하기",
    "Strength and extraction control via brew ratio": "추출 비율로 농도와 추출 수율 조절하기",
    "Summary": "요약",
    "Synonyms": "이명",
    "The 'big five' critical climate challenges": "주요 기후 문제 다섯 가지",
    "The advantages of bulk coffee in containers": "커피 벌크 컨테이너 운송의 장점",
    "The coffee value chain": "커피 가치사슬",
    "The Common Code for the Coffee Community": "커피 공동체의 공통 규범",
    "The London Robusta contract": "런던 로부스타 계약",
    "The New York Arabica contract": "뉴욕 아라비카 계약",
    "Theory": "이론",
    "Timeline": "일정",
    "Turkish Coffee": "튀르키예 커피",
    "Use": "용도",
    "Version 1.4 at a glance": "1.4판 한눈에 보기",
    "Wet process": "워시드 가공",
    "What is Espresso Coffee Foam": "에스프레소 거품이란",
    "What is sample roasting": "샘플 로스팅이란",
    "What's included in the law": "법이 정한 내용",
    "Who does the EUDR apply to": "EUDR 적용 대상",
}
EVIDENCE_PATTERN = re.compile(
    r"(?<![A-Za-z])(?:" + "|".join(re.escape(key) for key in sorted(EVIDENCE_LABELS, key=len, reverse=True))
    + r")(?![A-Za-z])", re.I
)
EVIDENCE_TRANSLATIONS = {key.casefold(): value for key, value in EVIDENCE_LABELS.items()}


def evidence_list(body, sources):
    passages = defaultdict(list)
    other = []
    for line in body.splitlines():
        candidate = re.match(r"^\s*[-*]\s+(\[\[.*?\]\])\s*(.*?)\s*$", line)
        if not candidate or not (match := WIKI_LINK.fullmatch(candidate[1])) or wiki_target(match) not in sources:
            other.append(line)
            continue
        label, separator, quotation = candidate[2].partition(" · 원문 일부")
        if label.startswith("(") and label.endswith(")"):
            label = label[1:-1].strip()
        if label:
            translated = EVIDENCE_PATTERN.sub(lambda m: EVIDENCE_TRANSLATIONS[m[0].casefold()], label)
            translated += separator + quotation
            if translated not in passages[wiki_target(match)]:
                passages[wiki_target(match)].append(translated)
    return passages, "\n".join(other).strip()


def concept_link(note):
    return labeled_concept_link(note, note["stem"])


def labeled_concept_link(note, label):
    return f'<a href="{html.escape(note["slug"])}.html">{html.escape(label)}</a>'


def branch_label(note, domains):
    codes = note["fm"].get("domains") or []
    if len(note["path"]) == 2 and note["path"][0] == "커피" and len(codes) == 1:
        return domains.get(codes[0], note["stem"])
    return note["stem"]


def status_badge(applied):
    state, label = ("applied", "반영됨") if applied else ("proposed", "제안")
    hint = "" if applied else '<small class="status-hint">DB 검수 전</small>'
    return f'<span class="status-label"><span class="status-badge {state}">{label}</span>{hint}</span>'


def wiki_target(match):
    return match.group(1).strip().rsplit("/", 1)[-1].removesuffix(".md")


def seed_rows(sql, table):
    """Read the repository seed's explicit, one-row-per-line VALUES blocks."""
    insert = re.compile(rf"^INSERT INTO coffee\.{table}\s+\(([^)]+)\) VALUES\s*$", re.M)
    for block in insert.finditer(sql):
        columns = [name.strip() for name in block[1].split(",")]
        for line in sql[block.end():].lstrip().splitlines():
            match = re.fullmatch(r"\s*\((.+)\)\s*([,;])\s*", line)
            if not match:
                break
            values = next(csv.reader([match[1]], quotechar="'", skipinitialspace=True))
            if len(values) == len(columns):
                yield dict(zip(columns, values))
            if match[2] == ";":
                break


def seed_status(sql):
    predicates = {row["id"]: row["name_ko"] for row in seed_rows(sql, "predicate")}
    return {
        "predicates": predicates,
        "concept_ids": {row["id"] for row in seed_rows(sql, "concept")},
        "verified": {
            (row["claim_id"], row["revision"], row["subject_id"], predicates[row["predicate_id"]], row["object_id"])
            for row in seed_rows(sql, "claim_revision")
            if row["review_state"] == "verified" and row["predicate_id"] in predicates
        },
    }


def applied_concept(note, seed):
    fm = note["fm"]
    return fm.get("db_status") == "in_db" and fm.get("concept_id") in seed["concept_ids"]


def source_list(records, passages, inline):
    if not records:
        return '<p class="concept-muted">출처 없음</p>'
    items = []
    for source in records:
        url = source["url"]
        checked = source["checkedOn"]
        title = html.escape(source["title"])
        link = (f'<a href="{html.escape(url)}" class="concept-source-link" target="_blank" rel="noopener noreferrer">'
                f'{title}<span>원문 열기</span></a>') if url else f'<strong>{title}</strong>'
        date = f'확인일 <time datetime="{checked}">{checked}</time>' if checked else "확인일 미기록"
        cited = "".join(f'<p class="concept-source-passage">참고한 부분 {inline(text, "../")}</p>'
                        for text in passages.get(source["title"], ()))
        items.append(f'<li>{link}<p class="concept-source-date">{date}</p>{cited}</li>')
    return f'<ul class="concept-sources">{"".join(items)}</ul>'


def relation_groups(body, cells):
    """Collect the relation tables and keep prose that does not describe table directions."""
    groups = defaultdict(list)
    remainder = []
    scope = ""
    in_table = False
    for line in body.splitlines():
        strip = line.strip()
        if strip.startswith("### "):
            scope = strip[4:]
            in_table = False
            if scope not in ("이 개념을 대상으로 삼은 관계", "이 개념에서 나가는 관계"):
                remainder.append(line)
            continue
        if "관계를 시작한 개념" in strip:
            scope = "이 개념을 대상으로 삼은 관계"
            continue
        if not strip.startswith("|"):
            in_table = False
            remainder.append(line)
            continue
        row = cells(strip)
        if row == ["관계", "대상", "상태", "확인일", "출처"]:
            in_table = True
        elif in_table and len(row) == 5 and all(re.fullmatch(r"[\s:\-]*", c) for c in row):
            continue
        elif in_table and len(row) == 5:
            label, target, status, date, source = row
            incoming = scope == "이 개념을 대상으로 삼은 관계"
            groups[(label, incoming)].append((target, status, date, source))
        else:
            remainder.append(line)
    return groups, "\n".join(remainder)


def topic_with_particle(name, open_form, closed_form):
    last = ord(name[-1]) if name else 0
    if not 0xAC00 <= last <= 0xD7A3:
        # 숫자는 읽는 소리의 받침을 따른다(영, 일, 삼, 육, 칠, 팔). 로마자 L, M, N, R도 받침으로 끝난다.
        return f"‘{name}’{closed_form if name[-1:] in tuple('013678LMNR') else open_form}"
    return name + (closed_form if (last - 0xAC00) % 28 else open_form)


# 관계 이름마다 (나가는 관계의 제목, 들어오는 관계의 제목). {이}, {을}, {과}는 개념 이름에 조사를 붙인 말이다.
RELATION_HEADINGS = {
    "포함한다": ("{이} 포함하는 개념", "{을} 포함하는 개념"),
    "레시피가 있다": ("{name}의 레시피", "{을} 레시피로 둔 개념"),
    "종류가 있다": ("{name}의 종류", "{을} 종류로 두는 개념"),
    "품종이 있다": ("{name}에 드는 품종", "{이} 드는 종이나 품종 무리"),
    "나라별로 나눈다": ("{을} 나라별로 나눈 개념", "{을} 나라별 항목으로 두는 개념"),
    "산지가 있다": ("{이} 이루어지는 산지", "{을} 산지로 두는 개념"),
    "단계나 작업이 있다": ("{name}에 들어가는 단계와 작업", "{을} 단계나 작업으로 두는 개념"),
    "부분이 있다": ("{을} 이루는 부분", "{을} 부분으로 두는 개념"),
    "일어나는 현상이 있다": ("{name}에서 일어나는 현상", "{이} 일어나는 과정이나 장비"),
    "변하는 성분이 있다": ("{name}에서 변하는 성분", "{이} 변하는 과정"),
    "영향을 주는 조건이 있다": ("{name}에 영향을 주는 조건", "{이} 영향을 주는 개념"),
    "서류로 쓴다": ("{name}에 쓰는 서류", "{을} 서류로 쓰는 개념"),
    "함께 다룬다": ("{과} 함께 다루는 개념", "{을} 함께 다루는 개념"),
    "반응 생성물이 있다": ("{name}에서 생기는 물질", "{이} 생기는 과정"),
    "저하 요인이 있다": ("{을} 떨어뜨리는 요인", "{이} 떨어뜨리는 품질"),
    "대체를 발표했다": ("{이} 대체를 발표한 대상", "{을} 대체한다고 발표한 개념"),
    "채택을 발표했다": ("{이} 채택을 발표한 대상", "{을} 채택한다고 발표한 개념"),
    "계산에 사용한다": ("{이} 계산에 사용하는 개념", "{을} 계산에 사용하는 개념"),
    "파생 품종이 있다": ("{name}에서 나온 품종", "{이} 나온 품종"),
    "파생 품종으로 추정한다": ("{name}에서 나온 것으로 추정하는 품종", "{이} 나온 것으로 추정하는 품종"),
    READING_BRANCH_LABEL: ("{이} 안내하는 읽기 갈래", "{을} 읽는 갈래로 안내하는 개념"),
    "평가한다": ("{이} 평가하는 대상", "{을} 평가하는 개념"),
    "특성이 있다": ("{이} 지닌 특성", "{을} 특성으로 지닌 개념"),
    "측정 지표로 쓴다": ("{name}에 쓰는 측정 지표", "{을} 지표로 쓰는 개념"),
    "사례로 든다": ("{이} 사례로 드는 개념", "{을} 사례로 드는 개념"),
    "참여 주체가 있다": ("{name}에 참여하는 주체", "{을} 참여 주체로 두는 개념"),
    "도구로 쓴다": ("{이} 도구로 쓰는 개념", "{을} 도구로 쓰는 개념"),
    "피해를 받는다": ("{name}에 피해를 주는 병과 해충", "{을} 피해 원인으로 둔 개념"),
    "재배 방식으로 쓴다": ("{이} 쓰는 재배 방식", "{을} 재배 방식으로 쓰는 개념"),
}


def original_names(concept):
    """제목 아래에 보일 영문 이름. 제목과 같은 말과 단위는 뺀다."""
    return [name for name in concept["englishNames"]
            if name.casefold() != concept["name"].casefold() and name != "mg/L"]


def relation_heading(name, label, incoming, targets):
    template = RELATION_HEADINGS.get(label)
    if not template:
        place = "연결되는" if incoming else "연결한"
        return f"{name}에 {place} 개념 ({label})"
    text = template[incoming].format(name=name, 이=topic_with_particle(name, "가", "이"), 을=topic_with_particle(name, "를", "을"),
                                     과=topic_with_particle(name, "와", "과"))
    if incoming and label == "파생 품종이 있다" and any(target["kind"] == "species" for target in targets):
        text = text.removesuffix("품종") + "종"
    return text.replace("종류의 종류", "종류")


def take_footnotes(body):
    """각주 줄([^1]: ...)을 본문에서 떼어 번호와 내용으로 돌려준다."""
    return FOOTNOTE.sub("", body), FOOTNOTE.findall(body)


def footnote_section(notes, inline):
    if not notes:
        return ""
    # 확인일이 줄 끝에서 끊기지 않게 묶는다
    items = "".join(f'<li id="fn-{number}" value="{number}">'
                    f'{re.sub(r"확인일 (\d{4}-\d\d-\d\d)", r"확인일 <time>\1</time>", inline(text, "../"))} <a class="footnote-back" href="#fnref-{number}">본문으로</a></li>'
                    for number, text in notes)
    return f'<section id="concept-footnotes"><h2>각주</h2><ol>{items}</ol></section>'


def filter_link_list(body, omitted, summaries):
    kept = []
    for line in body.splitlines():
        bullet = re.match(r"^\s*[-*]\s+(\[\[.*?\]\])\s*(.*?)\s*$", line)
        match = WIKI_LINK.fullmatch(bullet[1]) if bullet else None
        target = wiki_target(match) if match else None
        if target not in omitted:
            kept.append(line)
            continue
        caption = bullet[2].lstrip(" ·:–—")
        if caption and caption not in summaries[target]:
            summaries[target].append(caption)
    return "\n".join(kept).strip()


def clean_hierarchy(body, omitted, summaries):
    body = "\n".join(line for line in body.splitlines() if not re.fullmatch(
        r"\s*-\s*하위 개념:\s*이번 실행에서 읽는 끝 단계다\.\s*", line))
    lines = filter_link_list(body, omitted, summaries).splitlines()
    # The complete trail already appears above the title. Keep unique ancestry notes.
    lines = [line for line in lines if not re.fullmatch(
        r"^\s*-\s*커피에서 이 노트까지:\s*\[\[.*?\]\](?:\s*→\s*\[\[.*?\]\])*\s*\.?\s*$", line)]
    kept = []
    for i, line in enumerate(lines):
        if re.fullmatch(r"^\s*-\s*하위 개념:\s*", line):
            following = next((item for item in lines[i + 1:] if item.strip()), "")
            if not re.match(r"^\s{2,}[-*]\s+", following):
                continue
        kept.append(line)
    return "\n".join(kept).strip()


def relation_list(name, groups, prose, summaries, sources, md, inline):
    blocks = []
    cited_summaries = set()
    for (label, incoming), rows in groups.items():
        items = []
        for target, relation in rows:
            target_name = target["name"]
            notes = "".join(f'<p class="relation-summary">{inline(text, "../")}</p>'
                            for text in summaries.get(target_name, ()) if target_name not in cited_summaries)
            cited_summaries.add(target_name)
            metadata = []
            if label == READING_BRANCH_LABEL:
                metadata.append("위키 읽기 순서")
            evidence_by_date = defaultdict(dict)
            for evidence in relation["evidence"]:
                source = sources[evidence["sourceId"]]
                evidence_by_date[evidence["checkedOn"]][source["id"]] = source
            for date, cited_sources in evidence_by_date.items():
                links = ", ".join(f'<a href="../{html.escape(source["page"])}">{html.escape(source["title"])}</a>'
                                  for source in cited_sources.values())
                checked = f'확인일 <time datetime="{date}">{date}</time> · ' if date else ""
                metadata.append(f'<span>{checked}{links}</span>')
            details = status_badge(relation["status"] == "applied")
            if metadata:
                details += " · " + " · ".join(metadata)
            href = html.escape(target["url"].removeprefix("concepts/"))
            link = f'<a href="{href}">{html.escape(target_name)}</a>'
            items.append(f'<li>{link}{notes}<span class="relation-evidence">{details}</span></li>')
        title = html.escape(relation_heading(name, label, incoming, [target for target, _ in rows]))
        blocks.append(f'<div class="relation-group"><h3>{title}</h3><ul>{"".join(items)}</ul></div>')
    return md(prose, "../") + "".join(blocks)


def authorship_section(note):
    return next((body.strip() for name, body in sections(note["body"]) if name == "작성 구분"), "")


def authorship_line(note, raw):
    names = [label for term, label in ((r"Codex", "Codex"), (r"Claude(?: Code)?", "Claude Code"))
             if re.search(rf"(?<![A-Za-z]){term}(?![A-Za-z])", raw)]
    authors = "·".join(names) if names else "작성자 미기록"
    date = html.escape(str(note["fm"].get("updated") or "미기록"))
    link = f' <a href="../progress.html#history-{html.escape(note["slug"])}">작성 기록 보기</a>' if raw else ""
    return f'<p class="concept-authorship">작성 {authors} · 마지막 갱신 {date}{link}</p>'


def authorship_history(concepts, md):
    details = []
    for note in sorted(concepts.values(), key=lambda item: item["stem"]):
        body = authorship_section(note)
        if body:
            slug, title = html.escape(note["slug"]), html.escape(note["stem"])
            details.append(f'<details id="history-{slug}" class="concept-history-item"><summary>{title}</summary>'
                           f'<p><a href="concepts/{slug}.html">개념 페이지</a></p>{md(body, "")}</details>')
    return (f'<details id="concept-history"><summary>개념별 작성 기록 ({len(details)}개)</summary>'
            f'{"".join(details)}</details>')


def article(note, *, concepts, sources, domains, kinds, wiki_concepts, wiki_sources, predicates,
            relations, relation_section, md, inline, globe_spot=None):
    concept_id = note["fm"]["concept_id"]
    concept = wiki_concepts[concept_id]
    title = html.escape(note["stem"])
    note_body, footnotes = take_footnotes(note["body"])
    parts = sections(note_body)
    section_bodies = {name: "\n\n".join(raw.strip() for heading, raw in parts if heading == name)
                      for name, _ in parts}
    beginner = section_bodies.get("처음 읽는 사람용", "")
    first_paragraph = re.split(r"\n\s*\n", beginner, maxsplit=1)[0]
    first_sentence = re.split(r"(?<=[.!?。])\s+", first_paragraph, maxsplit=1)[0]
    rest = beginner[len(first_sentence):].lstrip()
    if rest and "\n" not in rest and not re.match(r"[-*#>|] ", rest) and not re.search(r"[.!?。]\s+\S", rest):
        first_sentence, rest = beginner, ""
    sentence = " ".join(first_sentence.splitlines())
    lead = f'<p class="concept-lead">{inline(sentence, "../")}</p>' if sentence else ""
    # 외래어 이름은 한글만 보면 헷갈린다. 용어장의 영문 이름을 제목 아래에 보여 준다
    originals = original_names(concept)
    original = ('<p class="concept-original">영문 표기 '
                + ", ".join(f'<span lang="en">{html.escape(name)}</span>' for name in originals) + "</p>") if originals else ""
    domain_codes = concept["domainIds"]
    kind_label = kinds.get(concept["kind"], concept["kind"])
    chips = f'<span class="concept-chip">{html.escape(kind_label)}</span>' if kind_label else ""
    chips += "".join(f'<a class="concept-chip" href="../domains/{html.escape(code)}.html">{html.escape(domains.get(code, code))}</a>'
                     for code in domain_codes)
    badge = status_badge(concept["status"] == "applied")
    trail = [concepts[name] for name in note["path"] if name in concepts and name != note["stem"]]
    crumbs = "".join(f"<li>{labeled_concept_link(parent, branch_label(parent, domains))}</li>" for parent in trail)
    current_label = html.escape(branch_label(note, domains))
    context = (f'<aside class="concept-context"><a class="concept-back" href="../tree.html">개념 트리</a>'
               f'<nav class="concept-trail" aria-label="줄기 경로"><ol>{crumbs}<li aria-current="page">{current_label}</li></ol></nav>')
    roots = [c for c in concepts.values() if len(c["path"]) == 2 and c["path"][0] == "커피"]
    if roots:
        codes = sorted((c["fm"]["domains"][0] for c in roots), key=lambda code: domains.get(code, code))
        context += ('<nav class="concept-fields" aria-label="분야"><h2>분야에서 읽기</h2><ul>'
                    + "".join(f'<li><a href="../domains/{html.escape(code)}.html">{html.escape(domains.get(code, code))}</a></li>'
                              for code in codes) + "</ul></nav>")
    context += "</aside>"

    records = [wiki_sources[source_id] for source_id in concept["sourceIds"]]
    if len(records) == 1:
        summary = html.escape(records[0]["title"])
    else:
        summary = f"출처 {len(records)}개" if records else "출처 없음"
    dates = sorted({source["checkedOn"] for source in records if source["checkedOn"]})
    last_check = "확인일 미기록"
    if dates:
        last_check = f'확인일 <time datetime="{dates[0]}">{dates[0]}</time>'
        if len(dates) > 1:
            last_check += f'~<time datetime="{dates[-1]}">{dates[-1]}</time>'

    local_keys, prose = relation_section
    groups = defaultdict(list)
    by_key = {(relation["s"], relation["p"], relation["o"]): relation for relation in relations}
    targets, outgoing = set(), set()
    for key in dict.fromkeys([*local_keys, *by_key]):
        relation = by_key[key]
        subject, predicate, object_id = key
        incoming = local_keys.get(key, subject != concept_id)
        target = wiki_concepts[subject if incoming else object_id]
        groups[(predicates[predicate], incoming)].append((target, relation))
        # Keep the existing reading lists when adding a relation from the opposite page.
        if key in local_keys:
            targets.add(target["name"])
            if not incoming:
                outgoing.add(target["name"])
    summaries = defaultdict(list)
    hierarchy = clean_hierarchy(section_bodies.get("줄기에서 읽기", ""), outgoing, summaries)
    related = filter_link_list(section_bodies.get("관련 개념", ""), targets, summaries)

    body = []
    for name, raw in parts:
        if not name:
            body.append(md(raw, "../"))
        elif name == "처음 읽는 사람용":
            if rest:
                body.append(f'<section><h2>{name}</h2>{md(rest, "../")}</section>')
        elif name == "실무자용":
            body.append(f'<details class="concept-practice" open><summary><h2>{name}</h2></summary>{md(raw, "../")}</details>')
        elif name not in {"줄기에서 읽기", "관계", "관련 개념", "근거", "작성 구분"}:
            body.append(f'<section><h2>{html.escape(name)}</h2>{md(raw, "../")}</section>')
    if hierarchy:
        body.append(f'<section id="concept-hierarchy"><h2>줄기에서 읽기</h2>{md(hierarchy, "../")}</section>')
    has_relations = bool(groups) or "관계" in section_bodies
    if has_relations:
        relation_markup = relation_list(note["stem"], groups, prose, summaries, wiki_sources, md, inline)
        query = urlencode({"id": concept_id})
        graph_link = f'<p><a class="concept-jump" href="../graph.html?{query}">관계도로 보기</a></p>' if groups else ""
        body.append(f'<section id="concept-relations"><h2>관계</h2>{graph_link}{relation_markup}</section>')
    if related:
        body.append(f'<section id="concept-related"><h2>관련 개념</h2>{md(related, "../")}</section>')
    body.append(footnote_section(footnotes, inline))
    peers = [other for other in concepts.values() if other is not note and other["stem"] not in targets
             and set(domain_codes).intersection(other["fm"].get("domains") or [])]
    peers.sort(key=lambda other: (other["path"][:-1] != note["path"][:-1], other["stem"]))
    if peers:
        body.append('<section class="concept-related"><h2>같은 분야의 다른 개념</h2><ul>'
                    + "".join(f"<li>{concept_link(peer)}</li>" for peer in peers[:6]) + "</ul></section>")
    passages, additional_evidence = evidence_list(section_bodies.get("근거", ""), sources)
    body.append(f'<section id="concept-sources"><h2>근거와 출처</h2>{source_list(records, passages, inline)}'
                f'{md(additional_evidence, "../")}</section>')
    body.append(authorship_line(note, section_bodies.get("작성 구분", "")))
    relation_jump = (f'<p><a href="#concept-relations" class="concept-jump">관계 {len(relations)}개 보기</a></p>'
                     if groups else "")
    rail = ('<aside class="concept-rail" aria-label="개념 정보"><div class="concept-card">'
            f'<h2>출처와 확인일</h2><p>{summary}<br>{last_check}</p>'
            f'<a href="#concept-sources" class="concept-jump">출처 전체 보기</a></div>'
            f'{relation_jump}</aside>')
    globe = (f'<p><a class="concept-jump" href="../{html.escape(globe_spot[0])}">지구본에서 {html.escape(globe_spot[1])} 보기</a></p>'
             if globe_spot else "")
    entry = (f'<article class="concept-entry"><header class="concept-heading"><h1>{title}</h1>{original}'
             f'<div class="concept-tags">{chips}{badge}</div>{lead}{globe}'
             f'<a class="concept-mobile-source" href="#concept-sources">{summary} · {last_check}</a>'
             f'</header>{"".join(body)}</article>')
    return f'<div class="concept-layout">{context}{entry}{rail}</div>'
