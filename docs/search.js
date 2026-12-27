import { createSearchIndex, element, findsAnything, readGlobe, readWiki, searchConcepts, searchWordNote, statusNames,
  watchQuery } from "./wiki-search.js";
import { collectWords, nearestWord } from "./near-words.js";

const app = document.getElementById("search-app");
const form = document.getElementById("search-form");
const queryInput = form.elements.namedItem("q");
const domainSelect = form.elements.namedItem("domain");
const kindSelect = form.elements.namedItem("kind");
const statusSelect = form.elements.namedItem("status");
const selects = [domainSelect, kindSelect, statusSelect];
const controls = [queryInput, ...selects];
const filters = document.getElementById("search-filter-panel");
const filterCount = document.getElementById("search-filter-count");
const compact = matchMedia("(max-width: 600px)");
const status = document.getElementById("search-status");
const list = document.getElementById("search-results");
const empty = document.getElementById("search-empty");
const error = document.getElementById("search-error");
const retry = document.getElementById("search-retry");
const clear = document.getElementById("search-clear");
const conceptTitle = document.getElementById("search-concepts-title");
const globeBox = document.getElementById("search-globe");
const globeTitle = document.getElementById("search-globe-title");
const globeList = document.getElementById("search-globe-results");
const globeMore = document.getElementById("search-globe-more");
const globeJump = document.getElementById("search-globe-jump");
const firstPlaces = 5;

let domainNames, domainRoots, kindNames, index, globeIndex, nearWords;
let places = [];
let loading = false;
let lastRendered;
let committedHref = location.href;
let pendingCommit = false;

function resultItem({ concept, searchWords }) {
  const row = element("li");
  const link = element("a", "search-result-name", concept.name);
  link.href = concept.url;
  row.append(link);
  const summary = concept.definition || concept.beginner.split(/(?<=[.!?。！？])\s+/u, 1)[0];
  if (summary) row.append(element("p", "search-definition", summary));
  if (searchWords.length) row.append(element("p", "search-word-note", searchWordNote(searchWords)));
  const labels = [
    ...concept.domainIds.map((id) => domainNames.get(id)),
    kindNames.get(concept.kind),
  ].filter(Boolean);
  const meta = element("div", "search-meta");
  if (labels.length) meta.append(element("span", "", labels.join(" · ")));
  meta.append(element("span", `status-badge ${concept.status}`, statusNames[concept.status]));
  row.append(meta);
  return row;
}

function placeItem({ concept: place }) {
  const row = element("li");
  const link = element("a", "search-result-name", place.name);
  link.href = place.url;
  row.append(link);
  if (place.about) row.append(element("p", "search-definition", place.about));
  const meta = element("div", "search-meta");
  meta.append(element("span", "", place.label));
  row.append(meta);
  return row;
}

function showPlaces(count) {
  const from = globeList.children.length;
  for (const hit of places.slice(from, count)) globeList.append(placeItem(hit));
  const left = places.length - globeList.children.length;
  globeMore.hidden = !left;
  globeMore.textContent = `나머지 ${left}개 더 보기`;
  return globeList.children[from];
}

// 지금 방법으로 찾은 것이 없을 때만 부른다. 목록에 없는 낱말을 철자가 비슷한 말로 바꾼다.
function nearQuery(query) {
  nearWords ||= collectWords([...index, ...globeIndex].map((entry) => entry.concept));
  const swaps = [];
  const words = query.split(/\s+/u).map((word) => {
    if (findsAnything(index, word) || findsAnything(globeIndex, word)) return word;
    const near = nearestWord(nearWords, word);
    if (!near) return word;
    swaps.push({ from: word, ...near });
    return near.word;
  });
  return swaps.length ? { query: words.join(" "), swaps } : undefined;
}

function updateFilterPanel(resetOpen = false) {
  const count = selects.filter((select) => select.value).length;
  filterCount.textContent = count ? ` (${count}개)` : "";
  if (resetOpen) filters.open = !compact.matches || count > 0;
}

function render() {
  const [domain, kind, dbStatus] = selects.map((select) => select.value);
  const query = queryInput.value.trim();
  const search = JSON.stringify([query, domain, kind, dbStatus]);
  if (search === lastRendered) return;
  const filtered = Boolean(domain || kind || dbStatus);
  const find = (text) => ({
    concepts: searchConcepts(index, text, (concept) =>
      (!domain || concept.domainIds.includes(domain) || concept.path.includes(domainRoots.get(domain))) &&
      (!kind || concept.kind === kind) &&
      (!dbStatus || concept.status === dbStatus)),
    // 지구본에는 분야와 종류와 DB 상태가 없어서 거르기를 쓰면 개념만 찾는다.
    places: text && !filtered ? searchConcepts(globeIndex, text) : [],
  });
  let found = find(query);
  let swaps = [];
  if (query && !found.concepts.length && !found.places.length) {
    const near = nearQuery(query);
    const again = near && find(near.query);
    if (again && (again.concepts.length || again.places.length)) {
      found = again;
      swaps = near.swaps.filter(({ same }) => !same);
    }
  }
  const hits = found.concepts;
  const rows = document.createDocumentFragment();
  for (const hit of hits) rows.append(resultItem(hit));
  list.replaceChildren(rows);
  places = found.places;
  globeList.replaceChildren();
  showPlaces(firstPlaces);
  globeBox.hidden = !places.length;
  conceptTitle.hidden = !places.length || !hits.length;
  globeJump.hidden = !places.length || hits.length < 4;
  globeJump.textContent = `지구본에서 찾은 ${places.length}개로 내려가기`;
  empty.hidden = hits.length + places.length > 0;
  status.textContent = [
    swaps.length ? `${swaps.map(({ from }) => `'${from}'`).join(", ")}에 맞는 결과가 없어 철자가 비슷한 말로 찾았습니다: ${swaps.map(({ word }) => word).join(", ")}.` : "",
    places.length ? `위키 개념 ${hits.length}개, 지구본 ${places.length}개를 찾았습니다.` : `검색 결과 ${hits.length}개입니다.`,
    query && filtered ? "거르기를 쓰면 위키 개념만 찾습니다." : "",
    globeIndex.length ? "" : "지구본 목록을 불러오지 못해 위키 개념만 찾았습니다.",
  ].filter(Boolean).join(" ");
  updateFilterPanel();
  lastRendered = search;
}

function restoreControls() {
  const params = new URLSearchParams(location.search);
  for (const control of controls) {
    control.value = params.get(control.name) || "";
    if (control.selectedIndex === -1) control.value = "";
  }
  updateFilterPanel(true);
}

function update(commit = false) {
  inputWatcher.cancel();
  pendingCommit ||= commit;
  if (inputWatcher.composing || !index) return;
  const url = new URL(location.href);
  for (const control of controls) {
    const value = control.value.trim();
    if (value) url.searchParams.set(control.name, value);
    else url.searchParams.delete(control.name);
  }
  if (pendingCommit && url.href !== committedHref) {
    // Restore the last submitted URL so Back can return to it in one step.
    if (location.href !== committedHref) history.replaceState(null, "", committedHref);
    history.pushState(null, "", url);
    committedHref = url.href;
  } else if (url.href !== location.href) {
    history.replaceState(null, "", url);
  }
  pendingCommit = false;
  render();
}

function populate(select, labels) {
  const options = document.createDocumentFragment();
  for (const [id, label] of labels) {
    const option = element("option", "", label);
    option.value = id;
    options.append(option);
  }
  select.replaceChildren(select.options[0], options);
}

async function load(forceReload = false) {
  if (loading) return;
  loading = true;
  retry.setAttribute("aria-disabled", "true");
  status.textContent = "개념을 불러오고 있습니다.";
  try {
    // 지구본 목록이 없어도 개념은 찾을 수 있게 한다.
    const [data, globe] = await Promise.all([readWiki(forceReload), readGlobe(forceReload).catch(() => [])]);
    domainNames = new Map(data.domains.map(({ id, name }) => [id, name]));
    domainRoots = new Map(data.domains.map(({ id, rootId }) => [id, rootId]));
    kindNames = new Map(data.kinds.map(({ id, label }) => [id, label]));
    index = createSearchIndex(data.concepts);
    globeIndex = createSearchIndex(globe);
    nearWords = undefined;
    populate(domainSelect, domainNames);
    populate(kindSelect, kindNames);
    restoreControls();
    form.hidden = false;
    render();
    if (document.activeElement === retry) queryInput.focus();
    error.hidden = true;
  } catch {
    index = undefined;
    form.hidden = true;
    error.hidden = false;
    status.textContent = "개념을 불러오지 못했습니다.";
  } finally {
    retry.removeAttribute("aria-disabled");
    loading = false;
  }
}

const inputWatcher = watchQuery(queryInput, update);
for (const select of selects) select.addEventListener("change", () => update(true));
form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!inputWatcher.composing) update(true);
});
clear.addEventListener("click", () => {
  form.reset();
  filters.open = !compact.matches;
  queryInput.focus();
  update();
});
globeMore.addEventListener("click", () => showPlaces(places.length)?.querySelector("a").focus());
globeJump.addEventListener("click", () => {
  globeTitle.focus({ preventScroll: true });
  globeTitle.scrollIntoView({ block: "start" });
});
retry.addEventListener("click", () => load(true));
compact.addEventListener("change", () => updateFilterPanel(true));
window.addEventListener("popstate", () => {
  inputWatcher.cancel();
  pendingCommit = false;
  committedHref = location.href;
  if (!index) return;
  restoreControls();
  render();
});

app.hidden = false;
load();
