import { layoutGraph } from "./graph-layout.js";
import { byName, createSearchIndex, element, readWiki, searchConcepts,
  searchWordNote, statusNames, watchQuery } from "./wiki-search.js";

const get = (name) => document.getElementById(`graph-${name}`);
const app = get("app");
const status = get("status");
const retry = get("retry");
const searchForm = get("search");
const query = get("query");
const searchStatus = get("search-status");
const searchResults = get("search-results");
const recent = get("recent");
const start = get("start");
const view = get("view");
const currentHeading = get("current");
const detail = get("detail");
const neighborhood = get("neighborhood");
const neighbors = get("neighbors");
const diagram = get("diagram");
const canvas = get("canvas");
const diagramActions = get("diagram-actions");
const evidence = get("evidence");
const evidenceContent = get("evidence-content");
const fallback = get("fallback");
const compact = matchMedia("(max-width: 767px)");
const svgNamespace = "http://www.w3.org/2000/svg";
const maxNeighbors = 12;
const maxRecent = 5;
const directions = [
  { id: "incoming", title: "이 개념을 가리키는 개념" },
  { id: "outgoing", title: "이 개념이 가리키는 개념" },
];

let concepts, sources, connections, children, relations, index;
let current, sections;
let selectedEvidence = "";
let loading = false;
let drawnWidth = 0;
let expanded = new Set();
let hits = [];

function graphHref(id) {
  return `graph.html?${new URLSearchParams({ id })}`;
}

function conceptLink(concept, label = concept.name) {
  const link = element("a", "graph-touch", label);
  link.href = graphHref(concept.id);
  link.dataset.concept = concept.id;
  return link;
}

function populate(data) {
  concepts = new Map(data.concepts.map((concept) => [concept.id, concept]));
  sources = new Map(data.sources.map((source) => [source.id, source]));
  const predicates = new Map(data.predicates.map((predicate) => [predicate.id, predicate.label]));
  index = createSearchIndex(data.concepts);
  connections = new Map(data.concepts.map(({ id }) => [id, { incoming: [], outgoing: [] }]));
  children = new Map(data.concepts.map(({ id }) => [id, []]));
  for (const concept of data.concepts) children.get(concept.path.at(-2))?.push(concept);
  relations = new Map(data.relations.map((relation, i) => [String(i), { relation, label: predicates.get(relation.p) }]));
  for (const [key, { relation, label }] of relations) {
    connections.get(relation.s).outgoing.push({ key, relation, label, concept: concepts.get(relation.o) });
    connections.get(relation.o).incoming.push({ key, relation, label, concept: concepts.get(relation.s) });
  }
  for (const lanes of connections.values()) {
    for (const { id } of directions) {
      lanes[id].sort((a, b) => byName(a.label, b.label) || byName(a.concept.name, b.concept.name));
    }
  }
  const domainLinks = data.domains.map(({ name, rootId }) => {
    const item = element("li");
    item.append(conceptLink(concepts.get(rootId), name));
    return item;
  });
  get("domains").replaceChildren(...domainLinks);
}

function makeSections() {
  const lanes = connections.get(current.id);
  return directions.map((direction) => {
    const all = lanes[direction.id];
    const visible = expanded.has(direction.id) ? all : all.slice(0, maxNeighbors);
    const groups = new Map();
    for (const entry of visible) {
      const id = entry.relation.p;
      if (!groups.has(id)) groups.set(id, { label: entry.label, entries: [] });
      groups.get(id).entries.push(entry);
    }
    return { ...direction, count: all.length, groups: [...groups.values()] };
  });
}

function renderRecent() {
  const trail = history.state?.graphRecent || [];
  const items = trail.filter((id) => concepts.has(id) && id !== current?.id).slice(0, maxRecent).map((id) => {
    const item = element("li");
    item.append(conceptLink(concepts.get(id)));
    return item;
  });
  recent.querySelector("ol").replaceChildren(...items);
  recent.hidden = !items.length;
}

function resetSearch() {
  queryWatcher.cancel();
  query.value = "";
  renderSearch();
}

function openConcept(id) {
  if (!concepts.has(id) || id === current?.id) return;
  const trail = [current?.id, ...(history.state?.graphRecent || [])].filter((item) => item && item !== id);
  history.pushState({ graphRecent: [...new Set(trail)].slice(0, maxRecent) }, "", graphHref(id));
  resetSearch();
  showRoute();
  currentHeading.focus();
}

function showRoute() {
  const url = new URL(location.href);
  const id = url.searchParams.get("id");
  // DB에 들어간 개념은 ID에서 proposed.가 빠진다. 전에 공유한 주소도 열리게 한다.
  current = concepts.get(id) || concepts.get(id?.replace(/^proposed\./, ""));
  status.textContent = id !== null && !current ? "이 개념을 찾지 못했습니다. 분야를 골라 주세요." : "";
  if (id !== null && !current) {
    url.searchParams.delete("id");
    history.replaceState(history.state, "", url);
  }
  renderRecent();
  start.hidden = Boolean(current);
  view.hidden = !current;
  if (!current) return;

  currentHeading.textContent = current.name;
  detail.href = current.url;
  evidence.hidden = true;
  evidenceContent.replaceChildren();
  selectedEvidence = "";
  expanded = new Set();
  sections = makeSections();
  const hasRelations = sections.some(({ count }) => count > 0);
  neighborhood.hidden = !hasRelations;
  fallback.hidden = hasRelations;
  if (hasRelations) {
    arrangeDiagram();
    renderNeighbors();
  } else {
    renderBranches();
  }
}

function renderSearch() {
  const value = query.value.trim();
  hits = value && index ? searchConcepts(index, value) : [];
  searchResults.hidden = !hits.length;
  searchStatus.hidden = !value;
  searchStatus.textContent = value ? `검색 결과 ${hits.length}개입니다.` : "";
  const items = hits.map(({ concept, searchWords }) => {
    const row = element("li");
    row.append(conceptLink(concept));
    if (searchWords.length) row.append(element("small", "", searchWordNote(searchWords)));
    return row;
  });
  searchResults.replaceChildren(...items);
}

function renderBranches() {
  const parent = concepts.get(current.path.at(-2));
  const lower = [...children.get(current.id)].sort((a, b) => byName(a.name, b.name));
  const branches = [["상위 개념", parent ? [parent] : []], ["하위 개념", lower]];
  const blocks = branches.map(([title, entries]) => {
    const block = element("div");
    block.append(element("h3", "", title));
    if (!entries.length) {
      block.append(element("p", "", "없습니다."));
      return block;
    }
    const list = element("ul", "graph-branch-links");
    list.setAttribute("role", "list");
    for (const concept of entries) {
      const item = element("li");
      item.append(conceptLink(concept));
      list.append(item);
    }
    block.append(list);
    return block;
  });
  get("branches").replaceChildren(...blocks);
}

function moreButton(section, target) {
  if (section.count <= maxNeighbors) return null;
  const isOpen = expanded.has(section.id);
  const label = isOpen ? "접기" : `더 보기 (${section.count - maxNeighbors}개)`;
  const button = element("button", "", label);
  button.type = "button";
  button.dataset.more = section.id;
  button.setAttribute("aria-expanded", String(isOpen));
  button.setAttribute("aria-controls", target);
  button.setAttribute("aria-label", `${section.title} ${label}`);
  return button;
}

function neighborList(section) {
  const lane = element("div", "graph-list-lane");
  const laneId = `graph-list-${section.id}`;
  lane.append(element("h4", "", section.title));
  const button = moreButton(section, laneId);
  if (button) lane.append(button);
  const contents = element("div");
  contents.id = laneId;
  if (!section.count) contents.append(element("p", "", "없습니다."));
  for (const group of section.groups) {
    contents.append(element("h5", "", group.label));
    const list = element("ul");
    list.setAttribute("role", "list");
    for (const entry of group.entries) {
      const row = element("li");
      row.append(conceptLink(entry.concept));
      const button = element("button", "graph-evidence-button", "근거");
      button.type = "button";
      button.dataset.evidence = entry.key;
      button.setAttribute("aria-label", `${entry.concept.name} · ${entry.label} 근거`);
      row.append(button);
      list.append(row);
    }
    contents.append(list);
  }
  lane.append(contents);
  return lane;
}

function renderNeighbors() {
  get("lists").replaceChildren(...sections.map(neighborList));
  const actions = sections.flatMap((section) => {
    const button = moreButton(section, "graph-canvas");
    if (!button) return [];
    const side = section.id === "incoming" ? "들어오는 관계" : "나가는 관계";
    button.textContent = `${side} ${button.textContent}`;
    return [button];
  });
  diagramActions.replaceChildren(...actions);
  drawDiagram(true);
  markEvidence();
}

function arrangeDiagram() {
  if (compact.matches) neighborhood.prepend(neighbors);
  else neighborhood.prepend(diagram);
  diagram.open = !compact.matches;
  drawnWidth = 0;
}

function svg(tag, attrs = {}) {
  const node = document.createElementNS(svgNamespace, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

function svgText(lines, x, y, className, align = "start") {
  const text = svg("text", { x, y, class: className, "text-anchor": align });
  for (const [index, line] of lines.entries()) {
    const span = svg("tspan", { x, dy: index ? 19 : 0 });
    span.textContent = line;
    text.append(span);
  }
  return text;
}

function svgLink(box, concept, center = false) {
  const href = center ? concept.url : graphHref(concept.id);
  const label = center ? `${concept.name} 상세 보기` : `${concept.name} 관계도 보기`;
  const link = svg("a", { href, class: center ? "graph-svg-center" : "graph-svg-node", "aria-label": label });
  if (!center) link.dataset.concept = concept.id;
  const { x, y, width, height, lines } = box;
  link.append(svg("rect", { x, y, width, height }));
  const baseline = y + (height - (lines.length - 1) * 19) / 2 + 5;
  link.append(svgText(lines, x + width / 2, baseline, "graph-svg-name", "middle"));
  return link;
}

function svgEvidence({ entry, action }) {
  const label = `${entry.concept.name} · ${entry.label} 근거`;
  const link = svg("a", { href: "#graph-evidence", class: "graph-svg-evidence", "aria-label": label });
  link.dataset.evidence = entry.key;
  link.append(svg("rect", { ...action, width: 44, height: 44 }));
  link.append(svgText(["근거"], action.x + 22, action.y + 27, "graph-svg-action", "middle"));
  return link;
}

function drawDiagram(force = false) {
  const width = canvas.clientWidth;
  if (!current || neighborhood.hidden || !diagram.open || !width || (!force && width === drawnWidth)) return;
  const context = document.createElement("canvas").getContext("2d");
  const family = getComputedStyle(canvas).fontFamily;
  const measure = (text, type) => {
    const font = type === "direction" || type === "center" ? "700 15px" : "600 14px";
    context.font = `${font} ${family}`;
    return context.measureText(text).width;
  };
  const layout = layoutGraph(current, sections, width, compact.matches, measure);
  const chart = svg("svg", { viewBox: `0 0 ${width} ${layout.height}`, class: "graph-svg",
    role: "group", "aria-label": `${current.name}의 관계 그림` });
  const defs = svg("defs");
  const marker = svg("marker", { id: "graph-arrow", viewBox: "0 0 10 10", refX: 9, refY: 5,
    markerWidth: 10, markerHeight: 10, markerUnits: "userSpaceOnUse", orient: "auto" });
  marker.append(svg("path", { d: "M 0 0 L 10 5 L 0 10 Z", class: "graph-svg-arrow" }));
  defs.append(marker);
  chart.append(defs);
  for (const { entry, d } of layout.paths) {
    const dashed = entry.relation.p === "reading-branch" ? " graph-svg-reading" : "";
    chart.append(svg("path", { d, class: `graph-svg-edge${dashed}`, "marker-end": "url(#graph-arrow)",
      "aria-hidden": "true" }));
  }
  for (const [i, column] of [layout.first, layout.second].entries()) {
    if (i === 1) chart.append(svgLink(layout.center, current, true));
    for (const caption of column.captions) {
      chart.append(svgText(caption.lines, caption.x, caption.y + 15, `graph-svg-${caption.type}`));
    }
    for (const item of column.items) {
      chart.append(svgLink(item.node, item.entry.concept), svgEvidence(item));
    }
  }
  canvas.replaceChildren(chart);
  drawnWidth = width;
  markEvidence();
}

function markEvidence() {
  for (const button of app.querySelectorAll("[data-evidence]")) {
    const attribute = button.tagName === "BUTTON" ? "aria-pressed" : "aria-current";
    button.setAttribute(attribute, String(button.dataset.evidence === selectedEvidence));
  }
}

function showEvidence(key) {
  const { relation, label } = relations.get(key);
  selectedEvidence = key;
  const direction = element("dl", "graph-evidence-direction");
  for (const [term, value] of [
    ["시작 개념", concepts.get(relation.s).name],
    ["관계 유형", label],
    ["가리키는 개념", concepts.get(relation.o).name],
  ]) {
    const field = element("div");
    field.append(element("dt", "", term), element("dd", "", value));
    direction.append(field);
  }
  const dbStatus = element("p", "graph-db-status", "DB 상태 ");
  dbStatus.append(element("span", `status-badge ${relation.status}`, statusNames[relation.status]));
  const list = element("ul", "graph-sources");
  list.setAttribute("role", "list");
  const checkDates = new Map();
  for (const item of relation.evidence) {
    if (!checkDates.has(item.sourceId)) checkDates.set(item.sourceId, new Set());
    if (item.checkedOn) checkDates.get(item.sourceId).add(item.checkedOn);
  }
  for (const [id, dates] of checkDates) {
    const source = sources.get(id);
    const row = element("li");
    row.append(element("strong", "", source.title));
    if (source.url) {
      const link = element("a", "graph-touch", "원문 보기");
      link.href = source.url;
      link.setAttribute("aria-label", `${source.title} 원문 보기`);
      row.append(link);
    }
    const checked = element("p", "", "출처 확인일 ");
    if (source.checkedOn) {
      const date = element("time", "", source.checkedOn);
      date.dateTime = source.checkedOn;
      checked.append(date);
    } else {
      checked.append("미기록");
    }
    row.append(checked);
    if (dates.size && (dates.size > 1 || !dates.has(source.checkedOn))) {
      row.append(element("p", "", `관계 확인일 ${[...dates].sort().join(", ")}`));
    }
    list.append(row);
  }
  evidenceContent.replaceChildren(direction, dbStatus, list);
  evidence.hidden = false;
  markEvidence();
  evidence.focus();
}

async function load(forceReload = false) {
  if (loading) return;
  loading = true;
  retry.setAttribute("aria-disabled", "true");
  status.textContent = "개념을 불러오고 있습니다.";
  try {
    populate(await readWiki(forceReload));
    searchForm.hidden = false;
    showRoute();
    if (document.activeElement === retry) query.focus();
    retry.hidden = true;
  } catch {
    index = undefined;
    start.hidden = true;
    view.hidden = true;
    searchForm.hidden = true;
    retry.hidden = false;
    status.textContent = "개념을 불러오지 못했습니다.";
  } finally {
    retry.removeAttribute("aria-disabled");
    loading = false;
  }
}

const queryWatcher = watchQuery(query, renderSearch);
searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (queryWatcher.composing) return;
  queryWatcher.cancel();
  renderSearch();
  if (hits.length) openConcept(hits[0].concept.id);
});
app.addEventListener("click", (event) => {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const action = event.target.closest("[data-concept], [data-evidence], [data-more]");
  if (!action) return;
  event.preventDefault();
  const data = action.dataset;
  if (data.concept) openConcept(data.concept);
  if (data.evidence) showEvidence(data.evidence);
  if (data.more) {
    const controls = diagramActions.contains(action) ? diagramActions : get("lists");
    if (expanded.has(data.more)) expanded.delete(data.more);
    else expanded.add(data.more);
    sections = makeSections();
    renderNeighbors();
    controls.querySelector(`[data-more="${data.more}"]`).focus({ preventScroll: true });
  }
});
diagram.addEventListener("toggle", () => drawDiagram());
compact.addEventListener("change", () => {
  arrangeDiagram();
  drawDiagram();
});
new ResizeObserver(() => drawDiagram()).observe(canvas);
// 글꼴이 늦게 도착하면 글자 폭이 달라지므로 상자를 다시 잰다
document.fonts.addEventListener("loadingdone", () => { if (!canvas.contains(document.activeElement)) drawDiagram(true); });
window.addEventListener("popstate", () => {
  if (!index) return;
  resetSearch();
  showRoute();
  (current ? currentHeading : query).focus();
});
retry.addEventListener("click", () => load(true));

app.hidden = false;
load();
