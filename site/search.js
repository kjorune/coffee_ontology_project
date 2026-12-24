import { createSearchIndex, element, readWiki, searchConcepts, searchWordNote, statusNames, watchQuery } from "./wiki-search.js";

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

let domainNames, domainRoots, kindNames, index;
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
  const hits = searchConcepts(index, query, (concept) =>
    (!domain || concept.domainIds.includes(domain) || concept.path.includes(domainRoots.get(domain))) &&
    (!kind || concept.kind === kind) &&
    (!dbStatus || concept.status === dbStatus));
  const rows = document.createDocumentFragment();
  for (const hit of hits) rows.append(resultItem(hit));
  list.replaceChildren(rows);
  empty.hidden = hits.length > 0;
  status.textContent = `검색 결과 ${hits.length}개입니다.`;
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
    const data = await readWiki(forceReload);
    domainNames = new Map(data.domains.map(({ id, name }) => [id, name]));
    domainRoots = new Map(data.domains.map(({ id, rootId }) => [id, rootId]));
    kindNames = new Map(data.kinds.map(({ id, label }) => [id, label]));
    index = createSearchIndex(data.concepts);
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
