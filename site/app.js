// 이 사이트를 휴대폰에 설치하고 오프라인에서 열 수 있게 서비스 워커를 켠다.
const appRoot = new URL(".", document.currentScript.src);

if ("serviceWorker" in navigator) {
  const firstVisit = !navigator.serviceWorker.controller;
  navigator.serviceWorker.register(new URL("sw.js", appRoot)).catch(() => {});
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (firstVisit) saveFirstPage().catch(() => {});
  }, { once: true });
}

// 처음 연 페이지는 서비스 워커가 켜지기 전에 받았으므로 따로 저장한다.
async function saveFirstPage() {
  const page = new URL(location.pathname, location.origin);
  if (!page.href.startsWith(`${appRoot}concepts/`)) return;
  await (await caches.open("coffee-wiki-visited")).add(page);
}

async function showSavedPages() {
  const list = document.getElementById("saved-pages");
  if (!list || !("caches" in window)) return;
  const saved = new Map();
  for (const name of await caches.keys()) {
    if (!name.startsWith("coffee-wiki-")) continue;
    const cache = await caches.open(name);
    for (const request of await cache.keys()) {
      const url = new URL(request.url);
      if (!url.href.startsWith(`${appRoot}concepts/`)) continue;
      const response = await cache.match(request);
      if (!response) continue;
      const page = await response.text();
      const title = new DOMParser().parseFromString(page, "text/html").querySelector("h1");
      if (title) saved.set(url.pathname, title.textContent);
    }
  }
  const items = [...saved].sort((a, b) => a[1].localeCompare(b[1], "ko")).map(([path, title]) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = path;
    link.textContent = title;
    item.append(link);
    return item;
  });
  list.replaceChildren(...items);
  document.getElementById("saved-section").hidden = !items.length;
}

showSavedPages();
