// 묘목에서 한 잔까지. 화면을 내리면 그림과 아래 막대를 지금 읽는 단계에 맞춘다.
const steps = [...document.querySelectorAll(".step")];
const links = [...document.querySelectorAll(".bar li")];
const scenes = [...document.querySelectorAll(".stage figure")];
const list = document.querySelector(".bar ol");
const stage = document.querySelector(".stage");
const end = document.querySelector(".end");
const stacked = matchMedia("(max-width:860px) and (min-height:501px),(max-width:599px)");
let now = -2;
let ended = false;

function center() {
  const link = links[now];
  if (link) list.scrollTo({ left: link.offsetLeft - list.clientWidth / 2 + link.clientWidth / 2 });
}

// 새 단계가 글 칸의 절반을 차지하면 그림과 막대를 바꾼다.
function look() {
  const line = innerHeight * (stacked.matches ? 0.67 : 0.46);
  let current = -1;
  steps.forEach((step, i) => { if (step.getBoundingClientRect().top <= line) current = i; });
  ended = end.getBoundingClientRect().top <= line;
  if (current === now) return;
  now = current;
  scenes.forEach((scene, i) => {
    scene.classList.toggle("on", i === Math.max(current, 0));
    if (i === current + 1) scene.firstElementChild.loading = "eager";
  });
  links.forEach((link, i) => {
    link.classList.toggle("past", i <= current);
    link.classList.toggle("now", i === current);
    if (i === current) link.firstElementChild.setAttribute("aria-current", "step");
    else link.firstElementChild.removeAttribute("aria-current");
  });
  center();
}

function jump(part) {
  part.scrollIntoView({ behavior: "instant" });
  look();
}

addEventListener("scroll", look, { passive: true });
look();

// 창 크기나 방향이 바뀌면 글의 높이가 달라지므로 보던 단계로 돌아간다.
// 휴대폰 주소 막대가 접힐 때는 그림 높이가 그대로라 움직이지 않는다.
const size = () => `${innerWidth}x${stage.clientHeight}`;
let last = size();
addEventListener("resize", () => {
  const step = steps[now];
  if (size() !== last && step) jump(ended ? end : step);
  last = size();
  look();
  center();
});

// 주소에 단계가 있으면, 사용자가 움직이기 전까지 글꼴이 들어와 높이가 변할 때마다 자리를 다시 맞춘다.
const settle = new ResizeObserver(() => {
  const step = steps.find(({ id }) => `#${id}` === location.hash);
  if (step) jump(step);
});
settle.observe(document.querySelector(".steps"));
for (const name of ["wheel", "touchstart", "keydown", "pointerdown"]) {
  addEventListener(name, () => settle.disconnect(), { once: true, passive: true });
}

document.addEventListener("change", ({ target }) => {
  for (const pane of target.closest(".fork")?.querySelectorAll("[data-way]") ?? []) pane.hidden = pane.dataset.way !== target.value;
});
