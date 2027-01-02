"""커피 온톨로지 위키를 GitHub Pages용 정적 HTML로 만든다.

사용: py -3.14 site/build_site.py [--vault 볼트 경로] [--log 진행기록 경로] [--no-db] [--concept-only | --site-only]
- 볼트와 진행기록 경로를 인자로 주지 않으면 site/local_paths.json 을 읽는다(공개 저장소에 올리지 않는 파일).
- 결과는 docs/ 에 새로 만든다. 발전 기록은 site/data/ 의 JSON에 쌓인다.
- --concept-only 와 --site-only 는 기록 JSON과 DB 사본을 고치지 않고 사이트를 갱신한다.
"""
import argparse
import datetime as dt
import html
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import yaml
from concept_pages import article, authorship_history, branch_label, public_url, seed_status, status_badge
from globe_page import BODY as GLOBE_BODY, HEAD as GLOBE_HEAD, broken_wiki_links, copy_globe, is_library, is_picture, library_unchanged, read_globe, region_spots, search_list
from guide_pages import DomainPages, question_list, read_questions, render_home
from journey_page import HEAD as JOURNEY_HEAD, copy_journey, render_journey
from offline_app import OFFLINE_BODY, PNG_HEAD, head_tags, is_icon, write_app_files
from reader_pages import READERS, ReaderPages, address
from wiki_data import build_wiki_data

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DATA = SITE / "data"
OUT = ROOT / "docs"
WIKI_REL = Path("03_Study") / "Coffee" / "커피 온톨로지"
HUB_REL = Path("LLM 위키")
TODAY = dt.date.today().isoformat()

KIND = {"topic": "주제", "variety": "품종", "species": "종", "taxon": "분류군", "assessment_target": "평가 대상",
        "product_type": "제품 유형", "metric": "지표", "tradition": "전통", "equipment": "장비",
        "processing_step": "가공 단계", "standard": "표준", "processing_method": "가공법", "certification": "인증",
        "harvest_method": "수확법", "plant_disease": "병", "brewing_method": "추출법", "cultivation_method": "재배법",
        "event": "행사·발표", "organization": "기구", "packaging_type": "포장", "regulation": "규정",
        "cultivation_system": "재배 체계", "pest": "해충", "cultural_landscape": "문화경관", "place": "산지"}
DOMAIN = {"biology": "식물·품종·재배환경", "farming": "농업·생산자·산지 가공", "trade": "무역·물류·금융",
          "manufacturing": "로스팅·식품 제조·포장", "brewing": "추출·음료·장비", "assessment": "품질·감각·평가",
          "retail": "브랜드·유통·외식", "culture": "소비·역사·문화", "sustainability": "환경·노동·제도"}
# 본문 글꼴 Pretendard와 큰 제목 글꼴 고운바탕. 둘 다 공식 배포 파일을 고치지 않고 쓴다.
# 글자 조각으로 나뉘어 있어 브라우저는 페이지에 나온 글자의 조각만 받는다.
FONT_CSS = ("fonts/pretendard-1.3.9/pretendardvariable-dynamic-subset.css", "fonts/gowun-batang/gowun-batang-bold.css")
NAV = [("index.html", "홈"), ("search.html", "검색"), ("questions.html", "질문"), ("domains.html", "분야"),
       ("journey.html", "한 잔까지"), ("globe.html", "지구본"), ("graph.html", "관계도"), ("glossary.html", "용어장"),
       ("tree.html", "개념 트리")]
# 위키를 만드는 사람에게 필요한 페이지. 위쪽 메뉴에서는 '만드는 과정' 하나로 묶는다.
MAKING = [("progress.html", "발전 기록"), ("db.html", "DB 구조"), ("candidates.html", "DB 반영 후보"),
          ("references.html", "참고 프로젝트")]
SPECIAL = {"DB 반영 후보": "candidates.html", "커피 용어장": "glossary.html", "커피 온톨로지 위키": "index.html"}
LOCAL_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/][^\s|)>\]`]*")  # 앞 글자 조건: https:// 의 s:/ 는 경로가 아니다

concepts: dict[str, dict] = {}
sources: dict[str, dict] = {}
refs: dict[str, dict] = {}


# ---------- 읽기 ----------
def split_front(text: str) -> tuple[dict, str]:
    text = text.replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def slugify(raw: str, used: set) -> str:
    s = re.sub(r"[^a-z0-9._-]+", "-", raw.removeprefix("proposed.").lower()).strip("-") or "note"
    base, n = s, 2
    while s in used:
        s, n = f"{base}-{n}", n + 1
    used.add(s)
    return s


def link_names(value) -> list[str]:
    return [re.sub(r"^.*/", "", m) for m in re.findall(r"\[\[([^\]|#]+)", " ".join(map(str, value or [])))]


def load_notes(vault: Path) -> None:
    concepts.clear()
    sources.clear()
    refs.clear()
    used: set = set()
    for p in sorted((vault / WIKI_REL / "개념").glob("*.md")):
        fm, body = split_front(p.read_text(encoding="utf-8"))
        concepts[p.stem] = {"stem": p.stem, "fm": fm, "body": body, "path": link_names(fm.get("root_path")),
                            "slug": slugify(str(fm.get("concept_id") or p.stem), used), "kids": []}
    used = set()
    for p in sorted((vault / WIKI_REL / "출처").glob("*.md")):
        fm, body = split_front(p.read_text(encoding="utf-8"))
        sources[p.stem] = {"stem": p.stem, "fm": fm, "body": body,
                           "slug": slugify(str(fm.get("source_id") or p.stem), used)}
    used = set()
    for p in sorted((vault / WIKI_REL / "참고 프로젝트").glob("*.md")):
        fm, body = split_front(p.read_text(encoding="utf-8"))
        ascii_name = unicodedata.normalize("NFKD", p.stem).encode("ascii", "ignore").decode()  # Café → Cafe
        refs[p.stem] = {"stem": p.stem, "fm": fm, "body": body, "slug": slugify(ascii_name, used)}


def resolve(stem: str) -> str | None:
    if stem in concepts:
        return f"concepts/{concepts[stem]['slug']}.html"
    if stem in sources:
        return f"sources/{sources[stem]['slug']}.html"
    if stem in refs:
        return f"references/{refs[stem]['slug']}.html"
    return SPECIAL.get(stem)


# ---------- 마크다운 ----------
def scrub(text: str) -> str:
    return LOCAL_PATH.sub("(로컬 경로)", text)


def inline(text: str, prefix: str) -> str:
    keep: list[str] = []

    def stash(s: str) -> str:
        keep.append(s)
        return f"\x00{len(keep) - 1}\x00"

    text = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"), text)

    def wiki(m):
        stem = m.group(1).split("/")[-1].split("#")[0]
        display_name = m.group(2) or stem
        if display_name == stem and stem in concepts:
            display_name = branch_label(concepts[stem], DOMAIN)
        label = html.escape(display_name)
        href = resolve(stem)
        if href and public_url(href):
            return stash(f'<a href="{html.escape(href)}" target="_blank" rel="noopener noreferrer">{label}</a>')
        return stash(f'<a href="{prefix}{href}">{label}</a>' if href else f'<span class="nolink">{label}</span>')

    text = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", wiki, text)
    ext = '<a href="{0}" target="_blank" rel="noopener">{1}</a>'
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: stash(ext.format(html.escape(m.group(2)), html.escape(m.group(1)))), text)
    text = re.sub(r"\[\^(\d+)\]", lambda m: stash(
        f'<sup><a class="footnote-ref" id="fnref-{m[1]}" href="#fn-{m[1]}" aria-label="각주 {m[1]}">각주 {m[1]}</a></sup>'), text)
    text = re.sub(r"<(https?://[^>\s]+)>", lambda m: stash(ext.format(html.escape(m.group(1)), html.escape(m.group(1)))), text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], text)
    return text


def cells(row: str) -> list[str]:
    row = row.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]


def table(rows: list[str], prefix: str, *, glossary=False) -> str:
    head = cells(rows[0])
    body = [cells(r) for r in rows[1:] if not re.fullmatch(r"\|?[\s:|-]+\|?", r)]
    th = "".join(f"<th>{inline(c, prefix)}</th>" for c in head)
    trs = "".join("<tr>" + "".join(f"<td>{inline(c, prefix)}</td>" for c in row) + "</tr>" for row in body)
    classes = "tablewrap gloss-table" if glossary and head[0] == "용어" else "tablewrap"
    markup = f'<div class="{classes}"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'
    if classes == "tablewrap":
        return markup
    cards = []
    for term, *values in body:
        fields = "".join(f'<div><dt>{inline(label, prefix)}</dt><dd>{inline(value, prefix)}</dd></div>'
                         for label, value in zip(head[1:], values) if value)
        definition = f'<dl>{fields}</dl>' if fields else ""
        cards.append(f'<li><h3>{inline(term, prefix)}</h3>{definition}</li>')
    return markup + f'<ul class="gloss-cards">{"".join(cards)}</ul>'


def ulist(items: list[tuple[int, str]], prefix: str) -> str:
    parts, depth = [], -1
    for lvl, text in items:
        lvl = min(lvl, depth + 1)
        if lvl == depth + 1:
            parts.append("<ul>")
        else:
            parts.append("</li>")
            while depth > lvl:
                parts.append("</ul></li>")
                depth -= 1
        depth = lvl
        parts.append("<li>" + inline(text, prefix))
    parts.append("</li>")
    while depth > 0:
        parts.append("</ul></li>")
        depth -= 1
    parts.append("</ul>")
    return "".join(parts)


def md(body: str, prefix: str, drop_h1: bool = True, *, glossary=False) -> str:
    lines = [scrub(x) for x in body.replace("\r\n", "\n").split("\n")]
    out, para, i = [], [], 0

    def flush():
        if para:
            out.append("<p>" + "<br>".join(inline(x, prefix) for x in para) + "</p>")
            para.clear()

    while i < len(lines):
        s = lines[i].strip()
        if not s:
            flush()
            i += 1
        elif m := re.match(r"(#{1,6})\s+(.*)", s):
            flush()
            lvl = len(m.group(1))
            if not (lvl == 1 and drop_h1):
                out.append(f"<h{lvl}>{inline(m.group(2), prefix)}</h{lvl}>")
            i += 1
        elif s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            out.append(table(rows, prefix, glossary=glossary))
        elif re.match(r"[-*]\s+", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"\s*[-*]\s+", lines[i]):
                ln = lines[i]
                items.append(((len(ln) - len(ln.lstrip(" "))) // 2, re.sub(r"^\s*[-*]\s+", "", ln)))
                i += 1
            out.append(ulist(items, prefix))
        elif s.startswith(">"):
            flush()
            q = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote><p>" + "<br>".join(inline(x, prefix) for x in q if x) + "</p></blockquote>")
        elif re.fullmatch(r"-{3,}", s):
            flush()
            out.append("<hr>")
            i += 1
        else:
            para.append(s)
            i += 1
    flush()
    return "\n".join(out)


# ---------- 틀 ----------
def page(title: str, body: str, prefix: str = "", active: str = "", head: str = "", *, kind: str = "") -> str:
    def menu(entries, on=active):
        here = f' class="on" aria-current="{"page" if on == active and not prefix else "location"}"'
        return "".join(f'<a href="{prefix}{href}"{here if href == on else ""}>{label}</a>' for href, label in entries)

    making = active in dict(MAKING)
    nav = menu([*NAV, (MAKING[0][0], "만드는 과정")], MAKING[0][0] if making else active)
    if making:
        body = f'<nav class="making" aria-label="만드는 과정">{menu(MAKING)}</nav>{body}'
    body_attr = f' class="{kind}-page"' if kind else ""
    more = (f'<nav class="footer-links" aria-label="더 둘러보기">{menu(NAV, "")}</nav>'
            f'<nav class="footer-links" aria-label="만드는 과정"><b>만드는 과정</b>{menu(MAKING, "")}</nav>')
    # 지구본은 화면 높이를 모두 쓰므로 바닥글을 두지 않는다. 작성 방식과 출처는 지구본 안에 적는다.
    footer = "" if kind == "globe" else f"""
<footer>{more}<p>노트는 AI(Claude Code, Codex)가 출처를 열어 작성하고 사용자가 검토하는 중입니다. {status_badge(False)}</p>
<p>출처 인용은 원문의 짧은 일부이며 저작권은 각 원저작자에게 있습니다. 페이지 생성일 {TODAY}.</p></footer>"""
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · 커피 온톨로지 위키</title>{"".join(f'<link rel="stylesheet" href="{prefix}{css}">' for css in FONT_CSS)}<link rel="stylesheet" href="{prefix}style.css">
<script src="{prefix}table-scroll.js" defer></script>{head_tags(prefix)}{head}</head>
<body{body_attr}><a class="skip" href="#main">본문 바로가기</a><header class="top"><a class="brand" href="{prefix}index.html">커피 온톨로지 위키</a><nav aria-label="사이트 메뉴">{nav}</nav></header>
<main id="main" tabindex="-1">{body}</main>{footer}</body></html>"""


def write(rel: str, text: str) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


PRIVATE_PATH = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\[^\s\\<>]+[\\/]|(?:file|obsidian)://|"
    r"(?<![\w/:])/(?:Users|home|private|mnt/[a-z])/|\bAppData[\\/]", re.IGNORECASE
)
PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\b(?:sk-[A-Za-z0-9_-]{16,}|"
    r"gh[pousr]_[A-Za-z0-9]{24,}|github_pat_[A-Za-z0-9_]{24,}|AIza[A-Za-z0-9_-]{35}|"
    r"(?:AKIA|ASIA)[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b|"
    r"[?&](?:api[_-]?key|token|access[_-]?token|secret|password)=[^&\s\"'<>]+", re.IGNORECASE
)


def verify_concept_output(stage, private_paths):
    known = [path.replace("\\", "/").casefold() for path in private_paths if path]
    for file in stage.rglob("*"):
        if not file.is_file():
            continue
        if file.relative_to(stage).parts[0] == "fonts" and file.suffix == ".woff2":
            with file.open("rb") as font:
                if font.read(4) != b"wOF2":
                    raise ValueError("웹 글꼴 파일 형식을 확인해 주세요.")
            continue
        if is_icon(file.relative_to(stage)):
            if not file.read_bytes().startswith(PNG_HEAD):
                raise ValueError("앱 아이콘 파일 형식을 확인해 주세요.")
            continue
        if is_picture(file.relative_to(stage)):
            head = file.read_bytes()[:12]
            if head[:4] != b"RIFF" or head[8:] != b"WEBP":
                raise ValueError(f"그림 파일 형식을 확인해 주세요. {file.name}")
            continue
        if is_library(file.relative_to(stage)):
            if not library_unchanged(file):
                raise ValueError(f"지구본 라이브러리가 처음 받은 것과 다릅니다. {file.name}")
            continue
        for number, row in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            decoded = unquote(html.unescape(html.unescape(row)))
            normalized = decoded.replace("\\", "/").casefold()
            if PRIVATE_PATH.search(decoded) or any(path in normalized for path in known) or PRIVATE_KEY.search(decoded):
                raise ValueError(f"공개 가능한 내용인지 확인해 주세요. {file.relative_to(stage).as_posix()}:{number}")


def load_seed_status():
    return seed_status((ROOT / "db" / "seed.sql").read_text(encoding="utf-8"))


GLOBE_SPOTS = region_spots(read_globe(SITE))


def render_concept(note, *, wiki_concepts, wiki_sources, predicates, relations, relation_section):
    body = article(note, concepts=concepts, sources=sources, domains=DOMAIN, kinds=KIND,
                   wiki_concepts=wiki_concepts, wiki_sources=wiki_sources, predicates=predicates,
                   relations=relations, relation_section=relation_section, md=md,
                   globe_spot=GLOBE_SPOTS.get(wiki_concepts[note["fm"]["concept_id"]]["url"]),
                   inline=lambda text, prefix: inline(scrub(text), prefix))
    head = '<link rel="stylesheet" href="../concept.css">'
    return page(note["stem"], body, "../", "tree.html", head, kind="concept")


def copy_theme(target):
    for name in ("style.css", "concept.css", "graph.css", "table-scroll.js", "search.js",
                 "wiki-search.js", "near-words.js", "graph.js", "graph-layout.js", "app.js", "journey.css", "journey.js"):
        shutil.copyfile(SITE / name, target / name)
    for css in FONT_CSS:
        shutil.copytree((SITE / css).parent, (target / css).parent, dirs_exist_ok=True)
    copy_globe(SITE, target)
    copy_journey(SITE, target)


def remove_stale_files(stage, destination):
    """전체 빌드에서 더 만들지 않는 파일을 지운다."""
    for file in sorted(destination.rglob("*")):
        if file.is_file() and not file.is_relative_to(stage) and not (stage / file.relative_to(destination)).exists():
            file.unlink()


def publish_files(stage, destination):
    for file in sorted(stage.rglob("*")):
        if file.is_file():
            target = destination / file.relative_to(stage)
            target.parent.mkdir(parents=True, exist_ok=True)
            file.replace(target)


def chip(text: str, cls: str = "") -> str:
    return f'<span class="chip {cls}">{html.escape(text)}</span>'


# ---------- 트리 ----------
def build_tree() -> dict:
    root = None
    for c in concepts.values():
        parent = c["path"][-2] if len(c["path"]) >= 2 else (link_names(c["fm"].get("parent_concepts")) or [None])[0]
        if parent and parent in concepts and parent != c["stem"]:
            concepts[parent]["kids"].append(c)
        elif root is None and not c["path"][:-1]:
            root = c
    for c in concepts.values():
        c["kids"].sort(key=lambda k: (-count(k), k["stem"]))
    return root


def count(c: dict) -> int:
    return sum(1 + count(k) for k in c["kids"])


def depth(c: dict) -> int:
    return 1 + max((depth(k) for k in c["kids"]), default=0) if c["kids"] else 0


def tree_html(c: dict, wiki_concepts, level: int = 0) -> str:
    fm = c["fm"]
    concept = wiki_concepts[fm["concept_id"]]
    display_name = branch_label(c, DOMAIN)
    search_names = html.escape(f'{display_name} {c["stem"]}'.lower())
    label = (f'<a href="{html.escape(concept["url"])}">{html.escape(display_name)}</a>'
             f'<span class="kind">{KIND.get(concept["kind"], concept["kind"])}</span>'
             + (status_badge(True) if concept["status"] == "applied" else ""))
    if not c["kids"]:
        return f'<div class="leaf" data-name="{search_names}">{label}</div>'
    kids = "".join(tree_html(k, wiki_concepts, level + 1) for k in c["kids"])
    return (f'<details{" open" if level < 1 else ""} data-name="{search_names}"><summary>{label}'
            f'<span class="n">{count(c)}</span></summary><div class="kids">{kids}</div></details>')


# ---------- 기록 ----------
def load_json(name: str, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save_json(name: str, value) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_rounds(log: Path | None) -> list[dict]:
    rounds = {str(r["round"]): r for r in load_json("rounds.json", [])}
    rounds.setdefault("1~3", {"round": "1~3", "date": "2026-12-08 ~ 2026-12-12", "author": "",
                              "total": 85, "summary": "줄기와 분야 시작점 9개를 만들었다. 이 차수의 상세 기록은 위키 구성안과 노트에 있고, 누적 수는 4차 기록에서 거꾸로 셌다."})
    if log and log.exists():
        lines = log.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
        for i, ln in enumerate(lines):
            m = re.match(r"^\**(\d+)차\((\d{4}-\d{2}-\d{2})([^)]*)\)(.*)$", ln)
            if not m:
                continue
            no, date, meta, rest = m.groups()
            tot = re.search(r"(\d+)개", meta) or re.search(r"총 (\d+)개", rest)
            text = re.sub(r"^[:*\s]+", "", rest)
            if not text:
                text = next((x.lstrip("- ").strip() for x in lines[i + 1:i + 4] if x.strip().startswith("-")), "")
            text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", scrub(text)).replace("**", "")
            text = text if len(text) <= 150 else text[:150].rsplit(" ", 1)[0] + " …"
            rounds[no] = {"round": int(no), "date": date, "author": "Codex" if "Codex" in meta else "Claude Code",
                          "total": int(tot.group(1)) if tot else None, "summary": text}
    out = sorted(rounds.values(), key=lambda r: 0 if r["round"] == "1~3" else int(r["round"]))
    prev = None
    for r in out:
        r["added"] = (r["total"] - prev) if (prev is not None and r.get("total")) else None
        prev = r.get("total") or prev
    save_json("rounds.json", out)
    return out


def psql(sql: str) -> list[list[str]]:
    res = subprocess.run(["psql", "-X", "-h", "127.0.0.1", "-p", "55432", "-U", "coffee_owner", "-d", "coffee_ontology",
                          "-At", "-F", "\t", "-c", sql], capture_output=True, text=True, encoding="utf-8", timeout=20)
    if res.returncode:
        raise RuntimeError(res.stderr.strip())
    return [r.split("\t") for r in res.stdout.strip().split("\n") if r]


def db_counts(use_db: bool) -> dict:
    cached = load_json("db_counts.json", {})
    if not use_db:
        return cached
    try:
        tables = ["domain", "concept", "concept_domain", "concept_alias", "predicate", "claim", "claim_revision",
                  "source_edition", "article", "paragraph", "paragraph_evidence", "current_edges"]
        sql = " union all ".join(f"select '{t}', count(*) from coffee.{t}" for t in tables)
        result = {"checked_on": TODAY, "rows": {k: int(v) for k, v in psql(sql)},
                  "predicates": [{"id": a, "name": b} for a, b in psql("select id, name_ko from coffee.predicate order by id")],
                  "due": [{"date": a, "count": int(b)} for a, b in psql(
                      "select review_due_on, count(*) from coffee.claim_revision where review_due_on is not null "
                      "and upper_inf(recorded_during) group by 1 order by 1")]}
        save_json("db_counts.json", result)
        return result
    except Exception as e:  # DB가 꺼져 있으면 지난 기록을 쓴다
        print("DB 조회 실패, 지난 기록 사용:", e)
        return cached


def candidate_counts(vault: Path) -> dict:
    p = vault / WIKI_REL / "DB 반영 후보.md"
    _, body = split_front(p.read_text(encoding="utf-8"))
    out = {"concepts": 0, "relations": 0, "by_type": {}}
    for ln in body.split("\n"):
        if not ln.startswith("| `"):
            continue
        c = cells(ln)
        if len(c) < 9:
            continue
        if c[4] in ("없음", ""):
            out["concepts"] += 1
        else:
            out["relations"] += 1
            name = re.sub(r"`[^`]*`\s*", "", c[4]).strip()
            out["by_type"][name] = out["by_type"].get(name, 0) + 1
    return out, body


# ---------- 페이지 ----------
def bar_chart(rounds: list[dict]) -> str:
    pts = [r for r in rounds if r.get("total")]
    w, h, left, bottom, top = 680, 260, 40, 40, 20
    bw = (w - left - 10) / len(pts)
    mx = max(r["total"] for r in pts)
    bars = []
    for i, r in enumerate(pts):
        bh = (h - bottom - top) * r["total"] / mx
        x, y = left + i * bw + 4, h - bottom - bh
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 8:.1f}" height="{bh:.1f}" rx="2" class="bar"/>'
                    f'<text x="{x + (bw - 8) / 2:.1f}" y="{y - 5:.1f}" class="val">{r["total"]}</text>'
                    f'<text x="{x + (bw - 8) / 2:.1f}" y="{h - bottom + 16}" class="lab">{r["round"]}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="차수별 누적 개념 노트 수" class="chart">'
            f'<line x1="{left}" y1="{h - bottom}" x2="{w - 10}" y2="{h - bottom}" class="axis"/>{"".join(bars)}'
            f'<text x="{left}" y="{h - 6}" class="lab" text-anchor="start">차수</text></svg>')


def render_tree(root, wiki_concepts):
    tree = f"""<h1>개념 트리</h1><p>커피에서 시작하는 줄기를 따라 개념 노트 {len(concepts)}편을 펼쳐 봅니다. 숫자는 아래에 달린 노트 수입니다.</p>
<p><input id="q" type="search" placeholder="개념 이름 찾기" aria-label="개념 이름 찾기"> <button id="all">모두 펼치기</button> <button id="reset">처음처럼</button></p>
<div id="tree">{tree_html(root, wiki_concepts)}</div>
<script>
const items=[...document.querySelectorAll('#tree [data-name]')];
const dets=[...document.querySelectorAll('#tree details')];
const init=dets.map(d=>d.open);
function reset(){{items.forEach(e=>e.style.display='');dets.forEach((d,i)=>d.open=init[i]);}}
document.getElementById('q').addEventListener('input',e=>{{const q=e.target.value.trim().toLowerCase();if(!q){{reset();return;}}
items.forEach(e=>{{const hit=e.dataset.name.includes(q)||[...e.querySelectorAll('[data-name]')].some(x=>x.dataset.name.includes(q));e.style.display=hit?'':'none';if(e.tagName==='DETAILS')e.open=hit;}});}});
document.getElementById('all').onclick=()=>{{document.getElementById('q').value='';reset();dets.forEach(d=>d.open=true);}};
document.getElementById('reset').onclick=()=>{{document.getElementById('q').value='';reset();}};
</script>"""
    return page("개념 트리", tree, "", "tree.html")


def render_search():
    body = """<div class="wiki-search">
<h1>검색</h1>
<noscript><p>개념 트리에서 이름을 찾아볼 수 있습니다. <a href="tree.html">개념 트리 보기</a></p></noscript>
<div id="search-app" hidden>
  <form id="search-form" role="search" aria-label="위키와 지구본 검색" hidden>
    <label for="search-q">위키와 지구본 검색</label>
    <input type="search" id="search-q" name="q" autocomplete="off" placeholder="개념, 상품, 농장 이름">
    <details id="search-filter-panel" open>
      <summary>거르기<span id="search-filter-count"></span></summary>
      <div class="search-filters">
        <label for="search-domain">분야
          <select id="search-domain" name="domain"><option value="">모든 분야</option></select>
        </label>
        <label for="search-kind">종류
          <select id="search-kind" name="kind"><option value="">모든 종류</option></select>
        </label>
        <label for="search-db-status">DB 상태
          <select id="search-db-status" name="status">
            <option value="">모든 상태</option><option value="applied">반영됨</option><option value="proposed">제안</option>
          </select>
        </label>
      </div>
    </details>
  </form>
  <p id="search-status" role="status" aria-atomic="true"></p>
  <div id="search-error" hidden><button id="search-retry" type="button">다시 시도</button></div>
  <div id="search-empty" class="search-actions" hidden>
    <button id="search-clear" type="button">검색 조건 지우기</button>
    <a href="tree.html">개념 트리 보기</a>
    <a href="globe.html">지구본 보기</a>
  </div>
  <button id="search-globe-jump" type="button" hidden></button>
  <h2 id="search-concepts-title" hidden>위키 개념</h2>
  <ul id="search-results" role="list" aria-label="위키 개념 검색 결과"></ul>
  <section id="search-globe" aria-labelledby="search-globe-title" hidden>
    <h2 id="search-globe-title" tabindex="-1">지구본</h2>
    <p class="search-globe-note">국내에서 파는 생두와 산지, 커피가 거치는 곳입니다. 누르면 지구본 화면이 열립니다.</p>
    <ul id="search-globe-results" role="list" aria-label="지구본 검색 결과"></ul>
    <button id="search-globe-more" type="button" hidden></button>
  </section>
</div>
</div>"""
    return page("검색", body, "", "search.html", '<script src="search.js" type="module"></script>')


def render_graph():
    body = """<div class="wiki-graph">
<h1>관계도</h1>
<noscript><p>개념 트리에서 관계를 읽을 수 있습니다. <a href="tree.html">개념 트리 보기</a></p></noscript>
<div id="graph-app" hidden>
  <p id="graph-status" role="status" aria-atomic="true"></p>
  <button id="graph-retry" type="button" hidden>다시 시도</button>
  <form id="graph-search" role="search" aria-label="개념 찾기" hidden>
    <label for="graph-query">개념 찾기</label>
    <input type="search" id="graph-query" autocomplete="off">
    <p id="graph-search-status" class="graph-search-status" role="status" aria-atomic="true" hidden></p>
    <ul id="graph-search-results" class="graph-search-results" aria-label="찾은 개념" role="list" hidden></ul>
  </form>
  <nav id="graph-recent" class="graph-recent" aria-label="지나온 개념" hidden>
    <p>지나온 개념</p><ol role="list"></ol>
  </nav>
  <section id="graph-start" hidden>
    <h2>분야 고르기</h2>
    <ul id="graph-domains" class="graph-domains" role="list"></ul>
  </section>
  <section id="graph-view" hidden>
    <h2 id="graph-current" tabindex="-1"></h2>
    <a id="graph-detail" class="graph-touch">개념 상세 보기</a>
    <div id="graph-neighborhood">
      <details id="graph-diagram" open>
        <summary>그림 보기</summary>
        <ul class="graph-legend" aria-label="선의 뜻" role="list">
          <li>관계</li><li>읽는 갈래</li>
        </ul>
        <div id="graph-diagram-actions" class="graph-actions"></div>
        <div id="graph-canvas"></div>
      </details>
      <section id="graph-neighbors">
        <h3>이어진 개념</h3>
        <div id="graph-lists" class="graph-lists"></div>
      </section>
      <section id="graph-evidence" aria-labelledby="graph-evidence-title" tabindex="-1" hidden>
        <h3 id="graph-evidence-title">관계 근거</h3>
        <div id="graph-evidence-content"></div>
      </section>
    </div>
    <section id="graph-fallback" hidden>
      <p>기록된 관계가 없습니다. 줄기에서 이어지는 개념을 볼 수 있습니다.</p>
      <div id="graph-branches" class="graph-lists"></div>
    </section>
  </section>
</div>
</div>"""
    head = '<link rel="stylesheet" href="graph.css"><script src="graph.js" type="module"></script>'
    return page("관계도", body, "", "graph.html", head)

def render_progress(rounds, snaps, checks):
    rrows = "".join(f'<tr><td>{r["round"]}</td><td>{r["date"]}</td><td>{r["author"]}</td><td class="num">{r["total"] or ""}</td>'
                    f'<td class="num">{("+" + str(r["added"])) if r.get("added") else ""}</td><td>{html.escape(r["summary"])}</td></tr>'
                    for r in reversed(rounds))
    srows = "".join(f'<tr><td>{s["date"]}</td><td class="num">{s["concept_notes"]}</td><td class="num">{s["source_notes"]}</td>'
                    f'<td class="num">{s.get("db_concepts") or ""}</td><td class="num">{s.get("db_relations") or ""}</td>'
                    f'<td class="num">{s["candidate_concepts"]}</td><td class="num">{s["candidate_relations"]}</td></tr>' for s in reversed(snaps))
    qrows = "".join(f'<tr><td>{q["date"]}</td><td>{html.escape(q["set"])}</td><td>{html.escape(q["answerer"])}</td>'
                    f'<td>{html.escape(q["result"])}</td><td>{html.escape(q.get("note", ""))}</td></tr>' for q in reversed(checks)) or '<tr><td colspan="5">아직 기록이 없습니다. 질문 확인을 하면 <code>site/data/question_checks.json</code>에 한 줄씩 더합니다.</td></tr>'
    prog = f"""<h1>발전 기록</h1>
<p>위키를 어떻게 키워 왔는지 차수, 현황, 질문 확인 결과로 남깁니다. 페이지를 새로 만들 때마다 현황이 한 줄씩 쌓입니다.</p>
<h2>차수별 누적 개념 노트</h2>{bar_chart(rounds)}
<p class="note">자료: 위키 수집 진행기록. 1~3차는 합계만 있습니다. 4~13차는 Claude Code, 14차부터는 Codex가 수집했습니다.</p>
<div class="tablewrap"><table class="rounds"><thead><tr><th>차수</th><th>날짜</th><th>작성</th><th>누적</th><th>추가</th><th>내용</th></tr></thead><tbody>{rrows}</tbody></table></div>
<h2>현황 기록</h2>
<div class="tablewrap"><table><thead><tr><th>날짜</th><th>개념 노트</th><th>출처 노트</th><th>DB 개념</th><th>DB 관계</th><th>제안 개념</th><th>제안 관계</th></tr></thead><tbody>{srows}</tbody></table></div>
<h2>질문 확인 기록</h2>
<p>떠올린 질문에 위키와 DB로 답할 수 있는지 확인한 결과입니다.</p>
<div class="tablewrap"><table><thead><tr><th>날짜</th><th>질문</th><th>답한 쪽</th><th>결과</th><th>메모</th></tr></thead><tbody>{qrows}</tbody></table></div>"""
    open_history = """<script>
const historySection = document.getElementById('concept-history');
function openConceptHistory() {
    const entry = document.getElementById(location.hash.slice(1));
    if (!entry?.classList.contains('concept-history-item') || !historySection.contains(entry)) return;
    historySection.open = true;
    entry.open = true;
    requestAnimationFrame(() => entry.scrollIntoView());
}
openConceptHistory();
window.addEventListener('hashchange', openConceptHistory);
</script>"""
    return page("발전 기록", prog + authorship_history(concepts, md) + open_history, "", "progress.html")


def build(vault: Path, log: Path | None, use_db: bool, *, site_only=False) -> None:
    load_notes(vault)
    root = build_tree()
    if root is None:
        raise ValueError("볼트에서 개념 노트를 읽지 못했습니다.")
    seed = load_seed_status()
    rounds = load_json("rounds.json", []) if site_only else parse_rounds(log)
    db = db_counts(use_db and not site_only)
    cand, cand_body = candidate_counts(vault)
    _, gbody = split_front((vault / HUB_REL / "커피 용어장.md").read_text(encoding="utf-8"))
    all_words = json.loads((SITE / "search_words.json").read_text(encoding="utf-8"))
    search_words = all_words["words"]
    wiki, relation_sections = build_wiki_data(
        concepts, sources, DOMAIN, KIND, seed, gbody, cand_body, search_words, cells=cells, inline=inline, md=md)
    wiki_concepts = {entry["id"]: entry for entry in wiki["concepts"]}
    wiki_sources = {entry["id"]: entry for entry in wiki["sources"]}
    predicates = {entry["id"]: entry["label"] for entry in wiki["predicates"]}
    relations = defaultdict(list)
    for relation in wiki["relations"]:
        relations[relation["s"]].append(relation)
        if relation["o"] != relation["s"]:
            relations[relation["o"]].append(relation)
    in_db = sum(1 for c in concepts.values() if c["fm"].get("db_status") == "in_db")
    snaps = {s["date"]: s for s in load_json("snapshots.json", [])}
    if not site_only:
        snaps[TODAY] = {"date": TODAY, "concept_notes": len(concepts), "source_notes": len(sources), "concepts_in_db": in_db,
                        "db_concepts": db.get("rows", {}).get("concept"), "db_relations": db.get("rows", {}).get("claim"),
                        "candidate_concepts": cand["concepts"], "candidate_relations": cand["relations"]}
    snaps = sorted(snaps.values(), key=lambda item: item["date"])
    if not site_only:
        save_json("snapshots.json", snaps)
    checks = load_json("question_checks.json", [])

    copy_theme(OUT)
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    # 개념과 출처 노트
    for c in concepts.values():
        concept_id = c["fm"]["concept_id"]
        write(wiki_concepts[concept_id]["url"], render_concept(
            c, wiki_concepts=wiki_concepts, wiki_sources=wiki_sources, predicates=predicates,
            relations=relations[concept_id], relation_section=relation_sections[concept_id]))
    for s in sources.values():
        source = wiki_sources[s["fm"]["source_id"]]
        url = source["url"]
        meta = chip(f'확인일 {source["checkedOn"]}') if source["checkedOn"] else ""
        link = f'<p><a class="src" href="{html.escape(url)}" target="_blank" rel="noopener">원문 열기</a></p>' if url else ""
        body = f'<h1>{html.escape(s["stem"])}</h1><p class="chips">{chip("출처")}{meta}</p>{link}{md(s["body"], "../")}'
        write(source["page"], page(s["stem"], body, "../"))

    _, hub = split_front((vault / HUB_REL / "커피 온톨로지 위키.md").read_text(encoding="utf-8"))
    by_name = {concept["name"]: concept for concept in wiki["concepts"]}
    questions, missing = read_questions(hub, by_name)
    missing = [name for name in missing if name.split("#")[0] not in SPECIAL]
    if missing:
        print(f"[확인 필요] 빠른 탐색 질문이 가리키는 개념 노트가 없다: {missing}")
    domain_pages = DomainPages(wiki, questions, inline)
    created = {c["fm"]["concept_id"]: str(c["fm"].get("created") or "") for c in concepts.values()}
    # DB를 읽지 않은 빌드는 마지막으로 읽은 값을 쓴다.
    last_db = next((x for x in reversed(snaps) if x.get("db_concepts") is not None), {})
    home_db = db if db.get("rows") else {"rows": {"concept": last_db.get("db_concepts"),
                                                 "claim": last_db.get("db_relations") or 0}}
    reader_pages = ReaderPages(questions, by_name, question_list, inline)
    write("index.html", page("홈", render_home(domain_pages, reader_pages.render_doors(), created, rounds, home_db, cand), "", "index.html"))
    for reader in READERS:
        write(address(reader), page(reader["name"], reader_pages.render(reader), "../", "index.html"))
    write("domains.html", page("분야", domain_pages.render_index(), "", "domains.html"))
    write("questions.html", page("질문", domain_pages.render_questions(), "", "questions.html"))
    for domain in wiki["domains"]:
        write(f'domains/{domain["id"]}.html', page(domain["name"], domain_pages.render(domain), "../", "domains.html"))
    write("tree.html", render_tree(root, wiki_concepts))
    write("search.html", render_search())
    write("graph.html", render_graph())
    write("globe.html", page("지구본", GLOBE_BODY, "", "globe.html", GLOBE_HEAD, kind="globe"))
    write("journey.html", page("묘목에서 한 잔까지", render_journey(wiki), "", "journey.html", JOURNEY_HEAD, kind="journey"))
    if broken := broken_wiki_links(OUT):
        raise ValueError(f"지구본이 가리키는 위키 페이지가 없습니다. {broken}")
    write("data/wiki.json", json.dumps(wiki, ensure_ascii=False, indent=2) + "\n")
    write("data/globe.json", json.dumps({"entries": search_list(read_globe(OUT), all_words["globe"])}, ensure_ascii=False, indent=1) + "\n")
    write("progress.html", render_progress(rounds, snaps, checks))

    # DB 구조
    rows = db.get("rows", {})
    desc = {"domain": "분야", "concept": "개념(ID, 이름, 종류)", "concept_domain": "개념이 속한 분야", "concept_alias": "개념의 다른 이름",
            "predicate": "관계 유형", "claim": "관계 하나마다 붙는 ID", "claim_revision": "관계의 판본(주어, 관계, 대상, 근거 기간, 검수 상태, 출처)",
            "source_edition": "출처 문서와 확인일", "article": "개념 설명 글", "paragraph": "글의 문단", "paragraph_evidence": "문단이 근거로 쓴 관계",
            "current_edges": "오늘 기준 유효한 관계(뷰)"}
    trow = "".join(f'<tr><td><code>{t}</code></td><td class="num">{rows.get(t, "")}</td><td>{d}</td></tr>' for t, d in desc.items())
    preds = ", ".join(f'{html.escape(p["name"])}(<code>{p["id"]}</code>)' for p in db.get("predicates", []))
    ctypes = "".join(f"<li>{html.escape(k)} {v}건</li>" for k, v in sorted(cand["by_type"].items(), key=lambda x: -x[1]))
    erd = (SITE / "erd.mmd").read_text(encoding="utf-8")
    links = "".join(f"<li><code>{a}</code> 하나에 <code>{b}</code> 여러 개 ({html.escape(label)})</li>"
                    for a, b, label in re.findall(r'^\s*(\w+) \|\|--\S+ (\w+) : "(.+?)"', erd, re.M))
    due_text = "".join(f" 현재 관계 {d['count']}건은 {d['date']} 전에 원문을 다시 확인해야 하고, 그날부터 현재 관계 조회에서 빠집니다."
                       for d in db.get("due", []))
    dbp = f"""<h1>DB 구조</h1>
<p>PostgreSQL 18의 <code>coffee</code> 스키마입니다. 관계 하나는 <code>claim_revision</code>에 "주어 개념, 관계 유형, 대상 개념" 한 줄로 저장되고 출처와 검수 상태가 붙습니다. 관계를 고치면 덮어쓰지 않고 다음 판본을 더해 이력을 남깁니다. 표 정의는 저장소의 <code>schema.sql</code>, 초기 자료는 <code>seed.sql</code>에 있습니다.</p>
<h2>이 페이지의 기준</h2>
<ul>
<li><strong>운영 DB</strong> · 표와 행 수, 관계 유형은 {db.get("checked_on", "")}에 운영 DB를 조회한 결과입니다.</li>
<li><strong>SCA 시드 예시</strong> · 개념 8개와 관계 8개는 SCA 커핑 기준을 예로 처음 넣은 자료입니다.{due_text}</li>
<li><strong>승인한 위키 관계</strong> · 나머지 개념 {rows.get("concept", 8) - 8}개와 관계 {rows.get("claim", 8) - 8}개는 위키의 제안을 사람이 직접 검수하거나 사람이 정한 기준으로 승인한 뒤 넣었습니다. 관계마다 출처와 확인한 날짜가 붙어 있습니다.</li>
<li><strong>로트 검수 설계</strong> · <code>schema.sql</code>에는 원두 로트의 관계 후보를 사람이 검수하는 표 3개(<code>lot_source</code>, <code>lot_candidate</code>, <code>lot_review</code>)가 있지만 운영 DB에는 아직 만들지 않았습니다. 아래 그림은 운영 DB에 있는 표만 그렸습니다.</li>
</ul>
<pre class="mermaid">{html.escape(erd)}</pre>
<h2>표 사이의 연결</h2><p>괄호 안은 두 표를 잇는 뜻입니다.</p><ul>{links}</ul>
<h2>표와 행 수</h2><p class="note">{db.get("checked_on", "")} 기준</p>
<div class="tablewrap"><table><thead><tr><th>표</th><th>행</th><th>담는 것</th></tr></thead><tbody>{trow}</tbody></table></div>
<h2>관계 유형</h2><p>DB에 있는 관계 유형: {preds}</p>
<p>위키가 제안한 관계 {cand["relations"]}건의 유형:</p><ul>{ctypes}</ul>
<p>DB에 없는 유형은 검수 전에 관계 유형을 늘릴지 먼저 정해야 합니다.</p>"""
    # 그림 도구를 받지 못하면 그림 원본을 숨긴다. 같은 내용이 바로 아래 목록에 있다.
    head = ('<script type="module">try{const {default:mermaid}=await import('
            '"https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs");'
            'mermaid.initialize({startOnLoad:false,theme:"neutral"});await mermaid.run();}'
            'catch{document.querySelector("pre.mermaid").hidden=true}</script>')
    write("db.html", page("DB 구조", dbp, "", "db.html", head))

    # DB 반영 후보, 용어장
    cbody = (f'<h1>DB 반영 후보</h1><p>위키가 DB에 넣자고 제안한 개념 {cand["concepts"]}건과 관계 {cand["relations"]}건입니다. '
             f'{status_badge(False)}</p>' + md(cand_body, ""))
    write("candidates.html", page("DB 반영 후보", cbody, "", "candidates.html"))
    write("glossary.html", page("용어장", "<h1>커피 용어장</h1>" + md(gbody, "", glossary=True), "", "glossary.html"))

    # 참고 프로젝트: 반영 상태는 site/data/reference_status.json에서 프로젝트별로 고친다
    rstat = load_json("reference_status.json", {"checked_on": TODAY, "default": "설계만 참고, 옮긴 것 없음", "projects": {}})
    hub_terms = {}
    sec = re.search(r"^## 5\. 참고 프로젝트\n(.*?)(?=^## |\Z)", hub, re.S | re.M)
    for row in (sec.group(1).splitlines() if sec else []):
        cs = cells(row) if row.strip().startswith("|") else []
        if len(cs) >= 3 and cs[0] not in ("프로젝트", "") and not set(cs[0]) <= set("-: "):
            hub_terms[cs[0]] = cs[2]
    ref_rows = []
    for r in refs.values():
        fm = r["fm"]
        state = rstat["projects"].get(r["stem"], rstat["default"])
        terms = hub_terms.get(r["stem"]) or str(fm.get("license") or "")
        site_url, repo = str(fm.get("url") or ""), str(fm.get("repo") or "")
        links = "".join(f'<a class="src" href="{html.escape(u)}" target="_blank" rel="noopener">{t}</a> '
                        for u, t in ((site_url, "사이트 열기"), (repo, "저장소 열기")) if u.startswith("http"))
        body = (f'<h1>{html.escape(r["stem"])}</h1><p class="chips">{chip("참고 프로젝트")}{chip(state)}'
                f'{chip("확인일 " + str(fm.get("checked_on")))}</p><p>{links}</p>'
                f'<p class="note">공식 출처가 아니어서 개념과 관계의 근거로 쓰지 않습니다. '
                f'{rstat["checked_on"]} 기준 반영 상태: {html.escape(state)}.</p>{md(r["body"], "../")}')
        write(f'references/{r["slug"]}.html', page(r["stem"], body, "../", "references.html"))
        ref_rows.append(f'<tr><td><a href="references/{r["slug"]}.html">{html.escape(r["stem"])}</a></td>'
                        f'<td>{html.escape(str(fm.get("focus") or ""))}</td><td>{html.escape(state)}</td>'
                        f'<td>{inline(terms, "")}</td><td>{fm.get("checked_on") or ""}</td></tr>')
    rbody = f"""<h1>참고 프로젝트</h1>
<p>다른 사람이 만든 커피 온톨로지·데이터 프로젝트 가운데 설계를 참고하는 곳입니다. 2026-12-09에 조사 결과를 보고 골랐습니다. 공식 출처가 아니므로 개념과 관계의 근거로는 쓰지 않습니다.</p>
<p>{rstat["checked_on"]} 기준으로 이 위키와 DB에 옮긴 스키마, 데이터, 문장은 없습니다. 참고한 아이디어를 반영하면 반영 상태 칸에 적습니다. 프로젝트 이름을 누르면 참고할 점과 이용 조건을 정리한 노트가 열립니다.</p>
<div class="tablewrap"><table class="refs"><thead><tr><th>프로젝트</th><th>참고하는 분야</th><th>반영 상태</th><th>이용 조건</th><th>확인일</th></tr></thead><tbody>{"".join(ref_rows)}</tbody></table></div>"""
    write("references.html", page("참고 프로젝트", rbody, "", "references.html"))

    write("offline.html", page("오프라인", OFFLINE_BODY, "", ""))
    write_app_files(SITE, OUT)

    print(f"개념 {len(concepts)}, 출처 {len(sources)}, 차수 {len(rounds)}, 후보 {cand}")


def build_staged(vault, log, use_db, private_paths, *, site_only=False):
    global OUT
    destination = OUT
    destination.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".site-build-", dir=destination) as directory:
        stage = Path(directory)
        try:
            OUT = stage
            build(vault, log, use_db, site_only=site_only)
            old_concepts = {file.name for file in (destination / "concepts").glob("*.html")}
            new_concepts = {file.name for file in (stage / "concepts").glob("*.html")}
            missing = old_concepts - new_concepts
            if site_only and missing:
                raise ValueError(f"주소가 유지되지 않는 기존 개념 페이지가 {len(missing)}개 있습니다.")
            verify_concept_output(stage, private_paths)
        finally:
            OUT = destination
        if site_only:
            # 글꼴, 지구본, 한 잔까지 폴더는 통째로 복사하므로 여기서도 안 쓰는 파일을 지운다
            for name in ("fonts", "globe", "journey"):
                remove_stale_files(stage / name, destination / name)
        else:
            remove_stale_files(stage, destination)
        publish_files(stage, destination)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--log")
    ap.add_argument("--no-db", action="store_true")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--concept-only", action="store_true", help="--site-only와 같은 방식으로 사이트를 갱신합니다.")
    mode.add_argument("--site-only", action="store_true", help="기록 JSON과 DB 사본을 고치지 않고 사이트를 갱신합니다.")
    a = ap.parse_args()
    local = json.loads((SITE / "local_paths.json").read_text(encoding="utf-8")) if (SITE / "local_paths.json").exists() else {}
    vault = Path(a.vault or local["vault"])
    private_paths = [str(vault), *(local.get(key) for key in ("vault", "log", "project"))]
    if a.concept_only or a.site_only:
        build_staged(vault, None, False, private_paths, site_only=True)
        return
    log = Path(a.log or local.get("log", "")) if (a.log or local.get("log")) else None
    if local.get("project"):  # DB 정의 파일은 원본 폴더에서 복사해 둘이 어긋나지 않게 한다
        (ROOT / "db").mkdir(exist_ok=True)
        for name in ("schema.sql", "seed.sql"):
            shutil.copy(Path(local["project"]) / name, ROOT / "db" / name)
    build_staged(vault, log, not a.no_db, private_paths)


if __name__ == "__main__":
    main()
