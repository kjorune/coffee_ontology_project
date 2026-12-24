"""Build the shared public index from the loaded wiki notes."""

import datetime as dt
import hashlib
import html
import json
import re
from itertools import groupby

from concept_pages import (
    WIKI_LINK,
    READING_BRANCH_LABEL,
    applied_concept,
    public_url,
    relation_groups,
    sections,
    sources_for,
    wiki_target,
)


READING_BRANCH = "reading-branch"
CLAIM = re.compile(r"verified\s*\(\s*claim:\s*([\w.-]+)\s+r(\d+)\s*\)", re.I)


def checked_on(value):
    if not value:
        return None
    try:
        return dt.date.fromisoformat(str(value)).isoformat()
    except ValueError:
        return None


def plain_text(markup):
    separated = re.sub(r"<br>|</(?:p|li|h[1-6]|td|th)>", " ", markup)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", separated)).split())


def tables(body, cells):
    for is_table, lines in groupby(body.splitlines(), key=lambda line: line.lstrip().startswith("|")):
        if is_table:
            head = cells(next(lines))
            yield head, [dict(zip(head, cells(line))) for line in lines
                         if not re.fullmatch(r"[\s:|\-]+", line)]


def glossary_entries(body, cells, inline):
    entries = {}
    for head, rows in tables(body, cells):
        if not {"용어", "한 줄 뜻", "더 보기"}.issubset(head):
            continue
        for row in rows:
            link = WIKI_LINK.search(row.get("더 보기", ""))
            if not link:
                continue
            name = wiki_target(link)
            definition = plain_text(inline(row.get("한 줄 뜻", ""), ""))
            # The current glossary also places names in the same column as formulas and units.
            names = plain_text(inline(row.get("영문 이름", row.get("식 / 단위", "")), ""))
            english = [item.strip() for item in names.split(",") if re.fullmatch(
                r"[A-Za-zÀ-ÖØ-öø-ÿ0-9 .()'’/&-]+", item.strip()) and re.search(r"[A-Za-z]", item)]
            if scientific := re.search(r"학명은 ([A-Z][A-Za-z ]+)다\.$", definition):
                english.append(scientific[1])
            alias_text = plain_text(inline(row.get("별칭", ""), ""))
            aliases = [item.strip() for item in alias_text.split(",") if item.strip()]
            if common := re.match(r"흔히 ([가-힣 ]+?)(?:이라고|라고) 부르는 ", definition):
                aliases.append(common[1])
            entries[name] = (definition, english, aliases)
    return entries


def beginner_aliases(text):
    # Read standalone naming statements without taking names of other concepts mentioned in the explanation.
    names = re.findall(
        r"(?:^|(?<=[.!?])\s+)(?:영어 그대로 )?([가-힣]+?(?:\([a-z]+\))?"
        r"(?: [가-힣]+?){0,3}?)(?:이라고도|라고도) 부른다\.", text)
    return [re.sub(r"\([a-z]+\)", "", name) for name in names]


def predicate_labels(body, cells, seed):
    labels = dict(seed["predicates"])

    def add(predicate_id, label):
        if labels.setdefault(predicate_id, label) != label:
            raise ValueError(f"관계 유형 {predicate_id}의 이름이 일치하지 않습니다.")

    for head, rows in tables(body, cells):
        if {"제안 predicate_id", "name_ko"}.issubset(head):
            for row in rows:
                add(row["제안 predicate_id"].strip("`"), row["name_ko"])
        elif "관계(predicate)" in head:
            for row in rows:
                if match := re.fullmatch(r"`([^`]+)`\s+(.+)", row.get("관계(predicate)", "")):
                    add(*match.groups())
    add(READING_BRANCH, READING_BRANCH_LABEL)
    return labels


def search_words_by_concept(words, concepts):
    by_name = {}
    unknown = set()
    for word, names in words.items():
        for name in names:
            if name in concepts:
                by_name.setdefault(name, []).append(word)
            else:
                unknown.add(name)
    for name in sorted(unknown):
        print(f"검색용 단어가 가리키는 개념이 없습니다. {name}")
    return by_name


def build_wiki_data(concepts, sources, domains, kinds, seed, glossary, candidates, search_words, *, cells, inline, md):
    concept_ids = {name: note["fm"]["concept_id"] for name, note in concepts.items()}
    source_ids = {name: note["fm"]["source_id"] for name, note in sources.items()}
    glossary_by_name = glossary_entries(glossary, cells, inline)
    words_by_name = search_words_by_concept(search_words, concepts)
    labels = predicate_labels(candidates, cells, seed)
    predicate_ids = {label: key for key, label in labels.items()}
    roots = {}
    relations = {}
    relation_sections = {}
    concept_entries = []
    source_entries = [
        {"id": source_ids[name], "title": name, "url": public_url(note["fm"].get("url")),
         "checkedOn": checked_on(note["fm"].get("checked_on")), "page": f'sources/{note["slug"]}.html'}
        for name, note in sources.items()
    ]
    for name, note in concepts.items():
        fm = note["fm"]
        concept_id = concept_ids[name]
        parts = sections(note["body"])
        beginner = plain_text(md("\n\n".join(body for heading, body in parts if heading == "처음 읽는 사람용"), ""))
        relation_body = "\n\n".join(body for heading, body in parts if heading == "관계")
        domain_ids = fm.get("domains") or []
        path = [concept_ids[parent] for parent in note["path"] if parent != name] + [concept_id]
        if len(path) == 2 and len(domain_ids) == 1:
            roots[domain_ids[0]] = concept_id
        definition, english, glossary_aliases = glossary_by_name.get(name, ("", [], []))
        note_aliases = fm.get("aliases") or []
        if isinstance(note_aliases, str):
            note_aliases = [note_aliases]
        concept_entries.append({
            "id": concept_id, "url": f'concepts/{note["slug"]}.html', "name": name,
            "englishNames": list(dict.fromkeys(english)),
            "aliases": list(dict.fromkeys([*note_aliases, *glossary_aliases, *beginner_aliases(beginner)])),
            "searchWords": list(dict.fromkeys(words_by_name.get(name, ()))),
            "definition": definition, "beginner": beginner,
            "domainIds": domain_ids, "kind": fm.get("kind") or "",
            "status": "applied" if applied_concept(note, seed) else "proposed",
            "path": path, "sourceIds": [source_ids[source["stem"]] for source in sources_for(note, sources)],
        })
        groups, prose = relation_groups(relation_body, cells)
        local_keys = {}
        for (label, incoming), rows in groups.items():
            predicate = predicate_ids[label]
            for target, status, date, source_text in rows:
                links = [wiki_target(link) for link in WIKI_LINK.finditer(target)]
                claim = CLAIM.fullmatch(status)
                date = checked_on(date) if date not in ("-", "—") else None
                for target_name in links:
                    other_id = concept_ids[target_name]
                    subject, object_id = (other_id, concept_id) if incoming else (concept_id, other_id)
                    key = (subject, predicate, object_id)
                    local_keys[key] = incoming
                    relation = relations.setdefault(key, {
                        "s": subject, "p": predicate, "o": object_id, "status": "proposed", "evidence": [],
                    })
                    if claim and predicate != READING_BRANCH and (*claim.groups(), subject, label, object_id) in seed["verified"]:
                        relation["status"] = "applied"
                    for link in WIKI_LINK.finditer(source_text):
                        evidence = {"sourceId": source_ids[wiki_target(link)], "checkedOn": date}
                        if claim:
                            evidence.update(claimId=claim[1], revision=int(claim[2]))
                        if evidence not in relation["evidence"]:
                            relation["evidence"].append(evidence)
        relation_sections[concept_id] = (local_keys, prose)

    wiki = {
        "schemaVersion": 1,
        "domains": [{"id": key, "name": label, "rootId": roots[key]} for key, label in domains.items()],
        "predicates": [{"id": key, "label": label} for key, label in sorted(labels.items())],
        "kinds": [{"id": key, "label": label} for key, label in kinds.items()],
        "concepts": concept_entries,
        "sources": source_entries,
        "relations": [relations[key] for key in sorted(relations)],
    }
    content = json.dumps(wiki, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    wiki["buildVersion"] = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
    return wiki, relation_sections
