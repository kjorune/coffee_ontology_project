"use strict";
// 커피가 거치는 곳을 풍경 그림 위에 차례로 놓고, 트럭과 배와 비행기가 커피를 싣고 지나간다.
// 그림 조각은 art 폴더에 있다. 거치는 곳은 사례마다 기록에 맞춰 따로 그린 그림을, 배경은 산지마다 다른 그림을 쓴다. 자료에서 확인한 곳만 그리고, 찾지 못한 단계는 오른쪽 글에만 적는다.
// 항구와 공항도 확인하지 못해서 그리지 않는다. 길은 그림 밖으로 나가고, 배와 비행기는 바다 위에만 있다.
// el, svg, icon, art, STATE, V, quiet, step, badge, sortOf는 globe.js에 있다.
const Scene = (() => {
  const W = 1000, H = 780, SAIL = "M1230 548C1010 566 700 650 338 700", FLY = "M1230 432C1010 466 640 500 352 590";
  const XS = [[], [420], [225, 655], [152, 450, 748], [118, 350, 582, 812]], WIDE = [0, 380, 335, 288, 232];
  const pic = (name, x, y, w, ratio = 0.7, o = {}) => svg("image", { href: art(name), x: x - w / 2, y: y - w * ratio, width: w, height: w * ratio, ...o });
  const move = (name, w) => svg("g", {}, svg("g", {}, pic(name, 0, 4, w, 0.6)));
  const low = (w) => { const c = (w.charCodeAt(w.length - 1) - 0xac00) % 28; return { of: w + (c ? "을" : "를"), to: w + (c && c !== 8 ? "으로" : "로") }; };
  const name = (q) => q.t.replace(/ ?\(.+?\)/g, "");
  const BY = { sea: "배로", air: "주로 비행기로", both: "배나 비행기로" }, CRAFT = { sea: "배", air: "주로 비행기", both: "배 또는 비행기" }, clamp = (v) => Math.max(0, Math.min(1, v)), ease = (u) => u * u * (3 - 2 * u);
  let cur = null, raf = 0, last = 0;

  function build(s) {
    const n = s.nodes.length, m = n - 1, xs = XS[m], w = WIDE[m], base = (i) => 300 + (i % 2) * 20, road = (i) => [xs[i], base(i) + 16];
    const S = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }), add = (...k) => S.append(...k);
    add(svg("image", { href: art(s.bg), x: -206, y: -130, width: 1413, height: 942 }));
    // 길. 마지막 길은 그림 오른쪽 밖으로 나간다. 어디서 배나 비행기에 싣는지 모르기 때문이다
    const legs = [null]; for (let i = 1; i < m; i++) { const [a, b] = road(i - 1), [c, d] = road(i), q = (a + c) / 2; legs.push(`M${a} ${b}C${q} ${b} ${q} ${d} ${c} ${d}`); }
    const [ex, ey] = road(m - 1); legs.push(`M${ex} ${ey}C${ex + 110} ${ey} 1000 332 1230 322`);
    const trail = legs.slice(1), line = (d, a) => svg("path", { d, fill: "none", "stroke-linecap": "round", ...a });
    // 가는 쪽을 알려 주는 작은 꺾쇠
    const point = (d, fs, a) => { const p = line(d, {}), l = p.getTotalLength(); return fs.map((f) => { const [q, r] = [p.getPointAtLength(l * f), p.getPointAtLength(l * f + 2)]; return svg("path", { d: "M-6 -7L4 0L-6 7", fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", transform: `translate(${q.x} ${q.y}) rotate(${(Math.atan2(r.y - q.y, r.x - q.x) * 180) / Math.PI})`, ...a }); }); };
    add(svg("filter", { id: "rough", x: "-5%", y: "-20%", width: "110%", height: "140%" }, svg("feTurbulence", { type: "fractalNoise", baseFrequency: 0.035, numOctaves: 2, seed: 4 }), svg("feDisplacementMap", { in: "SourceGraphic", scale: 6 })));
    add(svg("g", { filter: "url(#rough)" }, ...trail.map((d) => line(d, { stroke: "#9c7646", "stroke-width": 23 })), ...trail.map((d) => line(d, { stroke: "#dcba8c", "stroke-width": 18 }))));
    // 근거의 세기를 나타내는 선은 두 곳을 잇는 자료가 있을 때만 길 위에 겹친다
    s.nodes.slice(1, m).forEach((q, j) => { const v = q.leg.v; if (v) add(line(legs[j + 1], { class: "way", ...(V[v].dash ? { "stroke-dasharray": "15 11" } : {}) })); });
    trail.forEach((d, j) => add(...point(d, j === m - 1 ? [0.25, 0.5] : [0.5], { stroke: "#fff", "stroke-width": 4.5 })));
    const paths = [s.by !== "air" && SAIL, s.by !== "sea" && FLY].filter(Boolean);
    paths.forEach((d) => add(line(d, { class: "wake" }), ...point(d, [0.55, 0.75, 0.93], { class: "wake" })));
    s.nodes.slice(0, m).forEach((q, i) => add(pic(q.art, xs[i], base(i) + 6, w)));
    add(pic("korea", 125, 740, 250));
    const T = svg("g", {}, svg("ellipse", { cx: 0, cy: 3, rx: 47, ry: 5, fill: "rgba(36,33,29,.22)" }), svg("g", {}, svg("g", {}), pic("truck", 0, 5, 108, 0.6), pic("pickup", 0, 5, 108, 0.6))), B = move("ship", 205), P = move("plane", 160);
    add(T, B, P);
    const tracks = legs.map((d) => d && line(d, { stroke: "none" })), sea = line(SAIL, { stroke: "none" }), sky = line(FLY, { stroke: "none" }); add(...tracks.filter(Boolean), sea, sky);

    const pct = (v, all) => `${(100 * v) / all}%`, board = el("div", { class: "board" }, S);
    const stops = s.nodes.map((q, i) => {
      const home = i === m, x = home ? 125 : xs[i], foot = home ? 740 : base(i), top = foot - (home ? 175 : w * 0.68), b = el("button", { type: "button", class: home ? "halt home" : "halt", "aria-label": `${i + 1}단계 ${q.k}, ${q.t}`, onclick: () => step(i) }, el("span", { class: "tag" }, el("b", {}, el("i", {}, String(i + 1)), q.k), home ? null : el("span", {}, name(q))));
      b.style.left = pct(x, W); b.style.top = pct(top, H); b.style.height = pct(foot + (home ? 38 : 82) - top, H); b.style.width = pct(home ? 230 : w * 0.94, W); return b;
    });
    const notes = s.nodes.slice(1, m).map((q, j) => { if (!q.leg.mini) return null; const e = el("span", { class: "dist", "aria-hidden": "true" }, q.leg.mini); e.style.left = pct((xs[j] + xs[j + 1]) / 2, W); e.style.top = pct(268, H); return e; });
    const craft = el("span", { class: "dist sea", "aria-hidden": "true" }, CRAFT[s.by]); craft.style.left = pct(600, W); craft.style.top = pct(612, H);
    const line2 = el("span", { class: "said" }), cap = el("p", { class: "cap", "aria-hidden": "true" }, line2);
    board.append(...stops, ...notes.filter(Boolean), craft); const sort = badge(s); sort.textContent = sortOf(s, true); $("scene").replaceChildren(board, cap, sort);
    cur = { s, n, m, tracks, sea, sky, stops, T, B, P, cap: line2, i: 0, u: 1, wait: 0, loop: true, load: "", said: "" };
    [...tracks, sea, sky].forEach((g) => { if (g) g.len = g.getTotalLength(); });
    // 떠나기 전에는 배와 비행기가 바다 오른쪽에서 기다린다
    [[sea, 800], [sky, 895]].forEach(([g, x]) => { let f = 0; while (g.getPointAtLength(g.len * f).x > x) f += 0.005; g.rest = f; });
  }
  const on = (g, f) => { const l = g.len * f; return [g.getPointAtLength(l), g.getPointAtLength(Math.max(0, l - 3)), g.getPointAtLength(Math.min(g.len, l + 3))]; };
  // 커피 모양은 떠날 때는 싣는 것, 닿으면 그곳에서 바뀐 것으로 바뀐다
  function draw(t) {
    const c = cur, { i, u, m, s } = c, q = s.nodes[i], over = i === m, moving = i > 0 && u < 1, wave = quiet ? 0 : 2.4 * Math.sin(t / 420);
    // 트럭: 마지막 단계에서는 앞쪽 4분의 1 동안 그림 밖으로 나간다
    const g = c.tracks[Math.max(1, i)], f = i === 0 ? 0 : over ? ease(clamp(u / 0.26)) : ease(u), [p, a, b] = on(g, f), dx = b.x - a.x, dir = dx < -0.4 ? -1 : 1, tilt = Math.max(-9, Math.min(9, (Math.atan2(b.y - a.y, Math.abs(dx)) * 180) / Math.PI)) * dir;
    c.T.setAttribute("transform", `translate(${p.x} ${p.y})`); c.T.lastChild.setAttribute("transform", `scale(${dir} 1) rotate(${tilt * dir})`); c.T.style.opacity = clamp((1090 - p.x) / 110);
    // 배와 비행기는 한국으로 가는 마지막 단계에서만 움직인다
    const x = over ? clamp((u - 0.24) / 0.76) : 0, along = (g) => on(g, g.rest + (1 - g.rest) * ease(x))[0], w = along(c.sea), k = along(c.sky);
    c.B.setAttribute("transform", `translate(${w.x} ${w.y + wave})`); c.B.style.display = s.by === "air" ? "none" : "";
    c.P.setAttribute("transform", `translate(${k.x} ${k.y + wave * 0.6})`); c.P.style.display = s.by === "sea" ? "none" : "";
    const kind = moving ? q.leg.load[0] : q.s, [load, truck, pickup] = c.T.lastChild.children;
    if (c.load !== kind) { c.load = kind; load.replaceChildren(svg("image", { href: art(kind), x: -42, y: -59, width: 44, height: 44 })); }
    truck.style.display = kind === "cherry" ? "none" : ""; pickup.style.display = kind === "cherry" ? "" : "none"; load.style.display = kind === "cherry" ? "none" : "";
    const said = !moving ? `${q.k} · ${STATE[q.s]}` : `${low(q.leg.load[1]).of} 싣고 ${over ? `한국으로 · ${BY[s.by]}` : low(q.k).to}${!over && q.leg.mini ? ` · ${q.leg.mini}` : ""}`;
    if (c.said !== said) { c.said = said; c.cap.replaceChildren(icon(kind, 26), said); }
    c.stops.forEach((n, j) => n.classList.toggle("on", j === i && (!moving || !c.loop)));
  }
  function tick(t) {
    raf = requestAnimationFrame(tick); const c = cur, dt = Math.min(60, t - (last || t)); last = t;
    if (quiet) return;
    if (c.u < 1) { c.u = Math.min(1, c.u + dt / (c.i === c.m ? 7600 : 2600)); c.wait = c.i === c.m ? 2600 : 1300; }
    else if (c.loop && (c.wait -= dt) <= 0) { c.i = (c.i + 1) % c.n; c.u = c.i ? 0 : 1; c.wait = 1300; }
    draw(t);
  }
  return {
    // k가 없으면 처음부터 끝까지 되풀이하고, 있으면 그 단계까지 한 번만 간다
    show(s, k, before) {
      if (!cur || cur.s !== s) build(s);
      const c = cur; c.loop = k == null;
      if (k == null) { c.i = 0; c.u = 1; c.wait = 1300; } else { c.i = k; c.u = k > 0 && before === k - 1 && !quiet ? 0 : 1; }
      draw(last); if (!raf) { last = 0; raf = requestAnimationFrame(tick); }
    },
    hide() { cancelAnimationFrame(raf); raf = 0; },
    get now() { return cur && { i: cur.i, u: cur.u, loop: cur.loop, said: cur.said }; },
  };
})();
