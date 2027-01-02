"""만들어진 docs/ 를 볼트와 대조해 검사한다. 빌드 코드를 불러오지 않고 따로 읽어서, 빌드의 실수가 검사에 그대로 옮겨 오지 않게 한다.

사용: py -3.14 site/check_site.py [--vault 볼트 경로] [--docs 폴더] [--old 비교할 이전 docs]
문제가 하나라도 있으면 종료 코드 1로 끝난다.
"""
import argparse
import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

SITE = Path(__file__).resolve().parent
SITE_PATH = "/coffee_ontology_project/"
SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{24,}|"
                    r"\bgithub_pat_\w{24,}|\bAIza[\w-]{35}|\bxox[baprs]-[\w-]{10,}")
LOCAL = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/](?!/)|Users[\\/]|AppData|iCloudDrive|obsidian://|file://", re.I)
# 압축된 라이브러리는 글자를 훑지 않고 처음 받은 파일과 같은지 본다
LIBRARIES = {"globe/globe.gl.min.js": "2c3e445c04d121215910a89688b96091c8a72071c122a4f830081a39b636c94c",
             "globe/topojson-client.min.js": "25cd02ae486cc5063e0215a4e4cfb15de83700c87ac48bac4d57dc6aaf3ebb89"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    """주소, id, 태그 짝, 본문 글자를 모은다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.ids, self.stack, self.errors, self.h1 = [], [], [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        self.links += [a[k] for k in ("href", "src") if a.get(k)]
        self.h1 += tag == "h1"
        if tag == "img" and "alt" not in a:
            self.errors.append("설명(alt) 없는 그림")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif tag == "p" or (tag in self.stack):
            while self.stack and self.stack[-1] != tag:
                left = self.stack.pop()
                if left not in ("p", "li", "td", "th", "tr", "dt", "dd"):
                    self.errors.append(f"닫히지 않은 <{left}>")
            if self.stack:
                self.stack.pop()
        else:
            self.errors.append(f"짝이 없는 </{tag}>")


def front(path):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    return (yaml.safe_load(m[1]) or {}, m[2]) if m else ({}, text)


def part(body, title):
    m = re.search(rf"^## {re.escape(title)}[ \t]*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    return m[1] if m else ""


def names(text):
    return [m.rsplit("/", 1)[-1] for m in re.findall(r"\[\[([^\]|#\\]+)", text)]


def relations(concepts):
    """노트의 관계 표를 읽어 (주어, 관계, 대상)으로 바꾼다. 양쪽 노트에 적힌 같은 관계는 하나로 센다."""
    found = {}
    for name, (_, body) in concepts.items():
        incoming = False
        for line in part(body, "관계").splitlines():
            s = line.strip()
            if s.startswith("### "):
                incoming = "대상으로 삼은" in s
            elif "관계를 시작한 개념" in s:
                incoming = True
            elif s.startswith("|"):
                row = [c.strip() for c in re.split(r"(?<!\\)\|", s.strip("|"))]
                target = names(row[1]) if len(row) == 5 else []
                if target:
                    key = (target[0], row[0], name) if incoming else (name, row[0], target[0])
                    found.setdefault(key, set()).add(name)
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--docs", default=str(SITE.parent / "docs"))
    ap.add_argument("--old")
    a = ap.parse_args()
    if not a.vault:
        a.vault = json.loads((SITE / "local_paths.json").read_text(encoding="utf-8"))["vault"]
    docs, base = Path(a.docs), Path(a.vault) / "03_Study/Coffee/커피 온톨로지"
    concepts = {p.stem: front(p) for p in (base / "개념").glob("*.md")}
    sources = {p.stem: front(p) for p in (base / "출처").glob("*.md")}
    results, problems = [], 0

    def check(title, bad, note=""):
        nonlocal problems
        bad = list(bad)
        problems += len(bad)
        results.append(f'{"통과" if not bad else "실패"}  {title}{" (" + note + ")" if note else ""}'
                       + "".join(f"\n      {b}" for b in bad[:8]) + (f"\n      외 {len(bad) - 8}건" if len(bad) > 8 else ""))

    pages, raw = {}, {}
    for f in docs.rglob("*.html"):
        rel = f.relative_to(docs).as_posix()
        raw[rel] = f.read_text(encoding="utf-8")
        pages[rel] = Page()
        pages[rel].feed(raw[rel])

    made = {Path(r).stem for r in pages if r.startswith("concepts/")}
    slug = {n: str(fm.get("concept_id", "")).removeprefix("proposed.") for n, (fm, _) in concepts.items()}
    titles = {html.unescape(m[1]): r for r, t in raw.items() if r.startswith("concepts/")
              and (m := re.search(r"<h1>(.*?)</h1>", t))}
    check("볼트의 개념마다 페이지가 하나씩 있다", sorted(set(concepts) ^ set(titles)), f"개념 {len(concepts)}, 페이지 {len(made)}")
    check("개념 페이지 수가 볼트와 같다", [] if len(made) == len(concepts) else [f"{len(made)} / {len(concepts)}"])

    bad, ext = [], 0
    for rel, p in pages.items():
        for u in p.links:
            s = urlsplit(u)
            if s.scheme or u.startswith("//"):
                ext += 1
                if s.scheme not in ("https", "http", "mailto", "data"):
                    bad.append(f"{rel}: {u[:60]}")
                continue
            if s.path.startswith("/"):
                if not s.path.startswith(SITE_PATH):
                    bad.append(f"{rel}: {u[:80]} (사이트 밖 주소)")
                    continue
                target = docs / unquote(s.path.removeprefix(SITE_PATH))
            else:
                target = (docs / rel).parent / unquote(s.path) if s.path else docs / rel
            target = target / "index.html" if target.is_dir() else target
            if not target.is_file():
                bad.append(f"{rel}: {u[:80]}")
            elif s.fragment and target.suffix == ".html":
                t = target.resolve().relative_to(docs.resolve()).as_posix()
                # 지구본은 화면을 스크립트가 그려서 자리가 HTML에 없다. 아래에서 지구본 자료와 따로 맞춰 본다
                if t != "globe.html" and unquote(s.fragment) not in pages[t].ids and "=" not in s.fragment:
                    bad.append(f"{rel}: {u[:80]} (자리 없음)")
    check("내부 링크와 자리 표시가 모두 열린다", bad, f"HTML {len(pages)}, 외부 링크 {ext}")
    check("태그 짝이 맞는다", [f"{r}: {e}" for r, p in pages.items() for e in p.errors[:2]])
    check("페이지마다 h1이 하나다", [f"{r}: {p.h1}개" for r, p in pages.items() if p.h1 != 1])
    check("한 페이지 안에 같은 id가 없다", [r for r, p in pages.items() if len(set(p.ids)) != len(p.ids)])
    check("옵시디언 문법이 그대로 보이지 않는다", [r for r, t in raw.items() if "[[" in re.sub(r"<(script|code)\b.*?</\1>", "", t, flags=re.S)])

    bad = []
    for name, (fm, body) in concepts.items():
        text = raw.get(titles.get(name), "")
        cited = [s for s in dict.fromkeys(names(part(body, "근거"))) if s in sources]
        if not cited:
            bad.append(f"{name}: 노트에 출처가 없음")
        for s in cited:
            date = str(sources[s][0].get("checked_on") or "")
            if not re.fullmatch(r"\d{4}-\d\d-\d\d", date) or date not in text:
                bad.append(f"{name}: {s[:30]} 확인일 {date or '없음'}")
            url = str(sources[s][0].get("url") or "")
            if url.startswith("http") and html.escape(url) not in text and url not in text:
                bad.append(f"{name}: {s[:30]} 원문 주소 없음")
    check("개념마다 근거 출처의 주소와 확인일이 보인다", bad, f"출처 {len(sources)}")

    home = raw.get("index.html", "")
    check("홈에 적힌 개념 수가 볼트와 같다", [] if f"<b>{len(concepts)}</b>" in home else [f"볼트 {len(concepts)}"])

    rels = relations(concepts)
    single = [k for k, v in rels.items() if len(v) < 2]
    results.append(f"알림  관계 {len(rels)}개 가운데 {len(single)}개는 한쪽 노트에만 적혀 있다(데이터 파일에서는 양쪽에 이어진다)")

    data = docs / "data" / "wiki.json"
    if data.is_file():
        j = json.loads(data.read_text(encoding="utf-8"))
        by_id = {c["id"]: c for c in j["concepts"]}
        labels = {p["id"]: p["label"] for p in j["predicates"]}
        src = {x["id"]: x for x in j["sources"]}
        check("데이터 파일의 개념이 볼트와 같다", sorted({c["name"] for c in j["concepts"]} ^ set(concepts)), f"{len(by_id)}개")
        got = [(by_id[r["s"]]["name"], labels.get(r["p"], r["p"]), by_id[r["o"]]["name"]) for r in j["relations"]
               if r["s"] in by_id and r["o"] in by_id]
        check("데이터 파일의 관계와 방향이 노트와 같다", [f"{x[0]} - {x[1]} - {x[2]}" for x in set(got) ^ set(rels)], f"{len(got)}개")
        check("데이터 파일에 같은 관계가 두 번 없다", [] if len(j["relations"]) == len(set(got)) else [f"{len(j['relations'])} / {len(set(got))}"])
        check("데이터 파일의 주소가 열린다", [x["url"] for x in j["concepts"] if not (docs / x["url"]).is_file()]
              + [x["page"] for x in j["sources"] if not (docs / x["page"]).is_file()])
        bad = [f'{r["s"]} - {r["o"]}: 근거 없음' for r in j["relations"] if not r["evidence"]]
        bad += [f'{c["name"]}: {i}' for c in j["concepts"] for i in c["sourceIds"] if i not in src]
        bad += [f'{r["s"]} - {r["o"]}: {e["sourceId"]}' for r in j["relations"] for e in r["evidence"] if e["sourceId"] not in src]
        bad += [f'{c["name"]}: 출처 {len(c["sourceIds"])}개' for c in j["concepts"]
                if {src[i]["title"] for i in c["sourceIds"] if i in src} != {n for n in names(part(concepts[c["name"]][1], "근거")) if n in sources}]
        check("데이터 파일의 근거가 출처로 이어진다", bad)
        check("데이터 파일의 출처 확인일이 노트와 같다", [x["title"] for x in j["sources"]
              if str(sources.get(x["title"], ({},))[0].get("checked_on")) != x["checkedOn"]], f"출처 {len(src)}")
        bad = []
        for (s, p, o) in got:
            for here, other in ((s, o), (o, s)):
                box = re.search(r'<section id="concept-relations">(.*?)</section>', raw[titles[here]], re.S)
                if not box or f'href="{Path(titles[other]).name}"' not in box[1]:
                    bad.append(f"{here} 페이지에 {other} 없음")
        check("관계가 양쪽 개념 페이지에 모두 보인다", bad)
        notes = {name: re.findall(r"^\[\^(\d+)\]:", body, re.M) for name, (_, body) in concepts.items() if "[^" in body}
        bad = [f"{name} 각주 {n}" for name, numbers in notes.items() for n in sorted(set(numbers) | set(re.findall(r"\[\^(\d+)\]", concepts[name][1])))
               if raw[titles[name]].count(f'id="fn-{n}"') != 1 or raw[titles[name]].count(f'id="fnref-{n}"') != 1]
        check("각주와 각주 번호가 서로 이어진다", bad, f"개념 {len(notes)}개")
    else:
        check("데이터 파일이 있다", ["data/wiki.json 없음"])

    m = re.fullmatch(r"window\.COFFEE=(.*);\s*", (docs / "globe/data.js").read_text(encoding="utf-8"), re.S)
    g = json.loads(m[1])
    regions = {c["id"]: {r["id"] for r in c["regions"]} for c in g["countries"]}
    bad = [f'{c["name"]}: {c["url"]}' for c in g["countries"] if not (docs / c["url"]).is_file()]
    noted = [(c, r) for c in g["countries"] for r in c["regions"] if "url" in r]
    bad += [f'{r["name"]}: 위키 노트와 서로 이어지지 않음 ({r["url"]})' for c, r in noted
            if titles.get(r["note"]) != r["url"] or f'../globe.html#{c["id"]}/{r["id"]}' not in pages[r["url"]].links]
    bad += [f'{i["t"]}: 나라나 지역이 없음' for i in g["items"] if i["c"] not in regions or (i["r"] and i["r"] not in regions[i["c"]])]
    bad += [f'{s["id"]}: 나라나 지역이 없음' for s in g["stories"] if s["region"] not in regions.get(s["country"], ())]
    outside = [i["u"] for i in g["items"]] + [r[3] for s in g["stories"] for r in s["rec"]] + [a[3] for a in g["apart"] if a[3]]
    outside += [v["url"] for v in (*g["sea"].values(), g["busan"]) if v["url"]] + [r[3] for w in g["ways"] for r in w["rec"]] + [r[2] for r in g["bySea"] + g["byAir"]]
    bad += [f'{c}: 입고된 상품이 있는데 수출항이 없음' for c in {i["c"] for i in g["items"] if i["d"]} - set(g["sea"])]
    bad += [f'{c}: 근거가 없는데 확인 안 됨으로 적지 않음' for c, v in g["sea"].items() if not v["url"] and v["sure"] != "없음"]
    drawn = [s for s in g["stories"] + g["ways"] if not s.get("still")]
    bad += [f'{s["id"]}: 확인하지 못한 단계가 그림에 남음' for s in drawn if any(n["s"] == "none" or n["k"] == "수출항" for n in s["nodes"])]
    bad += [f'{s["id"]}: 한국에서 끝나지 않거나 운송 방법 표시가 없음' for s in drawn if s["nodes"][-1]["art"] != "korea" or s["by"] not in ("sea", "air", "both")]
    bad += [f'{w["id"]}: 나라나 출처가 없음' for w in g["ways"] if w["country"] not in regions or not w["rec"]]
    pictures = {n["art"] for s in drawn for n in s["nodes"]} | {n["s"] for s in drawn for n in s["nodes"]} | {n["leg"]["load"][0] for s in drawn for n in s["nodes"][1:]} | {s["bg"] for s in drawn} | {"truck", "pickup", "ship", "plane", "bag", "farm", "farms", "micro", "shade"}
    bad += [f"그림 {x}이 없음" for x in sorted(pictures) if not (docs / f"globe/art/{x}.webp").is_file()]
    places = [n["art"] for s in drawn for n in s["nodes"][:-1]]
    bad += [f"작은 그림 {x}이 없음" for x in places if not (docs / f"globe/art/small/{x}.webp").is_file()]
    bad += [f"그림 {x}을 두 곳에서 함께 씀" for x in sorted({x for x in places if places.count(x) > 1})]
    bad += [f"{f.name}: 쓰는 곳이 없는 그림" for f in (docs / "globe/art").rglob("*.webp") if f.stem not in pictures]
    cards = [(f'{c["name"]} {p["name"]}', p["grown"], p) for c in g["countries"] for p in (c, *c["regions"]) if "grown" in p]
    outside += [k["said"][3] for _, k, _ in cards]
    wiki = json.loads((docs / "data/wiki.json").read_text(encoding="utf-8"))
    called, home_of = {c["id"]: c["name"] for c in wiki["concepts"]}, {c["url"]: c["name"] for c in wiki["concepts"]}
    grows = {(called[r["s"]], called[r["o"]]) for r in wiki["relations"] if r["p"] == "grows-variety" and r["status"] == "applied"}
    bad += [f'{w}: 승인된 관계가 없는 품종 {k["t"]}' for w, card, p in cards for k in card["kinds"] if k["url"] and (home_of.get(p["url"]), k["t"]) not in grows]
    bad += [f'{w}: 품종 {k["t"]}의 노트가 없거나 이름이 다름' for w, card, _ in cards for k in card["kinds"] if k["url"] and titles.get(k["t"]) != k["url"]]
    bad += [f'{w}: 노트 없이 넣은 품종 {k["t"]}' for w, card, _ in cards for k in card["kinds"] if not k["url"] and k["t"] != "게이샤"]
    bad += [f"{u[:80]} (https가 아님)" for u in outside if not u.startswith("https://")]
    check("지구본의 나라, 상품, 경로가 이어진다", bad, f'나라 {len(g["countries"])}, 상품 {len(g["items"])}, 노트가 있는 지역 {len(noted)}, 경로 {len(g["stories"])}, 나라별 방식 {len(g["ways"])}, 재배 품종 카드 {len(cards)}')
    listed = json.loads((docs / "data/globe.json").read_text(encoding="utf-8"))["entries"]
    routes = {s["id"] for s in g["stories"] + g["ways"]}
    bad = []
    for e in listed:
        page_name, _, spot = e["url"].partition("#")
        first, second, number = (spot.split("/") + ["", "", ""])[:3]
        if number:
            item = g["items"][int(number)]
            opens = (item["t"], item["c"], item["r"] or "-") == (e["name"], first, second)
        else:
            opens = spot in ("", "routes") or (second in routes if first == "route" else first in regions and (not second or second in regions[first]))
        if page_name != "globe.html" or not opens:
            bad.append(f'{e["name"]}: {e["url"]}')
    want = 2 + len(g["countries"]) + sum(len(r) for r in regions.values()) + len(routes) + len(g["items"])
    bad += [] if len({e["url"] for e in listed}) == len(listed) == want else [f"목록 {len(listed)}개, 지구본 {want}개"]
    known = {c["name"] for c in g["countries"]} | {r["name"] for c in g["countries"] for r in c["regions"]}
    words = json.loads((SITE / "search_words.json").read_text(encoding="utf-8"))
    bad += [f"{w}: 가리키는 곳이 없음 ({n})" for w, ns in words["globe"].items() for n in ns if n not in known]
    bad += [f"{w}: 가리키는 개념이 없음 ({n})" for w, ns in words["words"].items() for n in ns if n not in concepts]
    check("검색에 나오는 지구본 목록이 지구본과 같다", bad, f"{len(listed)}개")
    text = raw["journey.html"]
    steps, links = re.findall(r'<section id="(\w+)" class="step">', text), re.findall(r'<li><a href="#(\w+)">', text)
    bad = [] if steps and steps == links == re.findall(r'data-for="(\w+)"', text) else [f"단계 {steps}, 막대 {links}"]
    boxes = re.findall(r"<summary>(.*?)</summary><p>(.*?)</p>.*?<a class=\"read\" href=\"(.*?)\"", text)
    for name, said, url in boxes:
        name = html.unescape(name)
        plain = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|\*\*", r"\1", part(concepts[name][1], "처음 읽는 사람용")) if name in concepts else ""
        if titles.get(name) != url or " ".join(html.unescape(said).split()) != " ".join(plain.split()):
            bad.append(f"{name}: 위키와 설명이나 주소가 다름")
    shown = set(re.findall(r'src="journey/([\w-]+)\.webp"', text))
    bad += [f"그림 {x}이 한쪽에만 있음" for x in sorted(shown ^ {f.stem for f in (docs / "journey").glob("*")})]
    bad += [f"{rel}: {u} (지구본에 없는 자리)" for rel, p in pages.items() for u in p.links
            if u.partition("globe.html#")[1] and u.partition("globe.html#")[2] not in {f"route/{x}" for x in routes} | {f"{c}/{r}" for c in regions for r in regions[c]}]
    check("한 잔까지의 단계, 그림, 위키 설명이 이어진다", bad, f"단계 {len(steps)}, 개념 {len(boxes)}")
    asked = dict((text, url) for url, text in re.findall(r'<li><a href="(concepts/[^"]+)">(.*?)</a>', raw["questions.html"]))
    doors = re.findall(r'<h3><a href="(readers/[^"]+)">(.*?)</a></h3>', home)
    bad = [] if {u for u, _ in doors} == {r for r in raw if r.startswith("readers/")} else [f"홈의 입구 {doors}"]
    for rel in ["index.html", *(u for u, _ in doors)]:
        up = "../" if "/" in rel else ""
        lists = re.findall(r'<ul class="link-list" role="list">(.*?)</ul>', raw.get(rel, ""), re.S)
        listed = [x for part_ in lists for x in re.findall(r'<li><a href="([^"]+)">(.*?)</a>', part_)]
        bad += [f"{rel}: {text} (질문 목록과 다름)" for url, text in listed if url != up + asked.get(text, "없음")]
        bad += [f"{rel}: {text} (두 번 나옴)" for text in {t for _, t in listed} if [t for _, t in listed].count(text) > 1]
        bad += [] if listed else [f"{rel}: 질문이 없음"]
    makers = ("progress.html", "db.html", "candidates.html", "references.html")
    for rel, p in pages.items():
        up = "../" * rel.count("/")
        lost = [m_ for m_ in makers[:1 if rel == "globe.html" else 4] if up + m_ not in p.links]
        bad += [f"{rel}: {lost}로 가는 길이 없음"] if lost else []
    check("독자별 입구의 질문과 만드는 과정 메뉴가 이어진다", bad, f"입구 {len(doors)}")
    check("지구본 라이브러리가 처음 받은 파일 그대로다",
          [n for n, h in LIBRARIES.items() if hashlib.sha256((docs / n).read_bytes()).hexdigest() != h])

    leaks = []
    for f in docs.rglob("*"):
        if f.is_file() and f.suffix not in (".woff2", ".png", ".ico", ".webp") and f.relative_to(docs).as_posix() not in LIBRARIES:
            for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                line = unquote(html.unescape(line))
                if LOCAL.search(line) or SECRET.search(line):
                    leaks.append(f"{f.relative_to(docs).as_posix()}:{n}")
    check("PC 경로와 인증키가 없다", leaks)
    if a.old:
        old = Path(a.old)
        gone = [f.relative_to(old).as_posix() for f in old.rglob("*.html") if not (docs / f.relative_to(old)).is_file()]
        check("이전에 공개한 주소가 그대로 있다", gone)
    print("\n".join(results))
    print(f"\n검사 {len(results)}개, 문제 {problems}건")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
