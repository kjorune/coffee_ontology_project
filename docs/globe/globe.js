"use strict";
const D = window.COFFEE, $ = (id) => document.getElementById(id);
const fam = Object.fromEntries(D.families.map((f) => [f.id, f]));
const SHORT = { landrace: "재래종", geisha: "게이샤", sl: "SL 계열", bourbon: "부르봉", caturra: "카투라·카투아이", big: "파카마라", hybrid: "교배종", robusta: "로부스타", typica: "티피카" };
const byId = Object.fromEntries(D.countries.map((c) => [c.id, c])), byNum = Object.fromEntries(D.countries.map((c) => [c.num, c]));
const story = (id) => D.stories.find((s) => s.id === id) || D.ways.find((s) => s.id === id), wayOf = (c) => D.ways.find((w) => w.country === c), KR = "한국", art = (name) => `globe/art/${name}.webp`;
// w: 들어온 길 화면, m: 고른 달, k: 따라가기에서 보고 있는 단계
const state = { c: null, r: null, s: null, f: null, w: null, m: null, k: null, side: null, i: null };
const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
// quiet: 움직임을 멈춘 상태, asMap: 이동 경로를 그림 대신 지구본으로 보는 상태
let globe = null, quiet = calm, asMap = false;

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "onclick") n.addEventListener("click", v);
    else if (k === "c") n.style.setProperty("--c", v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...kids.flat(9).filter((x) => x != null && x !== false));
  return n;
}
const dot = (f) => el("span", { class: "dot", c: f ? fam[f].color : null });
const safe = (u) => (/^https:\/\//.test(u) ? u : null);

// 주소 끝의 #ET/guji, #route/tafese/2, #routes/2026-10 으로 화면을 되살린다.
// 검색에서 고른 상품은 #CR/lossantos/12 로 들어온다. 자료가 바뀌면 상품 번호도 바뀌므로 자리를 찾은 뒤 주소에서 번호를 지운다
function hash() {
  if (state.s) return `#route/${state.s}${state.k == null ? "" : "/" + (state.k + 1)}`;
  if (state.w) return `#routes${state.m ? "/" + state.m : ""}`;
  return state.c ? `#${state.c}${state.r ? "/" + state.r : ""}` : "#";
}
function go(next, push = true) {
  const key = document.activeElement && document.activeElement.dataset.key, top = $("panel").scrollTop;
  Object.assign(state, { c: null, r: null, s: null, w: null, m: null, k: null, side: null, i: null }, next);
  if (state.i != null) history.replaceState(null, "", hash());
  if (push && location.hash !== hash()) history.pushState(null, "", hash());
  render(); stage();
  // 같은 화면에서 품종이나 달만 바꾼 때에는 보던 자리와 고른 단추를 그대로 둔다
  const again = key && document.querySelector(`[data-key="${key}"]`);
  if (again) { $("panel").scrollTop = top; again.focus({ preventScroll: true }); }
  if (state.k != null) mark();
  const found = document.querySelector(".bean.found");
  if (found) { found.focus({ preventScroll: true }); found.scrollIntoView({ block: found.offsetHeight > $("panel").clientHeight - 40 ? "start" : "center" }); }
}
function fromHash() {
  const [a, b, k] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (a === "route" && story(b)) return { s: b, k: story(b).nodes[k - 1] ? k - 1 : null };
  if (a === "routes") return { w: true, m: MONTHS.includes(b) ? b : null };
  if (byId[a]) {
    const r = byId[a].regions.some((x) => x.id === b) ? b : null, item = D.items[k];
    return { c: a, r, i: item && item.c === a && (item.r || null) === r ? +k : null };
  }
  return {};
}

/* ---------- 오른쪽 내용 ---------- */
function crumb(...parts) {
  return el("nav", { class: "crumb", "aria-label": "현재 위치" }, parts.flatMap(([t, to], i) => [i ? "›" : null, to ? el("button", { type: "button", onclick: () => go(to) }, t) : el("span", { "aria-current": "page" }, t)]));
}
// 한 커피의 기록인지 나라 전체의 설명인지. 두 화면의 그림이 비슷해서 그림과 제목 위에 함께 적는다
const isWay = (s) => D.ways.includes(s);
// 자료가 나라의 일부만 다루면 area에 그 범위를 적어 두고 나라 이름 대신 쓴다
const areaOf = (s) => s.area || byId[s.country].name;
const sortOf = (s, short) => (isWay(s) ? `${areaOf(s)}에서 흔한 방식${short ? "" : " · 특정 커피의 기록이 아님"}` : "이 커피의 기록");
const badge = (s) => el("p", { class: `sort${isWay(s) ? " wide-way" : ""}` }, sortOf(s));
const goods = (s) => { const L = s.products.map((n) => D.items[n].t); return L.length ? `상품: ${L[0]}${L.length > 1 ? ` 외 ${L.length - 1}개` : ""}` : ""; };
const storyCard = (s) => el("button", { type: "button", class: "story", onclick: () => go({ s: s.id }) }, el("b", {}, s.name ? s.kind : byId[s.country].name), el("span", {}, s.name || s.kind), s.products ? el("span", { class: "goods" }, goods(s)) : null, strip(s));
const storyOf = (i) => D.stories.find((s) => s.products.includes(D.items.indexOf(i)));

let more = false; // 나머지 나라 목록을 펼쳐 두었는지
function worldView() {
  const f = state.f && fam[state.f], count = (c) => (f ? (c.mix.find((m) => m[0] === f.id) || [0, 0])[1] : c.n);
  const all = [...D.countries].sort((a, b) => b.n - a.n), list = f ? all.filter(count).sort((a, b) => count(b) - count(a)) : [];
  const row = (c, n, d) => el("li", {}, el("button", { type: "button", onclick: () => go({ c: c.id }) }, dot(d), el("span", {}, el("b", {}, c.name), el("span", { class: "sub" }, c.fam ? `${fam[c.fam].name} 중심` : "확인한 국내 상품 없음")), el("span", { class: "num" }, n ? `상품 ${n}개` : "")));
  const rest = el("details", { class: "rest", open: more }, el("summary", {}, `나머지 ${all.length - 6}개 나라 보기`), el("ul", { class: "rows" }, all.slice(6).map((c) => row(c, c.n, c.fam)))); rest.addEventListener("toggle", () => { more = rest.open; });
  return [
    el("h1", {}, "커피 지구본"),
    el("p", {}, "국내에서 파는 생두가 어느 나라, 어느 지역, 어느 농장에서 왔는지 따라가 봅니다."),
    el("button", { type: "button", class: "story lead", onclick: () => go({ w: true }) }, el("b", {}, "커피가 들어온 길 보기"), el("span", {}, "나라마다 다른 생산 방식과, 산지에서 확인된 길을 그림으로 따라갑니다.")),
    el("h2", { class: "sec" }, "나라로 찾기"),
    el("ul", { class: "rows" }, all.slice(0, 6).map((c) => row(c, c.n, c.fam))), rest,
    el("h2", { class: "sec" }, "품종으로 찾기"),
    el("div", { class: "chips" }, D.families.map((x) => el("button", { type: "button", "data-key": "f-" + x.id, "aria-pressed": String(state.f === x.id), onclick: () => { state.f = state.f === x.id ? null : x.id; go({}); } }, dot(x.id), x.name))),
    f ? [el("p", { class: "muted" }, `${f.about}. 이 품종의 상품이 있는 ${list.length}개 나라만 색칠했습니다.`), el("ul", { class: "rows" }, list.map((c) => row(c, count(c), f.id)))] : el("p", { class: "muted" }, "품종을 누르면 그 품종이 들어온 나라만 남습니다."),
    el("p", { class: "muted" }, `${D.date}에 확인한 국내 생두 판매처 4곳(커피리브레, 소펙스코리아, 알마씨엘로, 위트러스트)의 상품 ${D.items.length}개를 기준으로 했습니다. 국내 수입량 전체를 나타내지는 않습니다.`),
    el("p", { class: "muted" }, "나라 모양은 Natural Earth, 지역 좌표는 위키백과와 ", el("a", { href: "https://www.openstreetmap.org/copyright", target: "_blank", rel: "noopener" }, "© OpenStreetMap contributors"), "에서 가져왔습니다. 점은 지역을 대표하는 위치 한 곳입니다."),
    el("p", { class: "muted" }, "상품과 농장 기록은 AI(Claude Code)가 판매처와 COE 페이지를 열어 정리했고 사용자가 검토하는 중입니다."),
  ];
}
// 산지 자료에 적힌 재배 품종과 가공법. 위키에서 승인된 관계에서 왔다
const how = (g) => (g && g.how ? [el("dt", {}, g.how[0]), el("dd", {}, g.how[1])] : []);
const said = (g) => [g.said[0], el("a", { href: safe(g.said[3]), target: "_blank", rel: "noopener" }, g.said[2]), g.said[1]];
function grownList(g, title) {
  if (!g || !g.kinds.length) return null;
  return [
    el("h2", { class: "sec" }, title),
    el("ul", { class: "grown" }, g.kinds.map((k) => el("li", {}, el(k.url ? "a" : "div", { href: k.url }, dot(k.f), el("span", {}, el("b", {}, k.t), k.say ? el("em", {}, k.say) : null, k.n ? el("span", { class: "sub" }, `국내 상품 ${k.n}개`) : null))))),
    el("p", { class: "muted" }, said(g), g.kinds.some((k) => k.n) ? " 국내 상품은 확인한 판매처 4곳에서 그 품종을 적은 상품 수입니다." : null),
  ];
}
function countryView(c) {
  const max = Math.max(1, ...c.mix.map((m) => m[1])), s = D.stories.filter((x) => x.country === c.id), way = wayOf(c.id);
  const lost = D.items.filter((i) => i.c === c.id && !i.r);
  return [
    crumb(["세계", {}], [c.name]), el("h1", {}, c.name), el("p", {}, c.about),
    el("dl", { class: "facts" }, el("dt", {}, "생산량"), el("dd", {}, c.bags ? `60kg 자루 ${c.bags.toLocaleString("ko")}만 개 (2026/27년도 전망)` : "다른 나라와 같은 기준의 자료 없음"), el("dt", {}, "국내 상품"), el("dd", {}, c.n ? `${c.n}개 확인${c.n < 5 ? " (수가 적어 참고용)" : ""}` : "확인한 4곳에는 없음"), how(c.grown)),
    grownList(c.grown, "이 나라에서 기르는 품종"),
    c.mix.length ? [el("h2", { class: "sec" }, "국내에 들어온 품종"), el("ul", { class: "mix" }, c.mix.map(([f, k]) => { const bar = el("i", { c: fam[f].color }); bar.style.width = `${(100 * k) / max}%`; return el("li", {}, el("span", {}, fam[f].name), bar, el("em", {}, `${k}개`)); })), el("p", { class: "muted" }, "한 상품에 품종이 여럿이면 모두 셉니다.")] : null,
    way ? [el("h2", { class: "sec" }, "이 나라 커피가 움직이는 방식"), storyCard(way)] : null,
    el("h2", { class: "sec" }, "지역"),
    el("ul", { class: "rows" }, c.regions.map((r) => el("li", {}, el("button", { type: "button", onclick: () => go({ c: c.id, r: r.id }) }, dot(topFam(c.id, r.id)), el("span", {}, el("b", {}, r.name), el("span", { class: "sub" }, r.about), r.grown && r.grown.kinds.length ? el("span", { class: "sub" }, `기르는 품종 ${r.grown.kinds.length}가지`) : null), el("span", { class: "num" }, r.n ? `상품 ${r.n}개` : ""))))),
    s.length ? [el("h2", { class: "sec" }, "한 커피를 따라가기"), s.map(storyCard)] : null,
    D.started[c.id] ? started(c) : null,
    apart(c.id),
    lost.length ? [el("h2", { class: "sec" }, "지역을 적지 않은 상품"), lost.map((i) => bean(i))] : null,
    el("p", { class: "to-wiki" }, el("a", { href: c.url }, `위키에서 ${c.name} 자세히 읽기`)),
  ];
}
// 농장이 직접 가공을 시작한 해를 한 줄에 하나씩 같은 눈금 위에 놓는다
function started(c) {
  const rows = D.started[c.id], y0 = 2000, y1 = 2026, at = (y) => `${(100 * (y - y0)) / (y1 - y0)}%`;
  return [
    el("h2", { class: "sec" }, "농장이 직접 가공을 시작한 해"),
    el("p", {}, `세운 해를 알 수 있는 가공소 ${rows.length}곳입니다. 여섯 곳은 그 전에 협동조합이나 다른 가공소, 업체에 체리를 넘겼다고 적혀 있습니다.`),
    el("div", { class: "axis", "aria-hidden": "true" }, el("span", {}), el("span", { class: "ticks" }, [2000, 2010, 2020].map((y) => { const t = el("i", {}, String(y)); t.style.left = at(y); return t; })), el("span", {})),
    el("ul", { class: "years" }, rows.map(([name, sub, a, b, t, to]) => {
      const mark = el("i", { class: a < b ? "span" : t.includes("무렵") ? "about" : null }); mark.style.left = at(a); if (a < b) mark.style.width = `calc(${at(b)} - ${at(a)} + 12px)`;
      return el("li", {}, el("button", { type: "button", onclick: () => go(story(to) ? { s: to } : { c: c.id, r: to }) }, el("span", {}, el("b", {}, name), el("span", { class: "sub" }, sub)), el("span", { class: "track", "aria-hidden": "true" }, mark), el("span", { class: "num" }, t)));
    })),
    el("p", { class: "muted" }, "채운 점은 해가 적힌 곳, 빈 점은 그 무렵으로 짐작되는 곳, 긴 막대는 기록마다 해가 다른 곳입니다. 아르모니, 베르데 알토, 수마바 데 루르데스, 라 에바는 세운 해를 찾지 못했습니다."),
  ];
}
// 비슷해 보여도 잇지 않은 기록. 제목만 보이고 누르면 까닭이 펼쳐진다
function apart(id) {
  const L = D.apart.filter((a) => !id || a[4] === id); if (!L.length) return null;
  return [
    el("h2", { class: "sec" }, "비슷해 보여도 잇지 않은 것"),
    el("p", {}, "이름만 같은 기록은 잇지 않았습니다. 생산자, 지역, 연도까지 맞춰 본 뒤 어긋나면 따로 두었습니다."),
    el("ul", { class: "apart" }, L.map(([t, k, d, u]) => el("li", {}, el("details", {}, el("summary", {}, el("b", {}, id ? t.replace(/ \(.+\)$/, "") : t), el("em", {}, k)), el("p", {}, d), u ? el("a", { href: safe(u), target: "_blank", rel: "noopener" }, "COE 기록 보기") : null)))),
  ];
}
function topFam(c, r) {
  const n = {}; D.items.filter((i) => i.c === c && i.r === r).forEach((i) => i.f.forEach((f) => (n[f] = (n[f] || 0) + 1)));
  return Object.keys(n).sort((a, b) => n[b] - n[a])[0] || null;
}
function bean(i, linked = true) {
  const to = linked && storyOf(i);
  const row = (k, v) => (v ? [el("dt", {}, k), el("dd", {}, v)] : []);
  const found = state.i != null && D.items[state.i] === i;
  return el("article", { class: found ? "bean found" : "bean", tabindex: found ? "-1" : null }, found ? el("p", { class: "from-search" }, "검색에서 고른 상품") : null, el("h3", {}, i.t), el("div", {}, i.f.map((f) => el("span", { class: "fam" }, dot(f), SHORT[f]))),
    el("dl", { class: "facts" }, row("농장", i.farm), row("생산자", i.by), row("가공소", i.st || i.mill), row("지역", i.where), row("고도", i.alt), row("품종", i.v), row("가공", i.p), row("국내 입고", i.d && day(i.d))),
    safe(i.u) ? el("a", { href: i.u, target: "_blank", rel: "noopener" }, `${i.s}에서 보기`) : i.s, to ? el("button", { type: "button", class: "goto", onclick: () => go({ s: to.id }) }, "이 커피의 경로 보기") : null);
}
function regionView(c, r) {
  const list = D.items.filter((i) => i.c === c.id && i.r === r.id), s = D.stories.filter((x) => x.country === c.id && x.region === r.id);
  const farms = new Set(list.map((i) => i.farm).filter(Boolean)).size;
  return [
    crumb(["세계", {}], [c.name, { c: c.id }], [r.name]), el("h1", {}, r.name), el("p", {}, r.about),
    r.url ? el("p", { class: "to-wiki" }, el("a", { href: r.url }, `위키에서 ${r.note} 자세히 읽기`)) : null,
    r.grown && r.grown.how ? el("dl", { class: "facts" }, how(r.grown)) : null,
    grownList(r.grown, "이 지역에서 기르는 품종"),
    r.grown && !r.grown.kinds.length ? el("p", { class: "muted" }, said(r.grown)) : null,
    s.map(storyCard),
    el("h2", { class: "sec" }, list.length ? `국내에서 파는 커피 ${list.length}개${farms > 1 ? ` · 농장 ${farms}곳` : ""}` : "국내에서 파는 커피"),
    list.length ? list.map((i) => bean(i)) : el("p", {}, "확인한 판매처 4곳에는 이 지역을 적은 상품이 없습니다."),
    list.length ? el("p", { class: "muted" }, `${D.date}에 판매처가 적어 둔 내용입니다. 품절되거나 바뀔 수 있습니다.`) : null,
  ];
}

const NS = "http://www.w3.org/2000/svg";
function svg(tag, a, ...k) { const n = document.createElementNS(NS, tag); for (const [x, v] of Object.entries(a)) n.setAttribute(x, v); n.append(...k); return n; }
// 로트가 만들어지는 모양을 비교한다. 왼쪽 농장, 가운데 가공소, 오른쪽 자루의 수가 다르다.
// 가공소를 여럿이 쓰는 사례(many, shared)는 가운데에 그 사례의 가공소 그림을 넣는다
const LOT = {
  many: ["farms", 3, "작은 농가 여럿", null, "워싱스테이션", 1, "로트 하나", "여러 농가의 체리가 워싱스테이션을 거쳐 로트 하나로 모이는 그림"],
  family: ["farm", 1, "한 농장의 구획", "micro", "가족 가공소", 4, "로트 여럿", "한 농장의 여러 구획이 같은 가족의 가공소를 거쳐 네 로트로 나뉘는 그림"],
  shared: ["farm", 3, "농장 여럿", null, "함께 쓰는 가공소", 3, "로트는 따로", "농장 여러 곳이 가공소 하나를 함께 쓰고 로트는 농장마다 따로 나오는 그림"],
  estate: ["shade", 3, "농장 여러 곳", "farm", "한 농장의 구역", 4, "로트 여럿", "한 회사의 농장 여러 곳 가운데 한 곳이 여러 구역과 로트로 나뉘는 그림"],
};
function lotFigure({ shape, nodes }) {
  const [from, a, t1, mid, t2, b, t3, label] = LOT[shape], S = svg("svg", { viewBox: "0 0 400 216", role: "img", "aria-label": label }), H = 184;
  const row = (n) => Array.from({ length: n }, (_, i) => (H * (i + 0.5)) / n), put = (name, x, y, w, h) => svg("image", { href: art(name), x: x - w / 2, y: y - h / 2, width: w, height: h }), tx = (x, t) => svg("text", { x, y: 208, "text-anchor": "middle", "font-size": 14, fill: "#24211d" }, t);
  const ln = (x1, y1, x2, y2) => svg("path", { d: `M${x1} ${y1}C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}`, fill: "none", stroke: "#c9a97f", "stroke-width": 3, "stroke-linecap": "round" });
  const w = a === 1 ? 130 : 82, x = a === 1 ? 68 : 58;
  S.append(...row(a).map((y) => ln(x, y, 205, H / 2)), ...row(b).map((y) => ln(205, H / 2, 350, y)), ...row(a).map((y) => put(from, x, y, w, w * 0.7)), put(mid || nodes[1].art, 205, H / 2 - 6, 136, 95), ...row(b).map((y) => put("bag", 352, y, b === 1 ? 74 : 44, b === 1 ? 74 : 44)), tx(68, t1), tx(205, t2), tx(352, t3));
  return el("figure", {}, S, el("figcaption", {}, "이해를 돕는 그림입니다. 실제 농장의 모양이나 수가 아닙니다."));
}
// 항구와 뱃길에 관한 근거. 커피마다의 기록이 아니라 나라와 한국 전체의 자료다
const SURE = { 커피: "커피 수출로 확인", 목록: "등록 항구 목록", 나라: "나라 전체 화물 기준", 없음: "확인 안 됨" };
const link = (t, u) => (safe(u) ? el("a", { href: u, target: "_blank", rel: "noopener" }, t) : null), cite = (x) => link(x.src, x.url);
const fold = (t, ...k) => el("details", { class: "rest" }, el("summary", {}, t), ...k);
function harbors() {
  const ids = [...new Set(came().map((i) => i.c))].sort((a, b) => came().filter((i) => i.c === b).length - came().filter((i) => i.c === a).length);
  return [
    el("p", {}, "상품 페이지에는 배인지 비행기인지, 어느 항구를 거쳤는지 적혀 있지 않습니다. 방향을 보여 주려고 나라마다 자료에 나온 수출항 한 곳을 골라 부산항까지 육지를 피해 이었습니다."),
    el("ul", { class: "apart" }, ids.map((c) => { const x = D.sea[c]; return el("li", {}, el("details", {}, el("summary", {}, el("b", {}, `${byId[c].name} ${x.port}`), el("em", {}, SURE[x.sure])), el("p", {}, x.why), cite(x))); })),
    el("p", { class: "muted" }, "국내의 점은 상품 페이지에 적힌 수입판매원 주소가 있는 파주입니다."),
  ];
}
// 무게로는 배가 대부분이고, 비행기는 적은 양의 비싼 로트에 쓴다
function arrive() {
  const row = (pic, t, L) => el("div", { class: "mode" }, el("img", { src: art(pic), width: 110, height: 66, alt: "" }), el("div", {}, el("b", {}, t), el("ul", {}, L.map(([x, src, url]) => el("li", {}, x, " ", link(src, url))))));
  return [
    el("h2", { class: "sec" }, "한국까지는 배와 비행기로"),
    row("ship", "무게로는 대부분 배로 옵니다", D.bySea), row("plane", "경매에서 산 적은 로트는 비행기로도 옵니다", D.byAir),
    el("p", { class: "muted" }, "부산항이 아닌 7.9%에는 다른 항구와 공항으로 들어온 커피가 함께 들어 있습니다. 공항으로 들어온 양만 따로 적은 자료는 찾지 못했습니다. 상품 페이지에도 운송 방법이 없어 어느 상품이 비행기로 왔는지는 구분하지 못했습니다."),
  ];
}
const day = (d) => { const [y, m, n] = d.split("-").map(Number); return `${y}년 ${m}월 ${n}일`; };

/* ---------- 이동 경로 ---------- */
// 선 모양은 근거의 세기를 나타낸다
const V = {
  1: { name: "한 자료에 적힘", about: "올해 이 커피를 다룬 한 자료에 두 곳이 함께 나옵니다.", dash: null },
  2: { name: "자료를 이어 붙임", about: "다른 자료나 다른 해의 기록을 농장과 생산자 이름으로 맞춰 이었습니다.", dash: "9 6" },
  3: { name: "사이를 모름", about: "떠난 곳과 닿은 곳만 압니다. 그 사이를 적은 자료는 찾지 못했습니다.", dash: "2 6" },
  4: { name: "지도용 선", about: "실제 기록이 아닙니다. 산지에서 한국까지의 방향만 보이려고 그었습니다. 지구본에만 나옵니다.", dash: "12 5" },
};
const wire = (v, w = 44) => svg("svg", { class: "wire", viewBox: `0 0 ${w} 10`, width: w, height: 10, "aria-hidden": "true" }, svg("line", { x1: 1, y1: 5, x2: w - 1, y2: 5, class: "v" + v, ...(V[v].dash ? { "stroke-dasharray": V[v].dash } : {}) }));
const proof = (v) => el("span", { class: "proof" }, wire(v, 30), V[v].name);
const legend = (used) => el("ul", { class: "legend" }, used.map((v) => el("li", {}, wire(v), el("span", {}, el("b", {}, V[v].name), " " + V[v].about))));
const STATE = { cherry: "체리", pod: "마른 체리", parch: "파치먼트", green: "생두", bag: "포장된 생두", box: "진공 포장한 생두" };
const used = (s) => [...new Set([...s.nodes.flatMap((n) => (n.leg ? (n.leg.lines || [n.leg]).map((x) => x.v) : [])), 4])].filter(Boolean).sort();
// 그 단계에서 커피가 어떤 모습인지 보여 주는 작은 그림
const icon = (kind, size = 34) => el("img", { src: art(kind), width: size, height: size, alt: "" });
// 거치는 곳의 그림을 순서대로 늘어놓고, 끝에는 한국까지 타고 오는 것을 둔다
const strip = (s) => (s.still ? null : el("span", { class: "strip", "aria-hidden": "true" }, s.nodes.slice(0, -1).map((n, i) => [i ? el("i", {}) : null, el("img", { src: art("small/" + n.art), width: 60, height: 42, loading: "lazy", alt: "" })]), el("i", {}), ["ship", "plane"].filter((m) => s.by === "both" || (m === "ship") === (s.by === "sea")).map((m) => el("img", { src: art(m), width: 50, height: 30, loading: "lazy", alt: "" }))));

const MONTHS = [...new Set(D.items.map((i) => i.d.slice(0, 7)).filter((d) => d >= "2026"))].sort();
const came = (m) => D.items.filter((i) => i.d && i.r && (!m || i.d.startsWith(m)));
function lanes() {
  const n = {};
  came(state.m).forEach((i) => { (n[i.c + "/" + i.r] ||= { c: byId[i.c], r: byId[i.c].regions.find((x) => x.id === i.r), n: 0 }).n++; });
  return Object.values(n).sort((a, b) => b.n - a.n);
}
const isWest = (x) => x.r.lng < -30, sum = (a) => a.reduce((n, x) => n + x.n, 0);
// 지금 중남미 쪽을 보고 있는지. 고르지 않았으면 들어온 상품이 많은 쪽을 본다
const side = () => { const L = lanes(), w = sum(L.filter(isWest)); return state.side == null ? w * 2 >= sum(L) : state.side; };
function routesView() {
  const all = came(), max = Math.max(...MONTHS.map((m) => came(m).length)), list = lanes(), old = all.filter((i) => i.d < "2026").length, ways = [...D.ways].sort((a, b) => byId[b.country].n - byId[a.country].n);
  return [
    crumb(["세계", {}], ["커피가 들어온 길"]), el("h1", {}, "커피가 들어온 길"),
    el("p", {}, `커피리브레가 입고일을 적어 둔 상품 ${all.length}개의 산지를 한국과 이었습니다. 굵은 선일수록 상품이 많습니다. 달을 누르면 그때 들어온 커피만 남습니다.`),
    el("h2", { class: "sec" }, "커피리브레에 언제 들어왔나 (2026년)"),
    el("div", { class: "months" }, MONTHS.map((m) => { const k = came(m).length, bar = el("i", {}); bar.style.height = `${Math.max(3, (96 * k) / max)}px`; return el("button", { type: "button", "data-key": "m-" + m, "aria-pressed": String(state.m === m), "aria-label": `${+m.slice(5)}월, 상품 ${k}개`, onclick: () => go({ w: true, m: state.m === m ? null : m }) }, el("em", {}, String(k)), bar, el("span", {}, `${+m.slice(5)}월`)); })),
    el("p", { class: "muted" }, `지금 목록에 남아 있고 입고일이 적힌 상품의 수입니다. 한국 전체의 수입량이나 그달에 들어온 양이 아닙니다. 2025년에 들어온 ${old}개는 달을 고르지 않았을 때 지도에 함께 나옵니다.`),
    el("div", { class: "sides", role: "group", "aria-label": "지구본에서 볼 쪽" }, [[true, "중남미에서"], [false, "아프리카와 아시아에서"]].map(([v, t]) => { const k = sum(list.filter((x) => isWest(x) === v)); return el("button", { type: "button", "data-key": "s-" + v, disabled: !k, "aria-pressed": String(side() === v), onclick: () => go({ w: true, m: state.m, side: v }) }, `${t} ${k}개`); })),
    el("h2", { class: "sec" }, state.m ? `${+state.m.slice(5)}월에 들어온 산지 ${list.length}곳` : `산지 ${list.length}곳`),
    el("p", { class: "muted" }, "숫자는 입고일이 적힌 상품만 센 것입니다. 지역 화면에는 입고일이 없는 상품도 함께 나와 수가 더 많을 수 있습니다."),
    el("ul", { class: "rows" }, (state.m ? list : list.slice(0, 8)).map((x) => el("li", {}, el("button", { type: "button", onclick: () => go({ c: x.c.id, r: x.r.id }) }, dot(topFam(x.c.id, x.r.id)), el("span", {}, el("b", {}, x.r.name), el("span", { class: "sub" }, x.c.name)), el("span", { class: "num" }, `입고일 있는 상품 ${x.n}개`))))),
    !state.m && list.length > 8 ? el("p", { class: "muted" }, `많은 순서로 8곳만 적었습니다. 지도에는 ${list.length}곳이 모두 나옵니다.`) : null,
    arrive(),
    el("h2", { class: "sec" }, "나라마다 다른 방식"),
    el("p", {}, `거치는 곳과 그 일을 맡는 사람이 나라마다 다릅니다. 자료를 찾은 ${D.ways.length}개 나라를 실었습니다. 나라나 산지를 설명한 자료라서 상품 하나하나가 이 길로 왔다는 뜻은 아닙니다.`),
    ways.slice(0, 6).map(storyCard), el("details", { class: "rest" }, el("summary", {}, `나머지 ${ways.length - 6}개 나라 보기`), ways.slice(6).map(storyCard)),
    el("h2", { class: "sec" }, "한 커피를 따라가기"),
    el("p", {}, "상품 하나를 골라 농장부터 확인된 만큼 이어 본 커피들입니다."), D.countries.map((c) => { const L = D.stories.filter((s) => s.country === c.id); return L.length > 3 ? [storyCard(L[0]), el("button", { type: "button", class: "story more", onclick: () => go({ c: c.id }) }, `${c.name}의 경로 ${L.length}개 모두 보기`)] : L.map(storyCard); }),
    apart(),
    fold("지구본의 선은 어떻게 그렸나", harbors()),
  ];
}
function legView(g) {
  const lines = g.lines || [{ v: g.v, d: g.why }];
  return el("div", { class: `gap s${g.size} v${g.v}` }, g.dist ? el("b", {}, g.dist) : null, g.carry ? el("span", { class: "carry" }, `옮기는 것: ${g.carry}`) : null,
    lines.map((x) => el("div", { class: "why" }, x.t ? el("strong", {}, `${x.t} · ${x.dist}`) : null, proof(x.v), el("span", {}, x.d))));
}
// 가까운 거리는 지구본에서 한 점으로 보여서 실제 비율의 작은 지도로 따로 그린다
function localMap(s) {
  const L = s.local, names = Object.keys(L.pts), P = D.places, k = Math.cos((P[L.hub][0] * Math.PI) / 180), W = 400, H = 270;
  const xs = names.map((n) => P[n][1] * k), ys = names.map((n) => -P[n][0]), x0 = Math.min(...xs), y0 = Math.min(...ys), z = Math.min(230 / (Math.max(...xs) - x0), 170 / (Math.max(...ys) - y0));
  const left = (W - (Math.max(...xs) - x0) * z) / 2, at = (n) => [left + (P[n][1] * k - x0) * z, 42 + (-P[n][0] - y0) * z], bar = (L.bar / 111.2) * z;
  const S = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${names.filter((n) => n !== L.hub).map((n) => L.pts[n]).join(", ")} 에서 ${L.pts[L.hub]}까지 이어지는 실제 비율 지도` });
  s.map.filter(([a, b]) => L.pts[a] && L.pts[b]).forEach(([a, b, v]) => {
    const [x1, y1] = at(a), [x2, y2] = at(b);
    S.append(svg("line", { x1, y1, x2, y2, class: "v" + v, ...(V[v].dash ? { "stroke-dasharray": V[v].dash } : {}) }));
    if (!quiet) S.append(svg("circle", { r: 4.5, fill: "#2456c8" }, svg("animateMotion", { dur: "3.2s", repeatCount: "indefinite", path: `M${x1} ${y1}L${x2} ${y2}` })));
  });
  names.forEach((n) => { const [x, y] = at(n), hub = n === L.hub, up = !hub; S.append(svg("circle", { cx: x, cy: y, r: hub ? 9 : 7, fill: hub ? "#24211d" : "#d8453f", stroke: "#fff", "stroke-width": 2 })); // 이름이 다른 선에 걸리는 곳은 점 오른쪽에 적는다
    const right = (L.right || []).includes(n), tx = right ? x + 14 : Math.min(W - 62, Math.max(62, x)), a = { "text-anchor": right ? "start" : "middle", class: "halo" };
    S.append(svg("text", { ...a, x: tx, y: right ? y + 4 : up ? y - 14 : y + 26, "font-size": 14, fill: "#24211d" }, L.pts[n]), svg("text", { ...a, x: tx, y: right ? y - 11 : up ? y - 28 : y + 42, "font-size": 12, fill: "#6e675e" }, n)); });
  S.append(svg("path", { d: `M14 ${H - 14}v-6m0 3h${bar}m0 -3v6`, stroke: "#24211d", fill: "none", "stroke-width": 1.5 }), svg("text", { x: 14, y: H - 26, "font-size": 12, fill: "#24211d" }, `${L.bar}km`));
  return el("figure", {}, S, el("figcaption", {}, `${L.title}. ${L.note}`));
}
// 같은 나라의 경로를 먼저 보여 주고 모자라면 다른 나라에서 채운다
const near = (s) => { const L = D.stories.filter((x) => x !== s), same = L.filter((x) => x.country === s.country); return same.length > 2 ? same : [...same, ...L.filter((x) => x.country !== s.country)].slice(0, 3); };
const DRAWN = "그림은 AI(Codex)가 그렸고 실제 장소의 모습이 아닙니다.";
function storyView(s) {
  if (isWay(s)) return wayView(s);
  const c = byId[s.country], r = c.regions.find((x) => x.id === s.region);
  return [
    crumb(["세계", {}], [c.name, { c: c.id }], [r.name, { c: c.id, r: r.id }], ["경로"]),
    badge(s), el("h1", {}, s.kind), el("p", {}, el("b", {}, s.name)), el("p", {}, s.one),
    s.still ? null : el("p", { class: "muted" }, `${c.name} 안에서는 자료로 확인한 곳만 그렸습니다. ${s.by === "sea" ? "한국까지 어느 항구를 거쳤는지는" : "한국까지 배로 왔는지 비행기로 왔는지는"} 적힌 기록이 없습니다. ${DRAWN}`),
    s.local ? localMap(s) : null,
    el("h2", { class: "sec" }, s.still ? "어떻게 나뉘나" : "어디를 거치나"),
    s.still ? null : legend(used(s)),
    el("ol", { class: "steps" }, s.nodes.map((n, i) => el("li", {}, n.leg ? legView(n.leg) : null,
      el("div", { class: "stepbody" }, el("span", { class: "ico", title: STATE[n.s] }, icon(n.s)), el("h3", {}, el("small", {}, `${i + 1}. ${n.k}`), n.t), el("p", {}, n.d))))),
    el("h2", { class: "sec" }, "어떤 기록으로 이었나"),
    el("ol", { class: "recs" }, s.rec.map(([d, t, x, u]) => el("li", {}, el("time", {}, d), el("a", { href: safe(u), target: "_blank", rel: "noopener" }, t), el("span", {}, x)))),
    s.open.length ? [el("h2", { class: "sec" }, "아직 찾지 못한 것"), el("dl", { class: "open" }, s.open.map(([k, d]) => [el("dt", {}, k), el("dd", {}, d)]))] : null,
    s.still ? null : fold("지구본의 선은 어떻게 그렸나", el("p", {}, "이 커피가 실제로 지난 길이 아닙니다. 방향을 보여 주려고 자료에 나온 항구 두 곳을 이었습니다."), el("ol", { class: "recs" }, el("li", {}, el("time", {}, "수출항"), cite(D.sea[c.id]) || el("b", {}, "확인 안 됨"), el("span", {}, D.sea[c.id].why)), el("li", {}, el("time", {}, "부산항"), cite(D.busan), el("span", {}, D.busan.why)))),
    el("h2", { class: "sec" }, "로트는 어떻게 만들어지나"), el("p", {}, s.lot), s.shape ? lotFigure(s) : null,
    el("h2", { class: "sec" }, `국내에 들어온 상품 ${s.products.length}개`), s.products.map((n) => bean(D.items[n], false)),
    el("h2", { class: "sec" }, "다른 커피 따라가기"), near(s).map(storyCard), el("button", { type: "button", class: "story more", onclick: () => go({ w: true }) }, "커피가 들어온 길 모두 보기"),
    s.still ? null : el("div", { class: "follow", id: "follow" }),
  ];
}
// 나라 전체를 설명하는 자료로 만든 길. 특정 상품의 기록이 아니라서 근거의 세기와 거리를 적지 않는다
function wayView(s) {
  const c = byId[s.country], rest = D.ways.filter((w) => w !== s).sort((a, b) => byId[b.country].n - byId[a.country].n).slice(0, 4), own = D.stories.filter((x) => x.country === c.id && !x.still);
  return [
    crumb(["세계", {}], [c.name, { c: c.id }], ["움직이는 방식"]),
    badge(s), el("h1", {}, s.kind), el("p", {}, el("b", {}, `${areaOf(s)} 커피가 보통 움직이는 길`)), el("p", {}, s.one),
    el("p", { class: "muted" }, `${s.area ? `${s.area}만 다룬 자료로 그렸습니다. 나라 전체나` : "나라 전체를 설명한 자료로 그렸습니다."} 국내 상품 하나하나의 기록은 아닙니다. ${DRAWN}`),
    el("h2", { class: "sec" }, "어디를 거치나"),
    el("ol", { class: "steps" }, s.nodes.map((n, i) => el("li", {}, n.leg ? el("div", { class: "gap plain" }, el("span", { class: "carry" }, `옮기는 것: ${n.leg.load[1]}`), n.leg.why ? el("div", { class: "why" }, n.leg.why) : null) : null,
      el("div", { class: "stepbody" }, el("span", { class: "ico", title: STATE[n.s] }, icon(n.s)), el("h3", {}, el("small", {}, `${i + 1}. ${n.k}`), n.t), el("p", {}, n.d))))),
    el("h2", { class: "sec" }, "어떤 자료로 그렸나"),
    el("ol", { class: "recs" }, s.rec.map(([d, t, x, u]) => el("li", {}, el("time", {}, d), link(t, u), el("span", {}, x)))),
    own.length ? [el("h2", { class: "sec" }, "이 나라의 커피 따라가기"), own.map(storyCard)] : null,
    c.n ? el("button", { type: "button", class: "story more", onclick: () => go({ c: c.id }) }, `${c.name}에서 들어온 상품 ${c.n}개 보기`) : null,
    el("h2", { class: "sec" }, "다른 나라의 방식"), rest.map(storyCard), el("button", { type: "button", class: "story more", onclick: () => go({ w: true }) }, "커피가 들어온 길 모두 보기"),
    el("div", { class: "follow", id: "follow" }),
  ];
}
// 따라가기: 단계를 옮길 때마다 그림의 차와 배가, 또는 지구본이 그곳으로 간다
function step(i) {
  const before = state.k; state.k = i; history.replaceState(null, "", hash()); mark(true); stage(before);
}
// 왼쪽 화면을 고른다. 이동 경로는 그림이 먼저이고 단추로 지구본과 바꾼다
function stage(before) {
  const s = story(state.s), route = !!s && !s.still, map = route && !!globe && !isWay(s), pic = route && !(asMap && map), show = (id, on) => { $(id).hidden = !on; };
  show("scene", pic); show("mode", map); show("zin", !pic); show("zout", !pic); show("pause", route || !!state.w); show("nogl", !globe && !pic);
  $("globe").classList.toggle("away", pic); $("stage").classList.toggle("route", route); document.querySelectorAll("#panel svg").forEach((x) => (quiet ? x.pauseAnimations() : x.unpauseAnimations())); $("aspic").setAttribute("aria-pressed", String(!asMap)); $("asmap").setAttribute("aria-pressed", String(asMap)); $("pause").textContent = quiet ? "움직이기" : "멈추기";
  $("key").textContent = pic || !globe || (s && s.still) ? "" : keyText(s); $("key").hidden = !$("key").textContent;
  if (pic) Scene.show(s, state.k, before); else Scene.hide();
  if (globe) { if (pic) globe.pauseAnimation(); else { globe.resumeAnimation(); paint(); fly(); } }
  sail();
}
// 지구본의 색과 선이 무엇을 뜻하는지 지구본 위에 늘 적어 둔다
function keyText(s) {
  if (s || state.w) return "긴 선은 방향만 보여 줍니다. 실제로 지난 길이 아닙니다.";
  if (state.c) return "점 색: 그 지역 상품에 많은 품종 · 회색: 상품 없음";
  return state.f ? `색칠한 나라: ${fam[state.f].name} 상품이 있는 곳` : "나라 색: 국내 상품에 많은 품종 · 진한 회색: 상품 없음";
}
function mark(focus) {
  const s = story(state.s), box = $("follow"); if (!s || !box) return;
  const k = state.k, n = s.nodes.length, b = (id, t, to, off) => el("button", { type: "button", id, disabled: off, onclick: () => step(to) }, t);
  box.replaceChildren(...(k == null ? [b("fnext", "처음부터 따라가기", 0)] : [b("fprev", "이전", k - 1, k === 0), el("p", { "aria-live": "polite" }, `${k + 1}/${n} ${s.nodes[k].k}`), k < n - 1 ? b("fnext", "다음", k + 1) : b("fnext", "처음으로", 0)]));
  document.querySelectorAll(".steps>li").forEach((li, i) => { li.classList.toggle("now", i === k); if (i === k) { li.setAttribute("aria-current", "step"); li.querySelector(".stepbody").scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" }); } else li.removeAttribute("aria-current"); });
  if (focus) $("fnext").focus({ preventScroll: true });
}

function render() {
  const c = byId[state.c], view = state.s ? storyView(story(state.s)) : state.w ? routesView() : !c ? worldView() : state.r ? regionView(c, c.regions.find((r) => r.id === state.r)) : countryView(c);
  $("panel").replaceChildren(...view.flat(4).filter(Boolean)); $("panel").scrollTop = 0;
  if (state.s && state.k == null) mark();
}

/* ---------- 지구본 ---------- */
const focusCountry = () => (state.s ? story(state.s).country : state.c);
// 땅은 옅게, 점은 진하게 칠해 고른 곳이 먼저 보이게 한다
const soft = (hex, t, base = "#f1ebe1") => "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * t + parseInt(base.slice(i, i + 2), 16) * (1 - t)).toString(16).padStart(2, "0")).join("");
function capColor(p) {
  const c = byNum[p.id], on = focusCountry();
  if (p.id === "410" && (state.w || state.s)) return "#8a8175";
  if (!c) return "#e4dccf";
  if (state.w) return lanes().some((x) => x.c === c) ? soft(fam[c.fam].color, 0.6) : "#d9d1c4";
  if (state.f && !on) return c.mix.some((m) => m[0] === state.f) ? soft(fam[state.f].color, 0.72) : "#d9d1c4";
  if (on) return on === c.id ? soft(c.fam ? fam[c.fam].color : "#a59b8d", 0.3) : "#ddd5c9";
  return c.fam ? soft(fam[c.fam].color, 0.68) : "#b3aa9d";
}
function pins() {
  const s = story(state.s), c = byId[state.c], P = D.places, end = { lat: P[KR][0], lng: P[KR][1], t: "국내 입고", stop: true, w: 1e3 };
  if (s) return s.pins.map(([a, ks, t]) => ({ lat: P[a][0], lng: P[a][1], t: a === KR ? "국내 입고" : t || a, stop: true, on: ks.includes(state.k), w: (ks.includes(state.k) ? 1e4 : 9) + (a === KR) }));
  if (state.w) { const n = {}; lanes().forEach((x) => (n[x.c.id] = (n[x.c.id] || 0) + x.n)); return [end, ...Object.entries(n).map(([id, k]) => ({ ...center(byId[id]), t: byId[id].name, sub: `${k}개`, f: byId[id].fam, w: k, to: { c: id } }))]; }
  if (c) return c.regions.map((r) => ({ lat: r.lat, lng: r.lng, t: r.name, f: topFam(c.id, r.id), on: r.id === state.r, w: r.id === state.r ? 1e3 : r.n, to: { c: c.id, r: r.id } }));
  return D.countries.filter((x) => !state.f || x.mix.some((m) => m[0] === state.f)).map((x) => ({ ...center(x), t: x.name, sub: state.f ? "" : x.fam ? SHORT[x.fam] : "", f: state.f || x.fam, w: state.f ? x.mix.find((m) => m[0] === state.f)[1] : x.n, to: { c: x.id } }));
}
function center(c) {
  const la = c.regions.map((r) => r.lat), lo = c.regions.map((r) => r.lng), mid = (a) => (Math.min(...a) + Math.max(...a)) / 2;
  return { lat: mid(la), lng: mid(lo), span: Math.max(Math.max(...la) - Math.min(...la), Math.max(...lo) - Math.min(...lo)) };
}
function pin(d) {
  const n = el(d.stop ? "div" : "button", { class: `pin${d.on ? " on" : ""}${d.stop ? " stop" : ""}`, tabindex: d.stop ? null : "-1", type: d.stop ? null : "button" }, d.stop ? null : dot(d.f), d.t, d.sub ? el("small", {}, d.sub) : null);
  // 이름표를 누른 것이 뒤쪽 나라까지 전달되지 않게 막는다
  if (d.to) ["pointerdown", "pointerup", "mousedown", "mouseup", "touchstart", "touchend"].forEach((t) => n.addEventListener(t, (e) => e.stopPropagation()));
  if (d.to) n.addEventListener("click", (e) => { e.stopPropagation(); go(d.to); });
  n.dataset.w = d.w; n.dataset.lat = d.lat; n.dataset.lng = d.lng; return n;
}
function paint() {
  if (!globe) return;
  globe.polygonCapColor((p) => capColor(p)).polygonAltitude((p) => (byNum[p.id] ? (byNum[p.id].id === focusCountry() ? 0.011 : 0.009) : 0.007));
  globe.htmlElementsData(pins());
  const s = story(state.s), P = D.places, near = []; ships = [];
  // 선마다 근거에 맞는 모양의 선 하나와, 방향을 알려 주는 움직이는 점 하나를 겹친다
  const add = (o) => { near.push(o); if (!quiet && o.v !== 4) near.push({ ...o, bean: true }); };
  if (s) s.map.forEach(([a, b, v]) => { const long = v === 4 && b === "부산항"; if (long) ships.push({ c: s.country, at: 0.12, n: 1 }); add({ p: long ? lane(s.country).p : [P[a], P[b]], v, col: v === 4 ? "#2f6b88" : v === 3 ? "#5f574c" : "#24211d", w: v === 4 ? 2 : 3 }); });
  if (state.w) {
    const n = {}; lanes().forEach((x) => { n[x.c.id] = (n[x.c.id] || 0) + x.n; near.push({ p: [[x.r.lat, x.r.lng], D.sea[x.c.id].at], v: 0, col: fam[x.c.fam].color, w: 1.5 }); });
    // 해협에서 겹치는 선이 얼룩지지 않게 높이를 조금씩 달리한다
    Object.entries(n).forEach(([c, k], i) => { near.push({ p: lane(c).p.map((q) => [...q, 0.012 + i * 0.0007]), v: 0, col: fam[byId[c].fam].color, w: 1.5 + 0.75 * Math.sqrt(k) }); ships.push({ c, at: (0.1 + i * 0.37) % 1, n: k }); });
  }
  globe.pathsData(near); setTimeout(declutter, 80);
}
// 뱃길의 점 사이를 지구 위의 가장 짧은 선으로 채운다. 데이터를 만들 때 육지를 지나지 않는지 같은 식으로 확인했다
const LANE = {};
function lane(c) {
  if (LANE[c]) return LANE[c];
  const R = Math.PI / 180, xyz = ([a, b]) => [Math.cos(a * R) * Math.cos(b * R), Math.cos(a * R) * Math.sin(b * R), Math.sin(a * R)], P = D.sea[c].path, p = [P[0]], d = [0];
  for (let i = 1; i < P.length; i++) {
    const u = xyz(P[i - 1]), v = xyz(P[i]), w = Math.acos(Math.min(1, u[0] * v[0] + u[1] * v[1] + u[2] * v[2])), n = Math.max(1, Math.ceil(w / 0.02));
    for (let k = 1; k <= n; k++) { const f = Math.sin((1 - k / n) * w) / Math.sin(w), g = Math.sin((k / n) * w) / Math.sin(w), q = u.map((x, j) => x * f + v[j] * g); p.push([Math.asin(q[2]) / R, Math.atan2(q[1], q[0]) / R]); d.push(d[d.length - 1] + w / n); }
  }
  return (LANE[c] = { p, d });
}
function onLane(c, f) {
  const { p, d } = lane(c), x = f * d[d.length - 1], i = Math.max(1, d.findIndex((v) => v >= x)), k = (x - d[i - 1]) / (d[i] - d[i - 1]), [a, b] = [p[i - 1], p[i]], turn = ((b[1] - a[1] + 540) % 360) - 180;
  return [a[0] + (b[0] - a[0]) * k, a[1] + turn * k];
}
// 지구본 위의 배와 비행기. 배로만 왔다는 통계가 있는 나라가 아니면 둘을 함께 그린다. 지구본이 도는 동안에도 제자리를 따라가고, 지구 뒤쪽으로 가면 숨는다
let ships = [], sea = 0, tide = 0;
const boat = (c) => { const w = wayOf(c), only = w && w.by === "sea"; return el("span", { class: only ? null : "pair" }, el("img", { src: art("ship"), alt: "" }), only ? null : el("img", { src: art("plane"), alt: "" })); };
function sail() {
  cancelAnimationFrame(sea); sea = 0; const on = globe && ships.length && (state.s || state.w) && $("scene").hidden; $("ships").replaceChildren(...(on ? ships.map((x) => { const n = boat(x.c); n.style.width = `${Math.min(58, 34 + 3 * Math.sqrt(x.n)) * ($("stage").clientWidth < 500 ? 0.7 : 1)}px`; return (x.el = n); }) : []));
  if (!on) return;
  let past = 0;
  const go = (t) => {
    sea = requestAnimationFrame(go); if (!quiet) tide += Math.min(60, t - (past || t)); past = t; const v = globe.pointOfView(), box = $("stage").getBoundingClientRect(), R = Math.PI / 180;
    ships.forEach((x) => {
      const f = (x.at + tide / 26000) % 1, [a, b] = onLane(x.c, f), [a2, b2] = onLane(x.c, Math.min(1, f + 0.01)), q = globe.getScreenCoords(a, b, 0.014), z = globe.getScreenCoords(a2, b2, 0.014);
      const front = Math.sin(v.lat * R) * Math.sin(a * R) + Math.cos(v.lat * R) * Math.cos(a * R) * Math.cos((v.lng - b) * R) > 1 / (1 + v.altitude) + 0.03, inside = q.x > 0 && q.y > 0 && q.x < box.width && q.y < box.height;
      x.el.style.display = front && inside && f > 0.015 && f < 0.975 ? "" : "none"; x.el.style.transform = `translate(${q.x}px, ${q.y}px) translate(-50%, -70%) scaleX(${z.x > q.x ? -1 : 1})`;
    });
  };
  sea = requestAnimationFrame(go);
}
function fly() {
  if (!globe) return;
  const s = story(state.s), c = byId[state.c];
  let v = { lat: 6, lng: 36, altitude: 2.1 };
  // 한국과 산지가 함께 보이는 자리. 중남미는 북태평양 쪽에서, 아프리카와 아시아는 인도양 쪽에서 본다
  const west = { lat: 58, lng: -136, altitude: 2.6 }, east = { lat: 26, lng: 82, altitude: 2.2 };
  if (state.w) v = side() ? west : east;
  if (s) {
    const q = s.nodes[state.k], port = !s.still && D.sea[s.country].port;
    const at = (q && q.at ? [q.at] : [...new Set(s.pins.map((x) => x[0]))].filter((x) => x !== KR)).map((x) => D.places[x]);
    // 산지에 확인한 곳이 하나뿐이면 가까이 가도 볼 것이 없어서 한국까지 함께 보이게 한다
    if ((q && q.at === KR) || (!s.still && !q && at.length === 1)) v = D.places[port][1] < 0 ? west : east;
    else { const la = at.map((x) => x[0]), lo = at.map((x) => x[1]); v = { lat: (Math.min(...la) + Math.max(...la)) / 2, lng: (Math.min(...lo) + Math.max(...lo)) / 2, altitude: Math.max(0.2, Math.max(Math.max(...la) - Math.min(...la), (Math.max(...lo) - Math.min(...lo)) * 0.8) * 0.1) }; }
  }
  else if (c) { const m = center(c); const r = state.r && c.regions.find((x) => x.id === state.r); v = { lat: r ? r.lat : m.lat, lng: r ? r.lng : m.lng, altitude: Math.min(1.1, Math.max(0.13, m.span * 0.085)) * (r ? 0.55 : 1) }; }
  if (!s && !c && !state.w && state.f) {
    // 고른 품종의 상품이 가장 많은 나라 쪽으로 돌린다
    const n = (x) => (x.mix.find((m) => m[0] === state.f) || [0, 0])[1], top = [...D.countries].sort((x, y) => n(y) - n(x))[0];
    v = { ...center(top), altitude: 2.1 };
  }
  globe.pointOfView(v, calm ? 0 : 900); [200, 500, 950, 1200].forEach((t) => setTimeout(declutter, t));
}
// 이름표가 겹치면 상품이 많은 쪽을 남긴다. 확대하면 숨은 이름표가 나온다.
function declutter() {
  const box = $("stage").getBoundingClientRect(), kept = [], v = globe.pointOfView(), rad = Math.PI / 180;
  // 지구 가장자리에 걸린 이름표는 다른 나라 위에 얹혀 보여서 숨긴다
  const edge = (n) => Math.sin(v.lat * rad) * Math.sin(n.dataset.lat * rad) + Math.cos(v.lat * rad) * Math.cos(n.dataset.lat * rad) * Math.cos((v.lng - n.dataset.lng) * rad) < 1 / (1 + v.altitude) + 0.12 * Math.min(1, v.altitude);
  [...document.querySelectorAll(".pin")].sort((a, b) => b.dataset.w - a.dataset.w).forEach((n) => {
    const r = n.getBoundingClientRect(), out = !r.width || n.dataset.back === "1" || edge(n) || r.right < box.left || r.left > box.right;
    const hit = kept.some((k) => r.left < k.right + 3 && r.right > k.left - 3 && r.top < k.bottom + 3 && r.bottom > k.top - 3);
    n.classList.toggle("off", out || hit); if (!out && !hit) kept.push(r);
  });
}
// 선 길이를 1로 보았을 때 칠하는 길이와 비우는 길이
const DASH = (d) => (d.bean ? [0.06, 0.94] : d.v === 2 ? [0.08, 0.05] : d.v === 3 ? [0.02, 0.06] : d.v === 4 ? [0.011, 0.005] : [1, 0]);
const tint = (d) => (d.bean ? "#2456c8" : d.col);
function start() {
  const world = topojson.feature(window.WORLD, window.WORLD.objects.countries).features;
  globe = Globe({ animateIn: false })($("globe")).backgroundColor("rgba(0,0,0,0)").showGlobe(true).showGraticules(false).atmosphereColor("#b7a78f").atmosphereAltitude(0.1)
    .polygonsData(world).polygonSideColor(() => "rgba(90,80,66,.25)").polygonStrokeColor(() => "#faf7f2").polygonsTransitionDuration(0).polygonCapCurvatureResolution(3)
    .polygonLabel(() => "").onPolygonClick((p) => { const c = byNum[p.id]; if (c) go({ c: c.id }); })
    .onPolygonHover((p) => { $("globe").style.cursor = p && byNum[p.id] ? "pointer" : "grab"; })
    .htmlElement(pin).htmlAltitude(0.012).htmlTransitionDuration(0)
    .htmlElementVisibilityModifier((n, vis) => { n.dataset.back = vis ? "0" : "1"; n.style.display = vis ? "" : "none"; })
    .pathPoints("p").pathPointLat((p) => p[0]).pathPointLng((p) => p[1]).pathPointAlt((p) => (p.length > 2 && p[2] < 1 ? p[2] : 0.014)).pathResolution(0.5).pathColor(tint).pathStroke((d) => (d.bean ? 7 : d.w))
    .pathDashLength((d) => DASH(d)[0]).pathDashGap((d) => DASH(d)[1]).pathDashAnimateTime((d) => (d.bean ? 3600 : 0)).pathTransitionDuration(0);
  globe.renderer().setPixelRatio(Math.min(devicePixelRatio, 1.75));
  const m = globe.globeMaterial(); m.color.set("#dbe5ea"); if (m.specular) m.specular.set("#000000");
  const k = globe.controls(); k.minDistance = 104; k.maxDistance = 420; k.enablePan = false;
  let wait = 0; k.addEventListener("change", () => { if (!wait) wait = setTimeout(() => { wait = 0; declutter(); }, 120); });
  const size = () => { const b = $("stage").getBoundingClientRect(); globe.width(b.width).height(b.height); declutter(); };
  new ResizeObserver(size).observe($("stage")); size();
  globe.renderer().domElement.after($("ships")); // 배가 이름표를 가리지 않게 지구본과 이름표 사이에 둔다
  window.__globe = globe;
}
const zoom = (f) => globe && globe.pointOfView({ altitude: Math.min(3, Math.max(0.05, globe.pointOfView().altitude * f)) }, calm ? 0 : 300);
$("home").onclick = () => { state.f = null; go({}); }; $("zin").onclick = () => zoom(0.6); $("zout").onclick = () => zoom(1.6);
$("aspic").onclick = () => { asMap = false; stage(); }; $("asmap").onclick = () => { asMap = true; stage(); };
$("pause").onclick = () => { quiet = !quiet; stage(); };
const seen = { get: () => { try { return localStorage.getItem("coffee-globe-guide"); } catch { return null; } }, set: () => { try { localStorage.setItem("coffee-globe-guide", "1"); } catch { /* 저장이 막힌 브라우저 */ } } };
$("help").onclick = () => { $("guide").hidden = !$("guide").hidden; }; $("guideok").onclick = () => { $("guide").hidden = true; seen.set(); $("help").focus(); };
$("guide").hidden = !!seen.get();
// 건너뛰기 링크가 주소의 #을 바꾸면 보던 나라가 사라지므로 초점만 옮긴다
document.querySelector(".skip").addEventListener("click", (e) => { e.preventDefault(); $("panel").focus(); });
// 좁은 화면에서는 메뉴가 옆으로 밀린다. 지금 메뉴가 보이게 밀어 두고, 더 있으면 오른쪽 끝을 흐리게 한다
const menu = document.querySelector(".top nav"), menuOn = menu.querySelector(".on"), menuMore = () => menu.classList.toggle("more", menu.scrollLeft + menu.clientWidth < menu.scrollWidth - 4);
if (menuOn) menu.scrollLeft = menuOn.offsetLeft - menu.offsetLeft - 40; menu.addEventListener("scroll", menuMore, { passive: true }); addEventListener("resize", menuMore); menuMore();
$("tools").hidden = false;
addEventListener("popstate", () => go(fromHash(), false));
try { start(); } catch (e) { console.error(e); globe = null; }
go(fromHash(), false);
// 좁은 화면에서는 처음 안내가 검색에서 고른 상품을 덮는다. 이때는 닫아 두고 다음에 열 때 보여 준다
if (state.i != null && matchMedia("(max-width:860px)").matches) $("guide").hidden = true;
