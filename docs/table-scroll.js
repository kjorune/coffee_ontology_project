for (const wrapper of document.querySelectorAll(".tablewrap")) {
  const table = wrapper.querySelector("table");
  if (!table) continue;

  const hint = document.createElement("p");
  hint.className = "table-scroll-hint";
  hint.textContent = "옆으로 밀어 보기";
  hint.hidden = true;
  wrapper.before(hint);

  function update() {
    const scrolls = wrapper.clientWidth > 0 && wrapper.scrollWidth > wrapper.clientWidth + 1;
    if (hint.hidden !== scrolls) return;
    hint.hidden = !scrolls;
    if (scrolls) {
      wrapper.tabIndex = 0;
      wrapper.setAttribute("role", "region");
      wrapper.setAttribute("aria-label", "가로로 이동할 수 있는 표");
    } else {
      wrapper.removeAttribute("tabindex");
      wrapper.removeAttribute("role");
      wrapper.removeAttribute("aria-label");
    }
  }

  update();
  const observer = new ResizeObserver(update);
  observer.observe(wrapper);
  observer.observe(table);
}
