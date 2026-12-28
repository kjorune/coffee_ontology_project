// 빌드가 버전과 파일 목록을 채운다. site/sw.template.js를 고친다.
const version = "b19f7a0d5837";
const files = [
  "index.html",
  "search.html",
  "graph.html",
  "domains.html",
  "tree.html",
  "glossary.html",
  "questions.html",
  "offline.html",
  "data/wiki.json",
  "data/globe.json",
  "manifest.webmanifest",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/maskable-512.png",
  "icons/apple-touch-icon.png",
  "icons/favicon-48.png",
  "domains/assessment.html",
  "domains/biology.html",
  "domains/brewing.html",
  "domains/culture.html",
  "domains/farming.html",
  "domains/manufacturing.html",
  "domains/retail.html",
  "domains/sustainability.html",
  "domains/trade.html",
  "readers/barista.html",
  "readers/enjoy.html",
  "readers/expert.html",
  "app.js",
  "concept.css",
  "graph-layout.js",
  "graph.css",
  "graph.js",
  "journey.css",
  "journey.js",
  "near-words.js",
  "search.js",
  "style.css",
  "table-scroll.js",
  "wiki-search.js",
  "fonts/gowun-batang/gowun-batang-bold.css",
  "fonts/pretendard-1.3.9/pretendardvariable-dynamic-subset.css"
];
const prefix = "coffee-wiki-";
const coreName = `${prefix}core-${version}`;
const visitedName = `${prefix}visited`;
const longWait = 4000;
const shortWait = 1000;
let useSaved = false;

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(coreName);
    await cache.addAll(files.map((file) => new Request(file, { cache: "reload" })));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(`${prefix}core-`) && name !== coreName) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

function pageKey(url) {
  const key = new URL(url.pathname, url.origin);
  if (key.pathname.endsWith("/")) key.pathname += "index.html";
  return key.href;
}

async function findSaved(key) {
  for (const name of [coreName, visitedName]) {
    const found = await (await caches.open(name)).match(key);
    if (found) return found;
  }
  return undefined;
}

async function savePage(key, response) {
  try {
    if (await (await caches.open(coreName)).match(key)) return;
    await (await caches.open(visitedName)).put(key, response);
  } catch {
    // 저장 공간이 모자라도 받은 페이지는 그대로 보여 준다.
  }
}

// 서버의 최신 내용을 먼저 쓴다. 저장한 사본은 연결이 없거나 서버가 고장 났거나 페이지가 늦을 때 쓴다.
// 딸린 파일은 페이지를 따라간다. 페이지는 새것인데 스크립트나 데이터만 예전 것이 되는 일을 막는다.
async function respond(event, url) {
  const key = pageKey(url);
  const isPage = event.request.mode === "navigate";
  // 글꼴 조각과 한 잔까지의 그림은 브라우저가 받은 것만 저장한다
  const isKept = /\/(fonts\/.+\.woff2|journey\/.+\.webp)$/u.test(url.pathname);
  if (/\/(fonts|icons)\//u.test(url.pathname)) {
    const asset = await findSaved(key);
    if (asset) return asset;
  }
  const fromServer = (async () => {
    const response = await fetch(event.request, { cache: "no-cache" });
    if ((isPage || isKept) && response.ok && !response.redirected) event.waitUntil(savePage(key, response.clone()));
    return response;
  })();
  const usable = fromServer.then((response) => response.status < 500 ? response : undefined, () => undefined);
  event.waitUntil(usable);
  let first;
  if (isPage) {
    const late = new Promise((resolve) => { setTimeout(resolve, useSaved ? shortWait : longWait, "late"); });
    first = await Promise.race([usable, late]);
    useSaved = !first || first === "late";
  } else {
    first = useSaved ? "late" : await usable;
  }
  if (first && first !== "late") return first;
  const saved = await findSaved(key);
  if (saved) return saved;
  try {
    return await fromServer;
  } catch (error) {
    if (isPage) return Response.redirect(new URL("offline.html", self.registration.scope));
    throw error;
  }
}

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || !url.href.startsWith(self.registration.scope)) return;
  event.respondWith(respond(event, url));
});
