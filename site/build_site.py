"""커피 온톨로지 위키를 GitHub Pages용 정적 HTML로 만든다.

사용: py -3.14 site/build_site.py [--vault 볼트 경로] [--log 진행기록 경로] [--no-db]
- 볼트와 진행기록 경로를 인자로 주지 않으면 site/local_paths.json 을 읽는다(공개 저장소에 올리지 않는 파일).
- 결과는 docs/ 에 새로 만든다. 발전 기록은 site/data/ 의 JSON에 쌓인다.
"""
import argparse
import datetime as dt
import html
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import yaml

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
        "event": "발표", "organization": "기구", "packaging_type": "포장", "regulation": "규정",
        "cultivation_system": "재배 체계", "pest": "해충", "cultural_landscape": "문화경관"}
DOMAIN = {"biology": "식물·품종·재배환경", "farming": "농업·생산자·산지 가공", "trade": "무역·물류·금융",
          "manufacturing": "로스팅·식품 제조·포장", "brewing": "추출·음료·장비", "assessment": "품질·감각·평가",
          "retail": "브랜드·유통·외식", "culture": "소비·역사·문화", "sustainability": "환경·노동·제도"}
NAV = [("index.html", "홈"), ("tree.html", "개념 트리"), ("progress.html", "발전 기록"), ("db.html", "DB 구조"),
       ("candidates.html", "DB 반영 후보"), ("glossary.html", "용어장"), ("references.html", "참고 프로젝트")]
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
        label = html.escape(m.group(2) or stem)
        href = resolve(stem)
        return stash(f'<a href="{prefix}{href}">{label}</a>' if href else f'<span class="nolink">{label}</span>')

    text = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", wiki, text)
    ext = '<a href="{0}" target="_blank" rel="noopener">{1}</a>'
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: stash(ext.format(html.escape(m.group(2)), html.escape(m.group(1)))), text)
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


def table(rows: list[str], prefix: str) -> str:
    head = cells(rows[0])
    body = [r for r in rows[1:] if not re.fullmatch(r"\|?[\s:|-]+\|?", r)]
    th = "".join(f"<th>{inline(c, prefix)}</th>" for c in head)
    trs = "".join("<tr>" + "".join(f"<td>{inline(c, prefix)}</td>" for c in cells(r)) + "</tr>" for r in body)
    return f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'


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


def md(body: str, prefix: str, drop_h1: bool = True) -> str:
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
            out.append(table(rows, prefix))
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
def page(title: str, body: str, prefix: str = "", active: str = "", head: str = "") -> str:
    nav = "".join(f'<a href="{prefix}{h}"{" class=on" if h == active else ""}>{t}</a>' for h, t in NAV)
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · 커피 온톨로지 위키</title><link rel="stylesheet" href="{prefix}style.css">{head}</head>
<body><header class="top"><a class="brand" href="{prefix}index.html">커피 온톨로지 위키</a><nav>{nav}</nav></header>
<main>{body}</main>
<footer><p>노트는 AI(Claude Code, Codex)가 공식 출처를 열어 작성하고 사용자가 검토하는 중입니다. <span class="chip todo">검수 전</span> 표시는 아직 DB 검수를 거치지 않은 내용입니다.</p>
<p>출처 인용은 원문의 짧은 일부이며 저작권은 각 원저작자에게 있습니다. 페이지 생성일 {TODAY}.</p></footer></body></html>"""


def write(rel: str, text: str) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def chip(text: str, cls: str = "") -> str:
    return f'<span class="chip {cls}">{html.escape(text)}</span>'


def status_chip(fm: dict) -> str:
    return chip("DB 반영", "ok") if fm.get("db_status") == "in_db" else chip("검수 전", "todo")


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


def tree_html(c: dict, level: int = 0) -> str:
    fm = c["fm"]
    label = (f'<a href="concepts/{c["slug"]}.html">{html.escape(c["stem"])}</a>'
             f'<span class="kind">{KIND.get(fm.get("kind"), fm.get("kind", ""))}</span>'
             + (chip("DB", "ok") if fm.get("db_status") == "in_db" else ""))
    if not c["kids"]:
        return f'<div class="leaf" data-name="{html.escape(c["stem"].lower())}">{label}</div>'
    kids = "".join(tree_html(k, level + 1) for k in c["kids"])
    return (f'<details{" open" if level < 1 else ""} data-name="{html.escape(c["stem"].lower())}"><summary>{label}'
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


def build(vault: Path, log: Path | None, use_db: bool) -> None:
    load_notes(vault)
    root = build_tree()
    rounds = parse_rounds(log)
    db = db_counts(use_db)
    cand, cand_body = candidate_counts(vault)
    in_db = sum(1 for c in concepts.values() if c["fm"].get("db_status") == "in_db")
    snaps = {s["date"]: s for s in load_json("snapshots.json", [])}
    snaps[TODAY] = {"date": TODAY, "concept_notes": len(concepts), "source_notes": len(sources), "concepts_in_db": in_db,
                    "db_concepts": db.get("rows", {}).get("concept"), "db_relations": db.get("rows", {}).get("claim_revision"),
                    "candidate_concepts": cand["concepts"], "candidate_relations": cand["relations"]}
    snaps = sorted(snaps.values(), key=lambda s: s["date"])
    save_json("snapshots.json", snaps)
    checks = load_json("question_checks.json", [])

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copy(SITE / "style.css", OUT / "style.css")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    # 개념과 출처 노트
    for c in concepts.values():
        fm = c["fm"]
        chips = chip(KIND.get(fm.get("kind"), str(fm.get("kind", "")))) + "".join(
            chip(DOMAIN.get(d, d), "dom") for d in fm.get("domains") or []) + status_chip(fm)
        body = f'<h1>{html.escape(c["stem"])}</h1><p class="chips">{chips}</p>{md(c["body"], "../")}'
        write(f'concepts/{c["slug"]}.html', page(c["stem"], body, "../"))
    for s in sources.values():
        fm = s["fm"]
        url = str(fm.get("url") or "")
        meta = chip(f'확인일 {fm.get("checked_on")}') if fm.get("checked_on") else ""
        link = f'<p><a class="src" href="{html.escape(url)}" target="_blank" rel="noopener">원문 열기</a></p>' if url.startswith("http") else ""
        body = f'<h1>{html.escape(s["stem"])}</h1><p class="chips">{chip("출처")}{meta}</p>{link}{md(s["body"], "../")}'
        write(f'sources/{s["slug"]}.html', page(s["stem"], body, "../"))

    # 홈
    doms = sorted(root["kids"], key=lambda k: -count(k))
    dom_rows = "".join(f'<tr><td><a href="concepts/{d["slug"]}.html">{html.escape(d["stem"])}</a></td>'
                       f'<td class="num">{count(d) + 1}</td><td class="num">{depth(d)}단계</td></tr>' for d in doms)
    recent = "".join(f'<li><strong>{r["round"]}차</strong> ({r["date"]}, {r["author"]}) 누적 {r["total"]}개 · {html.escape(r["summary"])}</li>'
                     for r in reversed(rounds[-3:]))
    rows = db.get("rows", {})
    home = f"""<h1>커피 온톨로지 위키</h1>
<p class="lead">커피를 나무와 품종에서 한 잔의 음료, 무역과 문화까지 하나의 줄기로 정리하는 개인 위키입니다. 노트마다 근거로 쓴 출처와 확인일을 적고, 검수한 개념과 관계는 PostgreSQL DB로 옮깁니다.</p>
<div class="stats">
<div><b>{len(concepts)}</b><span>개념 노트</span></div>
<div><b>{len(sources)}</b><span>출처 노트</span></div>
<div><b>{rows.get("concept", "?")} / {rows.get("claim_revision", "?")}</b><span>DB에 들어간 개념 / 관계</span></div>
<div><b>{cand["concepts"] + cand["relations"]}</b><span>DB 검수 대기 (개념 {cand["concepts"]}, 관계 {cand["relations"]})</span></div>
</div>
<h2>키워 가는 방법</h2>
<ol class="loop">
<li><strong>위키 넓히기</strong> · AI가 공식 출처를 열어 개념 노트를 차수별로 더합니다. 지금 {rounds[-1]["round"]}차까지 진행했습니다. <a href="progress.html">발전 기록</a></li>
<li><strong>DB 검수</strong> · 위키가 제안한 개념과 관계를 사람이 검수해 DB에 넣습니다. 지금은 SCA 커핑 사례만 들어가 있습니다. <a href="db.html">DB 구조</a></li>
<li><strong>질문 확인</strong> · 떠올린 질문에 위키와 DB로 답할 수 있는지 확인하고, 답하지 못한 원인을 다음 수집과 검수에 반영합니다.</li>
</ol>
<h2>분야 9개</h2>
<p>모든 개념은 <a href="concepts/{root["slug"]}.html">커피</a> 아래 분야 시작점 9개 중 하나로 이어집니다. 전체는 <a href="tree.html">개념 트리</a>에서 볼 수 있습니다. 노트 수에는 분야 시작점 노트도 들어 있고, 깊이는 분야 시작점을 0단계로 셉니다.</p>
<div class="tablewrap"><table><thead><tr><th>분야 시작점</th><th>노트 수</th><th>가장 깊은 노트</th></tr></thead><tbody>{dom_rows}</tbody></table></div>
<h2>최근 기록</h2><ul>{recent}</ul>"""
    _, hub = split_front((vault / HUB_REL / "커피 온톨로지 위키.md").read_text(encoding="utf-8"))
    quick = re.search(r"^## 빠른 탐색\n(.*?)(?=^## |\Z)", hub, re.S | re.M)
    if quick:
        home = home.replace("<h2>분야 9개</h2>", "<h2>먼저 읽어 볼 질문</h2><p>위키로 답할 수 있게 정리한 질문과 먼저 읽을 노트입니다.</p>"
                            + md(quick.group(1), "") + "<h2>분야 9개</h2>", 1)
    write("index.html", page("홈", home, "", "index.html"))

    # 개념 트리
    tree = f"""<h1>개념 트리</h1><p>커피에서 시작하는 줄기를 따라 개념 노트 {len(concepts)}편을 펼쳐 봅니다. 숫자는 아래에 달린 노트 수입니다.</p>
<p><input id="q" type="search" placeholder="개념 이름 찾기" aria-label="개념 이름 찾기"> <button id="all">모두 펼치기</button> <button id="reset">처음처럼</button></p>
<div id="tree">{tree_html(root)}</div>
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
    write("tree.html", page("개념 트리", tree, "", "tree.html"))

    # 발전 기록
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
<div class="tablewrap"><table><thead><tr><th>날짜</th><th>개념 노트</th><th>출처 노트</th><th>DB 개념</th><th>DB 관계</th><th>검수 대기 개념</th><th>검수 대기 관계</th></tr></thead><tbody>{srows}</tbody></table></div>
<h2>질문 확인 기록</h2>
<p>떠올린 질문에 위키와 DB로 답할 수 있는지 확인한 결과입니다.</p>
<div class="tablewrap"><table><thead><tr><th>날짜</th><th>질문</th><th>답한 쪽</th><th>결과</th><th>메모</th></tr></thead><tbody>{qrows}</tbody></table></div>"""
    write("progress.html", page("발전 기록", prog, "", "progress.html"))

    # DB 구조
    desc = {"domain": "분야", "concept": "개념(ID, 이름, 종류)", "concept_domain": "개념이 속한 분야", "concept_alias": "개념의 다른 이름",
            "predicate": "관계 유형", "claim": "관계 하나마다 붙는 ID", "claim_revision": "관계의 판본(주어, 관계, 대상, 근거 기간, 검수 상태, 출처)",
            "source_edition": "출처 문서와 확인일", "article": "개념 설명 글", "paragraph": "글의 문단", "paragraph_evidence": "문단이 근거로 쓴 관계",
            "current_edges": "오늘 기준 유효한 관계(뷰)"}
    trow = "".join(f'<tr><td><code>{t}</code></td><td class="num">{rows.get(t, "")}</td><td>{d}</td></tr>' for t, d in desc.items())
    preds = ", ".join(f'{html.escape(p["name"])}(<code>{p["id"]}</code>)' for p in db.get("predicates", []))
    ctypes = "".join(f"<li>{html.escape(k)} {v}건</li>" for k, v in sorted(cand["by_type"].items(), key=lambda x: -x[1]))
    erd = (SITE / "erd.mmd").read_text(encoding="utf-8")
    due_text = "".join(f" 현재 관계 {d['count']}건은 {d['date']} 전에 원문을 다시 확인해야 하고, 그날부터 현재 관계 조회에서 빠집니다."
                       for d in db.get("due", []))
    dbp = f"""<h1>DB 구조</h1>
<p>PostgreSQL 18의 <code>coffee</code> 스키마입니다. 관계 하나는 <code>claim_revision</code>에 "주어 개념, 관계 유형, 대상 개념" 한 줄로 저장되고 출처와 검수 상태가 붙습니다. 관계를 고치면 덮어쓰지 않고 다음 판본을 더해 이력을 남깁니다. 표 정의는 저장소의 <code>schema.sql</code>, 초기 자료는 <code>seed.sql</code>에 있습니다.</p>
<h2>이 페이지의 기준</h2>
<ul>
<li><strong>운영 DB</strong> · 표와 행 수, 관계 유형은 {db.get("checked_on", "")}에 운영 DB를 조회한 결과입니다.</li>
<li><strong>SCA 시드 예시</strong> · 지금 DB에 든 개념 8개와 관계 8개는 SCA 커핑 기준을 예로 넣은 초기 자료(<code>seed.sql</code>)입니다.{due_text}</li>
<li><strong>로트 검수 설계</strong> · <code>schema.sql</code>에는 원두 로트의 관계 후보를 사람이 검수하는 표 3개(<code>lot_source</code>, <code>lot_candidate</code>, <code>lot_review</code>)가 있지만 운영 DB에는 아직 만들지 않았습니다. 아래 그림은 운영 DB에 있는 표만 그렸습니다.</li>
</ul>
<pre class="mermaid">{html.escape(erd)}</pre>
<h2>표와 행 수</h2><p class="note">{db.get("checked_on", "")} 기준</p>
<div class="tablewrap"><table><thead><tr><th>표</th><th>행</th><th>담는 것</th></tr></thead><tbody>{trow}</tbody></table></div>
<h2>관계 유형</h2><p>DB에 있는 관계 유형: {preds}</p>
<p>위키가 제안한 관계 {cand["relations"]}건의 유형:</p><ul>{ctypes}</ul>
<p>DB에 없는 유형은 검수 전에 관계 유형을 늘릴지 먼저 정해야 합니다.</p>"""
    head = ('<script type="module">import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";'
            'mermaid.initialize({startOnLoad:false,theme:"neutral"});await mermaid.run();</script>')
    write("db.html", page("DB 구조", dbp, "", "db.html", head))

    # DB 반영 후보, 용어장
    cbody = (f'<h1>DB 반영 후보</h1><p>위키가 DB에 넣자고 제안한 개념 {cand["concepts"]}건과 관계 {cand["relations"]}건입니다. '
             f'모두 검수 전입니다.</p>' + md(cand_body, ""))
    write("candidates.html", page("DB 반영 후보", cbody, "", "candidates.html"))
    _, gbody = split_front((vault / HUB_REL / "커피 용어장.md").read_text(encoding="utf-8"))
    write("glossary.html", page("용어장", "<h1>커피 용어장</h1>" + md(gbody, ""), "", "glossary.html"))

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

    leaks = [str(p.relative_to(OUT)) for p in OUT.rglob("*.html") if re.search(r"[A-Za-z]:\\\\|Users[\\/]ENCO|AppData", p.read_text(encoding="utf-8"))]
    print(f"개념 {len(concepts)}, 출처 {len(sources)}, 차수 {len(rounds)}, 후보 {cand}, 경로 노출 {len(leaks)}건 {leaks[:5]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--log")
    ap.add_argument("--no-db", action="store_true")
    a = ap.parse_args()
    local = json.loads((SITE / "local_paths.json").read_text(encoding="utf-8")) if (SITE / "local_paths.json").exists() else {}
    vault = Path(a.vault or local["vault"])
    log = Path(a.log or local.get("log", "")) if (a.log or local.get("log")) else None
    if local.get("project"):  # DB 정의 파일은 원본 폴더에서 복사해 둘이 어긋나지 않게 한다
        (ROOT / "db").mkdir(exist_ok=True)
        for name in ("schema.sql", "seed.sql"):
            shutil.copy(Path(local["project"]) / name, ROOT / "db" / name)
    build(vault, log, not a.no_db)


if __name__ == "__main__":
    main()
