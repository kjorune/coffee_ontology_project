// 결과가 하나도 없을 때만 쓴다. 외래어 표기가 조금 다른 말(네추럴, 까뚜라)을 검색 목록에 있는 말로 바꾼다.
const initial = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
const vowel = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ";
// 받침은 첫소리와 섞이지 않게 앞에 -를 붙여 구별한다.
const final = ["", ...Array.from("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ", (letter) => `-${letter}`)];
// 외래어를 적을 때 서로 바꿔 쓰는 글자. 이 안에서 바뀐 것은 다른 글자로 바뀐 것보다 가깝게 본다.
const soundsLike = ["ㄱㄲㅋ", "ㄷㄸㅌ", "ㅂㅃㅍ", "ㅅㅆ", "ㅈㅉㅊ", "ㅐㅔㅒㅖ", "ㅏㅑ", "ㅓㅕ", "ㅗㅛ", "ㅜㅠㅡ", "ㅏㅓ", "ㅓㅗ", "ㅏㅘ", "ㅘㅝ", "ㅙㅚㅞ", "ㅟㅢㅣ"].map((group) => Array.from(group))
  .concat(["ㄴㅁㅇ", "ㄱㄲㅋ", "ㄷㅅㅆㅈㅊㅌ", "ㅂㅍ"].map((group) => Array.from(group, (letter) => `-${letter}`)));
const closeCost = 0.4;

function clean(text) {
  return text.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
}

function letters(text) {
  return Array.from(text).flatMap((letter) => {
    const offset = letter.codePointAt(0) - 0xAC00;
    if (offset < 0 || offset >= 11172) return [letter];
    const parts = [initial[Math.floor(offset / 588)], vowel[Math.floor((offset % 588) / 28)]];
    return offset % 28 ? [...parts, final[offset % 28]] : parts;
  });
}

function swapCost(a, b) {
  if (a === b) return 0;
  return soundsLike.some((group) => group.includes(a) && group.includes(b)) ? closeCost : 1;
}

function distance(a, b) {
  let above = [0, ...b.map((_, index) => index + 1)];
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(above[j] + 1, row[j - 1] + 1, above[j - 1] + swapCost(a[i - 1], b[j - 1]));
    }
    above = row;
  }
  return above[b.length];
}

export function collectWords(entries) {
  const words = new Map();
  for (const entry of entries) {
    for (const text of [entry.name, ...entry.aliases, ...entry.englishNames, ...(entry.searchWords || [])]) {
      for (const part of text.split(/[^\p{L}\p{N}]+/u)) {
        // "니카라과의 커피 생산"에서는 "니카라과"를 담는다.
        const word = clean(part).replace(/(?<=\p{L}{2})의$/u, "");
        // SL28과 SL34처럼 숫자가 다른 이름은 비슷해도 다른 것이다.
        if (word.length < 2 || /\p{N}/u.test(word)) continue;
        const known = words.get(word);
        if (known) known.count += 1;
        else words.set(word, { word, count: 1, letters: letters(word) });
      }
    }
  }
  return [...words.values()];
}

export function nearestWord(words, text) {
  const wanted = clean(text);
  const parts = letters(wanted);
  if (parts.length < 4 || /\p{N}/u.test(wanted)) return undefined;
  // 짧은 말은 글자 하나만 달라도 다른 말이 된다. 두 글자쯤이면 비슷한 소리 하나, 세 글자쯤이면 둘까지만 받는다.
  const limit = parts.length < 6 ? closeCost : parts.length < 8 ? closeCost * 2 : parts.length * 0.2;
  let best;
  for (const candidate of words) {
    if (Math.abs(candidate.letters.length - parts.length) > limit) continue;
    if (swapCost(parts[0], candidate.letters[0]) === 1) continue;
    const gap = distance(parts, candidate.letters);
    if (gap > limit) continue;
    if (!best || gap < best.gap || (gap === best.gap && candidate.count > best.count)) best = { ...candidate, gap };
  }
  return best && { word: best.word, same: best.gap === 0 };
}
