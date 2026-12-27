const leadingJamo = "ᄀᄁᄂᄃᄄᄅᄆᄇᄈᄉᄊᄋᄌᄍᄎᄏᄐᄑᄒ";
export const byName = new Intl.Collator("ko").compare;
export const statusNames = { applied: "반영됨", proposed: "제안" };

function normalize(text) {
  return text.normalize("NFKC").toLowerCase().replace(/\s+/gu, "");
}

function initials(text) {
  return Array.from(text, (letter) => {
    const offset = letter.codePointAt(0) - 0xAC00;
    return offset >= 0 && offset < 11172 ? leadingJamo[Math.floor(offset / 588)] : letter;
  }).join("");
}

function term(text) {
  const value = normalize(text);
  return { value, initialOnly: /^[ᄀ-ᄒ]+$/u.test(value) };
}

export function createSearchIndex(concepts) {
  return concepts.map((concept) => {
    const name = normalize(concept.name);
    const aliases = concept.aliases.map(normalize);
    return {
      concept,
      name, nameInitials: initials(name), aliasInitials: aliases.map(initials),
      otherNames: [...concept.englishNames.map(normalize), ...aliases],
      definition: normalize(concept.definition), beginner: normalize(concept.beginner),
      searchWords: (concept.searchWords || []).map((text) => {
        const value = normalize(text);
        return { text, value, initials: initials(value) };
      }),
    };
  });
}

function matchTerm(entry, { value, initialOnly }) {
  const name = initialOnly ? entry.nameInitials : entry.name;
  if (name === value) return { tier: 0 };
  const exactWord = !initialOnly && entry.searchWords.find((word) => word.value === value);
  if (exactWord) return { tier: 1, word: exactWord.text };
  if (name.startsWith(value)) return { tier: 2 };
  if (name.includes(value)) return { tier: 3 };
  const otherNames = initialOnly ? entry.aliasInitials : entry.otherNames;
  if (otherNames.some((alias) => alias.includes(value))) return { tier: 4 };
  const searchWord = entry.searchWords.find((word) => (initialOnly ? word.initials : word.value).includes(value));
  if (searchWord) return { tier: 4, word: searchWord.text };
  if (initialOnly) return null;
  if (entry.definition.includes(value)) return { tier: 5 };
  if (entry.beginner.includes(value)) return { tier: 6 };
  return null;
}

function score(entry, whole, words) {
  if (!whole.value) return { rank: [0, 0, 0], searchWords: [] };
  const direct = matchTerm(entry, whole);
  const asDirect = () => direct && { rank: [direct.tier, 0, 0], searchWords: direct.word ? [direct.word] : [] };
  if (words.length === 1) return asDirect();
  const matches = words.map((word) => matchTerm(entry, word));
  if (matches.includes(null)) return asDirect();
  const weakest = Math.max(...matches.map(({ tier }) => tier));
  if (direct && direct.tier <= weakest) return asDirect();
  return {
    rank: [weakest, 1, matches.reduce((total, { tier }) => total + tier, 0)],
    searchWords: [...new Set(matches.map(({ word }) => word).filter(Boolean))],
  };
}

export function searchConcepts(index, query, accepts = () => true) {
  const whole = term(query);
  const words = query.trim().split(/\s+/u).filter(Boolean).map(term);
  const hits = [];
  for (const entry of index) {
    if (!accepts(entry.concept)) continue;
    const result = score(entry, whole, words);
    if (result) hits.push({ concept: entry.concept, ...result });
  }
  return hits.sort((a, b) =>
    a.rank[0] - b.rank[0] || a.rank[1] - b.rank[1] || a.rank[2] - b.rank[2] ||
    (a.concept.order || 0) - (b.concept.order || 0) || byName(a.concept.name, b.concept.name));
}

export function searchWordNote(words) {
  const offset = words.at(-1).codePointAt(words.at(-1).length - 1) - 0xAC00;
  const tail = offset >= 0 && offset < 11172 ? offset % 28 : 0;
  // 받침이 없거나 ㄹ이면 '로', 다른 받침이면 '으로'
  return words.map((word) => `'${word}'`).join(", ") + `${tail && tail !== 8 ? "으로" : "로"}도 찾습니다.`;
}

// 하나씩은 찾을 수 있는 말인지 본다. 비슷한 말로 바꿀 낱말을 고를 때 쓴다.
export function findsAnything(index, word) {
  const wanted = term(word);
  return index.some((entry) => matchTerm(entry, wanted));
}

export function watchQuery(input, update) {
  let composing = false;
  let timer;
  const cancel = () => clearTimeout(timer);
  function schedule() {
    cancel();
    timer = setTimeout(update, 250);
  }
  input.addEventListener("compositionstart", () => {
    composing = true;
    cancel();
  });
  input.addEventListener("compositionend", () => {
    composing = false;
    schedule();
  });
  input.addEventListener("input", (event) => {
    if (!event.isComposing && !composing) schedule();
  });
  return { cancel, get composing() { return composing; } };
}

export async function readWiki(forceReload) {
  const response = await fetch("data/wiki.json", { cache: forceReload ? "reload" : "default" });
  if (!response.ok) throw new Error("Wiki data unavailable");
  const data = await response.json();
  if (data.schemaVersion !== 1) throw new Error("Unknown wiki data version");
  return data;
}

// 지구본의 나라, 지역, 경로, 상품. 개념과 같은 방법으로 찾도록 모양을 맞춘다.
export async function readGlobe(forceReload) {
  const response = await fetch("data/globe.json", { cache: forceReload ? "reload" : "default" });
  if (!response.ok) throw new Error("Globe list unavailable");
  const kinds = ["화면", "나라", "지역", "경로", "상품"];
  return (await response.json()).entries.map(({ words, ...entry }) => ({
    ...entry, aliases: words, englishNames: [], definition: "", beginner: "", order: kinds.indexOf(entry.group),
  }));
}

export function element(tag, className = "", text = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}
