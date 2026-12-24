"""홈, 분야, 질문처럼 위키로 들어가는 페이지를 만든다."""
import html
import re
from collections import Counter

QUICK = re.compile(r"^## 빠른 탐색\n(.*?)(?=^## |\Z)", re.S | re.M)
QUESTION = re.compile(r"^\|\s*(.+?)\s*\|\s*\[\[(.+?)\]\]\s*\|\s*$", re.M)
HOME_QUESTIONS = 6
HOME_RECENT = 8


def read_questions(hub, by_name):
    """허브의 빠른 탐색 표에서 질문과 첫 문서를 읽는다. 순서를 그대로 둔다."""
    quick = QUICK.search(hub)
    questions, missing = [], []
    for text, target in QUESTION.findall(quick.group(1) if quick else ""):
        name = re.split(r"\\?\||#", target, maxsplit=1)[0].rsplit("/", 1)[-1]
        if name in by_name:
            questions.append({"text": text, "concept": by_name[name]})
        else:
            missing.append(name)
    return questions, missing


def branch_domains(wiki):
    """개념마다 줄기가 지나는 분야를 찾는다. 뿌리 개념은 분야가 없다."""
    roots = {domain["rootId"]: domain["id"] for domain in wiki["domains"]}
    return {concept["id"]: next((roots[i] for i in concept["path"] if i in roots), None)
            for concept in wiki["concepts"]}


def pick_questions(questions, home_of):
    seen, picked = set(), []
    for question in questions:
        domain = home_of[question["concept"]["id"]]
        if domain and domain not in seen:
            seen.add(domain)
            picked.append(question)
    return picked[:HOME_QUESTIONS]


def link(concept, prefix="", label=None):
    return f'<a href="{prefix}{html.escape(concept["url"])}">{html.escape(label or concept["name"])}</a>'


def question_list(questions, prefix=""):
    items = "".join(f'<li>{link(q["concept"], prefix, q["text"])}</li>' for q in questions)
    return f'<ul class="link-list" role="list">{items}</ul>'


def meaning(concept):
    return html.escape(concept["definition"] or concept["beginner"])


def described(concept, prefix=""):
    return f'{link(concept, prefix)}<p>{meaning(concept)}</p>'


class DomainPages:
    def __init__(self, wiki, questions, inline):
        self.wiki, self.questions, self.inline = wiki, questions, inline
        self.by_id = {concept["id"]: concept for concept in wiki["concepts"]}
        self.home_of = branch_domains(wiki)
        self.children = {concept["id"]: [] for concept in wiki["concepts"]}
        for concept in wiki["concepts"]:
            if len(concept["path"]) > 1:
                self.children[concept["path"][-2]].append(concept)
        for kids in self.children.values():
            kids.sort(key=lambda c: (-self.below(c["id"]), c["name"]))
        self.members = {domain["id"]: [c for c in wiki["concepts"]
                                       if self.home_of[c["id"]] == domain["id"] or domain["id"] in c["domainIds"]]
                        for domain in wiki["domains"]}
        self.sizes = {key: len(value) for key, value in self.members.items()}

    def below(self, concept_id):
        return sum(1 + self.below(kid["id"]) for kid in self.children[concept_id])

    def rows(self):
        items = []
        for domain in self.wiki["domains"]:
            branches = [kid["name"] for kid in self.children[domain["rootId"]]]
            shown = ", ".join(branches[:5]) + (f" 외 {len(branches) - 5}갈래" if len(branches) > 5 else "")
            items.append(f'<li><a href="domains/{domain["id"]}.html">{html.escape(domain["name"])}</a>'
                         f'<span class="entry-count">개념 {self.sizes[domain["id"]]}개</span><p>{html.escape(shown)}</p></li>')
        return f'<ul class="entry-list" role="list">{"".join(items)}</ul>'

    def branch(self, concept):
        kids = self.children[concept["id"]]
        nested = f'<ul>{"".join(self.branch(kid) for kid in kids)}</ul>' if kids else ""
        return f"<li>{described(concept, '../')}{nested}</li>"

    def render(self, domain):
        root = self.by_id[domain["rootId"]]
        members = self.members[domain["id"]]
        source_ids = {source_id for concept in members for source_id in concept["sourceIds"]}
        dates = sorted(s["checkedOn"] for s in self.wiki["sources"] if s["id"] in source_ids and s["checkedOn"])
        checked = ""
        if dates:
            span = dates[0] if dates[0] == dates[-1] else f"{dates[0]}~{dates[-1]}"
            checked = f" 출처 확인일은 {span}입니다."
        name = html.escape(domain["name"])
        body = [f'<div class="domain-page"><p class="back"><a href="../domains.html">분야 전체</a></p><h1>{name}</h1>',
                f'<p class="lead">{self.inline(root["beginner"] or root["definition"], "../")}</p>',
                f'<p class="note">개념 {len(members)}개와 출처 {len(source_ids)}개를 연결했습니다.{checked}</p>',
                f'<p class="page-actions">{link(root, "../", "시작점 개념 읽기")}'
                f'<a href="../search.html?domain={domain["id"]}">이 분야에서 검색</a>'
                f'<a href="../graph.html?id={html.escape(root["id"])}">관계도 보기</a></p>']
        questions = [q for q in self.questions if self.home_of[q["concept"]["id"]] == domain["id"]]
        if questions:
            shown = question_list(questions[:5], "../")
            rest = questions[5:]
            more = (f'<details class="more-list"><summary>질문 {len(rest)}개 더 보기</summary>'
                    f'{question_list(rest, "../")}</details>') if rest else ""
            body.append(f"<h2>질문으로 시작하기</h2>{shown}{more}")
        single = []
        for child in self.children[root["id"]]:
            kids = self.children[child["id"]]
            if not kids:
                single.append(child)
                continue
            body.append(f'<h2>{link(child, "../")}</h2><p>{meaning(child)}</p>'
                        f'<ul class="branch-list">{"".join(self.branch(kid) for kid in kids)}</ul>')
        if single:
            title = "이 분야의 다른 개념" if len(single) < len(self.children[root["id"]]) else "이 분야의 개념"
            body.append(f'<h2>{title}</h2><ul class="branch-list">{"".join(self.branch(c) for c in single)}</ul>')
        across = sorted((c for c in members if self.home_of[c["id"]] != domain["id"]), key=lambda c: c["name"])
        if across:
            body.append('<h2>다른 줄기에서 이어지는 개념</h2><p>줄기 자리는 다르지만 이 분야에서도 읽는 개념입니다.</p>'
                        f'<ul class="branch-list">{"".join(f"<li>{described(c, "../")}</li>" for c in across)}</ul>')
        return "".join(body) + "</div>"

    def render_index(self):
        both = sum(1 for count in Counter(c["id"] for group in self.members.values() for c in group).values() if count > 1)
        return ('<h1>분야</h1><p class="lead">커피를 아홉 분야로 나눠 정리했습니다. 분야를 고르면 개념을 줄기 순서로 읽을 수 있습니다.</p>'
                f'<p class="note">개념 {both}개는 두 분야 이상에 들어 있어 분야별 수를 더하면 전체보다 많습니다.</p>'
                + self.rows())

    def render_questions(self):
        blocks = []
        for domain in self.wiki["domains"]:
            found = [q for q in self.questions if self.home_of[q["concept"]["id"]] == domain["id"]]
            if found:
                blocks.append(f'<h2>{html.escape(domain["name"])}</h2>{question_list(found)}')
        rest = [q for q in self.questions if not self.home_of[q["concept"]["id"]]]
        if rest:
            blocks.append(f"<h2>커피 전체</h2>{question_list(rest)}")
        return (f'<h1>질문</h1><p class="lead">위키에 답을 정리해 둔 질문 {len(self.questions)}개입니다. '
                '질문을 고르면 먼저 읽을 개념이 열립니다.</p>' + "".join(blocks))


def render_home(pages, created, rounds, db, cand):
    wiki = pages.wiki
    concepts = wiki["concepts"]
    applied = sum(1 for concept in concepts if concept["status"] == "applied")
    recent = sorted(concepts, key=lambda c: c["name"])
    recent = sorted(recent, key=lambda c: created.get(c["id"], ""), reverse=True)[:HOME_RECENT]
    recent_items = "".join(f'<li>{described(concept)}</li>' for concept in recent)
    rows = db.get("rows", {})
    log = "".join(f'<li><strong>{r["round"]}차</strong> ({r["date"]}, {r["author"]}) 누적 {r["total"]}개 · '
                  f'{html.escape(r["summary"])}</li>' for r in reversed(rounds[-3:]))
    in_db = ""
    if rows.get("concept") is not None:
        in_db = f'DB에는 개념 {rows["concept"]}개와 관계 {rows.get("claim_revision", 0)}개가 있습니다. '
    return f"""<div class="home"><h1>커피 온톨로지 위키</h1>
<p class="lead">커피나무와 품종부터 한 잔의 음료, 무역과 문화까지 뜻과 관계를 출처와 함께 정리한 개인 위키입니다.</p>
<form class="home-search" action="search.html" role="search" aria-label="개념 검색">
<label for="home-q">개념 검색</label><div><input type="search" id="home-q" name="q" autocomplete="off" placeholder="예: 게이샤, 워시드, ㅇㄹㅂㅋ"><button type="submit">검색</button></div></form>
<p class="review-notice">개념 {len(concepts)}개 가운데 {len(concepts) - applied}개는 AI가 공식 출처를 열어 쓴 제안입니다. 사람이 검수해 DB에 넣은 개념은 {applied}개입니다.</p>
<h2>질문으로 시작하기</h2>{question_list(pick_questions(pages.questions, pages.home_of))}
<p><a class="more-link" href="questions.html">질문 {len(pages.questions)}개 모두 보기</a></p>
<h2>분야</h2>{pages.rows()}
<h2>최근 더한 개념</h2><ul class="entry-list" role="list">{recent_items}</ul>
<h2>이 위키를 만드는 방법</h2>
<div class="stats"><div><b>{len(concepts)}</b><span>개념 노트</span></div><div><b>{len(wiki["sources"])}</b><span>출처 노트</span></div>
<div><b>{len(wiki["relations"])}</b><span>개념 사이의 관계</span></div><div><b>{cand["concepts"] + cand["relations"]}</b><span>검수를 기다리는 제안 (개념 {cand["concepts"]}, 관계 {cand["relations"]})</span></div></div>
<ol class="loop"><li><strong>위키 넓히기</strong> · AI가 공식 출처를 열어 개념 노트를 차수별로 더합니다. 지금 {rounds[-1]["round"]}차까지 진행했습니다. <a href="progress.html">발전 기록</a></li>
<li><strong>DB 검수</strong> · 사람이 제안을 원문과 대조하고 승인한 것만 DB에 넣습니다. {in_db}<a href="candidates.html">DB 반영 후보</a></li>
<li><strong>질문 확인</strong> · 위키와 DB로 답할 수 있는지 질문해 보고, 답하지 못한 원인을 다음 수집과 검수에 반영합니다.</li></ol>
<h2>최근 기록</h2><ul>{log}</ul></div>"""
